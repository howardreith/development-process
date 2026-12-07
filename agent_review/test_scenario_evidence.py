"""Behavior tests: required scenarios bound to controller-run gate receipts (acceptance E1, E2).

Real temporary Git repositories, a real runner script executed by the controller's gate helper, real receipts, logs,
state, locks and publication ledger. Only the Codex reviewer and GitHub are simulated (test_agent_review's labeled
FakeReviewer/FakeGitHub). The audit case: the smoke gate passes while the mission requires save/load.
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

# A runner in the style of a game or application smoke command: one entry point, a scenario filter, and output lines
# naming what it exercised. It reads the candidate's files, so its result depends on the source under test.
RUNNER = """import pathlib, sys
root = pathlib.Path(__file__).resolve().parent
print("smoke: boot ok")
args = sys.argv[1:]
if args[:2] == ["--scenario", "save_load"]:
    if (root / "skip-save-load").exists():
        print("save/load: SKIPPED (no save slot fixture)")
        sys.exit(0)
    if "fixed" not in (root / "feature.txt").read_text():
        print("save/load round trip: FAIL (loaded state differs)")
        sys.exit(1)
    print("save/load round trip: ok")
"""
SMOKE = {"argv": [sys.executable, "{repo_root}/runner.py"], "extra_args_pattern": "--scenario [a-z_]+",
         "timeout_minutes": 5}
SAVE_LOAD = {"id": "save-load", "gate": "smoke", "args": ["--scenario", "save_load"],
             "observations": ["^save/load round trip: ok$"], "acceptance_ids": ["E1"]}
BOOT = {"id": "boot", "gate": "smoke", "args": ["--scenario", "save_load"], "observations": ["^smoke: boot ok$"]}


def plan(*scenarios):
    return {"schema_version": "agent-review.plan.v1", "mission_id": "fixture", "title": "Fixture mission",
            "checkpoints": [{"id": "final", "type": "final", "scope": "save and load a game",
                             "exit_conditions": ["the save/load scenario passes"],
                             **({"required_scenarios": list(scenarios)} if scenarios else {})}]}


class ScenarioAdmissionTests(unittest.TestCase):
    def make(self, *scenarios, gates=None):
        env = t.Env(plan=plan(*scenarios), cfg_overrides={"gates": gates or {"smoke": SMOKE}},
                    extra_files={"runner.py": RUNNER})
        self.addCleanup(env.cleanup)
        return env

    def review(self, env):
        path = env.root / "report.json"
        ar.atomic_write_json(path, t.report(env, "final"))
        return t.run_cli(env, ["review", "--enrollment", env.controller().state["enrollment_id"], "--report",
                               str(path)])

    def test_unrelated_smoke_is_refused_for_save_load_with_zero_reviewer_calls(self):
        env = self.make(SAVE_LOAD)
        ctl = env.controller()
        self.assertTrue(ctl.run_gate("smoke")["passed"])  # the audit case: smoke passes, save/load never ran
        error = ctl.accept_report(t.report(env, "final"))
        self.assertIn("scenario save-load", error)
        self.assertIn("no controller-run receipt of `smoke --scenario save_load`", error)
        code, out = self.review(env)
        self.assertEqual(ar.EXIT_USAGE, code, out)
        self.assertEqual(0, len(env.reviewer.calls))
        self.assertFalse(env.controller().state["rounds"])

    def test_failed_skipped_and_stale_scenarios_stay_ineligible(self):
        env = self.make(SAVE_LOAD)
        ctl = env.controller()
        self.assertFalse(ctl.run_gate("smoke", ["--scenario", "save_load"])["passed"])  # the behavior is broken
        self.assertIn("is not valid evidence: did not pass", ctl.accept_report(t.report(env, "final")))
        env.commit("feature.txt", "fixed\n", "repair save/load")
        env.commit("skip-save-load", "x\n", "a fixture that makes the runner skip the scenario")
        env.push()
        self.assertTrue(ctl.run_gate("smoke", ["--scenario", "save_load"])["passed"])  # exit 0, but skipped
        self.assertIn("does not show '^save/load round trip: ok$'", ctl.accept_report(t.report(env, "final")))
        t.git(env.work, "rm", "--quiet", "skip-save-load")
        t.git(env.work, "commit", "--quiet", "-m", "drop the skip fixture")
        env.push()
        self.assertTrue(ctl.run_gate("smoke", ["--scenario", "save_load"])["passed"])
        self.assertIsNone(ctl.accept_report(t.report(env, "final")))
        env.commit("feature.txt", "fixed again\n", "a later change")  # the passing run is now for an older commit
        env.push()
        self.assertIn("no controller-run receipt", ctl.accept_report(t.report(env, "final")))
        self.assertEqual(0, len(env.reviewer.calls))

    def test_replaced_gate_definition_makes_the_receipt_stale(self):
        env = self.make(SAVE_LOAD)
        ctl = env.controller()
        env.commit("feature.txt", "fixed\n", "repair save/load")
        env.push()
        self.assertTrue(ctl.run_gate("smoke", ["--scenario", "save_load"])["passed"])
        self.assertIsNone(ctl.accept_report(t.report(env, "final")))
        # SIMULATED activation of a project config whose smoke gate has a new definition (argument policy)
        ctl.state["project"]["gates"]["smoke"]["extra_args_pattern"] = "--scenario [a-z_]+( --fast)?"
        ctl.save()
        ctl = env.controller()
        self.assertIn("no controller-run receipt", ctl.accept_report(t.report(env, "final")))

    def test_valid_scenario_admits_review_and_one_run_serves_several_claims(self):
        env = self.make(SAVE_LOAD, BOOT)
        env.commit("feature.txt", "fixed\n", "repair save/load")
        env.push()
        ctl = env.controller()
        receipt = ctl.run_gate("smoke", ["--scenario", "save_load"])
        self.assertTrue(receipt["passed"])
        env.reviewer.script = [{"decision": "ready_for_owner_review"}]
        code, out = self.review(env)
        self.assertEqual(0, code, out)
        self.assertEqual(1, len(env.reviewer.calls))
        refs = env.reviewer.calls[0]["request"]["required_scenarios"]
        self.assertEqual(["save-load", "boot"], [r["scenario"] for r in refs])
        self.assertEqual(1, len({r["receipt"] for r in refs}))  # one run, two claims
        lines = (env.controller().dir / "evidence" / receipt["log"]).read_text(encoding="utf-8").splitlines()
        self.assertEqual("save/load round trip: ok", lines[refs[0]["observations"][0]["line"] - 1])
        self.assertIn("evidence/" + refs[0]["receipt"], env.reviewer.calls[0]["inbox"])
        request = next(c["body"] for c in env.gh.comments(7) if "review request" in c["body"])
        self.assertIn("**Required scenarios (controller-run receipts on this candidate)**", request)
        self.assertIn(f"`save-load` — `smoke --scenario save_load`, receipt `{refs[0]['receipt']}`", request)

    def test_evidence_altered_during_review_is_not_accepted_and_the_round_is_replayable(self):
        env = self.make(SAVE_LOAD)
        env.commit("feature.txt", "fixed\n", "repair save/load")
        env.push()
        ctl = env.controller()
        receipt = ctl.run_gate("smoke", ["--scenario", "save_load"])
        log = ctl.dir / "evidence" / receipt["log"]

        def tamper():
            log.write_text("save/load round trip: ok\nedited after the run\n", encoding="utf-8")
        env.reviewer.during_run = tamper
        env.reviewer.script = [{"decision": "ready_for_owner_review"}]
        code, out = self.review(env)
        self.assertEqual(ar.EXIT_PAUSED, code, out)
        state = env.controller().state
        self.assertIn("scenario save-load", state["status_reason"])
        self.assertEqual("invalidated", state["rounds"][0]["status"])
        self.assertEqual("save-load", state["rounds"][0]["scenarios"][0]["scenario"])  # the binding is persisted

    def test_a_project_without_scenarios_keeps_its_unconstrained_gate(self):
        env = t.Env(plan=plan(), cfg_overrides={"gates": {"smoke": SMOKE}, "required_gates": ["smoke"]},
                    extra_files={"runner.py": RUNNER})
        self.addCleanup(env.cleanup)
        ctl = env.controller()
        self.assertTrue(ctl.run_gate("smoke")["passed"])
        self.assertIsNone(ctl.accept_report(t.report(env, "final")))
        self.assertEqual(([], []), ctl.scenario_evidence(t.git(env.work, "rev-parse", "HEAD")))

    def test_invalid_declarations_are_refused_before_anything_is_created(self):
        for spec, why in (({**SAVE_LOAD, "gate": "undeclared"}, "does not declare"),
                          ({**SAVE_LOAD, "args": ["--anything"]}, "not permitted"),
                          ({**SAVE_LOAD, "observations": []}, "at least one observation"),
                          ({**SAVE_LOAD, "observations": ["("]}, "not a valid pattern")):
            env = t.Env(plan=plan(spec), cfg_overrides={"gates": {"smoke": SMOKE}}, auto_enroll=False)
            self.addCleanup(env.cleanup)
            with self.assertRaisesRegex(ar.UsageError, why):
                ar.enroll(env.args(), github=env.gh, root=env.wf, developer=env.developer)


class SprintChildScenarioTests(unittest.TestCase):
    def test_a_child_contract_binds_its_scenario(self):
        env = t.Env(auto_enroll=False, cfg_overrides={"gates": {"smoke": SMOKE}}, extra_files={"runner.py": RUNNER})
        self.addCleanup(env.cleanup)
        (env.root / "child.md").write_text("# Child\nE1: save and load.\n", encoding="utf-8")
        contracts = env.root / "contracts.json"
        child = {"id": "a", "branch": env.branch, "contract": "child.md", "acceptance_ids": ["E1"],
                 "scenarios": [{**SAVE_LOAD, "gate": "missing"}]}
        ar.atomic_write_json(contracts, {"parent": env.mission.name, "children": [child]})
        args = argparse.Namespace(id="scenario-sprint", project=env.args().project, repo=str(env.work),
                                  contracts=str(contracts), hours=12, prior_active_seconds=0)
        with self.assertRaisesRegex(ar.UsageError, "does not declare"):
            ar.create_foreground_sprint(args, env.wf)
        child["scenarios"] = [SAVE_LOAD]
        ar.atomic_write_json(contracts, {"parent": env.mission.name, "children": [child]})
        ar.create_foreground_sprint(args, env.wf)
        env.dir, state = ar.enroll(env.args(plan="single", mission=None, sprint="scenario-sprint", chunk="a"),
                                   github=env.gh, root=env.wf, developer=env.developer)
        self.assertEqual([SAVE_LOAD], state["sprint"]["scenarios"])
        ctl = env.controller()
        self.assertTrue(ctl.run_gate("smoke")["passed"])
        data = {**t.report(env, "final"), "self_review": "Checked the child diff.",
                "criterion_evidence": {"E1": "save/load scenario receipt"}}
        self.assertIn("scenario save-load", ctl.admit_report(data, "simulated foreground submission"))
        self.assertEqual(0, len(env.reviewer.calls))


if __name__ == "__main__":
    unittest.main()
