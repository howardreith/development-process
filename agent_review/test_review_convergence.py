"""Behavior tests for review convergence: materiality, correction origins, stable obligations, diagnosis, refused
redundant dispatches and one validator for the controller and direct CLI reviews (mission 2, A1-A15).

Real cooperating components: temporary Git repositories with a bare origin, the controller's state, locks, review
rounds, publication ledger and readiness, driven through the CLI dispatch (`run_cli`). The Codex reviewer, Claude
session provenance and GitHub are the labeled simulations from test_agent_review: each scripted reviewer item is a
simulated response, not a model exchange.

Run: python -m unittest agent_review/test_review_convergence.py -v
"""
import json
import os
import sys
import unittest
import uuid

_HERE = os.path.dirname(os.path.abspath(__file__))
if _HERE not in sys.path:
    sys.path.insert(0, _HERE)
if getattr(sys.modules.get("agent_review"), "__file__", None) is None:
    sys.modules.pop("agent_review", None)
import agent_review as ar  # noqa: E402
from test_agent_review import Env, finding, fixed, git, report, review_result, run_cli  # noqa: E402

RP = ar.review_policy


def rebutted(fid, evidence="simulated rebuttal"):
    return {"finding_id": fid, "disposition": "rebutted", "commits": [], "evidence": evidence}


def deferred(fid):
    return {"finding_id": fid, "disposition": "deferred_optional", "commits": [], "evidence": "optional follow-up"}


def source(reference, shows, ids=()):
    return {"kind": "source", "reference": reference, "finding_ids": list(ids), "shows": shows}


def follow_up(fid, category="optional_polish"):
    return finding(fid, blocks=False, category=category, kind="follow_up", reference="preference",
                   origin="first_review", origin_rationale="")


class ConvergenceFixture:
    """A foreground enrollment with one final checkpoint, driven through the real CLI command paths."""

    def make_env(self, max_rounds=8, gates=None, extra_files=None):
        plan = {"schema_version": "agent-review.plan.v1", "mission_id": "fixture", "title": "Fixture mission",
                "checkpoints": [{"id": "final", "type": "final", "scope": "s",
                                 "exit_conditions": ["the feature works", "its evidence is real"]}]}
        cfg = {"runtime_lock_paths": []}
        if gates:
            cfg.update(gates={g: {"argv": [sys.executable, "-c", "print('ok')"]} for g in gates},
                       required_gates=list(gates))
        env = Env("foreground", plan=plan, max_rounds=max_rounds, cfg_overrides=cfg,
                  extra_files={"caller.py": "import lib\n", "lib.py": "VALUE = 1\n", **(extra_files or {})})
        self.addCleanup(env.cleanup)
        return env

    @staticmethod
    def eid(env):
        return ar.read_json(env.dir / "state.json")["enrollment_id"]

    def cli(self, env, *argv):
        return run_cli(env, [argv[0], "--enrollment", self.eid(env), *argv[1:]])

    @staticmethod
    def change(env, name="feature.txt", text=None):
        sha = env.commit(name, text or f"{uuid.uuid4().hex}\n", f"change {name}")
        env.push()
        return sha

    def review(self, env, dispositions=(), evidence_delta=None, diagnoses=None):
        data = report(env, "final", dispositions, evidence_delta=evidence_delta)
        if diagnoses is not None:
            data["repair_diagnoses"] = diagnoses
        path = env.root / f"report-{uuid.uuid4().hex[:6]}.json"
        path.write_text(json.dumps(data), encoding="utf-8")
        return self.cli(env, "review", "--report", str(path))

    @staticmethod
    def state(env):
        return ar.read_json(env.dir / "state.json")

    @staticmethod
    def attempts(env):
        return ar.read_json(env.dir / "state.json")["rounds"][-1]["attempts"]

    def first_round(self, env, *findings):
        """Round 1 requires changes with the given findings (default: one material defect R1-F1)."""
        env.reviewer.script.append({"decision": "changes_required",
                                    "findings": list(findings) or [finding("R1-F1", origin="first_review")]})
        code, out = self.review(env)
        self.assertEqual(ar.EXIT_OK, code, out)
        return out


class MaterialityTests(ConvergenceFixture, unittest.TestCase):
    """A1, A2, A5, A12, A13: what may block, what may not, and that invalid output never becomes approval."""

    def test_a1_a_preference_produces_no_correction_round(self):
        env = self.make_env()
        preference = finding("R1-F1", category="optional_polish", origin="first_review")  # blocking preference
        env.reviewer.script = [{"decision": "changes_required", "findings": [preference]},
                               {"decision": "ready_for_owner_review", "findings": [follow_up("R1-F1")]}]
        code, out = self.review(env)
        self.assertEqual(ar.EXIT_OK, code, out)
        state = self.state(env)
        self.assertEqual(("finalize", {"final": 1}), (state["phase"], state["rounds_completed"]))
        attempts = self.attempts(env)
        self.assertEqual([False, True], [a["ok"] for a in attempts])
        self.assertIn("R1-F1: optional_polish cannot block readiness", attempts[0]["reasons"])
        self.assertIn("rejected for these reasons", env.reviewer.calls[1]["prompt"])  # A13: reasons reach the retry
        entry = state["findings"]["R1-F1"]
        self.assertEqual((False, False), (entry["blocks_readiness"], entry["correctness_obligation"]))
        self.assertEqual(2, len(env.reviewer.calls))

    def test_a2_a5_material_rare_and_evidence_blockers_still_block(self):
        env = self.make_env()
        rare = finding("R1-F1", origin="first_review", kind="protected_guarantee", reference="guarantee:data_loss")
        rare["priority"] = "P3"  # priority labels never decide materiality
        defect = finding("R1-F2", origin="first_review")
        gap = finding("R1-F3", category="evidence_gap", origin="first_review", kind="required_evidence",
                      reference="exit:2")
        self.first_round(env, rare, defect, gap)
        state = self.state(env)
        self.assertEqual(("develop", ["R1-F1", "R1-F2", "R1-F3"]), (state["phase"], state["pending_findings"]))
        self.assertTrue(all(state["findings"][f]["blocks_readiness"] for f in ("R1-F1", "R1-F2", "R1-F3")))
        review = next(c["body"] for c in env.gh.comments_list if "Astra — review" in c["body"])
        self.assertIn("Basis: `protected_guarantee` — guarantee:data_loss", review)

    def test_a_blocker_without_its_materiality_fields_is_invalid(self):
        env = self.make_env()
        bare = finding("R1-F1", origin="first_review", consequence=" ", evidence="")
        unknown = finding("R1-F2", origin="first_review", reference="X1")  # not a requirement of this enrollment
        env.reviewer.script = [{"decision": "changes_required", "findings": [bare, unknown]}] * 3
        code, out = self.review(env)
        self.assertEqual(ar.EXIT_BLOCKED, code, out)
        reasons = self.attempts(env)[0]["reasons"]
        self.assertTrue(any("R1-F1: a blocking finding needs basis.consequence" in r for r in reasons), reasons)
        self.assertTrue(any("R1-F2: a requirement basis must reference" in r for r in reasons), reasons)

    def test_a12_a13_relabelling_an_obligation_or_invalid_output_never_approves(self):
        env = self.make_env()
        self.first_round(env)
        relabel = {"decision": "ready_for_owner_review", "findings": [follow_up("R1-F1", category="defect")],
                   "assessments": [("R1-F1", "rebuttal_rejected")]}
        env.reviewer.script = [relabel] * 3
        code, out = self.review(env, [rebutted("R1-F1")], evidence_delta=[source("feature.txt:1", "the cited line")])
        self.assertEqual(ar.EXIT_BLOCKED, code, out)
        self.assertTrue(any("cannot be relabelled as a follow_up" in r for r in self.attempts(env)[0]["reasons"]))
        state = self.state(env)
        self.assertIsNone(state.get("ready_review"))
        self.assertEqual("open", state["findings"]["R1-F1"]["status"])
        self.assertEqual({"final": 1}, state["rounds_completed"])
        self.assertFalse([c for c in env.gh.comments_list if "awaiting owner review" in c["body"]])


class CorrectionTests(ConvergenceFixture, unittest.TestCase):
    """A3, A4, A9, A10, A11: correction reviews credit repairs, admit legitimate late blockers and refuse the rest."""

    def test_a3_a_repair_regression_in_an_unchanged_caller_is_admissible(self):
        env = self.make_env()
        self.first_round(env)
        fix = self.change(env, "lib.py", "VALUE = 2\n")  # the repair changes a dependency of the unchanged caller.py
        regression = finding("R2-F1", kind="regression", reference="file:lib.py", origin="repair_regression",
                             origin_rationale="")
        regression["location"] = {"file": "caller.py", "line": 1}
        unrelated = dict(regression, basis={**regression["basis"], "reference": "file:caller.py"})
        env.reviewer.script = [
            {"decision": "changes_required", "findings": [unrelated], "assessments": [("R1-F1", "fix_verified")]},
            {"decision": "changes_required", "findings": [regression], "assessments": [("R1-F1", "fix_verified")]}]
        code, out = self.review(env, [fixed("R1-F1", fix)])
        self.assertEqual(ar.EXIT_OK, code, out)
        self.assertTrue(any("must name the changed file" in r for r in self.attempts(env)[0]["reasons"]))
        state = self.state(env)
        self.assertEqual("resolved", state["findings"]["R1-F1"]["status"])  # the verified repair is credited
        self.assertEqual(["R2-F1"], state["pending_findings"])

    def test_a4_an_unsupported_constructed_case_is_deferred_not_blocking(self):
        env = self.make_env()
        constructed = follow_up("R1-F2", category="defect")
        self.first_round(env, finding("R1-F1", origin="first_review"), constructed)
        self.assertFalse(self.state(env)["findings"]["R1-F2"]["correctness_obligation"])
        fix = self.change(env)
        code, out = self.review(env, [deferred("R1-F1"), deferred("R1-F2")])  # an obligation cannot be deferred
        self.assertEqual(ar.EXIT_USAGE, code)
        self.assertIn("R1-F1 blocks readiness", out["refused"])
        env.reviewer.script = [{"decision": "ready_for_owner_review",
                                "assessments": [("R1-F1", "fix_verified"), ("R1-F2", "deferral_accepted")]}]
        code, out = self.review(env, [fixed("R1-F1", fix), deferred("R1-F2")])
        self.assertEqual(ar.EXIT_OK, code, out)
        self.assertEqual("finalize", self.state(env)["phase"])

    def test_a9_a_sixth_review_of_a_material_new_repair_is_admitted(self):
        env = self.make_env(max_rounds=8)
        self.first_round(env)
        for n in range(2, 7):
            fix = self.change(env)
            decision = "changes_required" if n < 6 else "ready_for_owner_review"
            item = {"decision": decision, "assessments": [(f"R{n - 1}-F1", "fix_verified")]}
            if n < 6:
                item["findings"] = [finding(f"R{n}-F1")]  # a distinct material omission each time
            env.reviewer.script.append(item)
            code, out = self.review(env, [fixed(f"R{n - 1}-F1", fix)])
            self.assertEqual(ar.EXIT_OK, code, out)
        self.assertEqual(6, len(env.reviewer.calls))
        self.assertEqual(("finalize", {"final": 6}), (self.state(env)["phase"], self.state(env)["rounds_completed"]))

    def test_a10_a11_late_blockers_need_a_checkable_material_origin(self):
        env = self.make_env()
        self.first_round(env)
        fix = self.change(env)
        polish = finding("R2-F1", category="optional_polish")  # a non-material late blocker on unchanged code
        unstated = finding("R2-F1", origin="first_review")
        unfounded = finding("R2-F1", origin="new_evidence")  # this round brought no new evidence
        verified = [("R1-F1", "fix_verified")]
        env.reviewer.script = [{"decision": "changes_required", "findings": [f], "assessments": verified}
                               for f in (polish, unstated, unfounded)]
        code, out = self.review(env, [fixed("R1-F1", fix)], evidence_delta=[])
        self.assertEqual(ar.EXIT_BLOCKED, code, out)
        reasons = [r for a in self.attempts(env) for r in a["reasons"]]
        self.assertIn("R2-F1: optional_polish cannot block readiness", reasons)
        self.assertTrue(any("must state its origin" in r for r in reasons), reasons)
        self.assertTrue(any("this round brought no new evidence" in r for r in reasons), reasons)
        self.assertIsNone(self.state(env).get("ready_review"))

    def test_an_earlier_omission_must_say_why_it_matters_now(self):
        env = self.make_env()
        self.first_round(env)
        fix = self.change(env)
        silent = finding("R2-F1", origin_rationale="")
        explained = finding("R2-F1")
        env.reviewer.script = [{"decision": "changes_required", "findings": [f],
                                "assessments": [("R1-F1", "fix_verified")]} for f in (silent, explained)]
        code, out = self.review(env, [fixed("R1-F1", fix)])
        self.assertEqual(ar.EXIT_OK, code, out)
        self.assertTrue(any("must explain why it is material" in r for r in self.attempts(env)[0]["reasons"]))
        self.assertEqual(["R2-F1"], self.state(env)["pending_findings"])


class DispatchTests(ConvergenceFixture, unittest.TestCase):
    """A6, A7 and regenerated evidence: a resubmission of the same candidate needs evidence that is new."""

    CLAIM = source("feature.txt:1", "the input is validated on line 1")

    def reviewed_with_claim(self, env):
        """Round 1 reviewed the candidate, whose report already cited CLAIM, and required changes."""
        env.reviewer.script.append({"decision": "changes_required", "findings": [finding("R1-F1", origin="first_review")]})
        code, out = self.review(env, evidence_delta=[self.CLAIM])
        self.assertEqual(ar.EXIT_OK, code, out)
        self.assertEqual(1, len(env.reviewer.calls))

    def test_a6_rewording_repetition_or_a_new_line_number_earns_no_review(self):
        env = self.make_env()
        self.reviewed_with_claim(env)
        attempts = (
            ([rebutted("R1-F1", "As stated, validation happens in feature.txt.")], []),  # reworded, no evidence
            ([rebutted("R1-F1")], [source("feature.txt:1", "The input is validated on line 1.")]),  # same claim
            ([rebutted("R1-F1")], [source("feature.txt:2", "the input is validated on line 1")]),  # new line only
        )
        for dispositions, delta in attempts:
            code, out = self.review(env, dispositions, evidence_delta=delta)
            self.assertEqual(ar.EXIT_USAGE, code, out)
            self.assertIn("adds no new evidence", out["refused"])
            self.assertIn("R1-F1: raised in round 1", out["refused"])
        self.assertEqual(1, len(env.reviewer.calls), "no reviewer call for any redundant resubmission")
        state = self.state(env)
        self.assertEqual(({"final": 1}, "ACTIVE"), (state["rounds_completed"], state["status"]))

    def test_a7_material_new_evidence_on_the_same_sha_keeps_a_rebuttal_possible(self):
        env = self.make_env()
        self.reviewed_with_claim(env)
        env.reviewer.script.append({"decision": "ready_for_owner_review",
                                    "assessments": [("R1-F1", "rebuttal_accepted")]})
        new = source("caller.py:1", "the only caller passes an already validated value", ["R1-F1"])
        code, out = self.review(env, [rebutted("R1-F1")], evidence_delta=[new])
        self.assertEqual(ar.EXIT_OK, code, out)
        self.assertEqual(2, len(env.reviewer.calls))
        self.assertEqual("finalize", self.state(env)["phase"])
        self.assertEqual(["source:caller.py:1"], self.state(env)["rounds"][-1]["policy_inputs"]["new_evidence"])
        request = [c["body"] for c in env.gh.comments_list if "review request" in c["body"]][-1]
        self.assertIn("**Evidence delta (new since the previous review):**", request)

    def test_regenerated_identical_gate_evidence_earns_no_review(self):
        env = self.make_env(gates=["unit", "extra"])
        for gate in ("unit", "extra"):
            self.assertEqual(ar.EXIT_OK, self.cli(env, "verify", "--gate", gate)[0])
        self.first_round(env)
        self.assertEqual(ar.EXIT_OK, self.cli(env, "verify", "--gate", "unit")[0])  # regenerated: same outcome
        code, out = self.review(env, [rebutted("R1-F1")],
                                evidence_delta=[{"kind": "gate", "reference": "unit", "finding_ids": ["R1-F1"],
                                                 "shows": "the suite passes"}])
        self.assertEqual(ar.EXIT_USAGE, code, out)
        self.assertIn("adds no new evidence", out["refused"])
        self.assertEqual(1, len(env.reviewer.calls))

    def test_a_malformed_evidence_delta_is_refused_before_any_review(self):
        env = self.make_env()
        for delta, fragment in (([source("missing.py:3", "an untracked file")], "not a tracked file"),
                                ([{"kind": "contract", "reference": "amendment:7", "finding_ids": [],
                                   "shows": "an amendment that does not exist"}], "contract reference"),
                                ([{"kind": "gate", "reference": "nightly", "finding_ids": [], "shows": "x"}],
                                 "not a declared gate")):
            code, out = self.review(env, evidence_delta=delta)
            self.assertEqual(ar.EXIT_USAGE, code, out)
            self.assertIn(fragment, out["refused"])
        self.assertEqual([], env.reviewer.calls)


class DiagnosisTests(ConvergenceFixture, unittest.TestCase):
    """A8: repeated unsuccessful repairs of one obligation, under changing IDs, require a diagnosis."""

    def test_a8_changing_ids_cannot_hide_repeated_failed_repairs(self):
        env = self.make_env()
        self.first_round(env)
        for n in (2, 3):  # each repair is verified, but the same obligation fails again through another example
            fix = self.change(env)
            env.reviewer.script.append({"decision": "changes_required",
                                        "findings": [finding(f"R{n}-F1", related_to=[f"R{n - 1}-F1"])],
                                        "assessments": [(f"R{n - 1}-F1", "fix_verified")]})
            code, out = self.review(env, [fixed(f"R{n - 1}-F1", fix)])
            self.assertEqual(ar.EXIT_OK, code, out)
        fix = self.change(env)
        code, out = self.review(env, [fixed("R3-F1", fix)])
        self.assertEqual(ar.EXIT_USAGE, code, out)
        self.assertIn("repair_diagnoses must contain one entry for each required finding: R1-F1", out["refused"])
        self.assertEqual(3, len(env.reviewer.calls))
        self.assertEqual(["R1-F1"], self.cli(env, "status")[1]["repair_diagnoses_required"])
        diagnosis = {"finding_id": "R3-F1", "underlying_blocker": "one obligation reached through three examples",
                     "why_repairs_failed": "each repair patched the reported example only",
                     "required_property": "every caller validates before use",
                     "changed_approach": "validate once at the shared entry point",
                     "new_evidence": "test_every_caller_rejects_invalid_input fails before and passes after"}
        env.reviewer.script.append({"decision": "ready_for_owner_review", "assessments": [("R3-F1", "fix_verified")]})
        code, out = self.review(env, [fixed("R3-F1", fix)], diagnoses=[diagnosis])
        self.assertEqual(ar.EXIT_OK, code, out)
        self.assertEqual(4, len(env.reviewer.calls))
        request = [c["body"] for c in env.gh.comments_list if "review request" in c["body"]][-1]
        self.assertIn("**Repair diagnosis for R3-F1**", request)

    def test_unrelated_findings_are_separate_obligations(self):
        ledger = {"R1-F1": {"first_round": 1}, "R2-F1": {"first_round": 2, "related_to": ["R1-F1"]},
                  "R2-F2": {"first_round": 2}, "R3-F1": {"first_round": 3, "related_to": ["R2-F1"]}}
        self.assertEqual({"R1-F1": "R1-F1", "R2-F1": "R1-F1", "R2-F2": "R2-F2", "R3-F1": "R1-F1"},
                         RP.obligation_groups(ledger))


class SharedValidatorTests(ConvergenceFixture, unittest.TestCase):
    """A14, A15: one validator for controller rounds and direct CLI reviews; preserved obligations."""

    def write(self, env, result):
        path = env.root / f"result-{uuid.uuid4().hex[:6]}.json"
        path.write_text(json.dumps(result), encoding="utf-8")
        return str(path)

    def test_a15_check_review_agrees_with_the_controller(self):
        env = self.make_env()
        self.first_round(env)
        fix = self.change(env)
        cases = [{"decision": "ready_for_owner_review", "assessments": [("R1-F1", "fix_verified")]},
                 {"decision": "changes_required", "findings": [finding("R2-F1", category="optional_polish")],
                  "assessments": [("R1-F1", "fix_verified")]},
                 {"decision": "changes_required", "findings": [finding("R2-F1", origin="new_evidence")],
                  "assessments": [("R1-F1", "fix_verified")]}]
        env.reviewer.script = [cases[1], cases[2], cases[1]]  # three invalid attempts: the round stays unaccepted
        code, out = self.review(env, [fixed("R1-F1", fix)], evidence_delta=[])
        self.assertEqual(ar.EXIT_BLOCKED, code, out)
        rnd = self.state(env)["rounds"][-1]
        rnd_dir = env.dir / "rounds" / f"r{rnd['round']:02d}"
        for attempt in rnd["attempts"]:  # the stored reviewer output, judged again by the read-only command
            code, out = self.cli(env, "check-review", "--result", str(rnd_dir / f"result-{attempt['n']}.json"))
            self.assertEqual((ar.EXIT_BLOCKED, False, attempt["reasons"]), (code, out["valid"], out["reasons"]))
        code, ctx = self.cli(env, "check-review")  # the round's context, for a direct review
        self.assertEqual(ar.EXIT_OK, code)
        context = env.root / "context.json"
        context.write_text(json.dumps(ctx), encoding="utf-8")
        ctl = env.controller()
        request = {"request_id": rnd["request_id"], "round": rnd["round"], "checkpoint_id": "final",
                   "checkpoint_type": "final", "H": rnd["H"]}
        variants = cases + [
            {"decision": "changes_required", "findings": [], "assessments": [("R1-F1", "fix_verified")]},
            {"decision": "ready_for_owner_review", "assessments": []},
            {"decision": "ready_for_owner_review", "findings": [finding("R2-F1")],
             "assessments": [("R1-F1", "fix_verified")]},
            {"decision": "changes_required", "findings": [finding("R1-F1")], "assessments": [("R1-F1", "fix_rejected")]},
            {"decision": "ready_for_owner_review", "findings": [follow_up("R1-F1", category="defect")],
             "assessments": [("R1-F1", "fix_rejected")]},
            {"decision": "changes_required", "findings": [finding("R2-F1", related_to=["R9-F9"])],
             "assessments": [("R1-F1", "fix_verified")]},
            {"decision": "changes_required",
             "findings": [finding("R2-F1", kind="regression", reference="file:lib.py", origin="repair_regression")],
             "assessments": [("R1-F1", "fix_verified")]},
            {"decision": "changes_required",
             "findings": [finding("R2-F1", kind="regression", reference="file:feature.txt",
                                  origin="repair_regression")], "assessments": [("R1-F1", "fix_verified")]},
            {"decision": "ready_for_owner_review", "findings": [follow_up("R2-F1")],
             "assessments": [("R1-F1", "fix_verified")]}]
        verdicts = []
        for item in variants:
            result = review_result(request, item["decision"], item.get("findings", []), item.get("assessments", []))
            path = self.write(env, result)
            by_enrollment = self.cli(env, "check-review", "--result", path)[1]
            by_context = run_cli(env, ["check-review", "--context", str(context), "--result", path])[1]
            controller = ctl.semantic_problems(rnd, result)
            self.assertEqual(by_enrollment, by_context)
            self.assertEqual((not controller, controller), (by_enrollment["valid"], by_enrollment["reasons"]))
            verdicts.append(by_enrollment["valid"])
        self.assertEqual([True, False, False, False, False, False, True, False, False, False, True, True], verdicts)
        malformed = env.root / "malformed.json"
        malformed.write_text("{not json", encoding="utf-8")
        code, out = self.cli(env, "check-review", "--result", str(malformed))
        self.assertEqual((ar.EXIT_BLOCKED, False), (code, out["valid"]))

    def test_a14_a_legacy_obligation_without_a_basis_still_blocks_readiness(self):
        legacy = {"R1-F1": {"status": "open", "category": "defect", "blocks_readiness": False, "first_round": 1}}
        ctx = {"request": {"request_id": "q", "round": 2, "checkpoint_id": "final", "checkpoint_type": "final",
                           "candidate_commit": "h"}, "pending_findings": [], "ledger": legacy}
        result = review_result({"request_id": "q", "round": 2, "checkpoint_id": "final", "checkpoint_type": "final",
                                "H": "h"}, "ready_for_owner_review")
        self.assertIn("ready_for_owner_review with actionable correctness findings lacking an accepted "
                      "disposition: R1-F1", RP.semantic_problems(result, ctx))

    def test_a14_a_pending_restoration_still_stops_before_review(self):
        env = self.make_env()
        data = report(env, "final", restoration="pending")
        path = env.root / "pending.json"
        path.write_text(json.dumps(data), encoding="utf-8")
        code, out = self.cli(env, "review", "--report", str(path))
        self.assertEqual(ar.EXIT_PAUSED, code, out)
        self.assertEqual([], env.reviewer.calls)


if __name__ == "__main__":
    unittest.main()
