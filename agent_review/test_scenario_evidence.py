"""Behavior tests: required scenarios bound to controller-run gate receipts (acceptance E1, E2).

Real temporary Git repositories, a real runner script executed by the controller's gate helper, real receipts, logs,
state, locks and publication ledger. Only the Codex reviewer and GitHub are simulated (test_agent_review's labeled
FakeReviewer/FakeGitHub). The audit case: the smoke gate passes while the mission requires save/load.
"""
import argparse
import hashlib
import os
import re
import shutil
import sys
import unittest

_HERE = os.path.dirname(os.path.abspath(__file__))
if _HERE not in sys.path:
    sys.path.insert(0, _HERE)
import test_agent_review as t  # noqa: E402  (shared fixtures; its own tests run from their own module)

ar = t.ar

# A runner in the style of a game or application smoke command: one entry point, a scenario filter, and output lines
# naming what it exercised. It reads the candidate's files, so its result depends on the source under test.
RUNNER = """import pathlib, sys, time, uuid
root = pathlib.Path(__file__).resolve().parent
print("smoke: boot ok")
print("run", uuid.uuid4().hex)  # each run's log is its own
args = sys.argv[1:]
if args[:2] == ["--scenario", "formfeed"]:  # a diagnostic that embeds the success text after a form feed
    print("diagnostic\\fsave/load round trip: ok")
    sys.exit(0)
if args[:2] == ["--scenario", "split"]:  # stdout ends without a terminator; the success line is on stderr
    sys.stdout.write("partial")
    sys.stdout.flush()
    sys.stderr.write("save/load round trip: ok\\n")
    sys.exit(0)
if args[:2] == ["--scenario", "save_load"]:
    if (root / "slow-save-load").exists():  # a fixture that makes the scenario take three seconds
        time.sleep(3)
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
        ctl.state["project"]["gates"]["smoke"]["timeout_minutes"] = 4  # SIMULATED refresh: only the deadline
        ctl.save()
        self.assertIsNone(env.controller().accept_report(t.report(env, "final")))  # an ordinary gate is unaffected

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
        # a recovered enrollment whose copy of the child's scenarios is absent, then weaker (R1-F3): the frozen sprint
        # plan still governs
        for copy in (None, [BOOT]):
            ctl = env.controller()
            if copy is None:
                ctl.state["sprint"].pop("scenarios", None)
            else:
                ctl.state["sprint"]["scenarios"] = copy
            ctl.save()
            ctl = env.controller()
            self.assertIn("scenario save-load", ctl.admit_report(data, "simulated foreground submission"))
        self.assertEqual(0, len(env.reviewer.calls))


class RoundEvidenceBindingTests(unittest.TestCase):
    """A round is bound to the exact evidence its reviewer received (round-1 review findings R1-F1, R1-F2, R1-F7)."""

    make = ScenarioAdmissionTests.make
    review = ScenarioAdmissionTests.review

    def fixed(self, *scenarios):
        env = self.make(*scenarios or (SAVE_LOAD,))
        env.commit("feature.txt", "fixed\n", "repair save/load")
        env.push()
        return env

    @staticmethod
    def crash_after_request(env):
        def crash(record):
            if "review request" in record["body"]:
                env.gh.on_post = None
                raise KeyboardInterrupt("simulated controller crash after the request was stored, before launch")
        env.gh.on_post = crash

    @staticmethod
    def receipt_path(ctl, receipt):
        return ctl.dir / "evidence" / (receipt["log"][:-len(".log")] + ".json")

    def test_a_resumed_request_never_launches_without_its_scenario(self):  # R1-F1
        env = self.fixed()
        ctl = env.controller()
        receipt = ctl.run_gate("smoke", ["--scenario", "save_load"])
        self.crash_after_request(env)
        self.assertIsNone(ctl.accept_report(t.report(env, "final")))
        ctl.transition("review", "t")
        with self.assertRaises(KeyboardInterrupt):
            ctl.review_round()
        (ctl.dir / "evidence" / receipt["log"]).unlink()  # the required log is gone before the restart
        with self.assertRaises(ar.UsageError) as refused:
            env.controller().review_round()
        self.assertIn("scenario save-load", str(refused.exception))
        self.assertIn("no reviewer was launched", str(refused.exception))
        self.assertEqual(0, len(env.reviewer.calls))
        state = env.controller().state
        self.assertEqual("superseded", state["rounds"][0]["status"])
        self.assertEqual("develop", state["phase"])
        # the recovery path: run the scenario again and submit a report
        self.assertTrue(env.controller().run_gate("smoke", ["--scenario", "save_load"])["passed"])
        env.reviewer.script = [{"decision": "ready_for_owner_review"}]
        code, out = self.review(env)
        self.assertEqual(0, code, out)
        self.assertEqual(1, len(env.reviewer.calls))

    def test_a_retry_never_launches_without_its_bound_scenario(self):  # R1-F1
        env = self.fixed()
        ctl = env.controller()
        receipt = ctl.run_gate("smoke", ["--scenario", "save_load"])
        env.reviewer.during_run = lambda: (ctl.dir / "evidence" / receipt["log"]).unlink()
        env.reviewer.script = [{"decision": "ready_for_owner_review", "exit_code": 1}]  # a failed, retryable attempt
        code, out = self.review(env)
        self.assertEqual(ar.EXIT_USAGE, code, out)
        self.assertEqual(1, len(env.reviewer.calls))  # the retry was refused before launch
        self.assertIn("scenario save-load", str(out))
        state = env.controller().state
        self.assertEqual(("ACTIVE", "develop", "superseded"), (state["status"], state["phase"],
                                                                state["rounds"][0]["status"]))

    def test_another_passing_run_cannot_stand_in_for_the_reviewed_receipt(self):  # R1-F2
        env = self.fixed()
        ctl = env.controller()
        earlier = ctl.run_gate("smoke", ["--scenario", "save_load"])
        later = ctl.run_gate("smoke", ["--scenario", "save_load"])
        self.assertNotEqual(earlier["log_sha256"], later["log_sha256"])  # two genuine passing runs, different logs
        evidence = ctl.dir / "evidence"

        def substitute():  # SIMULATED recovery: the earlier run's files under the later run's names
            shutil.copyfile(evidence / earlier["log"], evidence / later["log"])
            shutil.copyfile(self.receipt_path(ctl, earlier), self.receipt_path(ctl, later))
        env.reviewer.during_run = substitute
        env.reviewer.script = [{"decision": "ready_for_owner_review", "exit_code": 1}]
        code, out = self.review(env)
        self.assertEqual(ar.EXIT_USAGE, code, out)
        self.assertEqual(1, len(env.reviewer.calls))
        self.assertIn("replaced or altered", str(out))

    def test_an_old_verdict_cannot_establish_a_handoff_on_other_evidence(self):  # R1-F2
        env = self.fixed()
        ctl = env.controller()
        earlier = ctl.run_gate("smoke", ["--scenario", "save_load"])
        later = ctl.run_gate("smoke", ["--scenario", "save_load"])
        env.reviewer.script = [{"decision": "ready_for_owner_review"}]
        code, out = self.review(env)
        self.assertEqual(0, code, out)
        self.assertEqual(self.receipt_path(ctl, later).name,
                         env.reviewer.calls[0]["request"]["required_scenarios"][0]["receipt"])
        evidence = ctl.dir / "evidence"
        for path in [evidence / later["log"], self.receipt_path(ctl, later)] + \
                [m for m in evidence.glob("*.pending") if ar.read_json(m).get("run_id") == later["run_id"]]:
            path.unlink()  # SIMULATED recovery of an evidence directory holding only the earlier run
        ctl = env.controller()
        head = ctl.state["ready_review"]["H"]
        self.assertEqual([], ctl.scenario_evidence(head)[1])  # the earlier run alone would satisfy the scenario
        reviewed = ctl.state["rounds"][ctl.state["ready_review"]["round"] - 1]
        verification = ctl.missing_gates(head, None, reviewed)
        self.assertTrue(any("reviewed scenario save-load" in m and "missing" in m for m in verification), verification)
        with self.assertRaises(ar.Stop) as stop:
            ctl.finalize()
        self.assertIn("reviewed scenario save-load", stop.exception.reason)
        self.assertTrue(evidence.joinpath(earlier["log"]).is_file())

    def test_an_interrupted_request_is_replayed_and_archived_with_a_verifiable_reference(self):  # R1-F7
        env = self.fixed()
        ctl = env.controller()
        receipt = ctl.run_gate("smoke", ["--scenario", "save_load"])
        self.crash_after_request(env)
        self.assertIsNone(ctl.accept_report(t.report(env, "final")))
        ctl.transition("review", "t")
        with self.assertRaises(KeyboardInterrupt):
            ctl.review_round()
        env.reviewer.script = [{"decision": "ready_for_owner_review"}]
        restarted = env.controller()  # a fresh instance reconciles the delivered request, reviews and archives
        try:
            restarted.review_round()
        except ar.Stop:
            pass
        self.assertEqual("AWAITING_OWNER_REVIEW", env.controller().finalize())
        self.assertEqual(1, len([c for c in env.gh.comments_list if "review request — round 1" in c["body"]]))
        self.assertEqual(1, len(env.reviewer.calls))
        archived = sorted((env.work / "docs/agent-reviews/pr-7").glob("*-r01-request*"))
        self.assertEqual(1, len(archived))
        text = archived[0].read_text(encoding="utf-8")
        m = re.search(r"receipt `([^`]+)` \(sha256 `([0-9a-f]{64})`, run `([0-9a-f]+)`\), log `([^`]+)` "
                      r"\(sha256 `([0-9a-f]{64})`\): `[^`]+` at line (\d+) \(line sha256 `([0-9a-f]{64})`\)", text)
        self.assertIsNotNone(m, text)
        name, receipt_sha, run, log_name, log_sha, line, line_sha = m.groups()
        evidence = env.controller().dir / "evidence"
        self.assertEqual(self.receipt_path(ctl, receipt).name, name)
        self.assertEqual(ar.sha256_file(evidence / name), receipt_sha)
        self.assertEqual(receipt["run_id"], run)
        self.assertEqual((receipt["log"], receipt["log_sha256"]), (log_name, log_sha))
        self.assertEqual(ar.sha256_file(evidence / log_name), log_sha)
        raw = (evidence / log_name).read_bytes().split(b"\n")[int(line) - 1]
        self.assertEqual(b"save/load round trip: ok", raw)
        self.assertEqual(hashlib.sha256(raw).hexdigest(), line_sha)


class ReceiptIdentityTests(unittest.TestCase):
    """Gate settings, file names and log lines of scenario evidence (round-1 findings R1-F4, R1-F5, R1-F6)."""

    make = ScenarioAdmissionTests.make
    review = ScenarioAdmissionTests.review

    def test_a_scenario_receipt_must_have_run_under_the_current_gate_settings(self):  # R1-F4
        env = self.make(SAVE_LOAD)
        env.commit("feature.txt", "fixed\n", "repair save/load")
        env.commit("slow-save-load", "x\n", "the scenario takes three seconds")
        env.push()
        ctl = env.controller()
        receipt = ctl.run_gate("smoke", ["--scenario", "save_load"])
        self.assertGreater(receipt["duration_s"], 2)
        self.assertIsNone(ctl.accept_report(t.report(env, "final")))
        ctl.state["project"]["gates"]["smoke"]["timeout_minutes"] = 0.02  # SIMULATED refresh: only the deadline,
        ctl.save()  # now 1.2 s, shorter than that run required
        code, out = self.review(env)
        self.assertEqual(ar.EXIT_USAGE, code, out)
        self.assertIn("other gate settings", str(out))
        ctl = env.controller()
        self.assertFalse(ctl.run_gate("smoke", ["--scenario", "save_load"])["passed"])  # under the new deadline
        self.assertIn("did not pass", ctl.accept_report(t.report(env, "final")))
        ctl.state["project"]["gates"]["smoke"]["timeout_minutes"] = 4
        ctl.save()
        ctl = env.controller()
        latest = ctl.run_gate("smoke", ["--scenario", "save_load"])
        self.assertIsNone(ctl.accept_report(t.report(env, "final")))  # a qualifying run exists again
        path = ctl.dir / "evidence" / (latest["log"][:-len(".log")] + ".json")
        data = ar.read_json(path)
        del data["gate_settings_sha256"]  # SIMULATED: a receipt from before gate-settings binding
        ar.atomic_write_json(path, data)
        self.assertIn("predates gate-settings binding", env.controller().accept_report(t.report(env, "final")))
        self.assertEqual(0, len(env.reviewer.calls))
        self.assertTrue(receipt["passed"])

    def test_a_dotted_gate_name_keeps_each_run(self):  # R1-F5
        spec = {**SAVE_LOAD, "gate": "smoke.save"}
        env = self.make(spec, gates={"smoke.save": SMOKE})
        env.commit("feature.txt", "fixed\n", "repair save/load")
        env.push()
        ctl = env.controller()
        first = ctl.run_gate("smoke.save", ["--scenario", "save_load"])
        second = ctl.run_gate("smoke.save", ["--scenario", "save_load"])
        self.assertNotEqual(first["log"], second["log"])
        self.assertTrue(second["log"].startswith("gate-smoke.save-"))
        self.assertEqual(2, len(list((ctl.dir / "evidence").glob("gate-smoke.save-*.json"))))
        env.reviewer.script = [{"decision": "ready_for_owner_review"}]
        code, out = self.review(env)
        self.assertEqual(0, code, out)
        self.assertEqual(second["log"], env.reviewer.calls[0]["request"]["required_scenarios"][0]["log"])

    def test_observations_use_the_saved_logs_physical_lines(self):  # R1-F6
        formfeed = {**SAVE_LOAD, "args": ["--scenario", "formfeed"]}
        env = self.make(formfeed)
        ctl = env.controller()
        self.assertTrue(ctl.run_gate("smoke", ["--scenario", "formfeed"])["passed"])
        self.assertIn("does not show", ctl.accept_report(t.report(env, "final")))  # not a line of its own
        split = {**SAVE_LOAD, "args": ["--scenario", "split"]}
        env = self.make(split)
        ctl = env.controller()
        receipt = ctl.run_gate("smoke", ["--scenario", "split"])
        refs, problems = ctl.scenario_evidence(t.git(env.work, "rev-parse", "HEAD"))
        self.assertEqual([], problems)
        seen = refs[0]["observations"][0]
        raw = (ctl.dir / "evidence" / receipt["log"]).read_bytes().split(b"\n")[seen["line"] - 1]
        self.assertEqual(b"save/load round trip: ok", raw)  # stderr kept its own line
        self.assertEqual(hashlib.sha256(raw).hexdigest(), seen["text_sha256"])


class HeadlessScenarioPromptTests(unittest.TestCase):
    def test_the_headless_developer_is_shown_the_due_scenario(self):  # R1-F8
        env = t.Env("headless", plan=plan(SAVE_LOAD), cfg_overrides={"gates": {"smoke": SMOKE}},
                    extra_files={"runner.py": RUNNER})
        self.addCleanup(env.cleanup)
        env.developer.script = []  # SIMULATED: the first invocation is only inspected
        try:
            env.controller().develop_step()
        except (ar.Stop, IndexError):
            pass
        prompt = env.developer.calls[0]["prompt"]
        self.assertIn("--gate smoke -- --scenario save_load", prompt)
        self.assertIn("`^save/load round trip: ok$`", prompt)


if __name__ == "__main__":
    unittest.main()
