"""Behavior tests: review scope (acceptance R1, protocol section 6).

Real temporary Git repositories, controller state, locks, gate receipts and publication ledger, driven through the
ordinary report admission and verdict path. Only the Codex reviewer and GitHub are simulated (test_agent_review's
labeled FakeReviewer/FakeGitHub); every reviewer response below is a SIMULATED result, not a model exchange.
"""
import argparse
import os
import sys
import unittest

_HERE = os.path.dirname(os.path.abspath(__file__))
if _HERE not in sys.path:
    sys.path.insert(0, _HERE)
import test_agent_review as t  # noqa: E402  (shared fixtures; its own tests run from their own module)

ar = t.ar
GATE = {"required_gates": ["unit"], "gates": {"unit": {"argv": [sys.executable, "-c", "print('disposable gate')"]}}}


def basis(kind, reference, evidence="simulated observation at the candidate"):
    return {"kind": kind, "reference": reference, "evidence": evidence}


class SprintChildScopeTests(unittest.TestCase):
    """A sprint child assigned A1/A2: only its own IDs, a standing rule or a regression can block."""

    def setUp(self):
        self.env = env = t.Env(auto_enroll=False, cfg_overrides=dict(GATE),
                               extra_files={"caller.py": "import feature  # unchanged caller\n"})
        self.addCleanup(env.cleanup)
        contracts = env.root / "contracts.json"
        (env.root / "child.md").write_text("# Child\nA1: export works. A2: the save/load observation is recorded.\n",
                                           encoding="utf-8")
        ar.atomic_write_json(contracts, {"parent": env.mission.name, "children": [
            {"id": "a", "branch": env.branch, "contract": "child.md", "acceptance_ids": ["A1", "A2"]}]})
        ar.create_foreground_sprint(argparse.Namespace(
            id="scope-sprint", project=env.args().project, repo=str(env.work), contracts=str(contracts), hours=12,
            prior_active_seconds=0), env.wf)
        env.dir, _ = ar.enroll(env.args(plan="single", mission=None, sprint="scope-sprint", chunk="a"),
                               github=env.gh, root=env.wf, developer=env.developer)
        self.ctl = env.controller()
        self.assertTrue(self.ctl.run_gate("unit")["passed"])

    def child_report(self, dispositions=()):
        return {**t.report(self.env, "final", dispositions), "self_review": "Checked the complete child diff.",
                "criterion_evidence": {"A1": "feature.txt at the candidate", "A2": "unit gate receipt"}}

    def submit(self, data):
        self.assertIsNone(self.ctl.admit_report(data, "simulated foreground submission"))
        return self.ctl.review_round()

    def test_blocking_polish_on_an_unassigned_id_is_an_invalid_verdict(self):
        env = self.env
        polish = t.finding("R1-F1", category="optional_polish", acceptance_ids=["UNASSIGNED-999"],
                           basis=basis("acceptance_criterion", "UNASSIGNED-999", "the reviewer prefers shorter names"))
        env.reviewer.script = [{"decision": "changes_required", "findings": [polish]}] * 3
        path = env.root / "report.json"
        ar.atomic_write_json(path, self.child_report())
        code, out = t.run_cli(env, ["review", "--enrollment", self.ctl.state["enrollment_id"], "--report", str(path)])
        self.assertEqual(ar.EXIT_BLOCKED, code, out)
        reason = env.controller().state["status_reason"]
        self.assertIn("no valid review after 3 attempts", reason)
        self.assertIn("optional polish cannot block readiness", reason)
        self.assertEqual(3, len(env.reviewer.calls))  # bounded: the attempt limit, never a fourth reviewer call
        state = env.controller().state
        self.assertEqual({}, state.get("findings") or {})  # nothing reached the ledger or the developer
        self.assertFalse([r for r in state["rounds"] if r.get("status") == "accepted"])
        self.assertNotEqual("findings", state.get("develop_context"))
        self.assertEqual("BLOCKED", state["status"])
        self.assertIsNone(env.controller().status()["readiness"]["substantive_review"])
        # each retry is told why its predecessor was not admitted
        self.assertNotIn("rejected the previous attempt", env.reviewer.calls[0]["prompt"])
        self.assertIn("UNASSIGNED-999", env.reviewer.calls[1]["prompt"].split("rejected the previous attempt")[1])

    def test_retry_converges_when_the_polish_becomes_a_follow_up(self):
        env = self.env
        blocking = t.finding("R1-F1", category="optional_polish", acceptance_ids=["A1"],
                             basis=basis("acceptance_criterion", "A1"))
        follow_up = t.finding("R1-F1", blocks=False, category="optional_polish", acceptance_ids=["UNASSIGNED-999"],
                              basis=basis("follow_up", "naming preference"))
        contradictory = t.finding("R1-F2", basis=basis("follow_up", "pre-existing defect in another module"))
        env.reviewer.script = [{"decision": "changes_required", "findings": [blocking]},
                               {"decision": "changes_required", "findings": [contradictory]},
                               {"decision": "ready_for_owner_review", "findings": [follow_up]}]
        self.assertEqual("ready_for_owner_review", self.submit(self.child_report()))
        self.assertEqual(3, len(env.reviewer.calls))
        self.assertIn("a follow_up cannot block readiness", env.reviewer.calls[2]["prompt"])
        entry = env.controller().state["findings"]["R1-F1"]
        self.assertFalse(entry["blocks_readiness"])
        body = env.gh.comments(7)[-1]["body"]
        self.assertIn("#### Follow-up (does not block readiness)", body)
        self.assertNotIn("#### Findings that block readiness", body)

    def test_regression_in_unchanged_caller_and_missing_required_observation_block(self):
        env = self.env
        env.reviewer.script = [{"decision": "changes_required", "findings": [
            t.finding("R1-F1", acceptance_ids=["A1"], basis=basis("acceptance_criterion", "A1"))]}]
        self.assertEqual("changes_required", self.submit(self.child_report()))
        fix = env.commit("feature.txt", "v2\n", "repair A1")
        env.push()
        self.assertTrue(self.ctl.run_gate("unit")["passed"])
        regression = {**t.finding("R2-F1", basis=basis("regression", "caller.py imports the renamed feature",
                                                        "caller.py fails to import after the repair")),
                      "location": {"file": "caller.py", "line": 1}}
        observation = t.finding("R2-F2", category="evidence_gap", acceptance_ids=["A2"],
                                basis=basis("acceptance_criterion", "A2", "no save/load receipt at the candidate"))
        env.reviewer.script = [{"decision": "changes_required", "findings": [regression, observation],
                                "assessments": [("R1-F1", "fix_verified")]}]
        self.assertEqual("changes_required", self.submit(self.child_report([t.fixed("R1-F1", fix)])))
        self.assertEqual(2, len(env.reviewer.calls))  # both admitted on the first attempt
        ledger = env.controller().state["findings"]
        self.assertEqual("resolved", ledger["R1-F1"]["status"])
        for fid, kind in (("R2-F1", "regression"), ("R2-F2", "acceptance_criterion")):
            self.assertTrue(ledger[fid]["blocks_readiness"])
            self.assertEqual(kind, ledger[fid]["finding"]["scope_basis"]["kind"])
        body = env.gh.comments(7)[-1]["body"]
        self.assertIn("#### Findings that block readiness", body)
        self.assertIn("Scope basis: `regression` — caller.py imports the renamed feature", body)


class ProseMissionScopeTests(unittest.TestCase):
    """A prose mission: a blocker quotes its governing passage or a standing repository rule."""

    MISSION = ("# Fixture mission\n\nThe exporter **must** write a checksum line\nafter every record, "
               "including the last one.\n")
    RULE = "Never weaken a safeguard to make a test pass.\n"

    def setUp(self):
        self.env = env = t.Env(mission_text=self.MISSION, cfg_overrides={"instructions": ["RULES.md"]},
                               extra_files={"RULES.md": self.RULE})
        self.addCleanup(env.cleanup)

    def submit(self, ctl, checkpoint="phase-1", dispositions=()):
        self.assertIsNone(ctl.accept_report(t.report(self.env, checkpoint, dispositions)))
        ctl.transition("review", "test submit")
        return ctl.review_round()

    def test_quoted_passages_must_come_from_the_task_and_the_standing_rules(self):
        env = self.env
        env.commit("RULES.md", self.RULE + "Every exporter prints a banner before the first record.\n",
                   "the candidate adds a rule")
        env.push()
        invented = t.finding("R1-F1", basis=basis("mission_passage", "The exporter must compress every record"))
        added_rule = t.finding("R1-F1", basis=basis("repository_rule",
                                                    "Every exporter prints a banner before the first record."))
        unknown_id = t.finding("R1-F1", acceptance_ids=["EX9"], basis=basis("acceptance_criterion", "EX9"))
        passage = t.finding("R1-F1", basis=basis(
            "mission_passage", "“the exporter must write a checksum line after every record, ... the last one”"))
        rule = t.finding("R1-F2", basis=basis("repository_rule", "never weaken a SAFEGUARD to make a test pass"))
        env.reviewer.script = [{"decision": "changes_required", "findings": [invented]},
                               {"decision": "changes_required", "findings": [added_rule, unknown_id]},
                               {"decision": "changes_required", "findings": [passage, rule]}]
        self.assertEqual("changes_required", self.submit(env.controller()))
        self.assertEqual(3, len(env.reviewer.calls))
        self.assertIn("must quote the governing passage", env.reviewer.calls[1]["prompt"])
        retry = env.reviewer.calls[2]["prompt"]
        self.assertIn("as of the merge base", retry)
        ledger = env.controller().state["findings"]
        self.assertEqual({"R1-F1", "R1-F2"}, set(ledger))
        self.assertTrue(all(e["blocks_readiness"] for e in ledger.values()))

    def test_restated_established_blocker_keeps_its_stable_id(self):
        env = self.env
        ctl = env.controller()
        env.reviewer.script = [{"decision": "changes_required", "findings": [t.finding("R1-F1", basis=basis(
            "mission_passage", "write a checksum line after every record"))]}]
        self.assertEqual("changes_required", self.submit(ctl))
        attempt = env.commit("feature.txt", "v2\n", "an attempted repair")
        env.push()
        # the next round restates it (still open) under its stable ID; it is not re-litigated as a new blocker
        restated = t.finding("R1-F1", basis=basis("mission_passage", "a paraphrase the mission does not contain"))
        env.reviewer.script = [{"decision": "changes_required", "findings": [restated],
                                "assessments": [("R1-F1", "fix_rejected")]}]
        self.assertEqual("changes_required", self.submit(ctl, dispositions=[t.fixed("R1-F1", attempt)]))
        self.assertEqual(2, len(env.reviewer.calls))
        self.assertEqual(2, env.controller().state["findings"]["R1-F1"]["last_round"])


    def test_legacy_blocking_polish_can_only_be_released_as_a_follow_up(self):
        env = self.env
        ctl = env.controller()
        env.reviewer.script = [{"decision": "changes_required", "findings": [
            t.finding("R1-F1", basis=basis("mission_passage", "write a checksum line after every record")),
            t.finding("R1-F2", basis=basis("mission_passage", "including the last one"))]}]
        self.assertEqual("changes_required", self.submit(ctl))
        ctl = env.controller()  # SIMULATED legacy ledger: an earlier workflow version recorded R1-F1 as blocking polish
        ctl.state["findings"]["R1-F1"]["category"] = "optional_polish"
        ctl.save()
        env.commit("feature.txt", "v2\n", "clarify the exporter")
        env.push()
        rebut = [{"finding_id": fid, "disposition": "rebutted", "commits": [], "evidence": "naming preference only"}
                 for fid in ("R1-F1", "R1-F2")]
        released = t.finding("R1-F1", blocks=False, category="optional_polish",
                             basis=basis("follow_up", "naming preference"))
        relabeled = t.finding("R1-F2", blocks=False, category="optional_polish",
                              basis=basis("follow_up", "a real blocker relabeled"))
        kept = t.finding("R1-F2", basis=basis("mission_passage", "including the last one"))
        assessments = [("R1-F1", "rebuttal_rejected"), ("R1-F2", "rebuttal_rejected")]
        env.reviewer.script = [{"decision": "changes_required", "findings": [released, relabeled],
                                "assessments": assessments},
                               {"decision": "changes_required", "findings": [released, kept],
                                "assessments": assessments}]
        self.assertEqual("changes_required", self.submit(ctl, dispositions=rebut))
        self.assertIn("R1-F2: an open blocking finding cannot be restated", env.reviewer.calls[2]["prompt"])
        ledger = env.controller().state["findings"]
        self.assertFalse(ledger["R1-F1"]["blocks_readiness"])  # polish released; the real blocker kept
        self.assertTrue(ledger["R1-F2"]["blocks_readiness"])


class QuotationMatchingTests(unittest.TestCase):
    def test_matching_ignores_markup_case_and_wrapping_but_not_content(self):
        source = ["Keep the **CLI** thin.\nPrefer the existing `Python` standard library."]
        self.assertTrue(ar.verdict_scope.quotes_from("keep the CLI thin. prefer the existing python", source))
        self.assertTrue(ar.verdict_scope.quotes_from("Keep the CLI thin ... standard library", source))
        self.assertFalse(ar.verdict_scope.quotes_from("CLI", source))  # too short to be a governing passage
        self.assertFalse(ar.verdict_scope.quotes_from("Keep the CLI thick. Prefer the existing", source))


if __name__ == "__main__":
    unittest.main()
