"""Behavior tests for review convergence: materiality, correction origins, stable obligations, diagnosis, refused
redundant dispatches and one validator for the controller and direct CLI reviews (mission 2, A1-A15).

Real cooperating components: temporary Git repositories with a bare origin, the controller's state, locks, gate
receipts, review rounds, publication ledger and readiness, driven through the CLI dispatch (`run_cli`). The Codex
reviewer, Claude session provenance and GitHub are the labeled simulations from test_agent_review: each scripted
reviewer item is a simulated response, not a model exchange.

Run: python -m unittest agent_review/test_review_convergence.py -v
"""
import json
import os
import subprocess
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
GATE = [sys.executable, "-c", "print('ok')"]


def rebutted(fid, evidence="simulated rebuttal"):
    return {"finding_id": fid, "disposition": "rebutted", "commits": [], "evidence": evidence}


def deferred(fid, evidence="optional follow-up"):
    return {"finding_id": fid, "disposition": "deferred_optional", "commits": [], "evidence": evidence}


def unresolved(fid):
    return {"finding_id": fid, "disposition": "unresolved_blocker", "commits": [], "evidence": "cannot resolve it"}


def item(kind, reference, shows, ids=()):
    return {"kind": kind, "reference": reference, "finding_ids": list(ids), "shows": shows}


def follow_up(fid, category="optional_polish", **basis):
    return finding(fid, blocks=False, category=category, **{"kind": "follow_up", "reference": "preference",
                                                            "origin": "first_review", "origin_rationale": "", **basis})


def concrete(f, trigger, actual, consequence, evidence, resolve):
    """Give a simulated finding concrete materiality fields."""
    f.update(trigger=trigger, actual=actual, requested_evidence=resolve)
    f["basis"].update(consequence=consequence, evidence=evidence)
    return f


def full_context(**overrides):
    ctx = {"request": {"request_id": "q", "round": 2, "checkpoint_id": "final", "checkpoint_type": "final",
                       "candidate_commit": "h"}, "pending_findings": [], "ledger": {}, "qualification_due": [],
           "correction": True, "requirement_refs": ["mission"], "owned_ids": [], "declared_ids": [], "instruction_files": [],
           "required_gates": [], "changed_files": [], "repair_files": [], "new_evidence": [],
           "amendment_revision": None, "previous_amendment_revision": None, "deferral_authority": {}}
    ctx.update(overrides)
    return ctx


REQUEST = {"request_id": "q", "round": 2, "checkpoint_id": "final", "checkpoint_type": "final", "H": "h"}


class ConvergenceFixture:
    """A foreground enrollment with one final checkpoint, driven through the real CLI command paths."""

    def make_env(self, max_rounds=8, gates=None, required=None, plan_extra=None, extra_files=None):
        final = {"id": "final", "type": "final", "scope": "s",
                 "exit_conditions": ["the feature works", "its evidence is real"]}
        plan = {"schema_version": "agent-review.plan.v1", "mission_id": "fixture", "title": "Fixture mission",
                "checkpoints": [final], **(plan_extra or {})}
        cfg = {"runtime_lock_paths": []}
        if gates:
            cfg.update(gates=gates, required_gates=list(required if required is not None else gates))
        files = {"caller.py": "from lib import VALUE\nprint(VALUE + 1)\n", "lib.py": "VALUE = 1\n"}
        env = Env("foreground", plan=plan, max_rounds=max_rounds, cfg_overrides=cfg,
                  extra_files={**files, **(extra_files or {})})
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

    def review(self, env, dispositions=(), evidence_delta=None, diagnoses=None, cite=None, summary=None):
        data = report(env, env.controller().checkpoint["id"], dispositions, evidence_delta=evidence_delta)
        if diagnoses is not None:
            data["repair_diagnoses"] = diagnoses
        if cite:
            data["evidence_refs"] = [cite]
        if summary:
            data["summary"] = summary
        path = env.root / f"report-{uuid.uuid4().hex[:6]}.json"
        path.write_text(json.dumps(data), encoding="utf-8")
        before = len(env.reviewer.calls)
        outcome = self.cli(env, "review", "--report", str(path))
        launched = len(env.reviewer.calls) - before
        if launched:
            rnd = self.state(env)["rounds"][-1]
            code, ctx = self.cli(env, "check-review", "--round", str(rnd["round"]))
            self.assertEqual(ar.EXIT_OK, code, ctx)
            context = env.root / "replay-context.json"
            context.write_text(json.dumps(ctx), encoding="utf-8")
            for attempt in self.attempts(env)[-launched:]:
                result = env.dir / "rounds" / f"r{rnd['round']:02d}" / f"result-{attempt['n']}.json"
                code, direct = run_cli(env, ["check-review", "--context", str(context), "--result", str(result)])
                self.assertEqual(ar.EXIT_OK if attempt["ok"] else ar.EXIT_BLOCKED, code, direct)
                self.assertEqual(attempt.get("reasons") or [], direct["reasons"])
        return outcome

    @staticmethod
    def state(env):
        return ar.read_json(env.dir / "state.json")

    def attempts(self, env):
        rnd = self.state(env)["rounds"][-1]
        return (rnd.get("earlier_attempts") or []) + rnd["attempts"]

    def reasons(self, env):
        return [r for a in self.attempts(env) for r in a.get("reasons") or []]

    def first_round(self, env, *findings, evidence_delta=None):
        """Round 1 requires changes with the given findings (default: one material defect R1-F1)."""
        env.reviewer.script.append({"decision": "changes_required", "findings": list(findings) or [finding("R1-F1")]})
        code, out = self.review(env, evidence_delta=evidence_delta if evidence_delta is not None else [])
        self.assertEqual(ar.EXIT_OK, code, out)
        return out

    def check(self, env, result, *extra):
        path = env.root / f"result-{uuid.uuid4().hex[:6]}.json"
        path.write_text(result if isinstance(result, str) else json.dumps(result), encoding="utf-8")
        return self.cli(env, "check-review", "--result", str(path), *extra)


class MaterialityTests(ConvergenceFixture, unittest.TestCase):
    """A1, A2, A5, A12, A13 and checkpoint ownership: what may block, and invalid output never approves."""

    def test_a1_a_preference_produces_no_correction_round(self):
        env = self.make_env()
        preference = finding("R1-F1", category="optional_polish")  # a preference raised as a blocker
        env.reviewer.script = [{"decision": "changes_required", "findings": [preference]},
                               {"decision": "ready_for_owner_review", "findings": [follow_up("R1-F1")]}]
        code, out = self.review(env)
        self.assertEqual(ar.EXIT_OK, code, out)
        state = self.state(env)
        self.assertEqual(("finalize", {"final": 1}), (state["phase"], state["rounds_completed"]))
        self.assertEqual([False, True], [a["ok"] for a in self.attempts(env)])
        self.assertIn("R1-F1: optional_polish cannot block readiness", self.attempts(env)[0]["reasons"])
        self.assertIn("rejected for these reasons", env.reviewer.calls[1]["prompt"])
        entry = state["findings"]["R1-F1"]
        self.assertEqual((False, False), (entry["blocks_readiness"], entry["correctness_obligation"]))

    def test_a2_a5_material_rare_and_evidence_blockers_still_block(self):
        save_script = ("from pathlib import Path\nimport sys\n"
                       "events = []\n"
                       "if '--restart' in sys.argv:\n"
                       "    previous = Path('saved.txt').read_text()\n"
                       "    events.append('restored:' + previous)\n"
                       "with Path('saved.txt').open('w') as saved:\n"
                       "    if '--interrupt' in sys.argv:\n        raise SystemExit('interrupted')\n"
                       "    saved.write('new value')\nprint('restart trigger count:', len(events))\n")
        env = self.make_env(extra_files={"save.py": save_script})
        smoke = subprocess.check_output([sys.executable, "save.py"], cwd=env.work, text=True)
        self.assertEqual("restart trigger count: 0", smoke.strip())
        control = subprocess.check_output([sys.executable, "save.py", "--restart"], cwd=env.work, text=True)
        self.assertEqual("restart trigger count: 1", control.strip())
        self.assertNotEqual(0, subprocess.run([sys.executable, "save.py", "--interrupt"], cwd=env.work,
                                               capture_output=True).returncode)
        self.assertEqual("", (env.work / "saved.txt").read_text())
        (env.work / "saved.txt").unlink()
        self.change(env, "smoke.log", smoke)
        rare = concrete(finding("R1-F1", kind="protected_guarantee", reference="guarantee:data_loss"),
                        "run save.py --interrupt while replacing an existing save",
                        "saved.txt becomes empty",
                        "the owner's saved state is silently lost",
                        "save.py opens saved.txt for writing before the interrupt check",
                        "a restart test after an interrupted save keeps the previous value")
        rare["priority"] = "P3"  # priority labels never decide materiality
        defect = concrete(finding("R1-F2"), "run caller.py", "it prints 2 for VALUE 1", "every caller is off by one",
                          "caller.py line 2 adds 1", "caller.py prints VALUE unchanged")
        gap = concrete(finding("R1-F3", category="evidence_gap", kind="required_evidence", reference="exit:2"),
                       "read the report's restart claim", "the trigger log shows the restart branch never fired",
                       "the claimed scenario was never exercised", "the report cites only a smoke run",
                       "a trace that reaches the restart branch")
        env.reviewer.script = [{"decision": "changes_required", "findings": [rare, defect, gap]}]
        code, out = self.review(env, evidence_delta=[item("source", "smoke.log:1", "smoke run trace")],
                                summary="The smoke run exercised restart recovery; see smoke.log.")
        self.assertEqual(ar.EXIT_OK, code, out)
        state = self.state(env)
        self.assertEqual(("develop", ["R1-F1", "R1-F2", "R1-F3"]), (state["phase"], state["pending_findings"]))
        self.assertTrue(all(state["findings"][f]["blocks_readiness"] for f in ("R1-F1", "R1-F2", "R1-F3")))
        review = next(c["body"] for c in env.gh.comments_list if "Astra — review" in c["body"])
        self.assertIn("Basis: `protected_guarantee` — guarantee:data_loss", review)
        self.assertIn("Consequence: the owner's saved state is silently lost", review)

    def test_a_blocker_without_its_materiality_fields_is_invalid(self):
        env = self.make_env()
        bare = finding("R1-F1", consequence=" ", evidence="")
        unknown = finding("R1-F2", reference="X1")  # not a requirement of this enrollment
        discovered = finding("R1-F3", origin="repair_regression", kind="regression", reference="file:feature.txt")
        env.reviewer.script = [{"decision": "changes_required", "findings": [bare, unknown, discovered]}] * 3
        code, out = self.review(env)
        self.assertEqual(ar.EXIT_BLOCKED, code, out)
        reasons = self.attempts(env)[0]["reasons"]
        self.assertTrue(any("R1-F1: a blocking finding needs basis.consequence" in r for r in reasons), reasons)
        self.assertTrue(any("R1-F2: a requirement basis must reference" in r for r in reasons), reasons)
        self.assertIn("R1-F3: a first review's findings use origin first_review", reasons)

    def test_ownership_plan_ids_and_required_gates(self):
        gates = {"unit": {"argv": GATE}, "smoke": {"argv": GATE}}
        env = self.make_env(gates=gates, required=["unit"], plan_extra={"acceptance_ids": ["A1"]})
        self.assertEqual(ar.EXIT_OK, self.cli(env, "verify", "--gate", "unit")[0])
        owned = finding("R1-F1", reference="A1", acceptance_ids=["A1"])  # a plan-level ID, owned at the final
        sibling = finding("R1-F2", reference="A1", acceptance_ids=["B9"])  # an ID this checkpoint does not own
        optional = finding("R1-F3", category="evidence_gap", kind="required_evidence", reference="gate:smoke")
        required = finding("R1-F4", category="evidence_gap", kind="required_evidence", reference="gate:unit")
        prose = finding("R1-F5", reference="mission")
        env.reviewer.script = [{"decision": "changes_required", "findings": [owned, sibling, optional]},
                               {"decision": "changes_required", "findings": [owned, required, prose]}]
        code, out = self.review(env)
        self.assertEqual(ar.EXIT_OK, code, out)
        reasons = self.attempts(env)[0]["reasons"]
        self.assertTrue(any("R1-F2: acceptance_ids ['B9'] are not owned" in r for r in reasons), reasons)
        self.assertTrue(any("R1-F3: a required_evidence basis must reference a requirement or gate:" in r
                            for r in reasons), reasons)
        self.assertFalse([r for r in reasons if r.startswith("R1-F1")], reasons)
        self.assertEqual(["R1-F1", "R1-F4", "R1-F5"], self.state(env)["pending_findings"])

    def test_a12_relabelling_or_continuing_an_obligation_as_a_follow_up_never_approves(self):
        env = self.make_env()
        self.first_round(env)
        fix = self.change(env)
        relabel = {"decision": "ready_for_owner_review", "findings": [follow_up("R1-F1", category="defect")],
                   "assessments": [("R1-F1", "fix_rejected")]}
        continuing = {"decision": "ready_for_owner_review",
                      "findings": [follow_up("R2-F1", category="defect", related_to=["R1-F1"])],
                      "assessments": [("R1-F1", "fix_verified")]}
        independent = {"decision": "ready_for_owner_review", "findings": [follow_up("R2-F1")],
                       "assessments": [("R1-F1", "fix_verified")]}
        env.reviewer.script = [relabel, continuing, independent]
        code, out = self.review(env, [fixed("R1-F1", fix)])
        self.assertEqual(ar.EXIT_OK, code, out)
        reasons = self.reasons(env)
        self.assertTrue(any("cannot be relabelled as a follow_up" in r for r in reasons), reasons)
        self.assertTrue(any("R2-F1: a follow_up cannot continue R1-F1" in r for r in reasons), reasons)
        self.assertEqual("finalize", self.state(env)["phase"])  # the independent optional follow-up permits a pass
        rnd = self.state(env)["rounds"][-1]
        request = {"request_id": rnd["request_id"], "round": rnd["round"], "checkpoint_id": "final",
                   "checkpoint_type": "final", "H": rnd["H"]}
        staged = review_result(request, RP.STAGED_DECISION, continuing["findings"], continuing["assessments"])
        ctx = env.controller().review_context(rnd)
        ctx.update(qualification_due=["full"])  # a provisional pass is judged by the same rule
        self.assertTrue(any("cannot continue R1-F1" in r for r in RP.semantic_problems(staged, ctx)))

    def test_empty_intermediate_checkpoint_cannot_claim_a_later_id(self):
        checkpoints = [{"id": "first", "type": "intermediate", "scope": "build", "exit_conditions": ["works"]},
                       {"id": "last", "type": "final", "scope": "validate", "exit_conditions": ["passes"],
                        "acceptance_ids": ["B9"]}]
        env = self.make_env(plan_extra={"checkpoints": checkpoints})
        env.reviewer.script = [{"decision": "changes_required", "findings": [finding("R1-F1", acceptance_ids=["B9"])]},
                               {"decision": "checkpoint_passed"}]
        code, out = self.review(env)
        self.assertEqual(ar.EXIT_OK, code, out)
        self.assertTrue(any("['B9'] are not owned" in reason for reason in self.reasons(env)))

    def test_a_linked_nonblocking_gap_preserves_the_obligation(self):
        env = self.make_env()
        self.first_round(env)
        fix = self.change(env)
        linked = finding("R2-F1", blocks=False, category="evidence_gap", related_to=["R1-F1"])
        env.reviewer.script = [{"decision": "ready_for_owner_review", "findings": gaps,
                                "assessments": [("R1-F1", "fix_verified")]} for gaps in ([linked], [])]
        code, out = self.review(env, [fixed("R1-F1", fix)])
        self.assertEqual(ar.EXIT_OK, code, out)
        self.assertTrue(any("continues R1-F1" in reason for reason in self.reasons(env)))
        ctx = self.cli(env, "check-review", "--round", "2")[1]
        ctx["qualification_due"] = ["full"]
        path = env.root / "staged.json"
        path.write_text(json.dumps(ctx), encoding="utf-8")
        result = ar.read_json(env.dir / "rounds/r02/result-1.json")
        result["decision"] = RP.STAGED_DECISION
        staged = env.root / "provisional.json"
        staged.write_text(json.dumps(result), encoding="utf-8")
        code, out = run_cli(env, ["check-review", "--context", str(path), "--result", str(staged)])
        self.assertEqual(ar.EXIT_BLOCKED, code, out)
        self.assertTrue(any("continues R1-F1" in reason for reason in out["reasons"]))

    def test_a13_malformed_output_then_a_valid_retry_keeps_findings_and_evidence(self):
        env = self.make_env(gates={"unit": {"argv": GATE}})
        self.assertEqual(ar.EXIT_OK, self.cli(env, "verify", "--gate", "unit")[0])
        self.first_round(env)
        fix = self.change(env)
        self.assertEqual(ar.EXIT_OK, self.cli(env, "verify", "--gate", "unit")[0])
        receipts = sorted((env.dir / "evidence").glob("gate-unit-*.json"))
        env.reviewer.script = [{"raw": "{not json"},
                               {"decision": "ready_for_owner_review", "assessments": [("R1-F1", "fix_verified")]}]
        code, out = self.review(env, [fixed("R1-F1", fix)])
        self.assertEqual(ar.EXIT_OK, code, out)
        self.assertTrue(self.attempts(env)[0]["reasons"][0].startswith("malformed JSON"))
        self.assertIn("malformed JSON", env.reviewer.calls[2]["prompt"])
        self.assertEqual(receipts, sorted((env.dir / "evidence").glob("gate-unit-*.json")), "no new gate run")
        self.assertEqual("resolved", self.state(env)["findings"]["R1-F1"]["status"])

    def test_a_blocking_gap_continuing_a_defect_cannot_be_deferred_later(self):
        env = self.make_env()
        self.first_round(env)
        fix = self.change(env)
        gap = finding("R2-F1", category="evidence_gap", related_to=["R1-F1"])
        env.reviewer.script = [{"decision": "changes_required", "findings": [gap],
                                "assessments": [("R1-F1", "fix_verified")]}]
        self.assertEqual(ar.EXIT_OK, self.review(env, [fixed("R1-F1", fix)])[0])
        self.assertTrue(self.state(env)["findings"]["R2-F1"]["correctness_obligation"])
        code, out = self.review(env, [deferred("R2-F1")])
        self.assertEqual(ar.EXIT_USAGE, code, out)
        self.assertIn("cannot be deferred as optional", out["refused"])
        self.assertEqual(2, len(env.reviewer.calls))

    def test_direct_ledger_keeps_a_linked_defect_when_its_derived_flag_is_missing(self):
        env = self.make_env()
        self.first_round(env)
        fix = self.change(env)
        child = finding("R2-F1", category="evidence_gap", related_to=["R1-F1"])
        env.reviewer.script = [{"decision": "changes_required", "findings": [child],
                                "assessments": [("R1-F1", "fix_verified")]}]
        self.assertEqual(ar.EXIT_OK, self.review(env, [fixed("R1-F1", fix)])[0])
        ledger = self.state(env)["findings"]
        ledger["R2-F1"].pop("correctness_obligation")
        ledger["R2-F1"]["dispositions"] = [deferred("R2-F1")]
        ledger_path = env.root / "ledger.json"
        ledger_path.write_text(json.dumps(ledger), encoding="utf-8")
        request = dict(REQUEST, request_id="direct-review", round=3, H=fix)
        for decision, due in (("ready_for_owner_review", []), (RP.STAGED_DECISION, ["--qualification-due", "full"])):
            result = review_result(request, decision, [], [("R2-F1", "deferral_accepted")])
            path = env.root / "result.json"
            path.write_text(json.dumps(result), encoding="utf-8")
            code, out = run_cli(env, ["check-review", "--build-context", "--repo", str(env.work), "--head", fix,
                                      "--base", "master", "--previous-head", fix, "--round", "3", "--ledger",
                                      str(ledger_path), "--deferral", "R2-F1=amendment:1", "--amendment-revision", "1",
                                      *due, "--result", str(path)])
            self.assertEqual(ar.EXIT_USAGE, code, out)
            self.assertIn("inherited from R1-F1", out["refused"])

    def test_promoting_a_parent_preserves_child_correctness_in_either_finding_order(self):
        for child_first in (True, False):
            with self.subTest(child_first=child_first):
                env = self.make_env()
                self.first_round(env, finding("R1-F1", category="evidence_gap"))
                fix = self.change(env)
                parent = finding("R1-F1")
                child = finding("R2-F1", category="evidence_gap", related_to=["R1-F1"])
                env.reviewer.script = [{"decision": "changes_required",
                                        "findings": [child, parent] if child_first else [parent, child],
                                        "assessments": [("R1-F1", "fix_rejected")]}]
                code, out = self.review(env, [fixed("R1-F1", fix)])
                self.assertEqual(ar.EXIT_OK, code, out)
                ledger = self.state(env)["findings"]
                self.assertTrue(all(ledger[fid]["correctness_obligation"] for fid in ("R1-F1", "R2-F1")))

                amendment = env.root / "amendment.md"
                amendment.write_text("Simulated owner allows optional gaps to be deferred.", encoding="utf-8")
                code, out = self.cli(env, "resume", "--reason", "owner clarifies scope", "--amend-mission", str(amendment))
                self.assertEqual(ar.EXIT_OK, code, out)
                env.developer.show(json.dumps(out))
                cite = out["effective_task"]["amendments"]["report_citation"]
                fix = self.change(env)
                authority = item("contract", "amendment:1", "owner defers optional gaps", ["R2-F1"])
                code, out = self.review(env, [fixed("R1-F1", fix), deferred("R2-F1")], evidence_delta=[authority], cite=cite)
                self.assertEqual(ar.EXIT_USAGE, code, out)
                self.assertIn("cannot be deferred as optional", out["refused"])
                self.assertEqual(2, len(env.reviewer.calls))
                env.reviewer.script = [{"decision": "ready_for_owner_review",
                                        "assessments": [("R1-F1", "fix_verified"), ("R2-F1", "fix_verified")]}]
                code, out = self.review(env, [fixed("R1-F1", fix), fixed("R2-F1", fix)], cite=cite)
                self.assertEqual(ar.EXIT_OK, code, out)
                self.assertEqual([], self.state(env)["pending_findings"])

    def linked_gaps_with_amendment(self):
        env = self.make_env()
        gap = finding("R1-F1", category="evidence_gap")
        child = finding("R2-F1", category="evidence_gap", related_to=["R1-F1"])
        self.first_round(env, gap)
        self.change(env)
        retained = ("R1-F1", "rebuttal_rejected")
        env.reviewer.script = [{"decision": "changes_required", "findings": [gap, child], "assessments": [retained]}]
        code, out = self.review(env, [rebutted("R1-F1")])
        self.assertEqual(ar.EXIT_OK, code, out)

        amendment = env.root / "amendment.md"
        amendment.write_text("Simulated owner permits deferring evidence gaps.", encoding="utf-8")
        code, out = self.cli(env, "resume", "--reason", "owner clarifies scope", "--amend-mission", str(amendment))
        self.assertEqual(ar.EXIT_OK, code, out)
        env.developer.show(json.dumps(out))
        cite = out["effective_task"]["amendments"]["report_citation"]
        return env, gap, child, retained, cite

    def test_promotion_and_child_deferral_in_the_same_verdict(self):
        env, _, child, retained, cite = self.linked_gaps_with_amendment()
        self.change(env)
        parent = finding("R1-F1")
        env.reviewer.script = [
            {"decision": "changes_required", "findings": [parent],
             "assessments": [retained, ("R2-F1", "deferral_accepted")]},
            {"decision": "changes_required", "findings": [child, parent],
             "assessments": [("R2-F1", "deferral_rejected"), retained]}]
        authority = item("contract", "amendment:1", "owner permits deferring a gap", ["R2-F1"])
        code, out = self.review(env, [rebutted("R1-F1"), deferred("R2-F1")], evidence_delta=[authority], cite=cite)
        self.assertIn(code, (ar.EXIT_OK, ar.EXIT_BLOCKED), out)
        self.assertTrue(any("R2-F1" in reason and "by deferral" in reason for reason in self.reasons(env)))
        self.assertEqual(["R1-F1", "R2-F1"], self.state(env)["pending_findings"])
        if code == ar.EXIT_BLOCKED:
            self.assertEqual(ar.EXIT_OK, self.cli(env, "resume", "--reason", "owner inspected the stop")[0])
        fix = self.change(env)
        env.reviewer.script = [{"decision": "ready_for_owner_review", "assessments": [
            ("R1-F1", "fix_verified"), ("R2-F1", "fix_verified")]}]
        code, out = self.review(env, [fixed("R1-F1", fix), fixed("R2-F1", fix)], cite=cite)
        self.assertEqual(ar.EXIT_OK, code, out)
        self.assertEqual([], self.state(env)["pending_findings"])

    def test_promoting_a_parent_reopens_a_previously_deferred_child(self):
        env, gap, _, _, cite = self.linked_gaps_with_amendment()
        fix = self.change(env)
        env.reviewer.script = [{"decision": "changes_required", "findings": [gap],
                                "assessments": [("R1-F1", "fix_rejected"), ("R2-F1", "deferral_accepted")]}]
        authority = item("contract", "amendment:1", "owner permits deferral of a gap", ["R2-F1"])
        code, out = self.review(env, [fixed("R1-F1", fix), deferred("R2-F1")], evidence_delta=[authority], cite=cite)
        self.assertEqual(ar.EXIT_OK, code, out)
        self.assertEqual(["R1-F1"], self.state(env)["pending_findings"])
        fix = self.change(env)
        env.reviewer.script = [{"decision": "changes_required", "findings": [finding("R1-F1")],
                                "assessments": [("R1-F1", "fix_verified")]}]
        # The prior two distinct unsuccessful attempts require a new, evidenced diagnosis.
        delta = item("source", "caller.py:1", "the caller reaches the faulty recovery path", ["R1-F1"])
        diagnosis = {"finding_id": "R1-F1", "underlying_blocker": "recovery loses a saved value",
                     "why_repairs_failed": "both attempts missed the restart caller",
                     "required_property": "restart restores the saved value",
                     "changed_approach": "repair recovery at the shared entry point", "new_evidence": delta["shows"]}
        # The resolved child is mentioned in the report, but only its parent can be assessed in this round.
        code, out = self.review(env, [fixed("R1-F1", fix), rebutted("R2-F1")],
                                evidence_delta=[delta], cite=cite, diagnoses=[diagnosis])
        self.assertEqual(ar.EXIT_OK, code, out)
        ledger = self.state(env)["findings"]
        self.assertEqual(("open", True), (ledger["R2-F1"]["status"], ledger["R2-F1"]["correctness_obligation"]))
        self.assertEqual(["R1-F1", "R2-F1"], self.state(env)["pending_findings"])

        fix = self.change(env)
        env.reviewer.script = [{"decision": "ready_for_owner_review", "assessments": assessments} for assessments in (
            [("R1-F1", "fix_verified")], [("R1-F1", "fix_verified"), ("R2-F1", "fix_verified")])]
        proof = item("source", "lib.py:1", "recovery restores the retained value", ["R1-F1"])
        code, out = self.review(env, [fixed("R1-F1", fix), fixed("R2-F1", fix)], evidence_delta=[proof],
                                cite=cite, diagnoses=[dict(diagnosis, new_evidence=proof["shows"])])
        self.assertEqual(ar.EXIT_OK, code, out)
        self.assertIn("R2-F1", " ".join(self.reasons(env)))
        self.assertEqual([], self.state(env)["pending_findings"])
        code, ctx = self.cli(env, "check-review", "--round", "5")
        self.assertEqual(ar.EXIT_OK, code, ctx)
        ctx["qualification_due"] = ["full"]
        for attempt, valid in ((1, False), (2, True)):
            result = ar.read_json(env.dir / f"rounds/r05/result-{attempt}.json")
            result["decision"] = RP.STAGED_DECISION
            self.assertEqual(valid, not RP.semantic_problems(result, ctx))

    def test_invalid_output_on_every_attempt_never_becomes_approval(self):
        env = self.make_env()
        self.first_round(env)
        fix = self.change(env)
        env.reviewer.script = [{"decision": "ready_for_owner_review", "findings": [finding("R2-F1")],
                                "assessments": [("R1-F1", "fix_verified")]}] * 3
        code, out = self.review(env, [fixed("R1-F1", fix)])
        self.assertEqual(ar.EXIT_BLOCKED, code, out)
        state = self.state(env)
        self.assertEqual((None, "open", {"final": 1}),
                         (state.get("ready_review"), state["findings"]["R1-F1"]["status"], state["rounds_completed"]))
        self.assertFalse([c for c in env.gh.comments_list if "awaiting owner review" in c["body"]])


class CorrectionTests(ConvergenceFixture, unittest.TestCase):
    """A3, A4, A9, A10, A11: correction reviews credit repairs, admit legitimate late blockers and refuse the rest."""

    def test_a3_a_repair_regression_in_an_unchanged_caller_is_admissible(self):
        env = self.make_env(extra_files={"util dir/my, lib.py": "def scale(x):\n    return x\n"})
        self.first_round(env)
        fix = self.change(env, "lib.py", "VALUE = '2'\n")  # the repair breaks the unchanged caller.py
        caller = subprocess.run([sys.executable, "-B", "caller.py"], cwd=env.work, capture_output=True, text=True)
        self.assertNotEqual(0, caller.returncode)
        self.assertIn("TypeError", caller.stderr)
        regression = concrete(finding("R2-F1", kind="regression", reference="file:lib.py", origin="repair_regression",
                                      origin_rationale=""),
                              "run caller.py after the repair", "TypeError: can only concatenate str",
                              "every caller of VALUE now crashes", "lib.py now defines VALUE as a string",
                              "caller.py runs and prints 3")
        regression["location"] = {"file": "caller.py", "line": 2}
        unrelated = json.loads(json.dumps(regression))
        unrelated["basis"]["reference"] = "file:caller.py"  # an unchanged file is not the regression's source
        env.reviewer.script = [
            {"decision": "changes_required", "findings": [unrelated], "assessments": [("R1-F1", "fix_verified")]},
            {"decision": "changes_required", "findings": [regression], "assessments": [("R1-F1", "fix_verified")]}]
        code, out = self.review(env, [fixed("R1-F1", fix)])
        self.assertEqual(ar.EXIT_OK, code, out)
        self.assertTrue(any("must name the changed file" in r for r in self.attempts(env)[0]["reasons"]))
        state = self.state(env)
        self.assertEqual("resolved", state["findings"]["R1-F1"]["status"])  # the verified repair is credited
        self.assertEqual(["R2-F1"], state["pending_findings"])
        spaced = self.change(env, "util dir/my, lib.py", "def scale(x):\n    return 2 * x\n")
        through_space = json.loads(json.dumps(regression))
        through_space["id"] = "R3-F1"
        through_space["basis"]["reference"] = "file:util dir/my, lib.py"
        env.reviewer.script = [{"decision": "changes_required", "findings": [through_space],
                                "assessments": [("R2-F1", "fix_verified")]}]
        code, out = self.review(env, [fixed("R2-F1", spaced)])
        self.assertEqual(ar.EXIT_OK, code, out)
        self.assertEqual(["R3-F1"], self.state(env)["pending_findings"])

    def test_a4_follow_ups_and_amendment_backed_deferrals(self):
        env = self.make_env()
        constructed = follow_up("R1-F3", category="defect")  # an unsupported constructed case: optional advice
        gap = concrete(finding("R1-F2", category="required_gap"), "connect two controllers to one worktree",
                       "the second one is not refused", "simultaneous edits could interleave",
                       "no lock covers that interaction", "a refusal test for the second controller")
        self.first_round(env, finding("R1-F1"), gap, constructed)
        self.assertFalse(self.state(env)["findings"]["R1-F3"]["correctness_obligation"])
        amendment = env.root / "amendment.md"
        amendment.write_text("Owner amendment (simulated): two controllers on one worktree are unsupported; the "
                             "documented fallback (one controller per worktree) covers it.\n", encoding="utf-8")
        code, out = self.cli(env, "resume", "--reason", "owner amends the task", "--amend-mission", str(amendment))
        self.assertEqual(ar.EXIT_OK, code, out)
        env.developer.show(json.dumps(out))  # SIMULATED: the amended task reached the session's transcript
        cite = out["effective_task"]["amendments"]["report_citation"]
        fix = self.change(env)
        authority = item("contract", "amendment:1", "the owner's fallback covers this interaction", ["R1-F2"])
        attempts = (([deferred("R1-F1"), deferred("R1-F2"), deferred("R1-F3")], [authority], "R1-F1 blocks"),
                    ([fixed("R1-F1", fix), deferred("R1-F2"), deferred("R1-F3")], [], "needs the owner amendment"),
                    ([fixed("R1-F1", fix), deferred("R1-F2"), deferred("R1-F3")],
                     [dict(authority, reference="amendment:4")], "contract reference 'amendment:4'"))
        for dispositions, delta, fragment in attempts:
            code, out = self.review(env, dispositions, evidence_delta=delta, cite=cite)
            self.assertEqual(ar.EXIT_USAGE, code, out)
            self.assertIn(fragment, out["refused"])
        self.assertEqual(1, len(env.reviewer.calls))
        env.reviewer.script = [{"decision": "ready_for_owner_review", "assessments": [
            ("R1-F1", "fix_verified"), ("R1-F2", "deferral_accepted"), ("R1-F3", "deferral_accepted")]}]
        code, out = self.review(env, [fixed("R1-F1", fix), deferred("R1-F2"), deferred("R1-F3")],
                                evidence_delta=[authority], cite=cite)
        self.assertEqual(ar.EXIT_OK, code, out)
        self.assertEqual({"R1-F2": "amendment:1"}, self.state(env)["rounds"][-1]["policy_inputs"]["deferral_authority"])
        self.assertEqual("finalize", self.state(env)["phase"])
        ctx = self.cli(env, "check-review", "--round", "2")[1]
        ledger = env.root / "ledger.json"
        ledger.write_text(json.dumps(ctx["ledger"]), encoding="utf-8")
        args = ["check-review", "--build-context", "--repo", str(env.work), "--base", "master", "--head", fix,
                "--previous-head", self.state(env)["rounds"][0]["H"], "--ledger", str(ledger),
                "--request-id", ctx["request"]["request_id"], "--amendment-revision", "1",
                "--result", str(env.dir / "rounds/r02/result-1.json")]
        code, out = run_cli(env, args)
        self.assertEqual(ar.EXIT_BLOCKED, code, out)
        self.assertTrue(any("R1-F2:" in reason and "deferral" in reason for reason in out["reasons"]))
        code, out = run_cli(env, args + ["--deferral", "R1-F2=amendment:4"])
        self.assertEqual(ar.EXIT_USAGE, code, out)
        code, out = run_cli(env, args + ["--deferral", "R1-F2=amendment:1"])
        self.assertEqual((ar.EXIT_OK, []), (code, out["reasons"]))

    def test_a9_a_sixth_review_of_a_material_new_repair_is_admitted(self):
        env = self.make_env(max_rounds=8)
        self.first_round(env)
        for n in range(2, 7):
            fix = self.change(env)
            decision = "changes_required" if n < 6 else "ready_for_owner_review"
            scripted = {"decision": decision, "assessments": [(f"R{n - 1}-F1", "fix_verified")]}
            if n < 6:
                scripted["findings"] = [finding(f"R{n}-F1")]  # a distinct material omission each time
            env.reviewer.script.append(scripted)
            code, out = self.review(env, [fixed(f"R{n - 1}-F1", fix)])
            self.assertEqual(ar.EXIT_OK, code, out)
        self.assertEqual(6, len(env.reviewer.calls))
        self.assertEqual(("finalize", {"final": 6}), (self.state(env)["phase"], self.state(env)["rounds_completed"]))

    def test_a10_a_late_non_material_blocker_leads_to_no_correction_round(self):
        env = self.make_env()
        self.first_round(env)
        fix = self.change(env)
        polish = finding("R2-F1", category="optional_polish", blocks=True)
        unstated = finding("R2-F1", origin="first_review")
        verified = [("R1-F1", "fix_verified")]
        env.reviewer.script = [{"decision": "changes_required", "findings": [polish], "assessments": verified},
                               {"decision": "changes_required", "findings": [unstated], "assessments": verified},
                               {"decision": "ready_for_owner_review", "findings": [follow_up("R2-F1")],
                                "assessments": verified}]
        code, out = self.review(env, [fixed("R1-F1", fix)])
        self.assertEqual(ar.EXIT_OK, code, out)
        reasons = self.reasons(env)
        self.assertIn("R2-F1: optional_polish cannot block readiness", reasons)
        self.assertTrue(any("must state its origin" in r for r in reasons), reasons)
        state = self.state(env)
        self.assertEqual(("finalize", {"final": 2}), (state["phase"], state["rounds_completed"]))
        self.assertEqual(4, len(env.reviewer.calls))
        code, out = self.review(env, [fixed("R1-F1", fix)])  # nothing further to review
        self.assertEqual(ar.EXIT_USAGE, code, out)
        self.assertEqual(4, len(env.reviewer.calls))

    def test_a11_a_new_evidence_origin_must_cite_evidence_new_in_its_round(self):
        env = self.make_env()
        old = item("observation", "trace-001", "the restart branch is reached on a clean exit")
        self.first_round(env, evidence_delta=[old])
        fix = self.change(env)
        new = item("observation", "trace-002", "the restart branch is skipped after a crash", ["R1-F1"])
        stale = finding("R2-F1", origin="new_evidence", origin_rationale="",
                        reference="mission, evidence:observation:trace-001")
        bound = finding("R2-F1", origin="new_evidence", origin_rationale="",
                        reference="mission, evidence:observation:trace-002")
        verified = [("R1-F1", "fix_verified")]
        env.reviewer.script = [{"decision": "changes_required", "findings": [stale], "assessments": verified},
                               {"decision": "changes_required", "findings": [bound], "assessments": verified}]
        repeated = dict(old, shows=old["shows"] + ".", finding_ids=["R1-F1"])
        code, out = self.review(env, [fixed("R1-F1", fix)], evidence_delta=[repeated, new])
        self.assertEqual(ar.EXIT_OK, code, out)
        reasons = self.attempts(env)[0]["reasons"]
        self.assertTrue(any("evidence:observation:trace-001 is not new evidence of this round" in r for r in reasons))
        self.assertEqual(["observation:trace-002"], self.state(env)["rounds"][-1]["policy_inputs"]["new_evidence"])
        self.assertEqual(["R2-F1"], self.state(env)["pending_findings"])
        request = [c["body"] for c in env.gh.comments_list if "review request" in c["body"]][-1]
        self.assertIn("**Evidence delta (cited before (not new)):**", request)
        self.assertIn("**Evidence delta (new since the previous review):**", request)
        fix = self.change(env)
        assessment = [("R2-F1", "fix_rejected")]
        env.reviewer.script = [{"decision": "changes_required", "findings": findings, "assessments": assessment}
                               for findings in ([bound, dict(bound, id="R3-F1")], [bound])]
        code, out = self.review(env, [fixed("R2-F1", fix)])
        self.assertEqual(ar.EXIT_OK, code, out)
        attempts = self.attempts(env)
        self.assertEqual([False, True], [attempt["ok"] for attempt in attempts])
        self.assertTrue(all(reason.startswith("R3-F1:") for reason in attempts[0]["reasons"]))
        for attempt in attempts:
            result = env.dir / "rounds/r03" / f"result-{attempt['n']}.json"
            direct = self.cli(env, "check-review", "--round", "3", "--result", str(result))[1]
            self.assertEqual((attempt["ok"], attempt.get("reasons") or []), (direct["valid"], direct["reasons"]))

    def test_promoting_an_advisory_gap_needs_a_material_origin(self):
        env = self.make_env()
        gap = finding("R1-F2", blocks=False, category="evidence_gap", reference="mission, evidence:observation:old")
        self.first_round(env, finding("R1-F1"), gap)
        fix = self.change(env)
        promoted = dict(gap, blocks_readiness=True, basis=dict(gap["basis"], origin="new_evidence"))
        env.reviewer.script = [{"decision": "changes_required", "findings": [promoted],
                                "assessments": [("R1-F1", "fix_verified"), ("R1-F2", "rebuttal_rejected")]},
                               {"decision": "ready_for_owner_review", "assessments": [
                                   ("R1-F1", "fix_verified"), ("R1-F2", "rebuttal_accepted")]}]
        code, out = self.review(env, [fixed("R1-F1", fix), rebutted("R1-F2")])
        self.assertEqual(ar.EXIT_OK, code, out)
        self.assertTrue(any("is not new evidence" in reason for reason in self.reasons(env)))
        self.assertTrue(any("a new_evidence origin cites" in reason for reason in self.reasons(env)))

    def test_an_earlier_omission_must_say_why_it_matters_now(self):
        env = self.make_env()
        self.first_round(env)
        fix = self.change(env)
        silent = finding("R2-F1", origin_rationale="")
        regression_only = finding("R2-F1", kind="regression", reference="file:feature.txt")
        explained = finding("R2-F1")
        env.reviewer.script = [{"decision": "changes_required", "findings": [f],
                                "assessments": [("R1-F1", "fix_verified")]}
                               for f in (silent, regression_only, explained)]
        code, out = self.review(env, [fixed("R1-F1", fix)])
        self.assertEqual(ar.EXIT_OK, code, out)
        reasons = self.reasons(env)
        self.assertTrue(any("must explain why it is material" in r for r in reasons), reasons)
        self.assertTrue(any("(a regression of the repair is a repair_regression)" in r for r in reasons), reasons)
        self.assertEqual(["R2-F1"], self.state(env)["pending_findings"])

    def test_scope_change_cites_the_newer_amendment(self):
        ctx = full_context(requirement_refs=["mission", "amendment:1", "amendment:2"], amendment_revision=2,
                           previous_amendment_revision=1)
        old = review_result(REQUEST, "changes_required", [finding("R2-F1", origin="scope_change",
                                                                  reference="amendment:1")])
        new = review_result(REQUEST, "changes_required", [finding("R2-F1", origin="scope_change",
                                                                  reference="amendment:2")])
        self.assertTrue(any("cites an owner amendment newer" in r for r in RP.semantic_problems(old, ctx)))
        self.assertEqual([], RP.semantic_problems(new, ctx))


class DispatchTests(ConvergenceFixture, unittest.TestCase):
    """A6, A7 and their neighbors: a resubmission of the same candidate needs evidence that is new, per finding."""

    CLAIM = item("source", "caller.py:1", "the input is validated where it is imported")

    def reviewed_with_claim(self, env, *findings):
        self.first_round(env, *(findings or [finding("R1-F1")]), evidence_delta=[self.CLAIM])
        self.assertEqual(1, len(env.reviewer.calls))

    def test_a6_rewording_repetition_or_a_new_line_number_earns_no_review(self):
        env = self.make_env()
        self.reviewed_with_claim(env)
        attempts = (
            ([rebutted("R1-F1", "As stated, validation happens in feature.txt.")], []),  # reworded, no evidence
            ([rebutted("R1-F1")], [item("source", "caller.py:1", "Validation happens at the import.", ["R1-F1"])]),
            ([rebutted("R1-F1")], [item("source", "caller.py:2", "the input is validated where it is imported",
                                        ["R1-F1"])]),  # another line of the same file: not a new observation
            ([rebutted("R1-F1")], [item("observation", "run-7f3a", "a fresh run token", ["R1-F1"])]),  # token only
            ([rebutted("R1-F1", "the input is validated where it is imported")], []),  # the old claim, reworded place
        )
        for dispositions, delta in attempts:
            code, out = self.review(env, dispositions, evidence_delta=delta)
            self.assertEqual(ar.EXIT_USAGE, code, out)
            self.assertIn("adds no new evidence for: R1-F1 (raised in round 1; needed: v)", out["refused"])
        self.assertEqual(1, len(env.reviewer.calls), "no reviewer call for any redundant resubmission")
        state = self.state(env)
        self.assertEqual(({"final": 1}, "ACTIVE"), (state["rounds_completed"], state["status"]))

    def test_a7_material_new_evidence_on_the_same_sha_keeps_a_rebuttal_possible(self):
        env = self.make_env(extra_files={"lib.py": "\nVALUE = 1\n"})
        env.reviewer.script = [{"decision": "changes_required", "findings": [finding("R1-F1")]}]
        self.assertEqual(ar.EXIT_OK, self.review(env, cite="caller.py:1")[0])
        code, out = self.review(env, [rebutted("R1-F1")], evidence_delta=[
            item("source", "caller.py:2", "a reworded assertion in the other report field", ["R1-F1"])])
        self.assertEqual(ar.EXIT_USAGE, code, out)
        self.assertEqual(1, len(env.reviewer.calls))
        env.reviewer.script.append({"decision": "ready_for_owner_review",
                                    "assessments": [("R1-F1", "rebuttal_accepted")]})
        new = item("source", "lib.py:2", "the definition confirms the imported value", ["R1-F1"])
        code, out = self.review(env, [rebutted("R1-F1")], evidence_delta=[new])
        self.assertEqual(ar.EXIT_OK, code, out)
        self.assertEqual(2, len(env.reviewer.calls))
        self.assertEqual("finalize", self.state(env)["phase"])
        self.assertEqual(["source:lib.py:2"], self.state(env)["rounds"][-1]["policy_inputs"]["new_evidence"])

    def test_each_resubmitted_disposition_needs_its_own_new_evidence(self):
        env = self.make_env()
        self.reviewed_with_claim(env, finding("R1-F1"), finding("R1-F2"))
        one = item("source", "README.md:1", "the base README documents the import", ["R1-F1"])
        code, out = self.review(env, [rebutted("R1-F1"), rebutted("R1-F2")], evidence_delta=[one])
        self.assertEqual(ar.EXIT_USAGE, code, out)
        self.assertIn("adds no new evidence for: R1-F2 (raised in round 1; needed: v)", out["refused"])
        code, out = self.review(env, [rebutted("R1-F1"), rebutted("R1-F2")],
                                evidence_delta=[dict(one, finding_ids=["R9-F9"])])
        self.assertEqual(ar.EXIT_USAGE, code, out)
        self.assertIn("finding_ids ['R9-F9'] are not findings", out["refused"])
        self.assertEqual(1, len(env.reviewer.calls))
        env.reviewer.script.append({"decision": "changes_required", "findings": [finding("R1-F2")],
                                    "assessments": [("R1-F1", "rebuttal_accepted"), ("R1-F2", "rebuttal_rejected")]})
        both = [one, item("source", "lib.py:1", "VALUE is a constant, so nothing mutates it", ["R1-F2"])]
        code, out = self.review(env, [rebutted("R1-F1"), rebutted("R1-F2")], evidence_delta=both)
        self.assertEqual(ar.EXIT_OK, code, out)
        self.assertEqual(2, len(env.reviewer.calls))

    def test_an_unresolved_blocker_stops_without_new_evidence(self):
        env = self.make_env()
        self.reviewed_with_claim(env)
        code, out = self.review(env, [unresolved("R1-F1")], evidence_delta=[])
        self.assertEqual(ar.EXIT_BLOCKED, code, out)
        self.assertIn("unresolved blocker", out["reason"])
        self.assertEqual(1, len(env.reviewer.calls))
        self.assertTrue(any("`unresolved_blocker`" in c["body"] for c in env.gh.comments_list))

    def test_gate_evidence_is_new_only_for_a_run_not_seen_before(self):
        gates = {"unit": {"argv": GATE}, "focused": {"argv": GATE, "extra_args_pattern": "case[AB]"}}
        env = self.make_env(gates=gates, required=["unit"])
        self.assertEqual(ar.EXIT_OK, self.cli(env, "verify", "--gate", "unit")[0])
        self.assertEqual(ar.EXIT_OK, self.cli(env, "verify", "--gate", "focused", "--", "caseA")[0])
        self.reviewed_with_claim(env, finding("R1-F1"), finding("R1-F2"))
        case_a = item("gate", "focused -- caseA", "the requested case passes", ["R1-F1"])
        case_b = item("gate", "focused -- caseB", "the requested case passes", ["R1-F2"])
        self.assertEqual(ar.EXIT_OK, self.cli(env, "verify", "--gate", "focused", "--", "caseA")[0])  # regenerated
        code, out = self.review(env, [rebutted("R1-F1"), rebutted("R1-F2")], evidence_delta=[case_a])
        self.assertEqual(ar.EXIT_USAGE, code, out)
        self.assertIn("adds no new evidence", out["refused"])
        self.assertEqual(ar.EXIT_OK, self.cli(env, "verify", "--gate", "focused", "--", "caseB")[0])  # a new case
        code, out = self.review(env, [rebutted("R1-F1"), rebutted("R1-F2")], evidence_delta=[case_a, case_b])
        self.assertEqual(ar.EXIT_USAGE, code, out)  # caseB is new; the repeated caseA item does not cover R1-F1
        self.assertIn("adds no new evidence for: R1-F1", out["refused"])
        env.reviewer.script.append({"decision": "ready_for_owner_review", "assessments": [
            ("R1-F1", "rebuttal_accepted"), ("R1-F2", "rebuttal_accepted")]})
        code, out = self.review(env, [rebutted("R1-F1"), rebutted("R1-F2")],
                                evidence_delta=[dict(case_b, finding_ids=["R1-F1", "R1-F2"])])
        self.assertEqual(ar.EXIT_OK, code, out)
        self.assertEqual(2, len(env.reviewer.calls))
        new = self.state(env)["rounds"][-1]["policy_inputs"]["new_evidence"]
        self.assertEqual([f"gate:{env.controller().gate_key('focused -- caseB')}=passed"], new)
        self.assertIn(f"evidence:{new[0]}", env.reviewer.calls[-1]["prompt"])
        request = [entry["body"] for entry in env.gh.comments_list if "review request" in entry["body"]][-1]
        self.assertIn("**Evidence delta (new since the previous review):**", request)

    def test_a_malformed_evidence_delta_is_refused_before_any_review(self):
        env = self.make_env(extra_files={"docs/notes.md": "one line\n"})
        for delta, fragment in (([item("source", "missing.py:3", "an untracked file")], "not a tracked file"),
                                ([item("source", "docs", "a directory")], "not a tracked file"),
                                ([item("source", "lib.py:20", "beyond the end")], "cites lines outside lib.py"),
                                ([item("contract", "amendment:7", "no such amendment")], "contract reference"),
                                ([item("gate", "nightly", "x")], "not a declared gate")):
            code, out = self.review(env, evidence_delta=delta)
            self.assertEqual(ar.EXIT_USAGE, code, out)
            self.assertIn(fragment, out["refused"])
        self.assertEqual([], env.reviewer.calls)

    def test_exact_receipt_arguments_and_a_new_outcome_after_an_older_pass(self):
        gates = {"filter": {"argv": [sys.executable, "-c", "from pathlib import Path; import sys; "
                                    "sys.exit(int(sys.argv[1:] == ['case A'] and Path('.git/filter-fail').exists()))"],
                            "extra_args_pattern": "case A"}}
        env = self.make_env(gates=gates, required=[])
        def run_filter(*args):
            code, observed = self.cli(env, "verify", "--gate", "filter", "--", *args)
            self.assertIn(code, (ar.EXIT_OK, ar.EXIT_BLOCKED), observed)
            return observed["evidence_reference"], observed["passed"]
        exact, passed = run_filter("case A")
        self.assertTrue(passed)
        self.first_round(env)
        fix = self.change(env)
        flag = env.work / ".git/filter-fail"
        flag.write_text("enabled\n", encoding="utf-8")
        self.assertEqual((exact, False), run_filter("case A"))
        split, passed = run_filter("case", "A")
        self.assertTrue(passed)
        self.assertNotEqual(exact, split)
        rejected = {"decision": "changes_required", "findings": [finding("R1-F1")],
                    "assessments": [("R1-F1", "fix_rejected")]}
        env.reviewer.script = [rejected]
        self.assertEqual(ar.EXIT_OK, self.review(env, [fixed("R1-F1", fix)])[0])
        self.assertIn(f"evidence:gate:{exact}=failed", env.reviewer.calls[-1]["prompt"])
        self.assertIn(f"evidence:gate:{split}=passed", env.reviewer.calls[-1]["prompt"])
        flag.unlink()
        self.assertEqual((exact, True), run_filter("case A"))
        delta = [item("gate", exact, "the single expression passes", ["R1-F1"])]
        repeated = dict(rejected, assessments=[("R1-F1", "rebuttal_rejected")])
        env.reviewer.script = [repeated]
        code, out = self.review(env, [rebutted("R1-F1")], evidence_delta=delta)
        self.assertEqual(ar.EXIT_BLOCKED, code, out)
        self.assertIn("no progress", out["reason"])
        self.assertIn(f"evidence:gate:{exact}=passed", env.reviewer.calls[-1]["prompt"])
        self.assertEqual(ar.EXIT_OK, self.cli(env, "resume", "--reason", "owner reviewed the stop")[0])
        self.assertEqual((exact, True), run_filter("case A"))
        self.assertEqual(ar.EXIT_USAGE, self.review(env, [rebutted("R1-F1")], evidence_delta=delta)[0])
        self.assertEqual(3, len(env.reviewer.calls))

    def test_disposition_alias_and_supported_trace_in_the_same_file(self):
        source = "def recover(saved):\n    return saved\n\ndef restart(saved):\n    return recover(saved)\n"
        env = self.make_env(extra_files={"restore.py": source})
        self.first_round(env)
        self.change(env)
        env.reviewer.script = [{"decision": "changes_required", "findings": [finding("R1-F1")],
                                "assessments": [("R1-F1", "rebuttal_rejected")]}]
        self.assertEqual(ar.EXIT_OK, self.review(env, [rebutted("R1-F1", "restore.py:2")])[0])
        for ref in ("restore.py:2", "./restore.py:2", "restore.py:5"):
            code, out = self.review(env, [rebutted("R1-F1")], evidence_delta=[
                item("source", ref, "the saved value is returned", ["R1-F1"])])
            self.assertEqual(ar.EXIT_USAGE, code, out)
        self.assertEqual(2, len(env.reviewer.calls))
        trace = dict(item("source", "restore.py:2", "restart calls the recovery function that returns saved",
                          ["R1-F1"]), support="restore.py:5")
        env.reviewer.script = [{"decision": "ready_for_owner_review", "assessments": [("R1-F1", "rebuttal_accepted")]}]
        self.assertEqual(ar.EXIT_OK, self.review(env, [rebutted("R1-F1")], evidence_delta=[trace])[0])
        self.assertEqual(3, len(env.reviewer.calls))

    def test_source_and_support_share_one_history(self):
        env = self.make_env()
        old = dict(item("source", "caller.py:1-2", "caller imports and increments VALUE"), support="lib.py:1")
        self.first_round(env, evidence_delta=[old])
        for trace in (item("source", "./lib.py:1", "move prior support", ["R1-F1"]),
                      dict(item("source", "caller.py:1", "reuse a subset", ["R1-F1"]), support="caller.py:2")):
            self.assertEqual(ar.EXIT_USAGE, self.review(env, [rebutted("R1-F1")], evidence_delta=[trace])[0])
        self.assertEqual(1, len(env.reviewer.calls))
        env.reviewer.script = [{"decision": "ready_for_owner_review", "assessments": [("R1-F1", "rebuttal_accepted")]}]
        primary = dict(item("source", "feature.txt:1", "independent feature value", ["R1-F1"]), support="lib.py:1")
        code, out = self.review(env, [rebutted("R1-F1")], evidence_delta=[primary])
        self.assertEqual(ar.EXIT_OK, code, out)
        self.assertEqual(2, len(env.reviewer.calls))


    def test_pair_of_source_ranges_is_independent_of_order_and_blank_padding(self):
        source = "def recover(saved):\n    return saved\n\ndef restart(saved):\n    return recover(saved)\n"
        for primary, support in (("restore.py:2", "restore.py:5"), ("restore.py:5", "restore.py:2")):
            with self.subTest(primary=primary):
                env = self.make_env(extra_files={"restore.py": source})
                old = dict(item("source", "caller.py:1", "initial recovery evidence"), support="restore.py:2")
                self.first_round(env, evidence_delta=[old])
                padded = dict(old, support="restore.py:2-3", finding_ids=["R1-F1"])
                swapped = dict(old, reference=old["support"], support=old["reference"], finding_ids=["R1-F1"])
                for stale in (padded, swapped):
                    code, out = self.review(env, [rebutted("R1-F1")], evidence_delta=[stale])
                    self.assertEqual(ar.EXIT_USAGE, code, out)
                self.assertEqual(1, len(env.reviewer.calls))
                trace = dict(item("source", primary, "restart calls recover", ["R1-F1"]), support=support)
                env.reviewer.script = [{"decision": "ready_for_owner_review",
                                        "assessments": [("R1-F1", "rebuttal_accepted")]}]
                code, out = self.review(env, [rebutted("R1-F1")], evidence_delta=[trace])
                self.assertEqual(ar.EXIT_OK, code, out)
                self.assertEqual(2, len(env.reviewer.calls))


class DiagnosisTests(ConvergenceFixture, unittest.TestCase):
    """A8: repeated unsuccessful repairs of one obligation, under changing IDs, require a diagnosis."""

    DIAGNOSIS = {"underlying_blocker": "one obligation reached through three examples",
                 "why_repairs_failed": "each repair patched the reported example only",
                 "required_property": "every caller validates before use",
                 "changed_approach": "validate once at the shared entry point",
                 "new_evidence": "test_every_caller_rejects_invalid_input fails before and passes after"}

    def repeat(self, env, link):
        """Rounds 2 and 3: each repair is verified, but the same obligation fails again through another example."""
        required = env.controller().required_gates()
        for gate in required:
            self.assertEqual(ar.EXIT_OK, self.cli(env, "verify", "--gate", gate)[0])
        self.first_round(env, link("R1-F1", None))
        for n in (2, 3):
            fix = self.change(env)
            for gate in required:
                self.assertEqual(ar.EXIT_OK, self.cli(env, "verify", "--gate", gate)[0])
            env.reviewer.script.append({"decision": "changes_required",
                                        "findings": [link(f"R{n}-F1", f"R{n - 1}-F1")],
                                        "assessments": [(f"R{n - 1}-F1", "fix_verified")]})
            code, out = self.review(env, [fixed(f"R{n - 1}-F1", fix)])
            self.assertEqual(ar.EXIT_OK, code, out)

    def diagnosed(self, env, fid, gate=None):
        if gate:
            self.assertFalse(env.controller().run_gate(gate)["passed"])
            fix = self.change(env, "lib.py", "def validate(value):\n    return max(0, value)\n")
            self.assertTrue(env.controller().run_gate(gate)["passed"])
        else:
            fix = self.change(env)
        code, out = self.review(env, [fixed(fid, fix)])
        self.assertEqual(ar.EXIT_USAGE, code, out)
        self.assertIn("repair_diagnoses must contain one entry for each required finding: R1-F1", out["refused"])
        calls = len(env.reviewer.calls)
        diagnosis = {"finding_id": fid, **self.DIAGNOSIS}
        code, out = self.review(env, [fixed(fid, fix)], evidence_delta=[], diagnoses=[diagnosis])  # assertion only
        self.assertEqual(ar.EXIT_USAGE, code, out)
        self.assertIn("needs a discriminating observation", out["refused"])
        self.assertEqual(calls, len(env.reviewer.calls), "no review is spent before the diagnosis")
        env.reviewer.script.append({"decision": "ready_for_owner_review", "assessments": [(fid, "fix_verified")]})
        test = item("source", "caller.py:2", "the shared entry point rejects invalid input for every caller", [fid])
        if gate:
            test = item("gate", gate, "negative input is clamped and positive input is preserved", [fid])
            diagnosis.update(required_property=test["shows"], new_evidence=f"{gate} failed before {fix} and passed after")
        code, out = self.review(env, [fixed(fid, fix)], evidence_delta=[test], diagnoses=[diagnosis])
        self.assertEqual(ar.EXIT_OK, code, out)
        self.assertEqual(calls + 1, len(env.reviewer.calls))

    def test_a8_changing_ids_cannot_hide_repeated_failed_repairs(self):
        env = self.make_env(gates={"boundary": {"argv": [sys.executable, "-B", "-c",
                            "from lib import validate; assert (validate(-1), validate(3)) == (0, 3)"]}},
                            required=[], extra_files={"lib.py": "def validate(value):\n    return value\n"})
        self.repeat(env, lambda fid, prev: finding(fid, related_to=[prev] if prev else []))
        self.assertEqual(["R1-F1"], self.cli(env, "status")[1]["repair_diagnoses_required"])
        self.diagnosed(env, "R3-F1", "boundary")
        request = [c["body"] for c in env.gh.comments_list if "review request" in c["body"]][-1]
        self.assertIn("**Repair diagnosis for R3-F1**", request)

    def test_findings_citing_the_same_owned_requirement_share_an_obligation(self):
        env = self.make_env(plan_extra={"acceptance_ids": ["A1", "A2"]})
        self.repeat(env, lambda fid, prev: finding(fid, reference="A1", acceptance_ids=["A1"]))
        self.diagnosed(env, "R3-F1")

    def test_unrelated_obligations_stay_independent(self):
        ledger = {"R1-F1": {"first_round": 1, "finding": finding("R1-F1", reference="A1")},
                  "R2-F1": {"first_round": 2, "related_to": ["R1-F1"], "finding": finding("R2-F1")},
                  "R2-F2": {"first_round": 2, "finding": finding("R2-F2", reference="A2")},
                  "R3-F1": {"first_round": 3, "finding": finding("R3-F1", reference="A1")},
                  "R3-F2": {"first_round": 3, "finding": finding("R3-F2", reference="mission")}}
        self.assertEqual({"R1-F1": "R1-F1", "R2-F1": "R1-F1", "R2-F2": "R2-F2", "R3-F1": "R1-F1", "R3-F2": "R3-F2"},
                         RP.obligation_groups(ledger, ["A1", "A2"]))

    def test_shared_required_gate_needs_diagnosis_but_an_unresolved_blocker_stops(self):
        env = self.make_env(gates={"unit": {"argv": GATE}})
        self.repeat(env, lambda fid, prev: finding(fid, category="required_gap", kind="required_evidence",
                                                   reference="gate:unit"))
        self.assertEqual(["R1-F1"], self.cli(env, "status")[1]["repair_diagnoses_required"])
        self.assertEqual(3, len(env.reviewer.calls))
        code, out = self.review(env, [unresolved("R3-F1")])
        self.assertEqual(ar.EXIT_BLOCKED, code, out)
        self.assertEqual("BLOCKED", self.state(env)["status"])
        self.assertTrue(any("R3-F1" in entry["body"] and "`unresolved_blocker`" in entry["body"]
                            for entry in env.gh.comments_list))
        self.assertEqual(3, len(env.reviewer.calls))

    def test_a_repeated_rebuttal_on_a_sibling_repair_counts_once(self):
        env = self.make_env(extra_files={"lib.py": "VALUE = 1\nOTHER = 2\n"})
        self.first_round(env, finding("R1-F1"), finding("R1-F2"))
        for number in (2, 3, 4):
            sibling = f"R{number - 1}-F2"
            fix = self.change(env, "lib.py", "VALUE = 7\nOTHER = 2\n") if number == 4 else self.change(env)
            env.reviewer.script = [{"decision": "changes_required", "findings": [
                finding("R1-F1"), finding(f"R{number}-F2")], "assessments": [
                    ("R1-F1", "rebuttal_rejected"), (sibling, "fix_verified")]}]
            rebuttal = rebutted("R1-F1", "lib.py" if number == 2 else "see bound source")
            delta = [] if number == 2 else [item("source", "./lib.py:1", "the module defines VALUE", ["R1-F1"])]
            code, out = self.review(env, [rebuttal, fixed(sibling, fix)], evidence_delta=delta)
            self.assertIn(code, (ar.EXIT_OK, ar.EXIT_BLOCKED), out)
            self.assertEqual(number, len(env.reviewer.calls))
            self.assertEqual(["R1-F1"] if number == 4 else [], self.cli(env, "status")[1]["repair_diagnoses_required"])
            if code == ar.EXIT_BLOCKED and number < 4:
                self.assertEqual(ar.EXIT_OK, self.cli(env, "resume", "--reason", "owner reviewed the stop")[0])

    def test_regrouped_source_rebuttal_counts_once_until_the_cited_content_changes(self):
        env = self.make_env(extra_files={"lib.py": "VALUE = 1\nOTHER = 2\n"})
        self.first_round(env, finding("R1-F1"), finding("R1-F2"))
        for number in (2, 3, 4):
            sibling = f"R{number - 1}-F2"
            if number == 4:
                fix = self.change(env, "lib.py", "VALUE = 7\nOTHER = 2\n")
            else:
                fix = self.change(env)
            source = item("source", "lib.py:1-2", "the values used by the caller", ["R1-F1"])
            if number == 2:
                source.update(reference="lib.py:1", support="lib.py:2")
            env.reviewer.script = [{"decision": "changes_required", "findings": [
                finding("R1-F1"), finding(f"R{number}-F2")], "assessments": [
                    ("R1-F1", "rebuttal_rejected"), (sibling, "fix_verified")]}]
            code, out = self.review(env, [rebutted("R1-F1"), fixed(sibling, fix)], evidence_delta=[source])
            self.assertIn(code, (ar.EXIT_OK, ar.EXIT_BLOCKED), out)
            self.assertEqual(number, len(env.reviewer.calls))
            if number >= 3:
                fresh = ["source:lib.py:1-2"] if number == 4 else []
                self.assertEqual(fresh, self.state(env)["rounds"][-1]["policy_inputs"]["new_evidence"])
            self.assertEqual(["R1-F1"] if number == 4 else [], self.cli(env, "status")[1]["repair_diagnoses_required"])
            if code == ar.EXIT_BLOCKED and number < 4:
                self.assertEqual(ar.EXIT_OK, self.cli(env, "resume", "--reason", "owner inspected the stop")[0])

    def test_stale_observation_on_a_sibling_repair_counts_once(self):
        env = self.make_env()
        self.first_round(env, finding("R1-F1"), finding("R1-F2"))
        for number, ref, shows in ((2, "restart-log", "0 restart events"),
                                   (3, "restart-log", "0 restart events."),
                                   (4, "crash-log", "2 restarts after a crash")):
            sibling = f"R{number - 1}-F2"
            fix = self.change(env)
            env.reviewer.script = [{"decision": "changes_required", "findings": [
                finding("R1-F1"), finding(f"R{number}-F2")], "assessments": [
                    ("R1-F1", "rebuttal_rejected"), (sibling, "fix_verified")]}]
            observation = item("observation", ref, shows, ["R1-F1"])
            code, out = self.review(env, [rebutted("R1-F1"), fixed(sibling, fix)], evidence_delta=[observation])
            self.assertIn(code, (ar.EXIT_OK, ar.EXIT_BLOCKED), out)
            fresh = self.state(env)["rounds"][-1]["policy_inputs"]["new_evidence"]
            self.assertEqual(number != 3, f"observation:{ref}" in fresh)
            self.assertEqual(["R1-F1"] if number == 4 else [], self.cli(env, "status")[1]["repair_diagnoses_required"])
            if code == ar.EXIT_BLOCKED and number < 4:
                self.assertEqual(ar.EXIT_OK, self.cli(env, "resume", "--reason", "owner inspected the stop")[0])

    def test_observation_support_is_remembered_when_carried_in_a_disposition(self):
        env = self.make_env()
        self.first_round(env, finding("R1-F1"), finding("R1-F2"))
        for number in (2, 3, 4):
            sibling = f"R{number - 1}-F2"
            fix = self.change(env)
            observation = dict(item("observation", "restart-log", "0 restart events", ["R1-F1"]), support="lib.py:1")
            if number == 4:
                observation.update(reference="crash-log", shows="2 restarts after a crash", support="caller.py:1")
            env.reviewer.script = [{"decision": "changes_required", "findings": [
                finding("R1-F1"), finding(f"R{number}-F2")], "assessments": [
                    ("R1-F1", "rebuttal_rejected"), (sibling, "fix_verified")]}]
            response = rebutted("R1-F1", "see log" if number == 2 else "lib.py:1")
            code, out = self.review(env, [response, fixed(sibling, fix)], evidence_delta=[observation])
            self.assertIn(code, (ar.EXIT_OK, ar.EXIT_BLOCKED), out)
            self.assertEqual(number, len(env.reviewer.calls))
            self.assertEqual(["R1-F1"] if number == 4 else [], self.cli(env, "status")[1]["repair_diagnoses_required"])
            if code == ar.EXIT_BLOCKED and number < 4:
                self.assertEqual(ar.EXIT_OK, self.cli(env, "resume", "--reason", "owner inspected the stop")[0])

    def test_second_lock_check_is_new_for_dispatch_and_diagnosis(self):
        source = "check_lock()\nreload()\ncheck_lock()\n"
        old = dict(item("source", "caller.py:1", "checks the lock before reload"), support="helper.py:1-2")
        extended = dict(old, support="helper.py:1-3", shows="checks the lock again after reload", finding_ids=["R1-F1"])
        env = self.make_env(extra_files={"helper.py": source})
        self.first_round(env, evidence_delta=[old])
        env.reviewer.script = [{"decision": "changes_required", "findings": [finding("R1-F1")],
                                "assessments": [("R1-F1", "rebuttal_rejected")]}]
        code, out = self.review(env, [rebutted("R1-F1")], evidence_delta=[extended])
        self.assertEqual(ar.EXIT_BLOCKED, code, out)  # review reached the unchanged-candidate no-progress stop
        self.assertEqual(2, len(env.reviewer.calls))
        self.assertEqual(ar.EXIT_OK, self.cli(env, "resume", "--reason", "owner inspected the stop")[0])
        self.assertEqual(ar.EXIT_USAGE, self.review(env, [rebutted("R1-F1")], evidence_delta=[extended])[0])
        self.assertEqual(2, len(env.reviewer.calls))

        env = self.make_env(extra_files={"helper.py": source})
        self.first_round(env, finding("R1-F1"), finding("R1-F2"))
        for number, support in ((2, "helper.py:1-2"), (3, "helper.py:2-3"), (4, "helper.py:2-4")):
            sibling = f"R{number - 1}-F2"
            fix = self.change(env, "helper.py", "# sibling-only edit\n" + source) if number == 3 else self.change(env)
            trace = dict(extended, support=support)
            env.reviewer.script = [{"decision": "changes_required", "findings": [
                finding("R1-F1"), finding(f"R{number}-F2")], "assessments": [
                    ("R1-F1", "rebuttal_rejected"), (sibling, "fix_verified")]}]
            code, out = self.review(env, [rebutted("R1-F1"), fixed(sibling, fix)], evidence_delta=[trace])
            self.assertIn(code, (ar.EXIT_OK, ar.EXIT_BLOCKED), out)
            self.assertEqual(["R1-F1"] if number == 4 else [], self.cli(env, "status")[1]["repair_diagnoses_required"])
            if code == ar.EXIT_BLOCKED and number < 4:
                self.assertEqual(ar.EXIT_OK, self.cli(env, "resume", "--reason", "owner inspected the stop")[0])

    def test_moved_observation_support_counts_once_until_its_value_changes(self):
        constants = "RESTART_LIMIT = 0\nIDLE = 1\nTIMEOUT = 9\n"
        moved = "IDLE = 1\nTIMEOUT = 9\nRESTART_LIMIT = 0\n"
        env = self.make_env(extra_files={"lib.py": constants})
        self.first_round(env, finding("R1-F1"), finding("R1-F2"))
        for number, source, line in ((2, None, 1), (3, moved, 3), (4, moved.replace("= 0", "= 2"), 3)):
            sibling = f"R{number - 1}-F2"
            fix = self.change(env, "lib.py", source) if source else self.change(env)
            ref = f"lib.py:{line}"
            observation = dict(item("observation", "run-1", "0 restarts", ["R1-F1"]), support=ref)
            env.reviewer.script = [{"decision": "changes_required", "findings": [
                finding("R1-F1"), finding(f"R{number}-F2")], "assessments": [
                    ("R1-F1", "rebuttal_rejected"), (sibling, "fix_verified")]}]
            code, out = self.review(env, [rebutted("R1-F1", ref if number > 2 else "see run-1"),
                                          fixed(sibling, fix)], evidence_delta=[observation])
            self.assertIn(code, (ar.EXIT_OK, ar.EXIT_BLOCKED), out)
            self.assertEqual(number, len(env.reviewer.calls))
            self.assertEqual(["R1-F1"] if number == 4 else [], self.cli(env, "status")[1]["repair_diagnoses_required"])
            if code == ar.EXIT_BLOCKED and number < 4:
                self.assertEqual(ar.EXIT_OK, self.cli(env, "resume", "--reason", "owner inspected the stop")[0])

    def test_incompatible_versions_do_not_cover_one_combined_execution(self):
        env = self.make_env(extra_files={"helper.py": "check_lock()\nreload()\n"})
        trace = dict(item("source", "caller.py:1", "timing of lock checks"), support="helper.py:1-2")
        self.first_round(env, evidence_delta=[trace])
        for source, delta in (("reload()\ncheck_lock()\n", [dict(trace, finding_ids=["R1-F1"])]),
                              ("check_lock()\nreload()\ncheck_lock()\n", [])):
            fix = self.change(env, "helper.py", source)
            env.reviewer.script = [{"decision": "changes_required", "findings": [finding("R1-F1")],
                                    "assessments": [("R1-F1", "fix_rejected")]}]
            code, out = self.review(env, [fixed("R1-F1", fix)], evidence_delta=delta)
            self.assertIn(code, (ar.EXIT_OK, ar.EXIT_BLOCKED), out)
            if code == ar.EXIT_BLOCKED:
                self.assertEqual(ar.EXIT_OK, self.cli(env, "resume", "--reason", "owner inspected the stop")[0])
        combined = dict(trace, finding_ids=["R1-F1"], support="helper.py:1-3")
        diagnosis = dict(self.DIAGNOSIS, finding_id="R1-F1", new_evidence=combined["shows"])
        env.reviewer.script = [{"decision": "changes_required", "findings": [finding("R1-F1")],
                                "assessments": [("R1-F1", "rebuttal_rejected")]}]
        code, out = self.review(env, [rebutted("R1-F1")], evidence_delta=[combined], diagnoses=[diagnosis])
        self.assertEqual(ar.EXIT_BLOCKED, code, out)
        self.assertEqual(4, len(env.reviewer.calls))
        self.assertEqual(ar.EXIT_OK, self.cli(env, "resume", "--reason", "owner inspected the stop")[0])
        self.assertEqual(ar.EXIT_USAGE, self.review(env, [rebutted("R1-F1")], evidence_delta=[combined])[0])
        self.assertEqual(4, len(env.reviewer.calls))

    def test_unassessed_resolved_member_supplies_no_failed_attempt(self):
        env = self.make_env(plan_extra={"acceptance_ids": ["A1"]})
        def joined(fid):
            return finding(fid, reference="A1", acceptance_ids=["A1"])

        self.first_round(env, joined("R1-F1"), joined("R1-F2"), finding("R1-F3"))
        for number in (2, 3, 4):
            fix = self.change(env)
            sibling = f"R{number - 1}-F3"
            assessments = [("R1-F1", "rebuttal_rejected"), (sibling, "fix_verified")]
            if number == 2:
                assessments.append(("R1-F2", "fix_verified"))
            env.reviewer.script = [{"decision": "changes_required", "assessments": assessments,
                                    "findings": [joined("R1-F1"), finding(f"R{number}-F3")]}]
            evidence = "caller.py:1" if number == 4 else "lib.py:1"
            code, out = self.review(env, [rebutted("R1-F1", evidence), fixed("R1-F2", fix), fixed(sibling, fix)],
                                    evidence_delta=[])
            self.assertIn(code, (ar.EXIT_OK, ar.EXIT_BLOCKED), out)
            self.assertEqual(number, len(env.reviewer.calls))
            self.assertEqual(["R1-F1"] if number == 4 else [], self.cli(env, "status")[1]["repair_diagnoses_required"])
            if code == ar.EXIT_BLOCKED and number < 4:
                self.assertEqual(ar.EXIT_OK, self.cli(env, "resume", "--reason", "owner inspected the stop")[0])

    def test_shared_observation_citation_cannot_lend_its_freshness_to_a_sibling(self):
        env = self.make_env()
        self.first_round(env, finding("R1-F1"), finding("R1-F2"))
        fix = self.change(env)
        stale = item("observation", "old-run", "0 restarts", ["R1-F1"])
        env.reviewer.script = [{"decision": "changes_required", "findings": [finding("R1-F1"), finding("R2-F2")],
                                "assessments": [("R1-F1", "rebuttal_rejected"), ("R1-F2", "fix_verified")]}]
        code, out = self.review(env, [rebutted("R1-F1"), fixed("R1-F2", fix)], evidence_delta=[stale])
        self.assertEqual(ar.EXIT_OK, code, out)
        fix = self.change(env)
        dispositions = [rebutted("R1-F1"), fixed("R2-F2", fix)]
        stale = dict(stale, reference="new-run", support="lib.py:1")
        fresh = dict(stale, shows="3 flushed buffers", finding_ids=["R2-F2"])
        env.reviewer.script = [{"decision": "changes_required", "findings": [finding("R1-F1")],
                                "assessments": [("R1-F1", "rebuttal_rejected"), ("R2-F2", "fix_verified")]}]
        code, out = self.review(env, dispositions, evidence_delta=[stale, fresh])
        self.assertEqual(ar.EXIT_USAGE, code, out)
        self.assertIn("distinguishable observation", out["refused"])
        self.assertEqual(2, len(env.reviewer.calls))
        fresh["reference"] = "new-run#buffers"
        code, out = self.review(env, dispositions, evidence_delta=[stale, fresh])
        self.assertIn(code, (ar.EXIT_OK, ar.EXIT_BLOCKED), out)
        self.assertEqual(3, len(env.reviewer.calls))
        self.assertEqual([], self.cli(env, "status")[1]["repair_diagnoses_required"])
        self.assertEqual([RP.evidence_label(fresh)], self.state(env)["rounds"][-1]["policy_inputs"]["new_evidence"])
        request = [c["body"] for c in env.gh.comments_list if "review request" in c["body"]][-1]
        fresh_text, old_text = request.split("**Evidence delta (cited before (not new)):**")
        self.assertIn("3 flushed buffers", fresh_text)
        self.assertNotIn("0 restarts", fresh_text)
        self.assertIn("0 restarts", old_text)

    def test_intact_moved_function_with_a_repeated_return_counts_once(self):
        helper = "def restart_limit():\n    return 0\n"
        neighbor = "def backoff(n):\n    if n:\n        return n\n    return 0\n"
        env = self.make_env(extra_files={"lib.py": helper + neighbor})
        self.first_round(env, finding("R1-F1"), finding("R1-F2"))
        for n, source, ref in ((2, None, "lib.py:1-2"), (3, neighbor + helper, "lib.py:5-6"),
                               (4, neighbor + helper.replace("return 0", "return 7"), "lib.py:5-6")):
            fix = self.change(env, "lib.py", source) if source else self.change(env)
            sibling = f"R{n - 1}-F2"
            observation = dict(item("observation", "run-1", "0 restarts", ["R1-F1"]), support=ref)
            env.reviewer.script = [{"decision": "changes_required", "findings": [
                finding("R1-F1"), finding(f"R{n}-F2")], "assessments": [
                    ("R1-F1", "rebuttal_rejected"), (sibling, "fix_verified")]}]
            code, out = self.review(env, [rebutted("R1-F1", ref if n > 2 else "see run-1"), fixed(sibling, fix)],
                                    evidence_delta=[observation])
            self.assertIn(code, (ar.EXIT_OK, ar.EXIT_BLOCKED), out)
            self.assertEqual(n, len(env.reviewer.calls))
            self.assertEqual(["R1-F1"] if n == 4 else [], self.cli(env, "status")[1]["repair_diagnoses_required"])
            if code == ar.EXIT_BLOCKED and n < 4:
                self.assertEqual(ar.EXIT_OK, self.cli(env, "resume", "--reason", "owner inspected the stop")[0])

    def assert_new_trace_reviewed_once(self, env, trace):
        trace = dict(trace, finding_ids=["R1-F1"])
        response = [rebutted("R1-F1")]
        before = len(env.reviewer.calls)
        env.reviewer.script = [{"decision": "changes_required", "findings": [finding("R1-F1")],
                                "assessments": [("R1-F1", "rebuttal_rejected")]}]
        code, out = self.review(env, response, evidence_delta=[trace])
        self.assertEqual(ar.EXIT_BLOCKED, code, out)
        self.assertEqual(before + 1, len(env.reviewer.calls))
        self.assertEqual(ar.EXIT_OK, self.cli(env, "resume", "--reason", "owner inspected the stop")[0])
        self.assertEqual(ar.EXIT_USAGE, self.review(env, response, evidence_delta=[trace])[0])
        self.assertEqual(before + 1, len(env.reviewer.calls))

    def test_caller_and_helper_evidence_must_coexist_in_a_revision(self):
        call = "persist(record)\n"
        env = self.make_env(extra_files={"caller.py": call * 2, "lib.py": "def persist(record):\n    pass\n"})
        trace = dict(item("source", "caller.py:1-2", "number of writes"), support="lib.py:1-2")
        self.first_round(env, finding("R1-F1"), finding("R1-F2"), evidence_delta=[trace])
        self.change(env, "caller.py", call)
        for n, path, source, delta in ((2, "lib.py", "def persist(record):\n    records.append(record)\n",
                                         [dict(trace, reference="caller.py:1", finding_ids=["R1-F2"])]),
                                        (3, "caller.py", call * 2, [])):
            fix = self.change(env, path, source)
            sibling = f"R{n-1}-F2"
            findings = [finding("R1-F1"), finding("R2-F2")] if n == 2 else [finding("R1-F1")]
            env.reviewer.script = [{"decision": "changes_required", "findings": findings,
                                    "assessments": [("R1-F1", "rebuttal_rejected"), (sibling, "fix_verified")]}]
            code, out = self.review(env, [rebutted("R1-F1"), fixed(sibling, fix)], evidence_delta=delta)
            self.assertIn(code, (ar.EXIT_OK, ar.EXIT_BLOCKED), out)
            if code == ar.EXIT_BLOCKED:
                self.assertEqual(ar.EXIT_OK, self.cli(env, "resume", "--reason", "owner inspected the stop")[0])
        self.assert_new_trace_reviewed_once(env, trace)

    def test_removing_a_guard_changes_the_complete_cited_trace(self):
        header, write = "def persist(record):\n", "    write(record)\n"
        env = self.make_env(extra_files={"lib.py": header + "    if record.cached:\n        return\n" + write})
        trace = dict(item("source", "caller.py:1", "cached records reaching write"), support="lib.py:1-4")
        self.first_round(env, evidence_delta=[trace])
        fix = self.change(env, "lib.py", header + write)
        env.reviewer.script = [{"decision": "changes_required", "findings": [finding("R1-F1")],
                                "assessments": [("R1-F1", "fix_rejected")]}]
        code, out = self.review(env, [fixed("R1-F1", fix)], evidence_delta=[])
        self.assertEqual(ar.EXIT_OK, code, out)
        self.assert_new_trace_reviewed_once(env, dict(trace, support="lib.py:1-2"))

    def test_separately_cited_caller_and_helper_stay_known_across_compatible_revisions(self):
        env = self.make_env()
        self.first_round(env, evidence_delta=[item("source", "caller.py:1", "caller imports VALUE")])
        fix = self.change(env, "caller.py", "# explanation\nfrom lib import VALUE\nprint(VALUE + 1)\n")
        env.reviewer.script = [{"decision": "changes_required", "findings": [finding("R1-F1")],
                                "assessments": [("R1-F1", "fix_rejected")]}]
        code, out = self.review(env, [fixed("R1-F1", fix)],
                                evidence_delta=[item("source", "lib.py:1", "module defines VALUE", ["R1-F1"])])
        self.assertEqual(ar.EXIT_OK, code, out)
        trace = dict(item("source", "caller.py:2", "caller imports the defined value", ["R1-F1"]), support="lib.py:1")
        code, out = self.review(env, [rebutted("R1-F1")], evidence_delta=[trace])
        self.assertEqual(ar.EXIT_USAGE, code, out)
        self.assertEqual(2, len(env.reviewer.calls))

    def test_accepted_rebuttal_does_not_count_as_a_failed_patch(self):
        env = self.make_env(plan_extra={"acceptance_ids": ["A1"]})
        first = finding("R1-F1", reference="A1")
        successor = finding("R2-F1", reference="A1")
        self.first_round(env, first)
        self.change(env)
        env.reviewer.script = [{"decision": "changes_required", "findings": [successor],
                                "assessments": [("R1-F1", "rebuttal_accepted")]}]
        code, out = self.review(env, [rebutted("R1-F1")], evidence_delta=[])
        self.assertEqual(ar.EXIT_OK, code, out)
        for n in (3, 4):
            fix = self.change(env)
            env.reviewer.script = [{"decision": "changes_required", "findings": [successor],
                                    "assessments": [("R2-F1", "fix_rejected")]}]
            code, out = self.review(env, [fixed("R2-F1", fix)])
            self.assertIn(code, (ar.EXIT_OK, ar.EXIT_BLOCKED), out)
            self.assertEqual(["R1-F1"] if n == 4 else [], self.cli(env, "status")[1]["repair_diagnoses_required"])

    def test_advisory_successor_does_not_turn_a_verified_fix_into_a_failed_patch(self):
        env = self.make_env(plan_extra={"acceptance_ids": ["A1"]})
        first, sibling = (finding(fid, reference="A1") for fid in ("R1-F1", "R1-F2"))
        self.first_round(env, first, sibling)
        for n in (2, 3, 4):
            fix = self.change(env)
            dispositions = [rebutted("R1-F1", "caller.py:1" if n == 4 else "lib.py:1")]
            assessments = [("R1-F1", "rebuttal_rejected")]
            findings = [first]
            if n < 4:
                dispositions.append(fixed("R1-F2", fix))
                assessments.append(("R1-F2", "fix_rejected" if n == 2 else "fix_verified"))
                findings.append(sibling if n == 2 else follow_up("R3-F1", reference="A1", origin="earlier_omission"))
            else:
                dispositions.append(deferred("R3-F1"))
                assessments.append(("R3-F1", "deferral_accepted"))
            env.reviewer.script = [{"decision": "changes_required", "findings": findings, "assessments": assessments}]
            code, out = self.review(env, dispositions, evidence_delta=[])
            self.assertIn(code, (ar.EXIT_OK, ar.EXIT_BLOCKED), out)
            self.assertEqual(n, len(env.reviewer.calls))
            self.assertEqual(["R1-F1"] if n == 4 else [], self.cli(env, "status")[1]["repair_diagnoses_required"])
            if code == ar.EXIT_BLOCKED and n < 4:
                self.assertEqual(ar.EXIT_OK, self.cli(env, "resume", "--reason", "owner inspected the stop")[0])

    def test_explicit_ancestor_and_shared_requirement_both_continue_verified_repairs(self):
        env = self.make_env(plan_extra={"acceptance_ids": ["A1"]})
        self.repeat(env, lambda fid, prev: finding(fid, reference="A1", acceptance_ids=["A1"],
                                                   related_to=["R1-F1"] if fid == "R3-F1" else []))
        self.assertEqual(["R1-F1"], self.cli(env, "status")[1]["repair_diagnoses_required"])
        self.diagnosed(env, "R3-F1")

    def test_complete_script_retains_its_boundaries_after_a_guard_is_removed(self):
        write = "Save-Record $record\n"
        guard = "if (-not $enabled) { return }\n"
        for prior in (guard + write, write + "Flush-Record $record\n"):
            with self.subTest(prior=prior):
                env = self.make_env(extra_files={"save.ps1": prior})
                trace = dict(item("source", "caller.py:1", "all operations performed by save"), support="save.ps1:1-2")
                self.first_round(env, evidence_delta=[trace])
                surviving = dict(trace, support="save.ps1:2" if prior.startswith(guard) else "save.ps1:1",
                                 finding_ids=["R1-F1"])
                self.assertEqual(ar.EXIT_USAGE, self.review(env, [rebutted("R1-F1")], evidence_delta=[surviving])[0])
                self.assertEqual(1, len(env.reviewer.calls))
                fix = self.change(env, "save.ps1", write)
                env.reviewer.script = [{"decision": "changes_required", "findings": [finding("R1-F1")],
                                        "assessments": [("R1-F1", "fix_rejected")]}]
                code, out = self.review(env, [fixed("R1-F1", fix)], evidence_delta=[])
                self.assertEqual(ar.EXIT_OK, code, out)
                self.assert_new_trace_reviewed_once(env, dict(trace, support="save.ps1:1"))

    def test_optional_advice_neither_fails_a_material_repair_nor_supplies_its_diagnosis(self):
        env = self.make_env(plan_extra={"acceptance_ids": ["A1", "A2"]})
        advice, other, defect = "R1-F1", "R1-F2", "R2-F1"
        self.first_round(env, follow_up(advice, reference="A1"), finding(other, reference="A2"))
        fix = self.change(env)
        material = finding(defect, reference="A1")
        env.reviewer.script = [{"decision": "changes_required", "findings": [material],
                                "assessments": [(advice, "fix_verified"), (other, "fix_verified")]}]
        code, out = self.review(env, [fixed(advice, fix), fixed(other, fix)])
        self.assertEqual(ar.EXIT_OK, code, out)
        for n in (3, 4):
            fix = self.change(env)
            env.reviewer.script = [{"decision": "changes_required", "findings": [material],
                                    "assessments": [(defect, "fix_rejected")]}]
            code, out = self.review(env, [fixed(defect, fix)])
            self.assertEqual(ar.EXIT_OK, code, out)
            self.assertEqual([defect] if n == 4 else [], self.cli(env, "status")[1]["repair_diagnoses_required"])
        fix = self.change(env)
        diagnosis = dict(self.DIAGNOSIS, finding_id=defect)
        evidence = item("source", "lib.py:1", "configured restart limit", [advice])
        env.reviewer.script = [{"decision": "ready_for_owner_review", "assessments": [(defect, "fix_verified")]}]
        code, out = self.review(env, [fixed(defect, fix)], evidence_delta=[evidence], diagnoses=[diagnosis])
        self.assertEqual(ar.EXIT_USAGE, code, out)
        self.assertIn("discriminating observation", out["refused"])
        self.assertEqual(4, len(env.reviewer.calls))
        code, out = self.review(env, [fixed(defect, fix)], evidence_delta=[dict(evidence, finding_ids=[defect])],
                                diagnoses=[diagnosis])
        self.assertEqual(ar.EXIT_OK, code, out)
        self.assertEqual(5, len(env.reviewer.calls))

    def test_reopening_a_resolved_material_id_continues_the_obligation(self):
        env = self.make_env(plan_extra={"acceptance_ids": ["A1"]})
        first, second = (finding(fid, reference="A1") for fid in ("R1-F1", "R2-F1"))
        self.first_round(env, first)
        for prior, next_finding in (("R1-F1", second), ("R2-F1", first)):
            fix = self.change(env)
            env.reviewer.script = [{"decision": "changes_required", "findings": [next_finding],
                                    "assessments": [(prior, "fix_verified")]}]
            code, out = self.review(env, [fixed(prior, fix)])
            self.assertEqual(ar.EXIT_OK, code, out)
        self.assertEqual(["R1-F1"], self.cli(env, "status")[1]["repair_diagnoses_required"])
        self.diagnosed(env, "R1-F1")

    def test_restatement_preserves_established_material_group_history(self):
        env = self.make_env(plan_extra={"acceptance_ids": ["A1"]})
        first, second = (finding(fid, reference="A1", acceptance_ids=["A1"]) for fid in ("R1-F1", "R2-F1"))
        self.first_round(env, first)
        fix = self.change(env)
        env.reviewer.script = [{"decision": "changes_required", "findings": [second],
                                "assessments": [("R1-F1", "fix_verified")]}]
        code, out = self.review(env, [fixed("R1-F1", fix)])
        self.assertEqual(ar.EXIT_OK, code, out)
        fix = self.change(env)
        restated = dict(second, basis=dict(second["basis"], kind="protected_guarantee", reference="guarantee:data_loss"))
        env.reviewer.script = [{"decision": "changes_required", "findings": [restated],
                                "assessments": [("R2-F1", "fix_rejected")]}]
        code, out = self.review(env, [fixed("R2-F1", fix)])
        self.assertEqual(ar.EXIT_OK, code, out)
        self.assertEqual(["R1-F1"], self.cli(env, "status")[1]["repair_diagnoses_required"])
        self.diagnosed(env, "R2-F1")

    def test_changed_standalone_config_and_emptied_hook_each_earn_one_review(self):
        for path, original, revised, support in (
                ("policy.toml", "retry_limit = 3\n", "retry_limit = 0\n", None),
                ("hook.py", "flush()\n", "", "caller.py:1")):
            with self.subTest(path=path):
                env = self.make_env(extra_files={path: original})
                ref = path if support else f"{path}:1"
                trace = item("source", ref, "operations configured at this source")
                if support:
                    trace["support"] = support
                self.first_round(env, evidence_delta=[trace])
                fix = env.commit(path, revised, "change configured behavior")
                env.push()
                env.reviewer.script = [{"decision": "changes_required", "findings": [finding("R1-F1")],
                                        "assessments": [("R1-F1", "fix_rejected")]}]
                code, out = self.review(env, [fixed("R1-F1", fix)], evidence_delta=[])
                self.assertEqual(ar.EXIT_OK, code, out)
                self.assert_new_trace_reviewed_once(env, trace)

    def test_standalone_range_requires_a_change_to_previously_cited_code(self):
        env = self.make_env(extra_files={"policy.toml": "retry = 3\nother = 7\n"})
        trace = item("source", "policy.toml:1", "configured retry count")
        self.first_round(env, evidence_delta=[trace])
        fix = self.change(env, "policy.toml", "retry = 0\nother = 7\n")
        env.reviewer.script = [{"decision": "changes_required", "findings": [finding("R1-F1")],
                                "assessments": [("R1-F1", "fix_rejected")]}]
        code, out = self.review(env, [fixed("R1-F1", fix)], evidence_delta=[])
        self.assertEqual(ar.EXIT_OK, code, out)
        unchanged = dict(trace, reference="policy.toml:2", finding_ids=["R1-F1"])
        self.assertEqual(ar.EXIT_USAGE, self.review(env, [rebutted("R1-F1")], evidence_delta=[unchanged])[0])
        self.assertEqual(2, len(env.reviewer.calls))
        self.assert_new_trace_reviewed_once(env, trace)

    def test_standalone_trace_shows_an_insertion_or_deletion_inside_cited_code(self):
        original = "begin()\nwrite()\n"
        guarded = "begin()\ncheck()\nwrite()\n"
        for before, after in ((original, guarded), (guarded, original)):
            with self.subTest(before=before):
                env = self.make_env(extra_files={"lib.py": before + "other()\n"})
                trace = item("source", f"lib.py:1-{len(before.splitlines())}", "operations before write")
                self.first_round(env, evidence_delta=[trace])
                fix = self.change(env, "lib.py", after + "other()\n")
                env.reviewer.script = [{"decision": "changes_required", "findings": [finding("R1-F1")],
                                        "assessments": [("R1-F1", "fix_rejected")]}]
                code, out = self.review(env, [fixed("R1-F1", fix)], evidence_delta=[])
                self.assertEqual(ar.EXIT_OK, code, out)
                self.assert_new_trace_reviewed_once(env, dict(trace, reference=f"lib.py:1-{len(after.splitlines())}"))

    def test_empty_hook_as_support_is_distinct_from_padding(self):
        env = self.make_env(extra_files={"hook.py": "flush()\n"})
        trace = dict(item("source", "caller.py:1", "what the hook executes"), support="hook.py:1")
        self.first_round(env, evidence_delta=[trace])
        fix = self.change(env, "hook.py", " \n\n")
        env.reviewer.script = [{"decision": "changes_required", "findings": [finding("R1-F1")],
                                "assessments": [("R1-F1", "fix_rejected")]}]
        code, out = self.review(env, [fixed("R1-F1", fix)], evidence_delta=[])
        self.assertEqual(ar.EXIT_OK, code, out)
        blank_slice = dict(trace, support="hook.py:2", finding_ids=["R1-F1"])
        self.assertEqual(ar.EXIT_USAGE, self.review(env, [rebutted("R1-F1")], evidence_delta=[blank_slice])[0])
        self.assertEqual(2, len(env.reviewer.calls))
        self.assert_new_trace_reviewed_once(env, dict(trace, support="hook.py"))

    def test_later_link_attributes_the_first_verified_repair_to_the_continued_failure(self):
        env = self.make_env(plan_extra={"acceptance_ids": ["A1", "A2"]})
        first = finding("R1-F1", reference="A1")
        second = finding("R2-F1", reference="A2")
        self.first_round(env, first)
        fix = self.change(env)
        env.reviewer.script = [{"decision": "changes_required", "findings": [second],
                                "assessments": [("R1-F1", "fix_verified")]}]
        code, out = self.review(env, [fixed("R1-F1", fix)])
        self.assertEqual(ar.EXIT_OK, code, out)
        self.assertEqual([], self.cli(env, "status")[1]["repair_diagnoses_required"])
        fix = self.change(env)
        linked = dict(second, basis=dict(second["basis"], related_to=["R1-F1"]))
        env.reviewer.script = [{"decision": "changes_required", "findings": [linked],
                                "assessments": [("R2-F1", "fix_rejected")]}]
        code, out = self.review(env, [fixed("R2-F1", fix)])
        self.assertEqual(ar.EXIT_OK, code, out)
        self.assertEqual(["R1-F1"], self.cli(env, "status")[1]["repair_diagnoses_required"])
        self.diagnosed(env, "R2-F1")

    def test_owned_requirement_remains_associated_before_a_successor_first_cites_it(self):
        env = self.make_env(plan_extra={"acceptance_ids": ["A1", "A2"]})
        first = finding("R1-F1", reference="A1")
        restated = finding("R1-F1", kind="protected_guarantee", reference="guarantee:data_loss")
        second = finding("R3-F1", reference="A1")
        self.first_round(env, first, finding("R1-F2", reference="A2"))
        fix = self.change(env)
        env.reviewer.script = [{"decision": "changes_required", "findings": [restated],
                                "assessments": [("R1-F1", "rebuttal_rejected"), ("R1-F2", "fix_verified")]}]
        code, out = self.review(env, [rebutted("R1-F1"), fixed("R1-F2", fix)], evidence_delta=[])
        self.assertEqual(ar.EXIT_OK, code, out)
        fix = self.change(env)
        env.reviewer.script = [{"decision": "changes_required", "findings": [second],
                                "assessments": [("R1-F1", "fix_verified")]}]
        code, out = self.review(env, [fixed("R1-F1", fix)])
        self.assertEqual(ar.EXIT_OK, code, out)
        self.assertEqual(["R1-F1"], self.cli(env, "status")[1]["repair_diagnoses_required"])
        self.diagnosed(env, "R3-F1")

    def bounded_call_order(self):
        before = "def handle(record):\n    persist(record)\n    validate(record)\n    return record\n"
        after = before.replace("persist(record)\n    validate(record)", "validate(record)\n    persist(record)")
        trace = item("source", "handler.py:2-3", "order of validation and persistence")
        env = self.make_env(extra_files={"handler.py": before})
        return env, after, trace

    def test_bounded_reordered_calls_earn_one_review(self):
        env, after, trace = self.bounded_call_order()
        self.first_round(env, evidence_delta=[trace])
        fix = self.change(env, "handler.py", after)
        env.reviewer.script = [{"decision": "changes_required", "findings": [finding("R1-F1")],
                                "assessments": [("R1-F1", "fix_rejected")]}]
        code, out = self.review(env, [fixed("R1-F1", fix)], evidence_delta=[])
        self.assertEqual(ar.EXIT_OK, code, out)
        self.assert_new_trace_reviewed_once(env, trace)

    def test_rejecting_the_bounded_swap_counts_as_a_second_attempt(self):
        env, after, trace = self.bounded_call_order()
        self.first_round(env, finding("R1-F1"), finding("R1-F2"))
        for n in (2, 3):
            sibling = f"R{n-1}-F2"
            fix = self.change(env) if n == 2 else self.change(env, "handler.py", after)
            env.reviewer.script = [{"decision": "changes_required", "findings": [
                finding("R1-F1"), finding(f"R{n}-F2")], "assessments": [
                    ("R1-F1", "rebuttal_rejected"), (sibling, "fix_verified")]}]
            code, out = self.review(env, [rebutted("R1-F1"), fixed(sibling, fix)],
                                    evidence_delta=[dict(trace, finding_ids=["R1-F1"])])
            self.assertIn(code, (ar.EXIT_OK, ar.EXIT_BLOCKED), out)
            self.assertEqual(n, len(env.reviewer.calls))
            self.assertEqual(["R1-F1"] if n == 3 else [], self.cli(env, "status")[1]["repair_diagnoses_required"])

    def test_moving_an_intact_pair_and_then_swapping_it(self):
        self.moving_and_reversing_pair(False)

    def test_moved_multiline_handler_reversal_earns_one_call(self):
        self.moving_and_reversing_pair(True)

    @staticmethod
    def moved_handlers(multiline, reverse=False):
        signature = "(\n    record,\n):\n" if multiline else "(record):\n"
        pair = ("    validate(record)\n    persist(record)\n" if reverse else
                "    persist(record)\n    validate(record)\n")
        handler = "def handle" + signature + pair + "    return record\n"
        retry = "def retry" + signature + "    a()\n    b()\n    c()\n    persist(record)\n    return record\n"
        tail = "def later" + signature + "    x()\n    y()\n    z()\n    return 19\n"
        return handler, retry, tail

    def moving_and_reversing_pair(self, multiline):
        handler, neighbor, tail = self.moved_handlers(multiline)
        swapped, _, _ = self.moved_handlers(multiline, reverse=True)
        env = self.make_env(extra_files={"handler.py": handler + neighbor + tail})
        old_ref = "handler.py:4-5" if multiline else "handler.py:2-3"
        trace = item("source", old_ref, "order of the two calls", ["R1-F1"])
        self.first_round(env, finding("R1-F1"), finding("R1-F2"), evidence_delta=[
            dict(trace, finding_ids=[]), item("source", "caller.py:1", "the caller")])
        relocated = dict(trace, reference="handler.py:12-13" if multiline else "handler.py:8-9")
        for n, body in ((2, handler), (3, swapped)):
            fix = self.change(env, "handler.py", neighbor + body + tail)
            sibling = f"R{n-1}-F2"
            findings = [finding("R1-F1"), finding("R2-F2")] if n == 2 else [finding("R1-F1")]
            env.reviewer.script = [{"decision": "changes_required", "findings": findings,
                                    "assessments": [("R1-F1", "rebuttal_rejected"), (sibling, "fix_verified")]}]
            code, out = self.review(env, [rebutted("R1-F1"), fixed(sibling, fix)], evidence_delta=[])
            self.assertIn(code, (ar.EXIT_OK, ar.EXIT_BLOCKED), out)
            if code == ar.EXIT_BLOCKED:
                self.assertEqual(ar.EXIT_OK, self.cli(env, "resume", "--reason", "owner inspected the stop")[0])
            if n == 2:
                code, out = self.review(env, [rebutted("R1-F1"), rebutted("R2-F2")],
                                        evidence_delta=[dict(relocated, finding_ids=["R1-F1", "R2-F2"])])
                self.assertEqual(ar.EXIT_USAGE, code, out)
                single = dict(relocated, reference="handler.py:12" if multiline else "handler.py:8",
                              support="caller.py:1", finding_ids=["R1-F1", "R2-F2"])
                code, out = self.review(env, [rebutted("R1-F1"), rebutted("R2-F2")], evidence_delta=[single])
                self.assertEqual(ar.EXIT_USAGE, code, out)
                self.assertEqual(2, len(env.reviewer.calls))
        self.assert_new_trace_reviewed_once(env, relocated)

    def test_reversed_moved_handler_with_shared_call_counts_as_a_second_attempt(self):
        self.rejected_moved_handler(False)

    def test_rejected_multiline_handler_reversal_needs_diagnosis(self):
        self.rejected_moved_handler(True)

    def rejected_moved_handler(self, multiline):
        handler, retry, tail = self.moved_handlers(multiline)
        reversed_handler, _, _ = self.moved_handlers(multiline, reverse=True)
        env = self.make_env(extra_files={"handler.py": handler + retry + tail})
        self.first_round(env, finding("R1-F1"), finding("R1-F2"))
        refs = ("handler.py:4-5", "handler.py:12-13") if multiline else ("handler.py:2-3", "handler.py:8-9")
        for n, ref in enumerate(refs, 2):
            fix = self.change(env) if n == 2 else self.change(env, "handler.py", retry + reversed_handler + tail)
            sibling = f"R{n-1}-F2"
            env.reviewer.script = [{"decision": "changes_required", "findings": [
                finding("R1-F1"), finding(f"R{n}-F2")], "assessments": [
                    ("R1-F1", "rebuttal_rejected"), (sibling, "fix_verified")]}]
            code, out = self.review(env, [rebutted("R1-F1", ref), fixed(sibling, fix)], evidence_delta=[])
            self.assertIn(code, (ar.EXIT_OK, ar.EXIT_BLOCKED), out)
            self.assertEqual(n, len(env.reviewer.calls))
            self.assertEqual(["R1-F1"] if n == 3 else [], self.cli(env, "status")[1]["repair_diagnoses_required"])

    def test_widening_a_reviewed_move_through_its_trailing_comment_earns_no_call(self):
        save = "persist(record)\n# end of save\n"
        validate = "load()\nnormalize()\ncheck_type()\nvalidate(record)\n"
        for old_save in ("handler.py:1", "handler.py:1-2"):
            with self.subTest(old_save=old_save):
                env = self.make_env(extra_files={"handler.py": save + validate + "finish()\n"})
                self.first_round(env, evidence_delta=[item("source", old_save, "persistence"),
                                                      item("source", "handler.py:6", "validation")])
                fix = self.change(env, "handler.py", validate + save + "finish()\n")
                trace = item("source", "handler.py:4-5", "validation precedes persistence", ["R1-F1"])
                rejected = {"decision": "changes_required", "findings": [finding("R1-F1")],
                            "assessments": [("R1-F1", "fix_rejected")]}
                env.reviewer.script = [rejected]
                code, out = self.review(env, [fixed("R1-F1", fix)], evidence_delta=[trace])
                self.assertEqual(ar.EXIT_OK, code, out)
                self.assertEqual([RP.evidence_label(trace)], self.state(env)["rounds"][-1]["policy_inputs"]["new_evidence"])
                env.reviewer.script = [dict(rejected, assessments=[("R1-F1", "rebuttal_rejected")])]
                code, out = self.review(env, [rebutted("R1-F1")], evidence_delta=[dict(trace, reference="handler.py:4-6")])
                self.assertEqual(ar.EXIT_USAGE, code, out)
                self.assertIn("adds no new evidence", out["refused"])
                self.assertEqual(2, len(env.reviewer.calls))

    def test_unchanged_retry_occurrence_is_stale_when_the_neighbor_reverses(self):
        self.unchanged_retry(False)

    def test_unchanged_multiline_retry_earns_no_call(self):
        self.unchanged_retry(True)

    def test_rewrapping_the_signature_preserves_the_unchanged_retry_occurrence(self):
        self.unchanged_retry(True, old_multiline=False)

    def unchanged_retry(self, multiline, old_multiline=None):
        if old_multiline is None:
            old_multiline = multiline
        original = "".join(self.moved_handlers(old_multiline))
        swapped, retry, tail = self.moved_handlers(multiline, reverse=True)
        env = self.make_env(extra_files={"handler.py": original})
        trace = dict(item("source", "handler.py:13" if old_multiline else "handler.py:9", "retry persists the record"),
                     support="caller.py:1")
        self.first_round(env, evidence_delta=[trace])
        fix = self.change(env, "handler.py", retry + swapped + tail)
        env.reviewer.script = [{"decision": "changes_required", "findings": [finding("R1-F1")],
                                "assessments": [("R1-F1", "fix_rejected")]}]
        code, out = self.review(env, [fixed("R1-F1", fix)], evidence_delta=[])
        self.assertEqual(ar.EXIT_OK, code, out)
        env.reviewer.script = [{"decision": "changes_required", "findings": [finding("R1-F1")],
                                "assessments": [("R1-F1", "rebuttal_rejected")]}]
        code, out = self.review(env, [rebutted("R1-F1")],
                                evidence_delta=[dict(trace, reference="handler.py:7" if multiline else "handler.py:5",
                                                     finding_ids=["R1-F1"])])
        self.assertEqual(ar.EXIT_USAGE, code, out)
        self.assertEqual(2, len(env.reviewer.calls))

    def test_typed_dispatch_registrations_preserve_the_unchanged_write(self):
        self.unchanged_registered_write("handlers.py")

    def test_rewrapped_dispatch_registrations_preserve_the_unchanged_write(self):
        self.unchanged_registered_write("handlers.py", rewrap=True)

    def test_brace_form_methods_preserve_the_unchanged_write(self):
        self.unchanged_registered_write("Handlers.cs")

    def test_shared_generic_constraints_preserve_the_unchanged_write(self):
        self.unchanged_registered_write("Handlers.cs", constrained=True)

    def test_shared_generic_constraints_preserve_the_reversed_pair(self):
        self.unchanged_registered_write("Handlers.cs", constrained=True, reversal=True)

    def test_changed_enclosing_class_header_preserves_the_unchanged_write(self):
        self.unchanged_registered_write("handlers.py", changed_class=True)

    def test_same_named_methods_retain_their_enclosing_class_during_a_move(self):
        self.same_named_class_methods("handlers.py")

    def test_brace_methods_retain_their_enclosing_class_after_modifier_change(self):
        self.same_named_class_methods("Handlers.cs")

    def test_new_save_order_in_brace_class_remains_admissible(self):
        self.same_named_class_methods("Handlers.cs", reversal=True)

    def test_attributed_csharp_classes_with_identical_bodies_preserve_retry_identity(self):
        self.same_named_class_methods("Handlers.cs", attributed=True)

    def test_attributed_csharp_classes_with_identical_bodies_preserve_save_reversal(self):
        self.same_named_class_methods("Handlers.cs", reversal=True, attributed=True)

    def test_inline_attribute_comments_preserve_retry_and_the_real_save_reversal(self):
        for reversal in (False, True):
            with self.subTest(reversal=reversal):
                self.same_named_class_methods("Handlers.cs", reversal=reversal, attributed=True, commented=True)

    def test_regions_inside_csharp_types_preserve_both_handler_identities(self):
        for reversal in (False, True):
            with self.subTest(reversal=reversal):
                self.same_named_class_methods("Handlers.cs", reversal=reversal, attributed=True, region=True)

    def same_named_class_methods(self, path, reversal=False, attributed=False, commented=False, region=False):
        handler, retry, later = self.moved_handlers(False)
        swapped, _, _ = self.moved_handlers(False, reverse=True)
        if attributed:
            retry = handler

        def body(name, code, parentheses):
            if path.endswith(".cs"):
                declaration = ("internal " if parentheses else "") + f"class {name}\n{{\n"
                if attributed:
                    label = f"docs://{name}]" if commented else name
                    suffix = " // Used by Register()" if commented else ""
                    declaration = f'[DisplayName("{label}")]{suffix}\n' + declaration
                calls = "".join("    " + line + ";\n" for line in code.splitlines()[1:])
                method = "    Record Handle(Record record)\n    {\n" + calls + "    }\n"
                if region:
                    method = "#region Handlers\n" + method + "#endregion\n"
                return declaration + method + "}\n"
            declaration = f"class {name}" + ("():" if parentheses else ":")
            code = "def handle(self, record):\n" + code.partition("\n")[2]
            return declaration + "\n" + "".join("    " + line for line in code.splitlines(keepends=True))

        save, old_retry = body("Save", handler, True), body("Retry", retry, True)
        old = save + old_retry + body("Later", later, True)
        env = self.make_env(extra_files={path: old})
        retry_line = next(i for i, line in enumerate(old_retry.splitlines(), 1) if "persist(record)" in line)
        trace = dict(item("source", f"{path}:{len(save.splitlines()) + retry_line}", "Retry writes"),
                     support="caller.py:1")
        if reversal:
            save_line = next(i for i, line in enumerate(save.splitlines(), 1) if "persist(record)" in line)
            trace = item("source", f"{path}:{save_line}-{save_line + 1}", "order in Save")
        self.first_round(env, evidence_delta=[trace])
        new = body("Retry", retry, False) + body("Save", swapped, False) + body("Later", later, False)
        fix = self.change(env, path, new)
        rejected = {"decision": "changes_required", "findings": [finding("R1-F1")],
                    "assessments": [("R1-F1", "fix_rejected")]}
        env.reviewer.script = [rejected]
        self.assertEqual(ar.EXIT_OK, self.review(env, [fixed("R1-F1", fix)], evidence_delta=[])[0])
        if reversal:
            start = len(old_retry.splitlines()) + save_line
            self.assert_new_trace_reviewed_once(env, dict(trace, reference=f"{path}:{start}-{start + 1}"))
            return
        env.reviewer.script = [dict(rejected, assessments=[("R1-F1", "rebuttal_rejected")])]
        code, out = self.review(env, [rebutted("R1-F1")], evidence_delta=[
            dict(trace, reference=f"{path}:{retry_line}", finding_ids=["R1-F1"])])
        self.assertEqual(ar.EXIT_USAGE, code, out)
        self.assertEqual(2, len(env.reviewer.calls))

    def unchanged_registered_write(self, path, rewrap=False, constrained=False, changed_class=False, reversal=False):
        def method(name, calls, wrapped):
            if path.endswith(".py"):
                args = f"(\n    record: {name},\n)" if wrapped else f"(record: {name})"
                declaration = "def " + name.lower() + "(record)" if changed_class else "@handle.register\ndef _" + args
                return declaration + ":\n" + "".join("    " + call + "\n" for call in calls)
            declaration = (f"Record Handle<T>({name} record, T context)\nwhere T : IContext"
                           if constrained else f"Record Handle({name} record)")
            return declaration + "\n{\n" + "".join("    " + call + ";\n" for call in calls) + "}\n"

        write, check, done = "persist(record)", "validate(record)", "return record"
        retry_calls = ["a()", "b()", "c()", write, done]
        later_calls = ["x()", "y()", "z()", "return 19"]
        save = method("Save", [write, check, done], False)
        retry = method("Retry", retry_calls, False)
        later = method("Later", later_calls, False)
        def enclosed(text, header):
            return header + "\n" + "".join("    " + line for line in text.splitlines(keepends=True))
        original = save + retry + later
        if changed_class:
            original = enclosed(original, "class Handlers():")
        env = self.make_env(extra_files={path: original})
        old_line = len(save.splitlines()) + next(i for i, line in enumerate(retry.splitlines(), 1) if write in line)
        old_line += int(changed_class)
        trace = dict(item("source", f"{path}:{old_line}", "the retry writes the record"), support="caller.py:1")
        if reversal:
            line = next(i for i, text in enumerate(save.splitlines(), 1) if write in text)
            trace = item("source", f"{path}:{line}-{line + 1}", "the order of the two Save operations")
        self.first_round(env, evidence_delta=[trace])
        retry = method("Retry", retry_calls, rewrap)
        source = retry + method("Save", [check, write, done], rewrap) + method("Later", later_calls, rewrap)
        if changed_class:
            source = enclosed(source, "class Handlers:")
        fix = self.change(env, path, source)
        rejected = {"decision": "changes_required", "findings": [finding("R1-F1")],
                    "assessments": [("R1-F1", "fix_rejected")]}
        env.reviewer.script = [rejected]
        self.assertEqual(ar.EXIT_OK, self.review(env, [fixed("R1-F1", fix)], evidence_delta=[])[0])
        if reversal:
            line = len(retry.splitlines()) + line
            self.assert_new_trace_reviewed_once(env, dict(trace, reference=f"{path}:{line}-{line + 1}"))
            return
        new_line = next(i for i, line in enumerate(retry.splitlines(), 1) if write in line)
        new_line += int(changed_class)
        env.reviewer.script = [dict(rejected, assessments=[("R1-F1", "rebuttal_rejected")])]
        code, out = self.review(env, [rebutted("R1-F1")],
                                evidence_delta=[dict(trace, reference=f"{path}:{new_line}", finding_ids=["R1-F1"])])
        self.assertEqual(ar.EXIT_USAGE, code, out)
        self.assertEqual(2, len(env.reviewer.calls))

    def validation_moved_into_write_path(self, exchange=False, comment=False):
        begin = "def handle(record):\n    begin(record)\n"
        persist = "    persist(record)\n    return record\n"
        inspect = "def inspect(record):\n"
        validate, audit = "    validate(record)\n", "    audit(record)\n"
        if comment:
            begin = begin.replace("begin(record)", "# store the record")
        old = begin + (audit if exchange else "") + persist + inspect + validate + ("" if exchange else audit)
        env = self.make_env(extra_files={"handler.py": old})
        return env, begin + validate + persist + inspect + audit

    def test_operation_moved_between_cited_neighbors_earns_one_review(self):
        self.moved_write_review("handler.py:2-4")

    def test_short_citation_of_validation_and_write_earns_one_review(self):
        self.moved_write_review("handler.py:3-4")

    def test_changed_destination_can_include_an_intact_comment_before_the_write(self):
        begin = "def handle(record):\n    begin(record)\n"
        write = "    # save the checked record\n    persist(record)\n    return record\n"
        inspect = "def inspect(record):\n"
        validate, audit = "    validate(record)\n", "    audit(record)\n"
        env = self.make_env(extra_files={"handler.py": begin + write + inspect + validate + audit})
        trace = item("source", "handler.py:4", "the write destination")
        self.first_round(env, evidence_delta=[trace])
        fix = self.change(env, "handler.py", begin + validate + write + inspect + audit)
        env.reviewer.script = [{"decision": "changes_required", "findings": [finding("R1-F1")],
                                "assessments": [("R1-F1", "fix_rejected")]}]
        code, out = self.review(env, [fixed("R1-F1", fix)], evidence_delta=[])
        self.assertEqual(ar.EXIT_OK, code, out)
        self.assert_new_trace_reviewed_once(env, dict(trace, reference="handler.py:3-5"))

    def test_validation_exchanged_with_audit_earns_one_review(self):
        self.moved_write_review("handler.py:2-4", exchange=True)

    def moved_write_review(self, ref, exchange=False):
        env, changed = self.validation_moved_into_write_path(exchange=exchange)
        trace = item("source", "handler.py:2-4" if exchange else "handler.py:2-3", "validation on the write path")
        self.first_round(env, evidence_delta=[trace])
        fix = self.change(env, "handler.py", changed)
        env.reviewer.script = [{"decision": "changes_required", "findings": [finding("R1-F1")],
                                "assessments": [("R1-F1", "fix_rejected")]}]
        code, out = self.review(env, [fixed("R1-F1", fix)], evidence_delta=[])
        self.assertEqual(ar.EXIT_OK, code, out)
        self.assert_new_trace_reviewed_once(env, dict(trace, reference=ref))

    def test_rejecting_a_moved_validation_on_the_write_path_requires_diagnosis(self):
        self.rejected_write_trace("handler.py:2-4")

    def test_rejecting_short_validation_write_trace_requires_diagnosis(self):
        self.rejected_write_trace("handler.py:3-4")

    def test_rejecting_exchanged_validation_write_trace_requires_diagnosis(self):
        self.rejected_write_trace("handler.py:2-4", exchange=True)

    def reload_moved_before_validation(self):
        start, end = "def handle(record):\n", "    persist(record)\n    return record\n"
        check, reload = "    validate(record)\n", "    reload(record)\n"
        env = self.make_env(extra_files={"handler.py": start + check + reload + end})
        return env, start + reload + check + end

    def test_removing_intervening_reload_establishes_the_validation_write_pair(self):
        env, changed = self.reload_moved_before_validation()
        trace = item("source", "handler.py:4", "the write")
        self.first_round(env, evidence_delta=[trace])
        fix = self.change(env, "handler.py", changed)
        env.reviewer.script = [{"decision": "changes_required", "findings": [finding("R1-F1")],
                                "assessments": [("R1-F1", "fix_rejected")]}]
        self.assertEqual(ar.EXIT_OK, self.review(env, [fixed("R1-F1", fix)], evidence_delta=[])[0])
        self.assert_new_trace_reviewed_once(env, dict(trace, reference="handler.py:3-4"))

    def test_rejected_post_reload_validation_pair_requires_diagnosis(self):
        env, changed = self.reload_moved_before_validation()
        self.rejected_write_path(env, changed, "handler.py:4", "handler.py:3-4")

    def rejected_write_trace(self, revised_ref, exchange=False):
        env, changed = self.validation_moved_into_write_path(exchange=exchange)
        self.rejected_write_path(env, changed, "handler.py:2-4" if exchange else "handler.py:2-3", revised_ref)

    def rejected_write_path(self, env, changed, old_ref, revised_ref):
        self.first_round(env, finding("R1-F1"), finding("R1-F2"))
        for n, ref in ((2, old_ref), (3, revised_ref)):
            sibling = f"R{n-1}-F2"
            fix = self.change(env) if n == 2 else self.change(env, "handler.py", changed)
            env.reviewer.script = [{"decision": "changes_required", "findings": [
                finding("R1-F1"), finding(f"R{n}-F2")], "assessments": [
                    ("R1-F1", "rebuttal_rejected"), (sibling, "fix_verified")]}]
            code, out = self.review(env, [rebutted("R1-F1", ref), fixed(sibling, fix)], evidence_delta=[])
            self.assertIn(code, (ar.EXIT_OK, ar.EXIT_BLOCKED), out)
            self.assertEqual(n, len(env.reviewer.calls))
            self.assertEqual(["R1-F1"] if n == 3 else [], self.cli(env, "status")[1]["repair_diagnoses_required"])

    def test_widening_reviewed_validation_and_write_through_a_leading_comment_earns_no_call(self):
        self.leading_extension(inspect_first=False, caller=False)

    def test_unchanged_leading_comment_with_inspect_first_earns_no_call(self):
        self.leading_extension(inspect_first=True, caller=False)

    def test_unchanged_leading_comment_with_same_caller_earns_no_call(self):
        for inspect_first in (True, False):
            with self.subTest(inspect_first=inspect_first):
                self.leading_extension(inspect_first, caller=True)

    def test_header_and_comment_history_still_credits_the_reviewed_move(self):
        self.leading_extension(False, caller=True, header=True)

    def test_shortening_the_range_still_credits_the_reviewed_move(self):
        self.leading_extension(False, caller=True, shorten=True)

    def test_splitting_the_reviewed_pair_and_old_comment_preserves_credit(self):
        self.leading_extension(False, caller=False, split=True)

    def test_old_support_across_a_gap_preserves_credit_for_the_move(self):
        self.leading_extension(False, caller=False, split=True, gap=True)

    def test_header_history_and_disjoint_old_support_preserve_move_credit(self):
        self.leading_extension(False, caller=True, header=True, split=True, gap=True)

    def test_subrange_of_reviewed_move_with_old_support_across_gap(self):
        self.leading_extension(True, caller=True, header=True, split=True, gap=True)

    def test_first_operation_of_reviewed_moved_block_retains_credit(self):
        self.leading_extension(True, caller=True, header=True, split=True, gap=True, normalize=True)

    def test_an_independent_change_beyond_a_reviewed_move_still_earns_one_call(self):
        handle = "def handle(record):\n    # store the record\n"
        write, finish = "    persist(record)\n", "    finish(record)\n"
        inspect, audit = "def inspect(record):\n", "    audit(record)\n"
        validate, verify = "    validate(record)\n", "    verify_receipt(record)\n"
        env = self.make_env(extra_files={"handler.py": inspect + validate + verify + audit + handle + write + finish})
        self.first_round(env, evidence_delta=[item("source", "handler.py:6-8", "the write and its completion")])
        fix = self.change(env, "handler.py", inspect + audit + handle + validate + write + verify + finish)
        trace = item("source", "handler.py:5-6", "validation before the write", ["R1-F1"])
        env.reviewer.script = [{"decision": "changes_required", "findings": [finding("R1-F1")],
                                "assessments": [("R1-F1", "fix_rejected")]}]
        code, out = self.review(env, [fixed("R1-F1", fix)], evidence_delta=[trace])
        self.assertEqual(ar.EXIT_OK, code, out)
        self.assert_new_trace_reviewed_once(env, dict(trace, reference="handler.py:4-8"))

    def leading_extension(self, inspect_first, caller, header=False, shorten=False, split=False, gap=False,
                          normalize=False):
        inspect, audit = "def inspect(record):\n", "    audit(record)\n"
        handle = "def handle(record):\n    # store the record\n"
        if gap:
            handle += "    begin(record)\n"
        write, validate = "    persist(record)\n    return record\n", "    validate(record)\n"
        moved = ("    normalize(record)\n" if normalize else "") + validate
        old_inspect, new_inspect = inspect + moved + audit, inspect + audit
        old_handle, new_handle = handle + write, handle + moved + write
        old = old_inspect + old_handle if inspect_first else old_handle + old_inspect
        changed = new_inspect + new_handle if inspect_first else new_handle + new_inspect
        env = self.make_env(extra_files={"handler.py": old})
        old_lines, new_lines = old.splitlines(), changed.splitlines()
        comment = "    # store the record"
        old_comment = old_lines.index(comment) + 1
        old_write = old_lines.index("    persist(record)") + 1
        store_ref = f"{old_comment - 1}-{old_comment}" if header else f"{old_comment}-{old_write}"
        validate_ref = old_lines.index(validate.rstrip()) + 1
        support = {"support": "caller.py:1"} if caller else {}
        initial = [dict(item("source", f"handler.py:{store_ref}", "store"), **support)]
        if not header:
            initial.append(item("source", f"handler.py:{validate_ref}", "validate"))
        self.first_round(env, evidence_delta=initial)
        fix = self.change(env, "handler.py", changed)
        new_comment = new_lines.index(comment) + 1
        new_validate = new_lines.index(validate.rstrip()) + 1
        first_moved = new_lines.index(moved.splitlines()[0]) + 1
        reviewed = f"{first_moved}-{new_validate + 1}"
        widened = f"{new_comment}-{new_validate if shorten else new_validate + 1}"
        trace = dict(item("source", f"handler.py:{reviewed}", "validation precedes persistence", ["R1-F1"]), **support)
        rejected = {"decision": "changes_required", "findings": [finding("R1-F1")],
                    "assessments": [("R1-F1", "fix_rejected")]}
        env.reviewer.script = [rejected]
        code, out = self.review(env, [fixed("R1-F1", fix)], evidence_delta=[trace])
        self.assertEqual(ar.EXIT_OK, code, out)
        self.assertEqual([RP.evidence_label(trace)], self.state(env)["rounds"][-1]["policy_inputs"]["new_evidence"])
        env.reviewer.script = [dict(rejected, assessments=[("R1-F1", "rebuttal_rejected")])]
        extension = dict(trace, reference=f"handler.py:{widened}")
        if split:
            extension = dict(trace, support=f"handler.py:{new_comment}")
        code, out = self.review(env, [rebutted("R1-F1")], evidence_delta=[extension])
        self.assertEqual(ar.EXIT_USAGE, code, out)
        self.assertEqual(2, len(env.reviewer.calls))
        if split and gap:
            subset = dict(extension, reference=f"handler.py:{first_moved}")
            code, out = self.review(env, [rebutted("R1-F1")], evidence_delta=[subset])
            self.assertEqual(ar.EXIT_USAGE, code, out)
            self.assertEqual(2, len(env.reviewer.calls))
        if caller:
            fresh_ref = f"handler.py:{first_moved}" if split and gap else f"handler.py:{widened}"
            self.assert_new_trace_reviewed_once(env, dict(trace, reference=fresh_ref, support="caller.py:2"))

    def test_whole_hook_still_establishes_the_removed_guard_after_review_of_the_move(self):
        original = "if not enabled: raise SystemExit\n# store the record\npersist(record)\nvalidate(record)\n"
        repaired = "# store the record\nvalidate(record)\npersist(record)\n"
        self.complete_guard_removal(original, repaired)

    def test_moved_block_in_replacement_hunk_preserves_the_removed_guard(self):
        original = "if not enabled: raise SystemExit\nvalidate(record)\npersist(record)\nnotify()\naudit()\nflush()\n"
        repaired = "audit()\nflush()\nvalidate(record)\npersist(record)\nnotify()\n"
        self.complete_guard_removal(original, repaired)

    def test_comment_in_replacement_hunk_does_not_conceal_the_missing_guard(self):
        original = "if not enabled: raise SystemExit\nvalidate(record)\npersist(record)\nnotify()\naudit()\nflush()\n"
        repaired = "audit()\nflush()\n# ready to validate\nvalidate(record)\npersist(record)\nnotify()\n"
        self.complete_guard_removal(original, repaired, "hook.py:2-4")

    def test_leading_telemetry_does_not_conceal_the_removed_guard(self):
        original = "if not enabled: raise SystemExit\nvalidate(record)\npersist(record)\n"
        repaired = "# record the attempt\nrecord_attempt()\nvalidate(record)\npersist(record)\n"
        self.complete_guard_removal(original, repaired, "hook.py:1-2")

    def test_boundary_guard_replaced_by_one_different_operation_remains_absent(self):
        original = "if not enabled: raise SystemExit\nvalidate(record)\npersist(record)\n"
        repaired = "record_attempt()\nvalidate(record)\npersist(record)\n"
        self.complete_guard_removal(original, repaired, "hook.py:1")

    def test_widening_conditional_telemetry_shows_removed_exit_once(self):
        body = "validate(record)\npersist(record)\n"
        self.complete_guard_removal("if not enabled: raise SystemExit\n" + body,
                                   "if debug: record_attempt()\n" + body, "hook.py:1")

    def test_widening_reviewed_comment_edit_over_unchanged_calls_earns_no_call(self):
        body = "validate(record)\npersist(record)\n"
        self.complete_guard_removal("# write the record\n" + body, "# save the record\n" + body,
                                    "hook.py:1", expect_loss=False)

    def test_widening_reviewed_condition_edit_preserves_credit_for_same_exit(self):
        body = "validate(record)\npersist(record)\n"
        self.complete_guard_removal("if offline: raise SystemExit\n" + body, "if disabled: raise SystemExit\n" + body,
                                   "hook.py:1", expect_loss=False)

    def test_integer_division_in_python_guard_preserves_the_exit_witness(self):
        body = "validate(record)\npersist(record)\n"
        self.complete_guard_removal("if free_bytes // block_size == 0: raise SystemExit\n" + body,
                                   "if debug: record_attempt()\n" + body, "hook.py:1")

    def test_widening_coalesced_leading_comments_earns_no_call(self):
        body = "validate(record)\npersist(record)\n"
        self.complete_guard_removal("# prepare\n# write\n" + body, "# prepare the write\n" + body,
                                   "hook.py:1", expect_loss=False)

    def test_leading_module_comment_preserves_removed_guard_witness(self):
        body = "validate(record)\npersist(record)\n"
        self.complete_guard_removal("# module comment\nif not enabled: raise SystemExit\n" + body,
                                    "# module comment\nif debug: record_attempt()\n" + body, "hook.py:2", expect_loss=True)

    def test_coalesced_comments_after_shebang_earn_no_call(self):
        body = "validate(record)\npersist(record)\n"
        self.complete_guard_removal("#!/usr/bin/env python3\n# prepare\n# write\n" + body,
                                    "#!/usr/bin/env python3\n# prepare the write\n" + body, "hook.py:2", expect_loss=False)

    def complete_guard_removal(self, original, repaired, pair="hook.py:2-3", expect_loss=True):
        env = self.make_env(extra_files={"hook.py": original})
        trace = item("source", "hook.py", "the complete execution path")
        self.first_round(env, evidence_delta=[trace])
        fix = self.change(env, "hook.py", repaired)
        env.reviewer.script = [{"decision": "changes_required", "findings": [finding("R1-F1")],
                                "assessments": [("R1-F1", "fix_rejected")]}]
        code, out = self.review(env, [fixed("R1-F1", fix)],
                                evidence_delta=[dict(trace, reference=pair, finding_ids=["R1-F1"])])
        self.assertEqual(ar.EXIT_OK, code, out)
        if expect_loss:
            self.assert_new_trace_reviewed_once(env, trace)
        else:
            env.reviewer.script = [{"decision": "changes_required", "findings": [finding("R1-F1")],
                                    "assessments": [("R1-F1", "rebuttal_rejected")]}]
            code, out = self.review(env, [rebutted("R1-F1")],
                                    evidence_delta=[dict(trace, finding_ids=["R1-F1"])])
            self.assertEqual(ar.EXIT_USAGE, code, out)
            self.assertIn("adds no new evidence", out["refused"])
            self.assertEqual(2, len(env.reviewer.calls))

    def test_restored_enabled_assignment_still_establishes_an_independent_change(self):
        original = "enabled = True\n# store the record\npersist(record)\nvalidate(record)\n"
        disabled = original.replace("True", "False").replace("persist(record)\nvalidate(record)", "validate(record)\npersist(record)")
        env = self.make_env(extra_files={"hook.py": original})
        trace = item("source", "hook.py", "the complete enabled execution path")
        self.first_round(env, finding("R1-F1"), finding("R1-F2"), evidence_delta=[trace])
        for n, source in ((2, disabled), (3, disabled.replace("False", "True"))):
            sibling = f"R{n-1}-F2"
            fix = self.change(env, "hook.py", source)
            findings = [finding("R1-F1"), finding("R2-F2")] if n == 2 else [finding("R1-F1")]
            env.reviewer.script = [{"decision": "changes_required", "findings": findings,
                                    "assessments": [("R1-F1", "rebuttal_rejected"), (sibling, "fix_verified")]}]
            ref = "hook.py" if n == 2 else "hook.py:3-4"
            code, out = self.review(env, [rebutted("R1-F1"), fixed(sibling, fix)],
                                    evidence_delta=[dict(trace, reference=ref, finding_ids=[sibling])])
            self.assertIn(code, (ar.EXIT_OK, ar.EXIT_BLOCKED), out)
            if code == ar.EXIT_BLOCKED:
                self.assertEqual(ar.EXIT_OK, self.cli(env, "resume", "--reason", "inspect the changed path")[0])
        self.assert_new_trace_reviewed_once(env, trace)

    def reversed_pair_with_intervening_audit(self):
        handler, neighbor, tail = self.moved_handlers(False)
        swapped, _, _ = self.moved_handlers(False, reverse=True)
        audited = swapped.replace("    persist(record)", "    audit(record)\n    persist(record)")
        env = self.make_env(extra_files={"handler.py": handler + neighbor + tail})
        return env, neighbor + audited + tail

    def test_reversal_with_intervening_new_audit_earns_one_call(self):
        env, changed = self.reversed_pair_with_intervening_audit()
        trace = item("source", "handler.py:2-3", "validation and persistence")
        self.first_round(env, evidence_delta=[trace])
        fix = self.change(env, "handler.py", changed)
        env.reviewer.script = [{"decision": "changes_required", "findings": [finding("R1-F1")],
                                "assessments": [("R1-F1", "fix_rejected")]}]
        self.assertEqual(ar.EXIT_OK, self.review(env, [fixed("R1-F1", fix)], evidence_delta=[])[0])
        self.assert_new_trace_reviewed_once(env, dict(trace, reference="handler.py:8-10"))

    def test_rejected_reversal_with_intervening_new_audit_requires_diagnosis(self):
        env, changed = self.reversed_pair_with_intervening_audit()
        self.rejected_write_path(env, changed, "handler.py:2-3", "handler.py:8-10")

    def ordering_previously_in_retry(self):
        save, retry = "def save(record):\n", "def retry(record):\n"
        write, validate, done = "    persist(record)\n", "    validate(record)\n", "    return record\n"
        original = save + write + validate + done + retry + validate + write + done
        changed = save + validate + write + done + retry + write + done
        return self.make_env(extra_files={"handler.py": original}), changed

    def test_changed_save_order_cannot_take_historical_credit_from_retry(self):
        env, changed = self.ordering_previously_in_retry()
        trace = item("source", "handler.py", "the order in each handler")
        self.first_round(env, evidence_delta=[trace])
        fix = self.change(env, "handler.py", changed)
        env.reviewer.script = [{"decision": "changes_required", "findings": [finding("R1-F1")],
                                "assessments": [("R1-F1", "fix_rejected")]}]
        self.assertEqual(ar.EXIT_OK, self.review(env, [fixed("R1-F1", fix)], evidence_delta=[])[0])
        self.assert_new_trace_reviewed_once(env, dict(trace, reference="handler.py:2-3"))

    def test_changed_save_order_counts_as_a_distinct_rebuttal_even_if_retry_once_had_it(self):
        env, changed = self.ordering_previously_in_retry()
        self.rejected_write_path(env, changed, "handler.py", "handler.py:2-3")

    def test_intact_primary_flush_pair_survives_a_swap_with_backup_in_one_function(self):
        self.primary_flush_swap("handler.py:5-6")

    def test_primary_flush_subrange_keeps_the_identity_of_its_reviewed_pair(self):
        self.primary_flush_swap("handler.py:6", supported=True)

    def test_primary_flush_pair_survives_return_annotation_and_swap(self):
        self.primary_flush_swap("handler.py:5-6", supported=True, annotation=True)

    def test_primary_flush_subrange_survives_separation_from_end_of_old_citation(self):
        self.primary_flush_swap("handler.py:6", supported=True, old_ref="handler.py:2-4")

    def test_primary_flush_keeps_its_owner_across_parameter_annotation(self):
        self.primary_flush_swap("handler.py:6", supported=True, parameter=True)

    def primary_flush_swap(self, ref, supported=False, annotation=False, old_ref="handler.py:2-3", parameter=False):
        header = "def update(record):\n" if parameter else "def update():\n"
        revised_header = header.replace("record", "record: object") if parameter else header
        if annotation:
            revised_header = revised_header.replace("):", ") -> None:")
        primary = "    save_primary()\n    flush()\n"
        backup = "    prepare_backup()\n    save_backup()\n    flush()\n"
        tail = "    notify()\n    record_metrics()\n    finish()\n"
        self.intact_flush_pair(header + primary + backup + tail, revised_header + backup + primary + tail,
                              old_ref, ref, supported)

    def test_tied_flush_occurrences_keep_the_identifiable_cited_pair(self):
        before = self.flush_order("abcd")
        after = self.flush_order("adcb")
        self.intact_flush_pair(before, after, "handler.py:4-5", "handler.py:8-9")

    def test_changed_table_range_admits_once_with_bounded_comparison_work(self):
        work = []
        for size in (32, 64, 128):
            rows = ["  0,"] * size
            def table():
                return "\n".join(["[", *rows, "  0", "]"]) + "\n"
            env = self.make_env(extra_files={"table.json": table()})
            trace = item("source", f"table.json:2-{size + 1}", "the default rows")
            self.first_round(env, evidence_delta=[trace])
            rows[size // 2] = "  7,"
            fix = self.change(env, "table.json", table())
            env.reviewer.script = [{"decision": "changes_required", "findings": [finding("R1-F1")],
                                    "assessments": [("R1-F1", "fix_rejected")]}]
            self.assertEqual(ar.EXIT_OK, self.review(env, [fixed("R1-F1", fix)], evidence_delta=[])[0])
            # Count executed policy lines through foreground admission, independently of the runner's load.
            count = 0
            def count_line(frame, event, arg):
                nonlocal count
                if event == "line":
                    count += 1
                return count_line
            def select_module(frame, event, arg):
                return count_line if frame.f_globals.get("__name__") == RP.__name__ else None
            prior = sys.gettrace()
            try:
                sys.settrace(select_module)
                self.assert_new_trace_reviewed_once(env, trace)
            finally:
                sys.settrace(prior)
            work.append(count)
        self.assertLessEqual(work[-1], 5 * work[-2], f"policy line events at 32, 64 and 128 rows: {work}")

    def test_tied_flush_before_a_named_save_can_also_identify_the_cited_pair(self):
        self.intact_flush_pair(self.flush_order("abcd"), self.flush_order("adcb"), "handler.py:3-4", "handler.py:7-8")

    @staticmethod
    def flush_order(destinations):
        return ("def update():\n" + "".join(f"    save_{name}()\n    flush()\n" for name in destinations)
                + "    finish()\n")

    def intact_flush_pair(self, old, new, old_ref, new_ref, supported=False):
        env = self.make_env(extra_files={"handler.py": old})
        trace = item("source", old_ref, "the cited save flushes")
        if supported:
            trace["support"] = "caller.py:1"
        self.first_round(env, evidence_delta=[trace])
        fix = self.change(env, "handler.py", new)
        rejected = {"decision": "changes_required", "findings": [finding("R1-F1")],
                    "assessments": [("R1-F1", "fix_rejected")]}
        env.reviewer.script = [rejected]
        self.assertEqual(ar.EXIT_OK, self.review(env, [fixed("R1-F1", fix)], evidence_delta=[])[0])
        env.reviewer.script = [dict(rejected, assessments=[("R1-F1", "rebuttal_rejected")])]
        code, out = self.review(env, [rebutted("R1-F1")], evidence_delta=[
            dict(trace, reference=new_ref, finding_ids=["R1-F1"])])
        self.assertEqual(ar.EXIT_USAGE, code, out)
        self.assertEqual(2, len(env.reviewer.calls))

    def test_reviewed_interior_deletion_cannot_lend_novelty_to_a_trailing_comment(self):
        original = "def save(record):\n    validate(record)\n    audit(record)\n    persist(record)\n    return record\n# end of hook\n"
        env = self.make_env(extra_files={"hook.py": original})
        trace = item("source", "hook.py", "the hook saves the validated record")
        self.first_round(env, evidence_delta=[trace])
        fix = self.change(env, "hook.py", original.replace("    audit(record)\n", ""))
        rejected = {"decision": "changes_required", "findings": [finding("R1-F1")],
                    "assessments": [("R1-F1", "fix_rejected")]}
        env.reviewer.script = [rejected]
        code, out = self.review(env, [fixed("R1-F1", fix)], evidence_delta=[
            dict(trace, reference="hook.py:1-4", finding_ids=["R1-F1"])])
        self.assertEqual(ar.EXIT_OK, code, out)
        env.reviewer.script = [dict(rejected, assessments=[("R1-F1", "rebuttal_rejected")])]
        code, out = self.review(env, [rebutted("R1-F1")], evidence_delta=[dict(trace, finding_ids=["R1-F1"])])
        self.assertEqual(ar.EXIT_USAGE, code, out)
        self.assertEqual(2, len(env.reviewer.calls))

    def test_new_call_at_the_edge_of_a_previously_cited_sequence(self):
        before = "def run():\n    check()\n    reload()\n    return True\n"
        env = self.make_env(extra_files={"handler.py": before})
        trace = item("source", "handler.py:2-3", "when the lock is checked")
        self.first_round(env, evidence_delta=[trace])
        fix = self.change(env, "handler.py", before.replace("    return", "    check()\n    return"))
        env.reviewer.script = [{"decision": "changes_required", "findings": [finding("R1-F1")],
                                "assessments": [("R1-F1", "fix_rejected")]}]
        code, out = self.review(env, [fixed("R1-F1", fix)], evidence_delta=[])
        self.assertEqual(ar.EXIT_OK, code, out)
        self.assert_new_trace_reviewed_once(env, dict(trace, reference="handler.py:2-4"))

    def test_standalone_edits_must_coexist_in_the_execution_path_being_cited(self):
        for trailer, ref in (("", "handler.py"), ("other = 7\n", "handler.py:1-3")):
            with self.subTest(reference=ref):
                preview = "enabled = True\nif enabled:\n    preview(record)\n" + trailer
                disabled = preview.replace("True", "False").replace("preview(record)", "persist(record)")
                combined = disabled.replace("False", "True")
                env = self.make_env(extra_files={"handler.py": preview})
                trace = item("source", ref, "whether the handler persists the record")
                self.first_round(env, finding("R1-F1"), finding("R1-F2"), evidence_delta=[trace])
                for n, source in ((2, disabled), (3, combined)):
                    sibling = f"R{n-1}-F2"
                    fix = self.change(env, "handler.py", source)
                    delta = [dict(trace, finding_ids=[sibling])] if n == 2 else []
                    findings = [finding("R1-F1"), finding("R2-F2")] if n == 2 else [finding("R1-F1")]
                    env.reviewer.script = [{"decision": "changes_required", "findings": findings,
                                            "assessments": [("R1-F1", "rebuttal_rejected"), (sibling, "fix_verified")]}]
                    code, out = self.review(env, [rebutted("R1-F1"), fixed(sibling, fix)], evidence_delta=delta)
                    self.assertIn(code, (ar.EXIT_OK, ar.EXIT_BLOCKED), out)
                    if code == ar.EXIT_BLOCKED:
                        self.assertEqual(ar.EXIT_OK, self.cli(env, "resume", "--reason", "owner inspected the stop")[0])
                self.assert_new_trace_reviewed_once(env, trace)

    def test_reviewed_edit_cannot_lend_novelty_to_an_unchanged_comment(self):
        env = self.make_env(extra_files={"policy.toml": "retry_limit = 3\n# the retry limit\nother = 1\n"})
        trace = item("source", "policy.toml:1", "configured retry limit")
        self.first_round(env, evidence_delta=[trace])
        fix = self.change(env, "policy.toml", "retry_limit = 0\n# the retry limit\nother = 1\n")
        env.reviewer.script = [{"decision": "changes_required", "findings": [finding("R1-F1")],
                                "assessments": [("R1-F1", "fix_rejected")]}]
        code, out = self.review(env, [fixed("R1-F1", fix)], evidence_delta=[])
        self.assertEqual(ar.EXIT_OK, code, out)
        self.assert_new_trace_reviewed_once(env, trace)
        for ref in ("policy.toml:1-2", "policy.toml"):
            widened = dict(trace, reference=ref, finding_ids=["R1-F1"])
            env.reviewer.script = [{"decision": "changes_required", "findings": [finding("R1-F1")],
                                    "assessments": [("R1-F1", "rebuttal_rejected")]}]
            code, out = self.review(env, [rebutted("R1-F1")], evidence_delta=[widened],
                                    diagnoses=[dict(self.DIAGNOSIS, finding_id="R1-F1")])
            self.assertEqual(ar.EXIT_USAGE, code, out)
            self.assertIn("adds no new evidence", out["refused"])
            self.assertEqual(3, len(env.reviewer.calls))

    def test_standalone_stale_range_counts_once_in_both_report_fields(self):
        source = "retry_limit = 3\n# the retry limit\nother = 1\n"
        for in_disposition in (False, True):
            with self.subTest(in_disposition=in_disposition):
                env = self.make_env(extra_files={"policy.toml": source})
                self.first_round(env, finding("R1-F1"), finding("R1-F2"))
                for n in (2, 3, 4):
                    sibling = f"R{n-1}-F2"
                    fix = self.change(env, "policy.toml", source.replace("= 3", "= 0")) if n == 4 else self.change(env)
                    ref = "policy.toml:1" if n == 2 else "policy.toml:1-2"
                    delta = [] if in_disposition else [item("source", ref, "configured retry limit", ["R1-F1"])]
                    response = rebutted("R1-F1", ref if in_disposition else "see bound source")
                    env.reviewer.script = [{"decision": "changes_required", "findings": [
                        finding("R1-F1"), finding(f"R{n}-F2")], "assessments": [
                            ("R1-F1", "rebuttal_rejected"), (sibling, "fix_verified")]}]
                    code, out = self.review(env, [response, fixed(sibling, fix)], evidence_delta=delta)
                    self.assertIn(code, (ar.EXIT_OK, ar.EXIT_BLOCKED), out)
                    self.assertEqual(n, len(env.reviewer.calls))
                    if n == 3:
                        self.assertEqual([], self.state(env)["rounds"][-1]["policy_inputs"]["new_evidence"])
                    self.assertEqual(["R1-F1"] if n == 4 else [], self.cli(env, "status")[1]["repair_diagnoses_required"])
                    if code == ar.EXIT_BLOCKED and n < 4:
                        self.assertEqual(ar.EXIT_OK, self.cli(env, "resume", "--reason", "owner inspected the stop")[0])

    def test_owned_requirement_first_binding_to_a_second_finding_is_not_a_new_origin(self):
        env = self.make_env(plan_extra={"acceptance_ids": ["A1", "A2"]})
        self.first_round(env)
        proof = item("contract", "A1", "the owner requires retry on restart", ["R1-F1"])
        second = finding("R2-F1", reference="A2")
        env.reviewer.script = [{"decision": "changes_required", "findings": [second],
                                "assessments": [("R1-F1", "rebuttal_accepted")]}]
        code, out = self.review(env, [rebutted("R1-F1")], evidence_delta=[proof])
        self.assertEqual(ar.EXIT_OK, code, out)
        proof = dict(proof, finding_ids=["R2-F1"])
        env.reviewer.script = [{"decision": "changes_required", "findings": [second],
                                "assessments": [("R2-F1", "rebuttal_rejected")]}]
        code, out = self.review(env, [rebutted("R2-F1")], evidence_delta=[proof])
        self.assertEqual(ar.EXIT_BLOCKED, code, out)
        self.assertEqual(3, len(env.reviewer.calls))
        self.assertEqual([], self.state(env)["rounds"][-1]["policy_inputs"]["new_evidence"])
        result = ar.read_json(env.dir / "rounds" / "r03" / "result-1.json")
        result["findings"].append(finding("R3-F1", origin="new_evidence", reference="A2, evidence:contract:A1"))
        check, verdict = self.check(env, result, "--round", "3")
        self.assertEqual(ar.EXIT_BLOCKED, check, verdict)
        self.assertTrue(any("not new evidence" in reason for reason in verdict["reasons"]))
        self.assertEqual(ar.EXIT_OK, self.cli(env, "resume", "--reason", "owner inspected the stop")[0])
        self.assertEqual(ar.EXIT_USAGE, self.review(env, [rebutted("R2-F1")], evidence_delta=[proof])[0])
        self.assertEqual(3, len(env.reviewer.calls))

    def test_requirement_with_mixed_bindings_only_covers_its_new_finding(self):
        env = self.make_env(plan_extra={"acceptance_ids": ["A1"]})
        fids = ["R1-F1", "R1-F2"]
        self.first_round(env, *(finding(fid) for fid in fids))
        self.change(env)
        responses = [rebutted(fid) for fid in fids]
        proof = item("contract", "A1", "the required restart behavior", [fids[0]])
        env.reviewer.script = [{"decision": "changes_required", "findings": [finding(fid) for fid in fids],
                                "assessments": [(fid, "rebuttal_rejected") for fid in fids]}]
        code, out = self.review(env, responses, evidence_delta=[proof])
        self.assertEqual(ar.EXIT_OK, code, out)
        both = dict(proof, finding_ids=fids)
        code, out = self.review(env, responses, evidence_delta=[both])
        self.assertEqual(ar.EXIT_USAGE, code, out)
        self.assertIn("adds no new evidence for: R1-F1", out["refused"])
        self.assertEqual(2, len(env.reviewer.calls))
        env.reviewer.script = [{"decision": "ready_for_owner_review",
                                "assessments": [(fid, "rebuttal_accepted") for fid in fids]}]
        separate = item("source", "caller.py:1", "the caller enforces the requirement", [fids[0]])
        code, out = self.review(env, responses, evidence_delta=[both, separate])
        self.assertEqual(ar.EXIT_OK, code, out)
        self.assertEqual(3, len(env.reviewer.calls))
        self.assertEqual(["source:caller.py:1"], self.state(env)["rounds"][-1]["policy_inputs"]["new_evidence"])

    def test_same_checkpoint_exit_condition_groups_changing_ids(self):
        env = self.make_env()
        self.repeat(env, lambda fid, prev: finding(fid, reference="exit:2"))
        self.assertEqual(["R1-F1"], self.cli(env, "status")[1]["repair_diagnoses_required"])
        self.diagnosed(env, "R3-F1")

    def test_reordered_calls_count_as_a_distinct_source_rebuttal(self):
        env = self.make_env(extra_files={"helper.py": "check_lock()\nreload()\n"})
        self.first_round(env, finding("R1-F1"), finding("R1-F2"))
        for number in (2, 3):
            sibling = f"R{number - 1}-F2"
            fix = self.change(env) if number == 2 else self.change(env, "helper.py", "reload()\ncheck_lock()\n")
            trace = item("source", "helper.py:1-2", "inspect where the helper checks the lock", ["R1-F1"])
            env.reviewer.script = [{"decision": "changes_required", "findings": [
                finding("R1-F1"), finding(f"R{number}-F2")], "assessments": [
                    ("R1-F1", "rebuttal_rejected"), (sibling, "fix_verified")]}]
            code, out = self.review(env, [rebutted("R1-F1"), fixed(sibling, fix)], evidence_delta=[trace])
            self.assertIn(code, (ar.EXIT_OK, ar.EXIT_BLOCKED), out)
            self.assertEqual(["R1-F1"] if number == 3 else [], self.cli(env, "status")[1]["repair_diagnoses_required"])

    def test_a_rebuttal_diagnosis_can_rest_on_decisive_source_evidence(self):
        env = self.make_env()
        self.first_round(env)
        for n in (2, 3):  # each rejected rebuttal on the unchanged candidate meets the existing no-progress stop
            env.reviewer.script.append({"decision": "changes_required", "findings": [finding("R1-F1")],
                                        "assessments": [("R1-F1", "rebuttal_rejected")]})
            code, out = self.review(env, [rebutted("R1-F1")], evidence_delta=[
                item("source", {2: "lib.py:1", 3: "README.md:1"}[n], f"rebuttal attempt {n}", ["R1-F1"])])
            self.assertEqual(ar.EXIT_BLOCKED, code, out)
            self.assertIn("no progress", out["reason"])
            self.assertEqual(ar.EXIT_OK, self.cli(env, "resume", "--reason", "owner reviewed the stop")[0])
        env.reviewer.script.append({"decision": "ready_for_owner_review",
                                    "assessments": [("R1-F1", "rebuttal_accepted")]})
        decisive = item("source", "caller.py:1", "the only import site already validates VALUE", ["R1-F1"])
        code, out = self.review(env, [rebutted("R1-F1")], evidence_delta=[decisive])
        self.assertEqual(ar.EXIT_USAGE, code, out)
        self.assertIn("repair_diagnoses must contain one entry for each required finding: R1-F1", out["refused"])
        code, out = self.review(env, [rebutted("R1-F1")], evidence_delta=[decisive],
                                diagnoses=[{"finding_id": "R1-F1", **self.DIAGNOSIS,
                                            "new_evidence": "caller.py line 1 is the only import site"}])
        self.assertEqual(ar.EXIT_OK, code, out)  # no code change or manufactured failing test was required
        self.assertEqual("finalize", self.state(env)["phase"])


class SharedValidatorTests(ConvergenceFixture, unittest.TestCase):
    """A14, A15: one validator for controller rounds and direct CLI reviews; preserved obligations."""

    def test_a15_both_routes_judge_the_same_files_alike(self):
        env = self.make_env()
        self.first_round(env)
        fix = self.change(env, "lib.py", "VALUE = 2\n")
        v = [("R1-F1", "fix_verified")]
        regression = finding("R2-F1", kind="regression", reference="file:lib.py", origin="repair_regression")
        misattributed = json.loads(json.dumps(regression))
        misattributed["basis"]["reference"] = "file:caller.py"
        variants = [("changes_required", [finding("R2-F1", category="optional_polish", blocks=True)], v),
                    ("changes_required", [finding("R2-F1", origin="new_evidence")], v),
                    ("changes_required", [], v),
                    ("ready_for_owner_review", [], []),
                    ("ready_for_owner_review", [finding("R2-F1")], v),
                    ("ready_for_owner_review", [follow_up("R1-F1", category="defect")], [("R1-F1", "fix_rejected")]),
                    ("changes_required", [finding("R2-F1", related_to=["R9-F9"])], v),
                    ("changes_required", [misattributed], v),
                    ("changes_required", [finding("R2-F1", origin="first_review")], v),
                    ("changes_required", [finding("R1-F1")], [("R1-F1", "fix_rejected")]),
                    ("changes_required", [regression], v),
                    ("ready_for_owner_review", [follow_up("R2-F1")], v)]
        # the controller route: the first ten files are real reviewer attempts of round 2 (three per command; the
        # owner's resume grants a new attempt budget); the tenth is a valid verdict and ends the round
        env.reviewer.script = [{"decision": d, "findings": f, "assessments": a} for d, f, a in variants[:10]]
        code, out = self.review(env, [fixed("R1-F1", fix)])
        self.assertEqual(ar.EXIT_BLOCKED, code, out)
        for _ in range(3):
            self.cli(env, "resume", "--reason", "owner grants another attempt budget")
        rnd = self.state(env)["rounds"][-1]
        attempts = (rnd.get("earlier_attempts") or []) + rnd["attempts"]
        self.assertEqual(("accepted", 10), (rnd["status"], len(attempts)))
        verdicts = self.direct_verdicts(env, attempts)
        empty = self.check(env, "", "--round", "2")[1]
        self.assertEqual(["no final structured message"], empty["reasons"])
        for decision, findings, assessments in variants[10:]:
            env = self.make_env()
            self.first_round(env)
            fix = self.change(env, "lib.py", "VALUE = 2\n")
            env.reviewer.script = [{"decision": decision, "findings": findings, "assessments": assessments}]
            code, out = self.review(env, [fixed("R1-F1", fix)])
            self.assertEqual(ar.EXIT_OK, code, out)
            self.assertEqual(2, len(env.reviewer.calls))
            verdicts.extend(self.direct_verdicts(env, self.attempts(env)))
        self.assertEqual([False] * 9 + [True] * 3, verdicts)

    def direct_verdicts(self, env, attempts):
        code, ctx = self.cli(env, "check-review", "--round", "2")  # the round's frozen context, for a direct review
        self.assertEqual(ar.EXIT_OK, code, ctx)
        context = env.root / "context.json"
        context.write_text(json.dumps(ctx), encoding="utf-8")
        verdicts = []
        for attempt in attempts:
            path = env.dir / "rounds/r02" / f"result-{attempt['n']}.json"
            by_round = self.cli(env, "check-review", "--round", "2", "--result", str(path))[1]
            by_context = run_cli(env, ["check-review", "--context", str(context), "--result", str(path)])[1]
            self.assertEqual(by_round, by_context)
            self.assertEqual((attempt["ok"], attempt.get("reasons") or []), (by_round["valid"], by_round["reasons"]))
            verdicts.append(by_round["valid"])
        return verdicts

    def test_a15_a_direct_review_outside_any_enrollment(self):
        env = self.make_env()
        base = git(env.work, "rev-parse", "master")
        head = git(env.work, "rev-parse", "HEAD")
        ledger = env.root / "ledger.json"
        ledger.write_text(json.dumps({"R1-F1": {
            "status": "open", "blocks_readiness": True, "category": "defect", "first_round": 1,
            "correctness_obligation": True, "finding": finding("R1-F1"),
            "dispositions": [{"round": 1, "disposition": "fixed", "finding_id": "R1-F1", "commits": [head],
                              "evidence": "repair"}]}}), encoding="utf-8")
        common = ["check-review", "--build-context", "--repo", str(env.work), "--base", base, "--head", head,
                  "--previous-head", base, "--ledger", str(ledger), "--exit-conditions", "2"]
        code, ctx = run_cli(env, common)
        self.assertEqual(ar.EXIT_OK, code, ctx)
        self.assertEqual((["feature.txt"], ["R1-F1"], 2),
                         (ctx["changed_files"], ctx["pending_findings"], ctx["request"]["round"]))
        request = {"request_id": "direct-review", "round": 2, "checkpoint_id": "final", "checkpoint_type": "final",
                   "H": head}
        path = env.root / "direct.json"
        path.write_text(json.dumps(review_result(request, "ready_for_owner_review", [], [("R1-F1", "fix_verified")])),
                        encoding="utf-8")
        code, out = run_cli(env, common + ["--result", str(path)])
        self.assertEqual((ar.EXIT_OK, True), (code, out["valid"]), out)
        code, out = run_cli(env, common + ["--qualification-due", "full", "--result", str(path)])
        self.assertEqual(ar.EXIT_BLOCKED, code, out)
        self.assertTrue(any("must be review_passed_qualification_pending" in r for r in out["reasons"]))
        partial = env.root / "partial.json"
        partial.write_text(json.dumps({"request": ctx["request"]}), encoding="utf-8")
        code, out = run_cli(env, ["check-review", "--context", str(partial), "--result", str(path)])
        self.assertEqual(ar.EXIT_USAGE, code, out)
        self.assertIn("the context lacks ledger", out["refused"])
        partial.write_text(json.dumps(dict(ctx, ledger={})), encoding="utf-8")
        code, out = run_cli(env, ["check-review", "--context", str(partial), "--result", str(path)])
        self.assertEqual(ar.EXIT_USAGE, code, out)
        self.assertIn("have no ledger entry", out["refused"])
        incomplete = {"R1-F1": {"status": "open", "blocks_readiness": False}}
        partial.write_text(json.dumps(dict(ctx, ledger=incomplete)), encoding="utf-8")
        code, out = run_cli(env, ["check-review", "--context", str(partial), "--result", str(path)])
        self.assertEqual(ar.EXIT_USAGE, code, out)
        self.assertIn("needs its status, category and blocks_readiness", out["refused"])
        common.remove("--ledger")
        common.remove(str(ledger))
        code, out = run_cli(env, common)
        self.assertEqual(ar.EXIT_USAGE, code, out)
        self.assertIn("needs the prior findings --ledger", out["refused"])
        ledger.write_text("{}", encoding="utf-8")
        code, out = run_cli(env, common + ["--ledger", str(ledger)])
        self.assertEqual((ar.EXIT_OK, []), (code, out["pending_findings"]))

    def test_direct_context_excludes_transcript_only_changes(self):
        env = self.make_env()
        self.first_round(env)
        previous = git(env.work, "rev-parse", "HEAD")
        code, out = self.cli(env, "archive")
        self.assertEqual(ar.EXIT_OK, code, out)
        head = git(env.work, "rev-parse", "HEAD")
        record = git(env.work, "diff", "--name-only", previous, head).splitlines()[0]
        wrong = finding("R2-F1", kind="regression", origin="repair_regression", reference=f"file:{record}")
        env.reviewer.script = [{"decision": "changes_required", "findings": [wrong],
                                "assessments": [("R1-F1", "rebuttal_accepted")]},
                               {"decision": "ready_for_owner_review", "assessments": [("R1-F1", "rebuttal_accepted")]}]
        code, out = self.review(env, [rebutted("R1-F1")], evidence_delta=[
            item("source", "caller.py:2", "caller prints the incremented value", ["R1-F1"])])
        self.assertEqual(ar.EXIT_OK, code, out)
        ctx = self.cli(env, "check-review", "--round", "2")[1]
        ledger = env.root / "ledger.json"
        ledger.write_text(json.dumps(ctx["ledger"]), encoding="utf-8")
        args = ["check-review", "--build-context", "--repo", str(env.work), "--base", "master", "--head", head,
                "--previous-head", previous, "--ledger", str(ledger), "--request-id", ctx["request"]["request_id"]]
        code, direct = run_cli(env, args)
        self.assertEqual(ar.EXIT_OK, code, direct)
        self.assertEqual([], direct["repair_files"])
        self.assertEqual(ctx["repair_files"], direct["repair_files"])
        code, out = run_cli(env, args + ["--result", str(env.dir / "rounds/r02/result-1.json")])
        self.assertEqual(ar.EXIT_BLOCKED, code, out)
        self.assertEqual(self.attempts(env)[0]["reasons"], out["reasons"])

    def test_a14_a_legacy_obligation_without_a_basis_still_blocks_readiness(self):
        legacy = {"R1-F1": {"status": "open", "category": "defect", "blocks_readiness": False, "first_round": 1}}
        result = review_result(REQUEST, "ready_for_owner_review")
        self.assertIn("ready_for_owner_review with actionable correctness findings lacking an accepted "
                      "disposition: R1-F1", RP.semantic_problems(result, full_context(ledger=legacy)))

    def test_a14_a_pending_restoration_still_stops_before_review(self):
        env = self.make_env()
        data = report(env, "final", restoration="pending")
        path = env.root / "pending.json"
        path.write_text(json.dumps(data), encoding="utf-8")
        code, out = self.cli(env, "review", "--report", str(path))
        self.assertEqual(ar.EXIT_PAUSED, code, out)
        self.assertEqual([], env.reviewer.calls)

    def test_the_first_review_brief_asks_for_the_scope_record(self):
        env = self.make_env()
        self.first_round(env)
        prompt = env.reviewer.calls[0]["prompt"]
        self.assertIn("Name the adjacent paths you inspected in `summary.scope_reviewed`", prompt)
        self.assertIn("`evidence_assessment.limitations`", prompt)
        self.assertIn("always `first_review` in a first review", prompt)


if __name__ == "__main__":
    unittest.main()
