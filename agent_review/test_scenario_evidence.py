"""Behavior tests: required scenarios bound to controller-run gate receipts (acceptance E1, E2).

Real temporary Git repositories, a real runner script executed by the controller's gate helper, real receipts, logs,
state, locks and publication ledger. Only the Codex reviewer and GitHub are simulated (test_agent_review's labeled
FakeReviewer/FakeGitHub). The audit case: the smoke gate passes while the mission requires save/load.
"""
import argparse
import uuid
import contextlib
import hashlib
import json
import time
import os
import re
import shutil
import tempfile
import subprocess
import sys
import unittest
from pathlib import Path
from unittest import mock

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
if args[:2] == ["--scenario", "git_save_load"]:  # reads the tested input from HEAD through Git
    import subprocess
    shown = subprocess.run(["git", "-C", str(root), "show", "HEAD:feature.txt"], capture_output=True, text=True).stdout
    print("save/load round trip: " + ("ok" if "fixed" in shown else "FAIL (loaded state differs)"))
    sys.exit(0 if "fixed" in shown else 1)
if args[:2] == ["--scenario", "parent_save_load"]:  # a migration check: reads the previous version through Git
    import subprocess
    shown = subprocess.run(["git", "-C", str(root), "show", "HEAD~1:feature.txt"], capture_output=True, text=True).stdout
    print("save/load round trip: " + ("ok" if "fixed" in shown else "FAIL (previous version differs)"))
    sys.exit(0 if "fixed" in shown else 1)
if args[:2] == ["--scenario", "crlf_save_load"]:  # byte-sensitive: only CRLF line endings load
    ok = b"fixed\\r\\n" in (root / "feature.txt").read_bytes()
    print("save/load round trip: " + ("ok" if ok else "FAIL (line endings differ)"))
    sys.exit(0 if ok else 1)
if args[:2] == ["--scenario", "where"]:  # reports the script path and working directory it actually ran with
    import os
    print("script " + str(pathlib.Path(__file__).resolve()))
    print("cwd " + str(pathlib.Path(os.getcwd()).resolve()))
    print("save/load round trip: ok")
    sys.exit(0)
if args[:2] == ["--scenario", "save_load"]:
    if (root.parent / "fail-save-load").exists():  # outside the repository: a later failing run, same commit
        print("save/load round trip: FAIL (simulated regression)")
        sys.exit(1)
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
GIT_SAVE_LOAD = {"id": "git-save-load", "gate": "smoke", "args": ["--scenario", "git_save_load"],
                 "observations": ["^save/load round trip: ok$"], "acceptance_ids": ["E1"]}
PARENT_SAVE_LOAD = {"id": "parent-save-load", "gate": "smoke", "args": ["--scenario", "parent_save_load"],
                    "observations": ["^save/load round trip: ok$"], "acceptance_ids": ["E1"]}
CRLF_SAVE_LOAD = {"id": "crlf-save-load", "gate": "smoke", "args": ["--scenario", "crlf_save_load"],
                  "observations": ["^save/load round trip: ok$"], "acceptance_ids": ["E1"]}
WHERE = {"id": "where", "gate": "smoke", "args": ["--scenario", "where"], "observations": ["^save/load round trip: ok$"],
         "acceptance_ids": ["E1"]}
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
        self.assertEqual(ar.EXIT_USAGE, code, out)
        self.assertIn("scenario save-load", str(out))
        self.assertIn("the verdict was not accepted or charged", str(out))
        state = env.controller().state
        self.assertEqual(("ACTIVE", "develop", "invalidated"), (state["status"], state["phase"],
                                                                state["rounds"][0]["status"]))
        self.assertEqual({}, state["rounds_completed"])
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
        enrollment = ctl.state["enrollment_id"]
        code, out = t.run_cli(env, ["finalize", "--enrollment", enrollment])
        self.assertEqual(ar.EXIT_USAGE, code, out)
        self.assertIn("reviewed scenario save-load", str(out))
        state = env.controller().state
        self.assertEqual(("develop", None, None), (state["phase"], state["ready_review"], state["handoff"]))
        self.assertTrue(evidence.joinpath(earlier["log"]).is_file())
        # recovery through the public commands: a fresh scenario run and an independent review reach a handoff
        code, out = t.run_cli(env, ["verify", "--enrollment", enrollment, "--gate", "smoke", "--",
                                    "--scenario", "save_load"])
        self.assertEqual(0, code, out)
        env.reviewer.script = [{"decision": "ready_for_owner_review"}]
        code, out = self.review(env)
        self.assertEqual(0, code, out)
        self.assertEqual(2, len(env.reviewer.calls))
        code, out = t.run_cli(env, ["finalize", "--enrollment", enrollment])
        self.assertEqual(0, code, out)
        self.assertEqual("done", env.controller().state["phase"])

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

    def test_a_newer_failing_run_blocks_a_resumed_request(self):  # R1-F1 (round 2)
        env = self.fixed()
        ctl = env.controller()
        ctl.run_gate("smoke", ["--scenario", "save_load"])
        self.crash_after_request(env)
        self.assertIsNone(ctl.accept_report(t.report(env, "final")))
        ctl.transition("review", "t")
        with self.assertRaises(KeyboardInterrupt):
            ctl.review_round()
        flag = env.root / "fail-save-load"
        flag.write_text("x", encoding="utf-8")
        self.assertFalse(env.controller().run_gate("smoke", ["--scenario", "save_load"])["passed"])  # newer, failing
        with self.assertRaises(ar.UsageError) as refused:
            env.controller().review_round()  # the round's own passing files are intact
        self.assertIn("scenario save-load", str(refused.exception))
        self.assertIn("did not pass", str(refused.exception))
        self.assertEqual(0, len(env.reviewer.calls))

    def test_the_reviewer_receives_the_exact_bound_receipt(self):  # R1-F2 (round 2)
        env = self.fixed()
        ctl = env.controller()
        bound = ctl.run_gate("smoke", ["--scenario", "save_load"])
        self.crash_after_request(env)
        self.assertIsNone(ctl.accept_report(t.report(env, "final")))
        ctl.transition("review", "t")
        with self.assertRaises(KeyboardInterrupt):
            ctl.review_round()
        newer = env.controller().run_gate("smoke", ["--scenario", "save_load"])  # a later passing run, other log
        self.assertNotEqual(bound["log_sha256"], newer["log_sha256"])
        seen = {}

        def at_boundary():  # SIMULATED reviewer: open what the snapshot's own request names
            inbox = Path(env.reviewer.calls[-1]["workdir"]) / ".agent-review-inputs"
            request = env.reviewer.calls[-1]["request"]  # the snapshot's own request.json
            ref = request["required_scenarios"][0]
            receipt = inbox / "evidence" / ref["receipt"]
            log = inbox / "evidence" / ref["log"]
            raw = log.read_bytes().split(b"\n")[ref["observations"][0]["line"] - 1]
            seen.update(receipt=ref["receipt"], receipt_ok=ar.sha256_file(receipt) == ref["receipt_sha256"],
                        log_ok=ar.sha256_file(log) == ref["log_sha256"],
                        line_ok=hashlib.sha256(raw).hexdigest() == ref["observations"][0]["text_sha256"], raw=raw)
        env.reviewer.during_run = at_boundary
        env.reviewer.script = [{"decision": "ready_for_owner_review"}]
        try:
            env.controller().review_round()
        except ar.Stop:
            pass
        self.assertEqual(1, len(env.reviewer.calls))
        self.assertEqual(self.receipt_path(ctl, bound).name, seen["receipt"])  # the earlier, bound run
        self.assertEqual((True, True, True, b"save/load round trip: ok"),
                         (seen["receipt_ok"], seen["log_ok"], seen["line_ok"], seen["raw"]))

    def test_a_nonpassing_verdict_on_lost_evidence_is_not_accepted(self):  # R2-F1
        env = self.fixed()
        ctl = env.controller()
        receipt = ctl.run_gate("smoke", ["--scenario", "save_load"])
        env.reviewer.during_run = lambda: (ctl.dir / "evidence" / receipt["log"]).unlink()
        env.reviewer.script = [{"decision": "changes_required", "findings": [t.finding("R1-F1")]}]
        code, out = self.review(env)
        self.assertEqual(ar.EXIT_USAGE, code, out)
        self.assertIn("the verdict was not accepted or charged", str(out))
        state = env.controller().state
        self.assertEqual("invalidated", state["rounds"][0]["status"])
        self.assertEqual({}, state["rounds_completed"])  # not charged
        self.assertNotIn("R1-F1", state.get("findings", {}))  # its findings were not recorded as current
        headings = env.gh.headings()
        self.assertFalse([h for h in headings if "review — round 1" in h and "HISTORICAL" not in h
                          and "correction" not in h])
        self.assertTrue([h for h in headings if "HISTORICAL" in h])  # preserved as history

    def test_a_superseded_request_is_never_replayed_and_a_visible_one_is_corrected(self):  # R2-F2
        for stored in (False, True):
            env = self.fixed()
            ctl = env.controller()
            receipt = ctl.run_gate("smoke", ["--scenario", "save_load"])
            real_send = ar.Controller.send

            def crash_before(controller, key, record, real_send=real_send):
                if key.endswith("-request"):
                    raise KeyboardInterrupt("simulated crash after the request was queued, before delivery")
                return real_send(controller, key, record)
            if stored:
                self.crash_after_request(env)
            self.assertIsNone(ctl.accept_report(t.report(env, "final")))
            ctl.transition("review", "t")
            with self.assertRaises(KeyboardInterrupt), mock.patch.object(
                    ar.Controller, "send", crash_before if not stored else real_send):
                ctl.review_round()
            (ctl.dir / "evidence" / receipt["log"]).unlink()
            with self.assertRaises(ar.UsageError):
                env.controller().review_round()
            bodies = [c["body"] for c in env.gh.comments_list]
            requests = [b for b in bodies if "review request — round 1" in b]
            corrections = [b for b in bodies if "round 1 review request is withdrawn" in b]
            self.assertEqual((1, 1) if stored else (0, 0), (len(requests), len(corrections)), bodies)
            self.assertEqual(0, len(env.reviewer.calls))
            ctl = env.controller()
            ctl.settle_publications()  # nothing withdrawn is ever sent later
            self.assertEqual(len(bodies), len(env.gh.comments_list))
            self.assertIn(ctl.state["publications"]["r01-request"]["state"], ("withdrawn", "posted"))


class RecoveryPathTests(unittest.TestCase):
    """Recovery through the public commands (round-3 review findings R2-F2, R3-F1, R3-F3, R3-F4)."""

    make = ScenarioAdmissionTests.make
    review = ScenarioAdmissionTests.review
    fixed = RoundEvidenceBindingTests.fixed
    crash_after_request = staticmethod(RoundEvidenceBindingTests.crash_after_request)
    receipt_path = staticmethod(RoundEvidenceBindingTests.receipt_path)

    def interrupted(self, env, stored):
        """A valid report admitted, then a crash while its request is sent: before delivery, or after GitHub stored
        it. Returns the scenario receipt."""
        ctl = env.controller()
        receipt = ctl.run_gate("smoke", ["--scenario", "save_load"])
        real_send = ar.Controller.send

        def crash_before(controller, key, record):
            if key.endswith("-request"):
                raise KeyboardInterrupt("simulated crash after the request was queued, before delivery")
            return real_send(controller, key, record)
        if stored:
            self.crash_after_request(env)
        self.assertIsNone(ctl.accept_report(t.report(env, "final")))
        ctl.transition("review", "t")
        with self.assertRaises(KeyboardInterrupt), mock.patch.object(
                ar.Controller, "send", real_send if stored else crash_before):
            ctl.review_round()
        return receipt

    @staticmethod
    def count(env, text):
        return len([c for c in env.gh.comments_list if text in c["body"]])

    def test_public_resume_never_publishes_an_invalid_request(self):  # R2-F2
        env = self.fixed()
        receipt = self.interrupted(env, stored=False)
        (env.controller().dir / "evidence" / receipt["log"]).unlink()
        code, out = t.run_cli(env, ["resume", "--enrollment", env.controller().state["enrollment_id"], "--reason",
                                    "recover after an interruption"])
        self.assertEqual(ar.EXIT_USAGE, code, out)
        self.assertIn("scenario save-load", str(out))
        self.assertEqual((0, 0), (self.count(env, "review request — round 1"), len(env.reviewer.calls)))
        self.assertEqual("withdrawn", env.controller().state["publications"]["r01-request"]["state"])

    def test_a_stored_request_that_appears_late_is_corrected_once(self):  # R2-F2
        env = self.fixed()
        receipt = self.interrupted(env, stored=True)
        (env.controller().dir / "evidence" / receipt["log"]).unlink()
        listing = env.gh.comments
        hidden = {"on": True}  # SIMULATED listing lag: the stored request is not yet visible to the first check
        env.gh.comments = lambda number: [c for c in listing(number)
                                          if not (hidden["on"] and "review request — round 1" in c["body"])]
        with self.assertRaises(ar.UsageError):
            env.controller().review_round()
        hidden["on"] = False
        env.controller().settle_publications()
        self.assertEqual(1, self.count(env, "review request — round 1"))
        self.assertEqual(1, self.count(env, "round 1 review request is withdrawn"))
        self.assertEqual(0, len(env.reviewer.calls))

    def test_a_live_reviewer_is_never_abandoned(self):  # R3-F1
        env = self.fixed()
        receipt = self.interrupted(env, stored=True)
        live = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(60)"])
        self.addCleanup(lambda: (live.kill(), live.wait()))
        ctl = env.controller()
        rnd = ctl.state["rounds"][0]  # SIMULATED: the controller exited while its reviewer attempt was running
        rnd.update(status="reviewing", attempt_seq=1)
        rnd["attempts"].append({"n": 1, "started": ar.now_iso(), "pid": live.pid})
        ctl.save()
        (ctl.dir / "evidence" / receipt["log"]).unlink()
        code, out = self.review(env)
        self.assertEqual(ar.EXIT_PAUSED, code, out)
        self.assertIn("still running", str(out))
        state = env.controller().state
        self.assertEqual((1, "reviewing"), (state["active_round"], state["rounds"][0]["status"]))
        self.assertEqual(0, len(env.reviewer.calls))
        live.kill()
        live.wait()
        code, out = t.run_cli(env, ["resume", "--enrollment", env.controller().state["enrollment_id"], "--reason",
                                    "the reviewer has exited"])
        self.assertEqual(ar.EXIT_USAGE, code, out)
        state = env.controller().state
        attempts = state["rounds"][0].get("earlier_attempts", []) + state["rounds"][0]["attempts"]
        self.assertIn("interrupted", attempts[0]["reasons"][0])  # closed only after its process exited
        self.assertEqual("superseded", state["rounds"][0]["status"])
        self.assertEqual(1, self.count(env, "round 1 review request is withdrawn"))
        self.assertEqual(0, len(env.reviewer.calls))

    def test_losing_a_newer_qualifying_run_reopens_through_public_commands(self):  # R3-F3
        env = self.fixed()
        ctl = env.controller()
        ctl.run_gate("smoke", ["--scenario", "save_load"])  # A, which the round will cite
        self.crash_after_request(env)
        self.assertIsNone(ctl.accept_report(t.report(env, "final")))
        ctl.transition("review", "t")
        with self.assertRaises(KeyboardInterrupt):
            ctl.review_round()
        newer = env.controller().run_gate("smoke", ["--scenario", "save_load"])  # B, newer and passing
        env.reviewer.script = [{"decision": "ready_for_owner_review"}]
        try:
            env.controller().review_round()
        except ar.Stop:
            pass
        enrollment = env.controller().state["enrollment_id"]
        self.assertEqual("finalize", env.controller().state["phase"])
        (env.controller().dir / "evidence" / newer["log"]).unlink()  # only B's log is lost; A's binding is intact
        code, out = t.run_cli(env, ["finalize", "--enrollment", enrollment])
        self.assertEqual(ar.EXIT_USAGE, code, out)
        self.assertEqual("develop", env.controller().state["phase"])
        code, out = t.run_cli(env, ["verify", "--enrollment", enrollment, "--gate", "smoke", "--",
                                    "--scenario", "save_load"])
        self.assertEqual(0, code, out)
        env.reviewer.script = [{"decision": "ready_for_owner_review"}]
        code, out = self.review(env)
        self.assertEqual(0, code, out)
        code, out = t.run_cli(env, ["finalize", "--enrollment", enrollment])
        self.assertEqual(0, code, out)
        self.assertEqual(("done", 2), (env.controller().state["phase"], len(env.reviewer.calls)))

    def test_a_similarly_named_hosted_check_does_not_reopen_a_scenario_free_review(self):  # R3-F3
        env = self.make()
        ctl = env.controller()
        self.assertTrue(ctl.run_gate("smoke")["passed"])
        env.gh.required = ["reviewed scenario coverage"]
        env.reviewer.script = [{"decision": "ready_for_owner_review"}]
        code, out = self.review(env)
        self.assertEqual(0, code, out)
        enrollment = env.controller().state["enrollment_id"]
        code, out = t.run_cli(env, ["finalize", "--enrollment", enrollment])
        self.assertNotEqual(0, code, out)
        self.assertIn("reviewed scenario coverage", str(out))
        self.assertIsNotNone(env.controller().state["ready_review"])  # the review stays ready; nothing reopened
        env.gh.commit_checks = lambda sha: [{"name": "reviewed scenario coverage", "status": "completed",
                                             "conclusion": "success"}]
        code, out = t.run_cli(env, ["resume", "--enrollment", enrollment, "--reason", "the required check passed"])
        self.assertEqual(0, code, out)
        self.assertEqual(("done", 1), (env.controller().state["phase"], len(env.reviewer.calls)))

    def test_a_headless_run_recovers_lost_evidence_through_its_own_loop(self):  # R3-F4
        env = t.Env("headless", plan=plan(SAVE_LOAD), cfg_overrides={"gates": {"smoke": SMOKE}},
                    extra_files={"runner.py": RUNNER})
        self.addCleanup(env.cleanup)
        runs = []

        def work(e):  # SIMULATED developer: repair, then run the scenario as its verify helper would
            e.commit("feature.txt", "fixed\n", "repair save/load")
            e.push()
            runs.append(e.controller().run_gate("smoke", ["--scenario", "save_load"]))
            return t.report(e, "final")

        def reverify(e):
            runs.append(e.controller().run_gate("smoke", ["--scenario", "save_load"]))
            return t.report(e, "final")
        env.developer.script = [work, reverify]
        env.reviewer.script = [{"decision": "ready_for_owner_review"}, {"decision": "ready_for_owner_review"}]
        real_finalize = ar.Controller.finalize
        first = {"done": False}

        def lose_then_finalize(controller):
            if not first["done"]:  # SIMULATED loss of the cited receipt at the first finalization
                first["done"] = True
                evidence = controller.dir / "evidence"
                (evidence / runs[0]["log"]).unlink()
                (evidence / (runs[0]["log"][:-len(".log")] + ".json")).unlink()
            return real_finalize(controller)
        with mock.patch.object(ar.Controller, "finalize", lose_then_finalize):
            code, out = t.run_cli(env, ["run", "--enrollment", env.controller().state["enrollment_id"]])
        self.assertEqual(0, code, out)
        state = env.controller().state
        self.assertEqual(("done", 2, 2), (state["phase"], len(env.developer.calls), len(env.reviewer.calls)))

    def test_a_request_retry_rechecks_its_evidence_before_posting(self):  # R2-F2 (round 4)
        env = self.fixed()
        ctl = env.controller()
        receipt = ctl.run_gate("smoke", ["--scenario", "save_load"])
        env.gh.fail_next = 1  # SIMULATED: GitHub rejects the first POST (nothing stored)

        def backoff(_seconds):  # the log is lost during the retry backoff
            log = ctl.dir / "evidence" / receipt["log"]
            if log.exists():
                log.unlink()
        ctl.sleep = backoff
        self.assertIsNone(ctl.accept_report(t.report(env, "final")))
        ctl.transition("review", "t")
        with self.assertRaises(ar.UsageError):
            ctl.review_round()
        self.assertEqual((0, 0), (self.count(env, "review request — round 1"), len(env.reviewer.calls)))
        self.assertEqual("withdrawn", env.controller().state["publications"]["r01-request"]["state"])

    def test_a_superseded_round_reconciles_its_stored_request_before_withdrawal(self):  # R2-F2 (round 4)
        env = self.fixed()
        receipt = self.interrupted(env, stored=True)  # stored on GitHub, never acknowledged locally
        (env.controller().dir / "evidence" / receipt["log"]).unlink()
        env.commit("feature.txt", "fixed, moved\n", "the candidate moves before recovery")
        env.push()
        enrollment = env.controller().state["enrollment_id"]
        code, out = t.run_cli(env, ["resume", "--enrollment", enrollment, "--reason", "recover"])
        self.assertIn(code, (0, ar.EXIT_USAGE), out)
        code, out = t.run_cli(env, ["settle-publications", "--enrollment", enrollment])
        self.assertEqual(0, code, out)
        self.assertEqual(1, self.count(env, "review request — round 1"))
        self.assertEqual(1, self.count(env, "round 1 review request is withdrawn"))
        self.assertEqual(0, len(env.reviewer.calls))

    def test_late_confirmed_parts_of_a_withdrawn_request_reach_the_archive(self):  # R4-F1
        env = self.fixed()
        ctl = env.controller()
        receipt = ctl.run_gate("smoke", ["--scenario", "save_load"])
        long_report = {**t.report(env, "final"), "summary": "simulated long developer summary line\n" * 1800}

        def crash_on_part_two(record):
            if "_Part 2 of 2._" in record["body"]:
                env.gh.on_post = None
                raise KeyboardInterrupt("simulated crash after GitHub stored part two, before acknowledgement")
        env.gh.on_post = crash_on_part_two
        self.assertIsNone(ctl.accept_report(long_report))
        ctl.transition("review", "t")
        with self.assertRaises(KeyboardInterrupt):
            ctl.review_round()
        request = env.controller().state["publications"]["r01-request"]
        self.assertEqual(2, len(request["parts"]))
        self.assertIn("**Required scenarios", Path(request["parts"][1]["body_file"]).read_text(encoding="utf-8"))
        (ctl.dir / "evidence" / receipt["log"]).unlink()
        listing = env.gh.comments
        hidden = {"on": True}  # SIMULATED listing lag for the stored part two
        env.gh.comments = lambda number: [c for c in listing(number)
                                          if not (hidden["on"] and "_Part 2 of 2._" in c["body"])]
        with self.assertRaises(ar.UsageError):
            env.controller().review_round()  # withdrawn: part one delivered, part two unconfirmed
        self.assertTrue(env.controller().run_gate("smoke", ["--scenario", "save_load"])["passed"])
        env.reviewer.script = [{"decision": "ready_for_owner_review"}]
        code, out = self.review(env)
        self.assertEqual(0, code, out)
        enrollment = env.controller().state["enrollment_id"]
        code, out = t.run_cli(env, ["finalize", "--enrollment", enrollment])  # the first archive: part two unresolved
        self.assertNotEqual(0, code, out)
        hidden["on"] = False
        code, out = t.run_cli(env, ["resume", "--enrollment", enrollment, "--reason", "part two is visible"])
        self.assertEqual(0, code, out)
        self.assertEqual("done", env.controller().state["phase"])
        folder = env.work / "docs/agent-reviews/pr-7"
        records = "".join(t.git(env.work, "show", f"HEAD:docs/agent-reviews/pr-7/{p.name}")
                          for p in folder.iterdir() if "-r01-request" in p.name and not p.name.endswith("withdrawn.md"))
        for part in request["parts"]:
            self.assertIn(part["marker"], records)  # both parts are in the committed records
        self.assertIn(f"receipt `{self.receipt_path(ctl, receipt).name}`", records)

    def test_evidence_lost_during_the_handoff_post_reopens_a_headless_run(self):  # R4-F2
        env = t.Env("headless", plan=plan(SAVE_LOAD), cfg_overrides={"gates": {"smoke": SMOKE}},
                    extra_files={"runner.py": RUNNER})
        self.addCleanup(env.cleanup)
        runs = []

        def work(e):
            e.commit("feature.txt", "fixed\n", "repair save/load")
            e.push()
            runs.append(e.controller().run_gate("smoke", ["--scenario", "save_load"]))
            return t.report(e, "final")

        def reverify(e):
            runs.append(e.controller().run_gate("smoke", ["--scenario", "save_load"]))
            return t.report(e, "final")
        env.developer.script = [work, reverify]
        env.reviewer.script = [{"decision": "ready_for_owner_review"}, {"decision": "ready_for_owner_review"}]

        def lose_on_first_receipt(record):  # SIMULATED: the bound log is lost while the first receipt is stored
            if "awaiting owner review" in record["body"]:
                env.gh.on_post = None
                (env.dir / "evidence" / runs[0]["log"]).unlink()
        env.gh.on_post = lose_on_first_receipt
        code, out = t.run_cli(env, ["run", "--enrollment", env.controller().state["enrollment_id"]])
        self.assertEqual(0, code, out)
        state = env.controller().state
        self.assertEqual(("done", 2, 2), (state["phase"], len(env.developer.calls), len(env.reviewer.calls)))
        receipts = [k for k in state["publications"] if k.startswith("final-status-") and ar.VERDICT_KEY_RE.match(k)]
        self.assertEqual(2, len(receipts))
        self.assertEqual(1, len([k for k in receipts if state["publications"][k]["state"] == "superseded"]))

    def test_the_last_check_before_a_post_follows_the_github_reads(self):  # R2-F2 (round 5)
        env = self.fixed()
        ctl = env.controller()
        receipt = ctl.run_gate("smoke", ["--scenario", "save_load"])
        env.gh.fail_next = 1  # SIMULATED: GitHub rejects the first POST (nothing stored)
        read = env.gh.pr
        calls = {"n": 0}

        def pr_lookup(number):  # the log is lost during the pre-POST draft-PR lookup of the retry
            calls["n"] += 1
            log = ctl.dir / "evidence" / receipt["log"]
            if env.gh.fail_next == 0 and log.exists() and calls["n"] > 1:
                log.unlink()
            return read(number)
        self.assertIsNone(ctl.accept_report(t.report(env, "final")))
        ctl.transition("review", "t")
        env.gh.pr = pr_lookup
        with self.assertRaises(ar.UsageError):
            ctl.review_round()
        self.assertFalse((ctl.dir / "evidence" / receipt["log"]).exists())
        self.assertEqual((0, 0), (self.count(env, "review request — round 1"), len(env.reviewer.calls)))
        self.assertEqual("withdrawn", env.controller().state["publications"]["r01-request"]["state"])

    def test_a_held_request_is_completed_before_any_launch(self):  # R5-F3, R6-F3
        env = self.fixed()
        ctl = env.controller()
        passed = ctl.run_gate("smoke", ["--scenario", "save_load"])
        receipt = self.receipt_path(ctl, passed)
        aside = receipt.with_name(receipt.name + ".aside")
        real_held = ar.Controller.request_held
        observed = []

        def unavailable_for_the_first_send_check(controller, key, **kwargs):
            if key.endswith("-request") and not observed:
                receipt.rename(aside)  # the real receipt is unavailable while the production check runs
                try:
                    held = real_held(controller, key, **kwargs)
                finally:
                    aside.rename(receipt)  # and available again afterwards
                observed.append((held, self.count(env, "review request — round 1")))
                return held
            return real_held(controller, key, **kwargs)
        seen = {}

        def at_boundary():
            parts = env.controller().state["publications"]["r01-request"]["parts"]
            seen["ids"] = [q.get("comment_id") for q in parts]
        env.reviewer.during_run = at_boundary
        env.reviewer.script = [{"decision": "ready_for_owner_review"}]
        with mock.patch.object(ar.Controller, "request_held", unavailable_for_the_first_send_check):
            code, out = self.review(env)
        self.assertEqual([(True, 0)], observed)  # the first send was held, with nothing posted
        if env.reviewer.calls:  # completed once eligible again: every part authenticated before the launch
            self.assertEqual(0, code, out)
            self.assertTrue(seen["ids"] and all(seen["ids"]), seen)
        else:  # or withdrawn without any launch
            self.assertEqual("withdrawn", env.controller().state["publications"]["r01-request"]["state"])

    def test_a_newer_receipt_damaged_during_staging_stops_the_launch(self):  # R5-F2
        env = self.fixed()
        ctl = env.controller()
        ctl.run_gate("smoke", ["--scenario", "save_load"])  # A, which the round cites
        self.crash_after_request(env)
        self.assertIsNone(ctl.accept_report(t.report(env, "final")))
        ctl.transition("review", "t")
        with self.assertRaises(KeyboardInterrupt):
            ctl.review_round()
        newer = env.controller().run_gate("smoke", ["--scenario", "save_load"])  # B, newer and passing
        real_inputs = ar.Controller.write_review_inputs

        def damage_then_stage(controller, *args, **kwargs):  # SIMULATED damage while the snapshot is prepared
            path = controller.dir / "evidence" / (newer["log"][:-len(".log")] + ".json")
            data = ar.read_json(path)
            data["log"] = ""
            ar.atomic_write_json(path, data)
            return real_inputs(controller, *args, **kwargs)
        env.reviewer.script = [{"decision": "changes_required", "findings": [t.finding("R1-F1")]}]
        with mock.patch.object(ar.Controller, "write_review_inputs", damage_then_stage):
            code, out = self.review(env)
        self.assertEqual(ar.EXIT_USAGE, code, out)
        self.assertEqual(0, len(env.reviewer.calls))
        state = env.controller().state
        self.assertEqual({}, state["rounds_completed"])
        self.assertFalse(state["rounds"][0]["attempts"][-1].get("launched", True))

    def test_a_handoff_is_never_recorded_after_its_evidence_disappears(self):  # R5-F1
        env = self.fixed()
        ctl = env.controller()
        receipt = ctl.run_gate("smoke", ["--scenario", "save_load"])
        env.gh.required = ["ci/test"]
        armed = {"on": False}
        edit = env.gh.edit_body

        def edit_then_arm(number, body_file):
            edit(number, body_file)
            if "awaiting owner review" in env.gh.body:
                armed["on"] = True

        def checks(sha):  # the final hosted-check lookup after the PR status edit loses the bound log
            if armed["on"]:
                log = ctl.dir / "evidence" / receipt["log"]
                if log.exists():
                    log.unlink()
            return [{"name": "ci/test", "status": "completed", "conclusion": "success"}]
        env.gh.edit_body = edit_then_arm
        env.gh.commit_checks = checks
        env.reviewer.script = [{"decision": "ready_for_owner_review"}]
        code, out = self.review(env)
        self.assertEqual(0, code, out)
        code, out = t.run_cli(env, ["finalize", "--enrollment", env.controller().state["enrollment_id"]])
        self.assertTrue(armed["on"])
        self.assertEqual(ar.EXIT_USAGE, code, out)
        state = env.controller().state
        self.assertEqual(("develop", None, None), (state["phase"], state["handoff"], state["ready_review"]))
        self.assertNotEqual("AWAITING_OWNER_REVIEW", state["status"])

    def test_an_integrity_stop_survives_a_scenario_loss(self):  # R5-F1
        env = self.fixed()
        ctl = env.controller()
        receipt = ctl.run_gate("smoke", ["--scenario", "save_load"])
        env.reviewer.script = [{"decision": "ready_for_owner_review"}]
        code, out = self.review(env)
        self.assertEqual(0, code, out)
        request = next(c for c in env.gh.comments_list if "review request — round 1" in c["body"])
        request["body"] += "\nedited on GitHub after it was posted"  # SIMULATED: an altered published record
        (ctl.dir / "evidence" / receipt["log"]).unlink()
        code, out = t.run_cli(env, ["finalize", "--enrollment", env.controller().state["enrollment_id"]])
        self.assertEqual(ar.EXIT_BLOCKED, code, out)
        state = env.controller().state
        self.assertEqual("BLOCKED", state["status"])
        self.assertIn("missing or altered", state["status_reason"])
        self.assertIn("scenario evidence cannot be verified", state["status_reason"])
        self.assertEqual(1, len(env.reviewer.calls))

    def headless_env(self, extra_gates=None):
        gates = {"smoke": SMOKE, **(extra_gates or {})}
        env = t.Env("headless", plan=plan(SAVE_LOAD), cfg_overrides={"gates": gates},
                    extra_files={"runner.py": RUNNER})
        self.addCleanup(env.cleanup)
        return env

    def test_an_independent_stop_is_durable_with_the_reopen(self):  # R5-F1
        """A scenario loss found together with independent readiness failures (an altered published record and a
        separately failing required gate): the established not-ready stop names every cause; nothing is reopened and no
        further developer is dispatched."""
        env = self.headless_env()
        flag = env.root / "fail-other"
        other = {"argv": [sys.executable, "-c",
                          f"import os, sys; sys.exit(1 if os.path.exists({str(flag)!r}) else 0)"],
                 "timeout_minutes": 5}
        ctl = env.controller()
        ctl.state["project"]["gates"]["other"] = other
        ctl.state["project"]["required_gates"] = ["other"]  # a separately required gate
        ctl.save()
        runs = []

        def work(e):
            e.commit("feature.txt", "fixed\n", "repair save/load")
            e.push()
            ctl = e.controller()
            runs.append(ctl.run_gate("smoke", ["--scenario", "save_load"]))
            self.assertTrue(ctl.run_gate("other")["passed"])
            return t.report(e, "final")
        env.developer.script = [work]
        env.reviewer.script = [{"decision": "ready_for_owner_review"}]
        real_finalize = ar.Controller.finalize

        def damage_then_finalize(controller):
            flag.write_text("x", encoding="utf-8")
            self.assertFalse(controller.run_gate("other")["passed"])  # the required gate now fails on its own
            request = next(c for c in env.gh.comments_list if "review request — round 1" in c["body"])
            request["body"] += "\nedited on GitHub after it was posted"  # SIMULATED: an altered published record
            (controller.dir / "evidence" / runs[0]["log"]).unlink()
            return real_finalize(controller)
        enrollment = env.controller().state["enrollment_id"]
        with mock.patch.object(ar.Controller, "finalize", damage_then_finalize):
            code, out = t.run_cli(env, ["run", "--enrollment", enrollment])
        self.assertEqual(ar.EXIT_BLOCKED, code, out)
        state = env.controller().state  # reloaded: the stop is durable
        self.assertEqual("BLOCKED", state["status"])
        for cause in ("missing or altered", "other", "scenario evidence cannot be verified"):
            self.assertIn(cause, state["status_reason"])
        self.assertEqual(("develop", None), (state["phase"], state["ready_review"]))  # reopened, but held BLOCKED
        self.assertTrue([c for c in env.gh.comments_list if "— blocked —" in c["body"]
                         and "missing or altered" in c["body"]])
        code, out = t.run_cli(env, ["run", "--enrollment", enrollment])
        self.assertNotEqual(0, code, out)
        self.assertEqual(1, len(env.developer.calls))  # no further developer was dispatched

    def test_an_unreadable_supplemental_pair_is_not_staged(self):  # R5-F5 (round 6)
        other = {"argv": [sys.executable, "-c", "print('other ok')"], "timeout_minutes": 5}
        env = self.headless_env({"other": other})
        runs = {}

        def work(e):
            e.commit("feature.txt", "fixed\n", "repair save/load")
            e.push()
            ctl = e.controller()
            runs["save"] = ctl.run_gate("smoke", ["--scenario", "save_load"])
            runs["other"] = ctl.run_gate("other")
            return t.report(e, "final")
        env.developer.script = [work]
        env.reviewer.script = [{"decision": "ready_for_owner_review"}]
        transcript = env.developer.tool_transcript

        def read_transcript(session_id, since):  # after hashing, before copying: the supplemental log is lost
            (env.dir / "evidence" / runs["other"]["log"]).unlink(missing_ok=True)
            return transcript(session_id, since)
        env.developer.tool_transcript = read_transcript
        code, out = t.run_cli(env, ["run", "--enrollment", env.controller().state["enrollment_id"]])
        self.assertEqual(0, code, out)
        inbox = env.reviewer.calls[0]["inbox"]
        save_receipt = runs["save"]["log"][:-len(".log")] + ".json"
        other_receipt = runs["other"]["log"][:-len(".log")] + ".json"
        self.assertIn(f"evidence/{save_receipt}", inbox)
        self.assertIn(f"evidence/{runs['save']['log']}", inbox)
        self.assertNotIn(f"evidence/{other_receipt}", inbox)  # no partial supplemental pair
        self.assertNotIn(f"evidence/{runs['other']['log']}", inbox)

    def test_a_bound_log_lost_while_staging_returns_to_development(self):  # R5-F5 (round 6)
        env = self.headless_env()
        runs = []

        def work(e):
            e.commit("feature.txt", "fixed\n", "repair save/load")
            e.push()
            runs.append(e.controller().run_gate("smoke", ["--scenario", "save_load"]))
            return t.report(e, "final")

        def reverify(e):
            runs.append(e.controller().run_gate("smoke", ["--scenario", "save_load"]))
            return t.report(e, "final")
        env.developer.script = [work, reverify]
        env.reviewer.script = [{"decision": "ready_for_owner_review"}]
        transcript = env.developer.tool_transcript
        lost = {"done": False}

        def read_transcript(session_id, since):
            if not lost["done"]:
                lost["done"] = True
                (env.dir / "evidence" / runs[0]["log"]).unlink()
            return transcript(session_id, since)
        env.developer.tool_transcript = read_transcript
        code, out = t.run_cli(env, ["run", "--enrollment", env.controller().state["enrollment_id"]])
        self.assertEqual(0, code, out)
        state = env.controller().state
        self.assertEqual(("done", 2, 1), (state["phase"], len(env.developer.calls), len(env.reviewer.calls)))
        self.assertEqual("superseded", state["rounds"][0]["status"])
        self.assertFalse(state["rounds"][0]["attempts"][-1].get("launched", True))

    def test_a_current_handoff_is_rechecked_after_the_hosted_check_lookup(self):  # R6-F2
        env = self.fixed()
        ctl = env.controller()
        receipt = ctl.run_gate("smoke", ["--scenario", "save_load"])
        env.gh.required = ["ci/test"]
        armed = {"on": False}

        def checks(sha):
            if armed["on"]:
                (ctl.dir / "evidence" / receipt["log"]).unlink(missing_ok=True)
            return [{"name": "ci/test", "status": "completed", "conclusion": "success"}]
        env.gh.commit_checks = checks
        env.reviewer.script = [{"decision": "ready_for_owner_review"}]
        code, out = self.review(env)
        self.assertEqual(0, code, out)
        enrollment = env.controller().state["enrollment_id"]
        code, out = t.run_cli(env, ["finalize", "--enrollment", enrollment])
        self.assertEqual(0, code, out)
        armed["on"] = True  # the bound log disappears during the next hosted-check lookup
        code, out = t.run_cli(env, ["status", "--enrollment", enrollment, "--remote"])
        self.assertFalse(out.get("handoff_current"), out)
        code, out = t.run_cli(env, ["resume", "--enrollment", enrollment, "--reason", "check the handoff"])
        state = env.controller().state
        self.assertEqual(("develop", None), (state["phase"], state["handoff"]))

    def test_the_scenarios_own_required_gate_is_not_an_independent_blocker(self):  # R7-F1
        env = self.headless_env()
        ctl = env.controller()
        ctl.state["project"]["required_gates"] = ["smoke"]  # the scenario's own gate is also project-required
        ctl.save()
        runs = []

        def work(e):
            e.commit("feature.txt", "fixed\n", "repair save/load")
            e.push()
            runs.append(e.controller().run_gate("smoke", ["--scenario", "save_load"]))
            return t.report(e, "final")

        def reverify(e):
            runs.append(e.controller().run_gate("smoke", ["--scenario", "save_load"]))
            return t.report(e, "final")
        env.developer.script = [work, reverify]
        env.reviewer.script = [{"decision": "ready_for_owner_review"}, {"decision": "ready_for_owner_review"}]

        def lose_on_first_receipt(record):
            if "awaiting owner review" in record["body"]:
                env.gh.on_post = None
                (env.dir / "evidence" / runs[0]["log"]).unlink()
        env.gh.on_post = lose_on_first_receipt
        code, out = t.run_cli(env, ["run", "--enrollment", env.controller().state["enrollment_id"]])
        self.assertEqual(0, code, out)
        state = env.controller().state
        self.assertEqual(("done", 2, 2), (state["phase"], len(env.developer.calls), len(env.reviewer.calls)))

    def finalize_with_altered_request_and_lost_log(self, limit=None):
        env = self.fixed()
        ctl = env.controller()
        receipt = ctl.run_gate("smoke", ["--scenario", "save_load"])
        env.reviewer.script = [{"decision": "ready_for_owner_review"}]
        code, out = self.review(env)
        self.assertEqual(0, code, out)
        ctl = env.controller()
        if limit is not None:
            ctl.state["limits"]["max_review_rounds_per_checkpoint"] = limit
            ctl.save()
        request = next(c for c in env.gh.comments_list if "review request — round 1" in c["body"])
        request["body"] += "\nedited on GitHub after it was posted"  # SIMULATED: an altered published record
        (ctl.dir / "evidence" / receipt["log"]).unlink()
        return env

    def test_a_publication_outage_never_displaces_the_integrity_stop(self):  # R5-F1 (round 7)
        env = self.finalize_with_altered_request_and_lost_log()
        enrollment = env.controller().state["enrollment_id"]
        real_post = env.gh.post_comment

        def outage(number, body_file):  # SIMULATED: GitHub rejects every POST (nothing stored)
            raise ar.NotDelivered("simulated outage")
        env.gh.post_comment = outage
        code, out = t.run_cli(env, ["finalize", "--enrollment", enrollment])
        self.assertEqual(ar.EXIT_BLOCKED, code, out)
        state = env.controller().state
        self.assertEqual("BLOCKED", state["status"])
        self.assertIn("missing or altered", state["status_reason"])
        env.gh.post_comment = real_post  # delivery restored
        code, out = t.run_cli(env, ["settle-publications", "--enrollment", enrollment])
        state = env.controller().state
        self.assertEqual("BLOCKED", state["status"])
        self.assertIn("missing or altered", state["status_reason"])
        self.assertTrue([c for c in env.gh.comments_list if "— blocked —" in c["body"]])

    def test_the_cap_and_the_integrity_stop_are_both_named(self):  # R5-F1 (round 7)
        env = self.finalize_with_altered_request_and_lost_log(limit=1)  # the last allowed round was used
        code, out = t.run_cli(env, ["finalize", "--enrollment", env.controller().state["enrollment_id"]])
        self.assertEqual(ar.EXIT_BLOCKED, code, out)
        reason = env.controller().state["status_reason"]
        self.assertIn("missing or altered", reason)  # the integrity failure is the stop, not hidden by the cap
        self.assertIn("scenario evidence cannot be verified", reason)

    def test_a_required_unfiltered_gate_is_never_omitted_from_staging(self):  # R7-F2
        env = t.Env("headless", plan=plan(), cfg_overrides={"gates": {"smoke": SMOKE}},
                    extra_files={"runner.py": RUNNER})
        self.addCleanup(env.cleanup)
        ctl = env.controller()
        ctl.state["project"]["required_gates"] = ["smoke"]
        ctl.save()
        runs = []

        def work(e):
            e.commit("feature.txt", "fixed\n", "a change")
            e.push()
            runs.append(e.controller().run_gate("smoke"))
            return t.report(e, "final")

        def reverify(e):
            runs.append(e.controller().run_gate("smoke"))
            return t.report(e, "final")
        env.developer.script = [work, reverify]
        env.reviewer.script = [{"decision": "ready_for_owner_review"}]
        transcript = env.developer.tool_transcript
        lost = {"done": False}

        def read_transcript(session_id, since):  # after hashing, before copying: the required gate's log is lost
            if not lost["done"]:
                lost["done"] = True
                (env.dir / "evidence" / runs[0]["log"]).unlink()
            return transcript(session_id, since)
        env.developer.tool_transcript = read_transcript
        enrollment = env.controller().state["enrollment_id"]
        code, out = t.run_cli(env, ["run", "--enrollment", enrollment])
        self.assertEqual(ar.EXIT_PAUSED, code, out)  # the established stop for invalid gate evidence
        self.assertIn("gate evidence", str(out))
        self.assertEqual((1, 0), (len(env.developer.calls), len(env.reviewer.calls)))  # nothing was launched
        code, out = t.run_cli(env, ["resume", "--enrollment", enrollment, "--reason", "re-run the gate"])
        self.assertEqual(0, code, out)
        self.assertEqual((2, 1), (len(env.developer.calls), len(env.reviewer.calls)))
        inbox = env.reviewer.calls[0]["inbox"]
        self.assertIn(f"evidence/{runs[1]['log']}", inbox)
        self.assertIn(f"evidence/{runs[1]['log'][:-len('.log')]}.json", inbox)

    def test_staging_reads_are_separate_from_snapshot_writes(self):  # R5-F5 (round 7)
        other = {"argv": [sys.executable, "-c", "print('other ok')"], "timeout_minutes": 5}
        env = self.make(SAVE_LOAD, gates={"smoke": SMOKE, "other": other})
        env.commit("feature.txt", "fixed\n", "repair save/load")
        env.push()
        ctl = env.controller()
        good = ctl.run_gate("smoke", ["--scenario", "save_load"])
        supplemental = ctl.run_gate("other")
        supplemental_receipt = ctl.dir / "evidence" / (supplemental["log"][:-len(".log")] + ".json")
        real_status = ar.Controller.gate_status
        real_inputs = ar.Controller.write_review_inputs
        staging = {"on": False}

        def status(controller, *args, **kwargs):  # listed, then unavailable at the staging reread
            out = real_status(controller, *args, **kwargs)
            if staging["on"] and supplemental_receipt.exists():
                supplemental_receipt.rename(supplemental_receipt.with_name(supplemental_receipt.name + ".aside"))
            return out

        def inputs(controller, *args, **kwargs):
            staging["on"] = True
            try:
                return real_inputs(controller, *args, **kwargs)
            finally:
                staging["on"] = False
        env.reviewer.script = [{"decision": "changes_required", "findings": [t.finding("R1-F1")]}]
        with mock.patch.object(ar.Controller, "gate_status", status), \
                mock.patch.object(ar.Controller, "write_review_inputs", inputs):
            code, out = self.review(env)
        self.assertEqual(0, code, out)
        inbox = env.reviewer.calls[0]["inbox"]
        self.assertIn(f"evidence/{good['log']}", inbox)
        self.assertNotIn(f"evidence/{supplemental_receipt.name}", inbox)
        self.assertNotIn(f"evidence/{supplemental['log']}", inbox)
        # a destination-only failure on the bound pair: a preparation failure, never a launch or a lost binding
        real_write = Path.write_bytes

        def write(path, data):
            if path.name == bound_receipt and ".agent-review-inputs" in str(path):
                real_write(path, data[:10])  # the destination is created, then the write fails
                raise OSError(28, "No space left on device (simulated)")
            return real_write(path, data)
        ctl = env.controller()
        fresh = ctl.run_gate("smoke", ["--scenario", "save_load"])
        self.assertTrue(fresh["passed"])
        bound_receipt = fresh["log"][:-len(".log")] + ".json"  # the receipt the new round binds
        env.reviewer.script = [{"decision": "ready_for_owner_review"}]
        path = env.root / "report2.json"
        ar.atomic_write_json(path, t.report(env, "final", [t.fixed("R1-F1", "HEAD")]))
        with mock.patch.object(Path, "write_bytes", write):
            code, out = t.run_cli(env, ["review", "--enrollment", ctl.state["enrollment_id"], "--report", str(path)])
        self.assertEqual(ar.EXIT_BLOCKED, code, out)
        self.assertIn("reviewer input preparation", str(out))
        self.assertEqual(1, len(env.reviewer.calls))  # no second launch
        attempt = env.controller().state["rounds"][-1]["attempts"][-1]
        self.assertFalse(attempt.get("launched", True))

    @staticmethod
    def staging_hook(action):
        """Patch the staging boundary: `action(controller)` runs right after gate_status returns inside
        write_review_inputs (after enumeration, before the staging reread and copies)."""
        real_status = ar.Controller.gate_status
        real_inputs = ar.Controller.write_review_inputs
        staging = {"on": False}

        def status(controller, *args, **kwargs):
            out = real_status(controller, *args, **kwargs)
            if staging["on"]:
                staging["on"] = False
                action(controller)
            return out

        def inputs(controller, *args, **kwargs):
            staging["on"] = True
            try:
                return real_inputs(controller, *args, **kwargs)
            finally:
                staging["on"] = False
        return mock.patch.multiple(ar.Controller, gate_status=status, write_review_inputs=inputs)

    def test_a_rejected_pr_edit_never_displaces_the_integrity_stop(self):  # R5-F1 (round 8)
        env = self.finalize_with_altered_request_and_lost_log()
        enrollment = env.controller().state["enrollment_id"]
        real_edit = env.gh.edit_body

        def rejected(number, body_file):  # SIMULATED: `gh pr edit` fails
            raise ar.CommandError(["gh", "pr", "edit"], argparse.Namespace(stderr="HTTP 502", stdout="", returncode=1))
        env.gh.edit_body = rejected
        code, out = t.run_cli(env, ["finalize", "--enrollment", enrollment])
        self.assertEqual(ar.EXIT_BLOCKED, code, out)
        for command in (None, ["settle-publications", "--enrollment", enrollment]):
            if command:
                env.gh.edit_body = real_edit  # delivery restored
                t.run_cli(env, command)
            state = env.controller().state
            self.assertEqual("BLOCKED", state["status"])
            self.assertIn("missing or altered", state["status_reason"])

    def test_at_the_cap_the_public_notice_names_both_causes(self):  # R5-F1 (round 8)
        env = self.finalize_with_altered_request_and_lost_log(limit=1)
        enrollment = env.controller().state["enrollment_id"]
        real_post = env.gh.post_comment

        def outage(number, body_file):
            raise ar.NotDelivered("simulated outage")
        env.gh.post_comment = outage
        code, out = t.run_cli(env, ["finalize", "--enrollment", enrollment])
        self.assertEqual(ar.EXIT_BLOCKED, code, out)
        env.gh.post_comment = real_post
        t.run_cli(env, ["settle-publications", "--enrollment", enrollment])
        state = env.controller().state
        self.assertEqual("BLOCKED", state["status"])
        self.assertIn("missing or altered", state["status_reason"])

    def test_a_required_log_restored_before_dispatch_is_still_checked_in_the_snapshot(self):  # R7-F2 (round 8)
        env = t.Env("headless", plan=plan(), cfg_overrides={"gates": {"smoke": SMOKE}},
                    extra_files={"runner.py": RUNNER})
        self.addCleanup(env.cleanup)
        ctl = env.controller()
        ctl.state["project"]["required_gates"] = ["smoke"]
        ctl.save()
        runs = []

        def work(e):
            e.commit("feature.txt", "fixed\n", "a change")
            e.push()
            runs.append(e.controller().run_gate("smoke"))
            return t.report(e, "final")

        def reverify(e):
            runs.append(e.controller().run_gate("smoke"))
            return t.report(e, "final")
        env.developer.script = [work, reverify]
        env.reviewer.script = [{"decision": "ready_for_owner_review"}]
        moved = {}

        def aside_on_request(record):  # the required log is unavailable from the request onwards...
            if "review request — round 1" in record["body"]:
                env.gh.on_post = None
                log = env.dir / "evidence" / runs[0]["log"]
                moved["path"] = log.rename(log.with_name(log.name + ".aside"))
        env.gh.on_post = aside_on_request
        transcript = env.developer.tool_transcript

        def read_transcript(session_id, since):  # ...and readable again before dispatch
            if moved.get("path"):
                moved.pop("path").rename(env.dir / "evidence" / runs[0]["log"])
            return transcript(session_id, since)
        env.developer.tool_transcript = read_transcript
        enrollment = env.controller().state["enrollment_id"]
        code, out = t.run_cli(env, ["run", "--enrollment", enrollment])
        if env.reviewer.calls:  # an intact pair at the reviewer boundary
            inbox = env.reviewer.calls[0]["inbox"]
            self.assertIn(f"evidence/{runs[0]['log']}", inbox)
        else:  # or zero calls, then a successful recovery
            self.assertEqual(ar.EXIT_PAUSED, code, out)
            code, out = t.run_cli(env, ["resume", "--enrollment", enrollment, "--reason", "re-run the gate"])
            self.assertEqual(0, code, out)
            inbox = env.reviewer.calls[0]["inbox"]
            self.assertIn(f"evidence/{runs[-1]['log']}", inbox)
            self.assertIn(f"evidence/{runs[-1]['log'][:-len('.log')]}.json", inbox)

    def test_complete_loss_of_the_scenario_run_is_not_an_independent_blocker(self):  # R7-F1 (round 8)
        env = self.headless_env()
        ctl = env.controller()
        ctl.state["project"]["required_gates"] = ["smoke"]
        ctl.save()
        runs = []

        def work(e):
            e.commit("feature.txt", "fixed\n", "repair save/load")
            e.push()
            runs.append(e.controller().run_gate("smoke", ["--scenario", "save_load"]))
            return t.report(e, "final")

        def reverify(e):
            runs.append(e.controller().run_gate("smoke", ["--scenario", "save_load"]))
            return t.report(e, "final")
        env.developer.script = [work, reverify]
        env.reviewer.script = [{"decision": "ready_for_owner_review"}, {"decision": "ready_for_owner_review"}]

        def lose_the_whole_run(record):  # receipt, log and start marker of the only save/load run
            if "awaiting owner review" in record["body"]:
                env.gh.on_post = None
                evidence = env.dir / "evidence"
                (evidence / runs[0]["log"]).unlink()
                (evidence / (runs[0]["log"][:-len(".log")] + ".json")).unlink()
                for marker in evidence.glob("*.pending"):
                    if ar.read_json(marker).get("run_id") == runs[0]["run_id"]:
                        marker.unlink()
        env.gh.on_post = lose_the_whole_run
        code, out = t.run_cli(env, ["run", "--enrollment", env.controller().state["enrollment_id"]])
        self.assertEqual(0, code, out)
        state = env.controller().state
        self.assertEqual(("done", 2, 2), (state["phase"], len(env.developer.calls), len(env.reviewer.calls)))

    def test_the_kind_of_lost_evidence_decides_recovery_not_its_wording(self):  # R8-F1
        # a project-required gate bound to save/load: the scenario's own evidence, recovered in the same run
        env = self.headless_env()
        ctl = env.controller()
        ctl.state["project"]["required_gates"] = ["smoke"]
        ctl.save()
        runs = []

        def work(e):
            e.commit("feature.txt", "fixed\n", "repair save/load")
            e.push()
            runs.append(e.controller().run_gate("smoke", ["--scenario", "save_load"]))
            return t.report(e, "final")

        def reverify(e):
            runs.append(e.controller().run_gate("smoke", ["--scenario", "save_load"]))
            return t.report(e, "final")
        env.developer.script = [work, reverify]
        env.reviewer.script = [{"decision": "ready_for_owner_review"}]
        transcript = env.developer.tool_transcript
        lost = {"done": False}

        def read_transcript(session_id, since):
            if not lost["done"]:
                lost["done"] = True
                (env.dir / "evidence" / runs[0]["log"]).unlink()
            return transcript(session_id, since)
        env.developer.tool_transcript = read_transcript
        code, out = t.run_cli(env, ["run", "--enrollment", env.controller().state["enrollment_id"]])
        self.assertEqual(0, code, out)
        self.assertEqual((2, 1), (len(env.developer.calls), len(env.reviewer.calls)))
        # an unfiltered gate whose name contains "scenario": an independent gate, paused before resume
        gate = {"argv": [sys.executable, "-c", "print('checked')"], "timeout_minutes": 5}
        env = t.Env("headless", plan=plan(), cfg_overrides={"gates": {"scenario-check": gate}},
                    extra_files={"runner.py": RUNNER})
        self.addCleanup(env.cleanup)
        ctl = env.controller()
        ctl.state["project"]["required_gates"] = ["scenario-check"]
        ctl.save()
        checks = []

        def check(e):
            e.commit("feature.txt", "changed\n", "a change")
            e.push()
            checks.append(e.controller().run_gate("scenario-check"))
            return t.report(e, "final")
        env.developer.script = [check]
        env.reviewer.script = [{"decision": "ready_for_owner_review"}]
        transcript2 = env.developer.tool_transcript

        def read_transcript2(session_id, since):
            (env.dir / "evidence" / checks[0]["log"]).unlink(missing_ok=True)
            return transcript2(session_id, since)
        env.developer.tool_transcript = read_transcript2
        code, out = t.run_cli(env, ["run", "--enrollment", env.controller().state["enrollment_id"]])
        self.assertEqual(ar.EXIT_PAUSED, code, out)
        self.assertEqual((1, 0), (len(env.developer.calls), len(env.reviewer.calls)))

    def test_a_required_receipt_unavailable_while_staging_never_leaves_an_empty_snapshot(self):  # R7-F2 (round 9)
        env = t.Env("headless", plan=plan(), cfg_overrides={"gates": {"smoke": SMOKE}},
                    extra_files={"runner.py": RUNNER})
        self.addCleanup(env.cleanup)
        ctl = env.controller()
        ctl.state["project"]["required_gates"] = ["smoke"]
        ctl.save()
        runs = []

        def work(e):
            e.commit("feature.txt", "fixed\n", "a change")
            e.push()
            runs.append(e.controller().run_gate("smoke"))
            return t.report(e, "final")

        def reverify(e):
            runs.append(e.controller().run_gate("smoke"))
            return t.report(e, "final")
        env.developer.script = [work, reverify]
        env.reviewer.script = [{"decision": "ready_for_owner_review"}]
        moved = {}

        def receipt_aside_on_request(record):  # only the JSON receipt; its marker and log stay
            if "review request — round 1" in record["body"]:
                env.gh.on_post = None
                receipt = env.dir / "evidence" / (runs[0]["log"][:-len(".log")] + ".json")
                moved["path"] = receipt.rename(receipt.with_name(receipt.name + ".aside"))
        env.gh.on_post = receipt_aside_on_request
        transcript = env.developer.tool_transcript

        def read_transcript(session_id, since):  # restored before dispatch
            if moved.get("path"):
                moved.pop("path").rename(env.dir / "evidence" / (runs[0]["log"][:-len(".log")] + ".json"))
            return transcript(session_id, since)
        env.developer.tool_transcript = read_transcript
        enrollment = env.controller().state["enrollment_id"]
        seen = {}

        def at_boundary():
            inbox = Path(env.reviewer.calls[-1]["workdir"]) / ".agent-review-inputs" / "evidence"
            seen["files"] = sorted(p.name for p in inbox.iterdir()) if inbox.is_dir() else []
        env.reviewer.during_run = at_boundary
        code, out = t.run_cli(env, ["run", "--enrollment", enrollment])
        if not env.reviewer.calls:  # zero calls, then a successful reverify and resume
            self.assertEqual(ar.EXIT_PAUSED, code, out)
            code, out = t.run_cli(env, ["resume", "--enrollment", enrollment, "--reason", "re-run the gate"])
            self.assertEqual(0, code, out)
        last = runs[-1]
        self.assertIn(last["log"], seen["files"])
        self.assertIn(last["log"][:-len(".log")] + ".json", seen["files"])  # both matching files at dispatch

    def test_an_independent_gate_decides_recovery_whichever_log_fails_first(self):  # R9-F1
        check = {"argv": [sys.executable, "-c", "print('checked')"], "timeout_minutes": 5}
        for check_first in (False, True):
            env = self.headless_env({"check": check})
            ctl = env.controller()
            ctl.state["project"]["required_gates"] = ["smoke", "check"]
            ctl.save()
            runs = {}

            def work(e, check_first=check_first, runs=runs):
                e.commit("feature.txt", "fixed\n", "repair save/load")
                e.push()
                ctl = e.controller()
                order = [("check", []), ("smoke", ["--scenario", "save_load"])]
                for gate, args in (order if check_first else order[::-1]):
                    runs[gate] = ctl.run_gate(gate, args)
                return t.report(e, "final")
            env.developer.script = [work]
            env.reviewer.script = [{"decision": "ready_for_owner_review"}]
            transcript = env.developer.tool_transcript

            def read_transcript(session_id, since, env=env, runs=runs, transcript=transcript):  # both logs lost
                for run in runs.values():
                    (env.dir / "evidence" / run["log"]).unlink(missing_ok=True)
                return transcript(session_id, since)
            env.developer.tool_transcript = read_transcript
            code, out = t.run_cli(env, ["run", "--enrollment", env.controller().state["enrollment_id"]])
            self.assertEqual(ar.EXIT_PAUSED, code, out)
            self.assertIn("required gate check", str(out))
            self.assertEqual((1, 0), (len(env.developer.calls), len(env.reviewer.calls)))

    def test_a_capped_handoff_recovery_keeps_every_cause(self):  # R5-F1 (round 10)
        env = self.fixed()
        ctl = env.controller()
        receipt = ctl.run_gate("smoke", ["--scenario", "save_load"])
        env.reviewer.script = [{"decision": "ready_for_owner_review"}]
        code, out = self.review(env)
        self.assertEqual(0, code, out)
        enrollment = env.controller().state["enrollment_id"]
        code, out = t.run_cli(env, ["finalize", "--enrollment", enrollment])
        self.assertEqual(0, code, out)  # a completed handoff on the last allowed round
        ctl = env.controller()
        ctl.state["limits"]["max_review_rounds_per_checkpoint"] = 1
        ctl.save()
        (ctl.dir / "evidence" / receipt["log"]).unlink()
        request = next(c for c in env.gh.comments_list if "review request — round 1" in c["body"])
        request["body"] += "\nedited on GitHub after it was posted"  # SIMULATED: an altered published record
        real_edit = env.gh.edit_body

        def rejected(number, body_file):
            raise ar.CommandError(["gh", "pr", "edit"], argparse.Namespace(stderr="HTTP 502", stdout="", returncode=1))
        env.gh.edit_body = rejected
        code, out = t.run_cli(env, ["resume", "--enrollment", enrollment, "--reason", "check the handoff"])
        self.assertEqual(ar.EXIT_BLOCKED, code, out)
        env.gh.edit_body = real_edit
        t.run_cli(env, ["settle-publications", "--enrollment", enrollment])
        state = env.controller().state
        self.assertEqual("BLOCKED", state["status"])
        for cause in ("exhausted", "missing or altered"):
            self.assertIn(cause, state["status_reason"])
        notices = [c["body"] for c in env.gh.comments_list if "— reopened —" in c["body"] or "— blocked —" in c["body"]]
        self.assertTrue(notices and "missing or altered" in notices[-1] and "exhausted" in notices[-1], notices[-1:])

    def test_a_pr_decoding_failure_is_a_retryable_settlement(self):  # R10-F3, R10-F4
        env = self.fixed()
        ctl = env.controller()
        receipt = ctl.run_gate("smoke", ["--scenario", "save_load"])
        env.reviewer.script = [{"decision": "ready_for_owner_review"}]
        code, out = self.review(env)
        self.assertEqual(0, code, out)
        enrollment = env.controller().state["enrollment_id"]
        (env.controller().dir / "evidence" / receipt["log"]).unlink()  # reopened at finalize: a PR edit is queued
        lookup = env.gh.pr
        state = {"editing": False, "broken": True, "hits": 0}

        def pr(number):  # SIMULATED: GitHub answers the queued edit's PR lookup with an undecodable response
            if state["editing"] and state["broken"]:
                state["hits"] += 1
                raise json.JSONDecodeError("unexpected response", "<html>", 0)
            return lookup(number)
        real_update = ar.Controller.update_pr_body

        def editing(controller, *args, **kwargs):  # the real update_pr_body, with its PR lookup failing
            state["editing"] = True
            try:
                return real_update(controller, *args, **kwargs)
            finally:
                state["editing"] = False
        env.gh.pr = pr
        with mock.patch.object(ar.Controller, "update_pr_body", editing):
            t.run_cli(env, ["finalize", "--enrollment", enrollment])
            self.assertGreater(state["hits"], 0)  # the failing lookup was reached during the queued edit
            self.assertTrue(env.controller().state.get("public_ops"))  # the edit is still queued
            code, out = t.run_cli(env, ["settle-publications", "--enrollment", enrollment])
            self.assertEqual(ar.EXIT_PAUSED, code, out)
            self.assertEqual("incomplete", out.get("result"), out)
            self.assertTrue(env.controller().state.get("public_ops"))
            state["broken"] = False  # the response is decodable again
            code, out = t.run_cli(env, ["settle-publications", "--enrollment", enrollment])
        self.assertEqual(0, code, out)
        self.assertFalse(env.controller().state.get("public_ops"))

    def test_losing_both_logs_after_the_request_names_the_independent_gate(self):  # R10-F1
        check = {"argv": [sys.executable, "-c", "print('checked')"], "timeout_minutes": 5}
        env = self.headless_env({"check": check})
        ctl = env.controller()
        ctl.state["project"]["required_gates"] = ["smoke", "check"]
        ctl.save()
        runs = {}

        def work(e):
            e.commit("feature.txt", "fixed\n", "repair save/load")
            e.push()
            ctl = e.controller()
            runs["smoke"] = ctl.run_gate("smoke", ["--scenario", "save_load"])
            runs["check"] = ctl.run_gate("check")
            return t.report(e, "final")
        env.developer.script = [work]
        env.reviewer.script = [{"decision": "ready_for_owner_review"}]

        def lose_both_on_request(record):
            if "review request — round 1" in record["body"]:
                env.gh.on_post = None
                for run in runs.values():
                    (env.dir / "evidence" / run["log"]).unlink(missing_ok=True)
        env.gh.on_post = lose_both_on_request
        code, out = t.run_cli(env, ["run", "--enrollment", env.controller().state["enrollment_id"]])
        self.assertEqual(ar.EXIT_PAUSED, code, out)
        self.assertIn("required gate check", str(out))
        self.assertEqual((1, 0), (len(env.developer.calls), len(env.reviewer.calls)))

    def test_an_older_failed_receipt_never_stands_in_for_the_passing_run(self):  # R7-F2 (round 10)
        env = t.Env("headless", plan=plan(), cfg_overrides={"gates": {"smoke": SMOKE}},
                    extra_files={"runner.py": RUNNER})
        self.addCleanup(env.cleanup)
        ctl = env.controller()
        ctl.state["project"]["required_gates"] = ["smoke"]
        ctl.save()
        flag = env.root / "fail-smoke"
        ctl.state["project"]["gates"]["smoke"] = {**SMOKE, "argv": [sys.executable, "-c", (
            f"import os, sys; print('smoke run'); sys.exit(1 if os.path.exists({str(flag)!r}) else 0)")]}
        ctl.save()
        runs = []

        def work(e):  # the same invocation twice on H: failing, then passing
            e.commit("feature.txt", "fixed\n", "a change")
            e.push()
            flag.write_text("x", encoding="utf-8")
            runs.append(e.controller().run_gate("smoke"))
            flag.unlink()
            runs.append(e.controller().run_gate("smoke"))
            return t.report(e, "final")

        def reverify(e):
            runs.append(e.controller().run_gate("smoke"))
            return t.report(e, "final")
        env.developer.script = [work, reverify]
        env.reviewer.script = [{"decision": "ready_for_owner_review"}]
        moved = {}

        def newer_aside_on_request(record):
            if "review request — round 1" in record["body"]:
                env.gh.on_post = None
                receipt = env.dir / "evidence" / (runs[1]["log"][:-len(".log")] + ".json")
                moved["path"] = receipt.rename(receipt.with_name(receipt.name + ".aside"))
        env.gh.on_post = newer_aside_on_request
        transcript = env.developer.tool_transcript

        def read_transcript(session_id, since):  # the newer receipt is back before dispatch
            if moved.get("path"):
                moved.pop("path").rename(env.dir / "evidence" / (runs[1]["log"][:-len(".log")] + ".json"))
            return transcript(session_id, since)
        env.developer.tool_transcript = read_transcript
        seen = {}

        def at_boundary():
            inbox = Path(env.reviewer.calls[-1]["workdir"]) / ".agent-review-inputs" / "evidence"
            seen.update({p.name: p.read_bytes() for p in inbox.iterdir()})
        env.reviewer.during_run = at_boundary
        enrollment = env.controller().state["enrollment_id"]
        code, out = t.run_cli(env, ["run", "--enrollment", enrollment])
        if not env.reviewer.calls:  # zero calls, then a successful recovery
            self.assertEqual(ar.EXIT_PAUSED, code, out)
            code, out = t.run_cli(env, ["resume", "--enrollment", enrollment, "--reason", "re-run the gate"])
            self.assertEqual(0, code, out)
        passing = runs[-1]
        receipt_name = passing["log"][:-len(".log")] + ".json"
        evidence = env.dir / "evidence"
        self.assertEqual((evidence / receipt_name).read_bytes(), seen.get(receipt_name))  # the passing run, exactly
        self.assertEqual((evidence / passing["log"]).read_bytes(), seen.get(passing["log"]))
        self.assertNotIn(runs[0]["log"], seen)  # never the older failed run

    def test_the_final_comparison_uses_the_final_pass_status(self):  # R11-F1, R12-F5
        env = self.make(gates={"smoke": SMOKE})
        ctl = env.controller()
        ctl.state["project"]["required_gates"] = ["smoke"]
        ctl.save()
        receipt = env.controller().run_gate("smoke")
        log = env.controller().dir / "evidence" / receipt["log"]
        aside = log.with_name(log.name + ".aside")
        real = ar.Controller.staged_evidence_changes
        seen = {}

        def lose_then_compare(controller, *args, **kwargs):  # after staging and the dispatch check
            if log.exists() and not seen.get("lost"):
                seen["lost"] = True
                log.rename(aside)
            return real(controller, *args, **kwargs)
        env.reviewer.script = [{"decision": "ready_for_owner_review"}]
        with mock.patch.object(ar.Controller, "staged_evidence_changes", lose_then_compare):
            code, out = self.review(env)
        self.assertTrue(seen.get("lost"))
        self.assertEqual(ar.EXIT_PAUSED, code, out)
        self.assertEqual(0, len(env.reviewer.calls))
        attempt = env.controller().state["rounds"][0]["attempts"][-1]
        self.assertFalse(attempt.get("launched", True))  # a staged attempt, closed before launch
        aside.rename(log)  # valid evidence restored
        enrollment = env.controller().state["enrollment_id"]
        t.run_cli(env, ["resume", "--enrollment", enrollment, "--reason", "evidence restored"])
        files = {}
        env.reviewer.during_run = lambda: files.update(
            {p.name: p.read_bytes() for p in (Path(env.reviewer.calls[-1]["workdir"]) / ".agent-review-inputs"
                                              / "evidence").iterdir()})
        code, out = self.review(env)
        self.assertEqual(0, code, out)
        self.assertEqual(log.read_bytes(), files.get(receipt["log"]))
        self.assertIn(receipt["log"][:-len(".log")] + ".json", files)

    def test_two_lost_logs_recover_through_public_commands(self):  # R11-F2
        check = {"argv": [sys.executable, "-c", "print('checked')"], "timeout_minutes": 5}
        env = self.make(SAVE_LOAD, gates={"smoke": SMOKE, "check": check})
        ctl = env.controller()
        ctl.state["project"]["required_gates"] = ["check"]
        ctl.save()
        env.commit("feature.txt", "fixed\n", "repair save/load")
        env.push()
        ctl = env.controller()
        save = ctl.run_gate("smoke", ["--scenario", "save_load"])
        checked = ctl.run_gate("check")
        env.reviewer.script = [{"decision": "ready_for_owner_review"}]
        code, out = self.review(env)
        self.assertEqual(0, code, out)
        evidence = env.controller().dir / "evidence"
        (evidence / save["log"]).unlink()
        (evidence / checked["log"]).unlink()
        enrollment = env.controller().state["enrollment_id"]
        code, out = t.run_cli(env, ["finalize", "--enrollment", enrollment])
        self.assertEqual(ar.EXIT_BLOCKED, code, out)
        state = env.controller().state
        self.assertEqual(("BLOCKED", "develop"), (state["status"], state["phase"]))
        for cause in ("check", "scenario"):
            self.assertIn(cause, state["status_reason"])
        code, out = t.run_cli(env, ["resume", "--enrollment", enrollment, "--reason", "re-verify both gates"])
        for gate, args in (("smoke", ["--", "--scenario", "save_load"]), ("check", [])):
            code, out = t.run_cli(env, ["verify", "--enrollment", enrollment, "--gate", gate, *args])
            self.assertEqual(0, code, out)
        env.reviewer.script = [{"decision": "ready_for_owner_review"}]
        code, out = self.review(env)
        self.assertEqual(0, code, out)
        code, out = t.run_cli(env, ["finalize", "--enrollment", enrollment])
        self.assertEqual(0, code, out)
        self.assertEqual(("done", 2), (env.controller().state["phase"], len(env.reviewer.calls)))

    def test_a_late_combined_failure_corrects_the_pr_status(self):  # R11-F3, R12-F5
        env = self.fixed()
        ctl = env.controller()
        receipt = ctl.run_gate("smoke", ["--scenario", "save_load"])
        env.gh.required = ["ci/test"]
        armed = {"on": False}
        edit = env.gh.edit_body

        def edit_then_arm(number, body_file):
            edit(number, body_file)
            if "awaiting owner review" in env.gh.body:
                armed["on"] = True

        def checks(sha):  # the final lookup after the PR status edit: the log is lost and the check fails
            if armed["on"]:
                (ctl.dir / "evidence" / receipt["log"]).unlink(missing_ok=True)
                return [{"name": "ci/test", "status": "completed", "conclusion": "failure"}]
            return [{"name": "ci/test", "status": "completed", "conclusion": "success"}]
        env.gh.edit_body = edit_then_arm
        env.gh.commit_checks = checks
        env.reviewer.script = [{"decision": "ready_for_owner_review"}]
        code, out = self.review(env)
        self.assertEqual(0, code, out)
        post = env.gh.post_comment
        refused = {"on": True}

        def refuse_corrections(number, body_file):  # the retirement correction is refused, every retry
            if refused["on"] and "correction" in Path(body_file).read_text(encoding="utf-8"):
                raise ar.NotDelivered("simulated rejection of the retirement correction")
            return post(number, body_file)
        env.gh.post_comment = refuse_corrections
        enrollment = env.controller().state["enrollment_id"]
        code, out = t.run_cli(env, ["finalize", "--enrollment", enrollment])
        self.assertNotEqual(0, code, out)
        state = env.controller().state  # reloaded with the correction still pending
        self.assertTrue([k for k, v in state["publications"].items() if v["state"] == "pending"
                         and "correction" in Path(v["parts"][0]["body_file"]).read_text(encoding="utf-8")])
        self.assertEqual("BLOCKED", state["status"])
        for cause in ("ci/test", "scenario evidence cannot be verified"):
            self.assertIn(cause, state["status_reason"])
        refused["on"] = False  # delivery restored
        t.run_cli(env, ["settle-publications", "--enrollment", enrollment])
        state = env.controller().state
        self.assertEqual("BLOCKED", state["status"])
        for cause in ("ci/test", "scenario evidence cannot be verified"):
            self.assertIn(cause, state["status_reason"])
        self.assertIsNone(state.get("handoff"))
        receipts = [k for k in state["publications"] if k.startswith("final-status-") and ar.VERDICT_KEY_RE.match(k)]
        self.assertTrue(receipts and all(state["publications"][k]["state"] == "superseded" for k in receipts))
        self.assertTrue([c for c in env.gh.comments_list if "correction" in c["body"]])  # delivered once restored
        self.assertNotIn("awaiting owner review", env.gh.body.split("agent-review:status:start")[-1].split(
            "agent-review:status:end")[0])

    def capped_superseded_handoff(self):
        env = self.fixed()
        ctl = env.controller()
        receipt = ctl.run_gate("smoke", ["--scenario", "save_load"])
        env.reviewer.script = [{"decision": "ready_for_owner_review"}]
        code, out = self.review(env)
        self.assertEqual(0, code, out)
        enrollment = env.controller().state["enrollment_id"]
        code, out = t.run_cli(env, ["finalize", "--enrollment", enrollment])
        self.assertEqual(0, code, out)
        ctl = env.controller()
        ctl.state["limits"]["max_review_rounds_per_checkpoint"] = 1
        ctl.save()
        (ctl.dir / "evidence" / receipt["log"]).unlink()
        request = next(c for c in env.gh.comments_list if "review request — round 1" in c["body"])
        request["body"] += "\nedited on GitHub after it was posted"  # SIMULATED: an altered published record
        return env, enrollment

    @staticmethod
    def rejecting_edits(env):
        def rejected(number, body_file):
            raise ar.CommandError(["gh", "pr", "edit"], argparse.Namespace(stderr="HTTP 502", stdout="", returncode=1))
        env.gh.edit_body = rejected

    def test_repeated_capped_resumes_keep_every_cause(self):  # R5-F1 (round 11), R10-F2
        env, enrollment = self.capped_superseded_handoff()
        real_edit = env.gh.edit_body
        self.rejecting_edits(env)
        for attempt in (1, 2):
            t.run_cli(env, ["resume", "--enrollment", enrollment, "--reason", f"retry {attempt}"])
            state = env.controller().state
            self.assertEqual("BLOCKED", state["status"], attempt)
            for cause in ("exhausted", "missing or altered"):
                self.assertIn(cause, state["status_reason"], attempt)
        env.gh.edit_body = real_edit
        for _ in (1, 2):
            t.run_cli(env, ["settle-publications", "--enrollment", enrollment])
        bodies = [c["body"] for c in env.gh.comments_list if "— blocked —" in c["body"]]
        latest = bodies[-1]
        for cause in ("exhausted", "missing or altered", "gh pr edit"):  # the edit failure and both held causes
            self.assertIn(cause, latest)
        self.assertEqual(len(bodies), len({b for b in bodies}))  # no duplicate from the second settlement

    def test_a_capped_amendment_keeps_the_held_causes(self):  # R5-F1 (round 11), R12-F5
        env, enrollment = self.capped_superseded_handoff()
        t.run_cli(env, ["resume", "--enrollment", enrollment, "--reason", "check the handoff"])  # edits succeed
        state = env.controller().state
        self.assertEqual("BLOCKED", state["status"])
        self.assertTrue(state.get("held_causes"))
        amendment = env.root / "amendment.md"
        amendment.write_bytes(b"Owner amendment (simulated): also add a CHANGELOG entry.\n")
        ar.resume_command(env.controller(), "an unrelated amendment", amendment_file=str(amendment))
        state = env.controller().state  # reloaded
        self.assertEqual(1, state["amendments"]["current"])  # the amendment was applied
        self.assertEqual("BLOCKED", state["status"])
        for cause in ("exhausted", "missing or altered"):
            self.assertIn(cause, state["status_reason"])

    def test_losing_both_logs_before_a_request_post_names_the_independent_gate(self):  # R11-F4
        check = {"argv": [sys.executable, "-c", "print('checked')"], "timeout_minutes": 5}
        env = self.headless_env({"check": check})
        ctl = env.controller()
        ctl.state["project"]["required_gates"] = ["smoke", "check"]
        ctl.save()
        runs = {}

        def work(e):
            e.commit("feature.txt", "fixed\n", "repair save/load")
            e.push()
            ctl = e.controller()
            runs["smoke"] = ctl.run_gate("smoke", ["--scenario", "save_load"])
            runs["check"] = ctl.run_gate("check")
            return t.report(e, "final")
        env.developer.script = [work]
        env.reviewer.script = [{"decision": "ready_for_owner_review"}]
        real_send = ar.Controller.send
        lookup = env.gh.pr
        armed = {"on": False}

        def send(controller, key, record):
            armed["on"] = key.endswith("-request")
            try:
                return real_send(controller, key, record)
            finally:
                armed["on"] = False

        def pr(number):  # the last PR lookup before the request POST loses both logs
            if armed["on"]:
                armed["on"] = False
                for run in runs.values():
                    (env.dir / "evidence" / run["log"]).unlink(missing_ok=True)
            return lookup(number)
        env.gh.pr = pr
        with mock.patch.object(ar.Controller, "send", send):
            code, out = t.run_cli(env, ["run", "--enrollment", env.controller().state["enrollment_id"]])
        self.assertEqual(ar.EXIT_PAUSED, code, out)
        self.assertIn("required gate check", str(out))
        self.assertEqual((1, 0), (len(env.developer.calls), len(env.reviewer.calls)))

    def test_the_final_comparison_covers_a_scenario_on_a_supplemental_gate(self):  # R12-F1
        check = {"argv": [sys.executable, "-c", "print('checked')"], "timeout_minutes": 5}
        env = self.make(SAVE_LOAD, gates={"smoke": SMOKE, "check": check})
        ctl = env.controller()
        ctl.state["project"]["required_gates"] = ["check"]  # save/load rides on the supplemental smoke gate
        ctl.save()
        env.commit("feature.txt", "fixed\n", "repair save/load")
        env.push()
        ctl = env.controller()
        save = ctl.run_gate("smoke", ["--scenario", "save_load"])
        ctl.run_gate("check")
        log = ctl.dir / "evidence" / save["log"]
        aside = log.with_name(log.name + ".aside")
        real = ar.Controller.staged_evidence_changes
        seen = {}

        def lose_then_compare(controller, *args, **kwargs):
            if log.exists() and not seen.get("lost"):
                seen["lost"] = True
                log.rename(aside)
            return real(controller, *args, **kwargs)
        env.reviewer.script = [{"decision": "ready_for_owner_review"}]
        with mock.patch.object(ar.Controller, "staged_evidence_changes", lose_then_compare):
            code, out = self.review(env)
        self.assertTrue(seen.get("lost"))
        self.assertEqual((ar.EXIT_USAGE, 0), (code, len(env.reviewer.calls)), out)  # the scenario's own recovery
        aside.rename(log)
        files = {}
        env.reviewer.during_run = lambda: files.update(
            {p.name: p.read_bytes() for p in (Path(env.reviewer.calls[-1]["workdir"]) / ".agent-review-inputs"
                                              / "evidence").iterdir()})
        code, out = self.review(env)
        self.assertEqual(0, code, out)
        self.assertEqual(log.read_bytes(), files.get(save["log"]))

    def test_a_healthy_sibling_invocation_does_not_choose_the_recovery(self):  # R11-F4 (round 12)
        for lose in ("scenario", "independent"):
            env = self.headless_env()
            ctl = env.controller()
            ctl.state["project"]["required_gates"] = ["smoke"]
            ctl.save()
            runs = {}

            def work(e, runs=runs):
                e.commit("feature.txt", "fixed\n", "repair save/load")
                e.push()
                ctl = e.controller()
                runs["scenario"] = ctl.run_gate("smoke", ["--scenario", "save_load"])
                runs["independent"] = ctl.run_gate("smoke")
                return t.report(e, "final")

            def reverify(e, runs=runs):
                ctl = e.controller()
                ctl.run_gate("smoke", ["--scenario", "save_load"])
                ctl.run_gate("smoke")
                return t.report(e, "final")
            env.developer.script = [work, reverify]
            env.reviewer.script = [{"decision": "ready_for_owner_review"}]
            real = ar.Controller.staged_evidence_changes
            done = {"lost": False}

            def lose_then_compare(controller, *args, lose=lose, runs=runs, done=done, env=env, **kwargs):
                if not done["lost"]:
                    done["lost"] = True
                    (env.dir / "evidence" / runs[lose]["log"]).unlink()
                return real(controller, *args, **kwargs)
            with mock.patch.object(ar.Controller, "staged_evidence_changes", lose_then_compare):
                code, out = t.run_cli(env, ["run", "--enrollment", env.controller().state["enrollment_id"]])
            if lose == "scenario":  # the scenario's own run: headless recovery in the same run
                self.assertEqual(0, code, out)
                self.assertEqual((2, 1), (len(env.developer.calls), len(env.reviewer.calls)))
            else:  # the independent invocation: the gate pause
                self.assertEqual(ar.EXIT_PAUSED, code, out)
                self.assertEqual((1, 0), (len(env.developer.calls), len(env.reviewer.calls)))

    def test_a_late_loss_of_two_logs_names_the_independent_gate(self):  # R12-F2
        check = {"argv": [sys.executable, "-c", "print('checked')"], "timeout_minutes": 5}
        env = self.headless_env({"check": check})
        ctl = env.controller()
        ctl.state["project"]["required_gates"] = ["check"]
        ctl.save()
        runs = {}

        def work(e):
            e.commit("feature.txt", "fixed\n", "repair save/load")
            e.push()
            ctl = e.controller()
            runs["smoke"] = ctl.run_gate("smoke", ["--scenario", "save_load"])
            runs["check"] = ctl.run_gate("check")
            return t.report(e, "final")
        env.developer.script = [work]
        env.reviewer.script = [{"decision": "ready_for_owner_review"}]
        env.gh.required = ["ci/test"]
        armed = {"on": False}
        edit = env.gh.edit_body

        def edit_then_arm(number, body_file):
            edit(number, body_file)
            if "awaiting owner review" in env.gh.body:
                armed["on"] = True

        def checks(sha):  # after the PR status edit: both local logs are lost; the hosted check succeeds
            if armed["on"]:
                for run in runs.values():
                    (env.dir / "evidence" / run["log"]).unlink(missing_ok=True)
            return [{"name": "ci/test", "status": "completed", "conclusion": "success"}]
        env.gh.edit_body = edit_then_arm
        env.gh.commit_checks = checks
        code, out = t.run_cli(env, ["run", "--enrollment", env.controller().state["enrollment_id"]])
        self.assertEqual(ar.EXIT_BLOCKED, code, out)
        state = env.controller().state
        self.assertEqual(("BLOCKED", "develop"), (state["status"], state["phase"]))
        for cause in ("check", "scenario evidence cannot be verified"):
            self.assertIn(cause, state["status_reason"])
        self.assertEqual(1, len(env.developer.calls))  # no second developer dispatch

    def test_a_post_review_gate_stop_reports_the_verdict(self):  # R12-F3
        check = {"argv": [sys.executable, "-c", "print('checked')"], "timeout_minutes": 5}
        env = self.make(SAVE_LOAD, gates={"smoke": SMOKE, "check": check})
        ctl = env.controller()
        ctl.state["project"]["required_gates"] = ["check"]
        ctl.save()
        env.commit("feature.txt", "fixed\n", "repair save/load")
        env.push()
        ctl = env.controller()
        save = ctl.run_gate("smoke", ["--scenario", "save_load"])
        checked = ctl.run_gate("check")

        def lose_both():  # during the reviewer's call
            for run in (save, checked):
                (ctl.dir / "evidence" / run["log"]).unlink(missing_ok=True)
        env.reviewer.during_run = lose_both
        env.reviewer.script = [{"decision": "changes_required", "findings": [t.finding("R1-F1")]}]
        code, out = self.review(env)
        self.assertEqual(1, len(env.reviewer.calls))
        self.assertIn("the verdict was not accepted or charged", str(out))
        self.assertNotIn("no reviewer was launched", str(out))
        notices = [c["body"] for c in env.gh.comments_list if "— paused —" in c["body"]]
        self.assertTrue(notices and "no reviewer was launched" not in notices[-1], notices[-1:])
        self.assertEqual({}, env.controller().state["rounds_completed"])

    def test_the_first_failed_edit_is_named_in_its_own_notice(self):  # R10-F2 (round 12)
        env, enrollment = self.capped_superseded_handoff()
        real_edit = env.gh.edit_body
        self.rejecting_edits(env)
        t.run_cli(env, ["resume", "--enrollment", enrollment, "--reason", "check the handoff"])  # the first rejection
        env.gh.edit_body = real_edit  # delivery restored at once
        for _ in (1, 2):
            t.run_cli(env, ["settle-publications", "--enrollment", enrollment])
        bodies = [c["body"] for c in env.gh.comments_list if "— blocked —" in c["body"]]
        latest = bodies[-1]
        for cause in ("gh pr edit", "exhausted", "missing or altered"):
            self.assertIn(cause, latest)
        self.assertEqual(len(bodies), len(set(bodies)))  # delivered once

    def test_a_capped_amendment_keeps_an_ordinary_not_ready_stop(self):  # R12-F4
        env = self.fixed()
        ctl = env.controller()
        ctl.run_gate("smoke", ["--scenario", "save_load"])  # the local scenario stays valid
        env.reviewer.script = [{"decision": "ready_for_owner_review"}]
        code, out = self.review(env)
        self.assertEqual(0, code, out)
        ctl = env.controller()
        ctl.state["limits"]["max_review_rounds_per_checkpoint"] = 1  # at the cap
        ctl.save()
        request = next(c for c in env.gh.comments_list if "review request — round 1" in c["body"])
        request["body"] += "\nedited on GitHub after it was posted"  # SIMULATED: an altered published record
        enrollment = env.controller().state["enrollment_id"]
        code, out = t.run_cli(env, ["finalize", "--enrollment", enrollment])
        self.assertEqual(ar.EXIT_BLOCKED, code, out)
        amendment = env.root / "amendment.md"
        amendment.write_bytes(b"Owner amendment (simulated): also add a CHANGELOG entry.\n")
        ar.resume_command(env.controller(), "an unrelated amendment", amendment_file=str(amendment))
        state = env.controller().state  # reloaded
        self.assertEqual(1, state["amendments"]["current"])  # the amendment revision was applied
        self.assertEqual("BLOCKED", state["status"])
        for cause in ("missing or altered", "exhausted"):
            self.assertIn(cause, state["status_reason"])

    def test_a_surviving_receipt_never_hides_a_failed_sibling_invocation(self):  # R13-F1
        env = self.fixed()
        ctl = env.controller()
        ctl.state["project"]["required_gates"] = ["smoke"]
        ctl.save()
        ctl = env.controller()
        ctl.run_gate("smoke", ["--scenario", "save_load"])
        unfiltered = ctl.run_gate("smoke")
        receipt = ctl.dir / "evidence" / (unfiltered["log"][:-len(".log")] + ".json")
        aside = receipt.with_name(receipt.name + ".aside")
        real = ar.Controller.staged_evidence_changes
        seen = {}

        def lose_then_compare(controller, *args, **kwargs):  # only the unfiltered receipt JSON; its marker stays
            if receipt.exists() and not seen.get("lost"):
                seen["lost"] = True
                receipt.rename(aside)
            return real(controller, *args, **kwargs)
        env.reviewer.script = [{"decision": "ready_for_owner_review"}]
        with mock.patch.object(ar.Controller, "staged_evidence_changes", lose_then_compare):
            code, out = self.review(env)
        self.assertTrue(seen.get("lost"))
        self.assertEqual((ar.EXIT_PAUSED, 0), (code, len(env.reviewer.calls)), out)  # the gate pause
        aside.rename(receipt)
        enrollment = env.controller().state["enrollment_id"]
        t.run_cli(env, ["resume", "--enrollment", enrollment, "--reason", "receipt restored"])
        code, out = self.review(env)
        self.assertEqual(0, code, out)
        self.assertEqual(1, len(env.reviewer.calls))

    def test_the_cited_log_is_checked_in_storage_and_in_the_snapshot(self):  # R12-F1 (round 13)
        for where in ("storage", "snapshot"):
            env = self.fixed()
            ctl = env.controller()
            cited = ctl.run_gate("smoke", ["--scenario", "save_load"])  # the earlier run, which the request cites
            self.crash_after_request(env)
            self.assertIsNone(ctl.accept_report(t.report(env, "final")))
            ctl.transition("review", "t")
            with self.assertRaises(KeyboardInterrupt):
                ctl.review_round()
            env.controller().run_gate("smoke", ["--scenario", "save_load"])  # a later passing run
            log = ctl.dir / "evidence" / cited["log"]
            real = ar.Controller.staged_evidence_changes
            seen = {}

            def lose_then_compare(controller, *args, where=where, log=log, seen=seen, **kwargs):
                if not seen.get("lost"):
                    seen["lost"] = True
                    target = log if where == "storage" else \
                        controller._staged["inbox"] / "evidence" / log.name
                    seen["bytes"] = target.read_bytes()
                    target.unlink()
                    seen["target"] = target
                return real(controller, *args, **kwargs)
            env.reviewer.script = [{"decision": "ready_for_owner_review"}]
            with mock.patch.object(ar.Controller, "staged_evidence_changes", lose_then_compare):
                with self.assertRaises(ar.UsageError):
                    env.controller().review_round()
            self.assertEqual(0, len(env.reviewer.calls), where)

    def test_the_failed_edit_stop_and_its_notice_are_saved_together(self):  # R10-F2 (round 13), R13-F2
        env, enrollment = self.capped_superseded_handoff()
        real_edit = env.gh.edit_body
        private = "PRIVATE-DIAGNOSTIC-" + "7f3a"

        def rejected(number, body_file):  # its output carries a private diagnostic
            raise ar.CommandError(["gh", "pr", "edit", "7", "--body-file", "x"],
                                  argparse.Namespace(stderr=f"HTTP 502 {private}", stdout="", returncode=1))
        env.gh.edit_body = rejected
        t.run_cli(env, ["resume", "--enrollment", enrollment, "--reason", "check the handoff"])
        state = env.controller().state  # reloaded: the stop and its notice are durable together
        self.assertEqual("BLOCKED", state["status"])
        pending = [k for k, v in state["publications"].items()
                   if k.endswith("-blocked") and v["state"] == "pending"
                   and "gh pr edit exited 1" in Path(v["parts"][0]["body_file"]).read_text(encoding="utf-8")]
        self.assertEqual(1, len(pending), sorted(state["publications"]))
        env.gh.edit_body = real_edit
        for _ in (1, 2):
            t.run_cli(env, ["settle-publications", "--enrollment", enrollment])
        notices = [c["body"] for c in env.gh.comments_list if "gh pr edit exited 1" in c["body"]]
        self.assertEqual(1, len(notices))
        for cause in ("exhausted", "missing or altered"):
            self.assertIn(cause, notices[0])
        outbox = "".join(p.read_text(encoding="utf-8") for p in (env.controller().dir / "outbox").glob("*.md"))
        self.assertNotIn(private, outbox)  # the private diagnostic never reaches public text
        self.assertFalse([c for c in env.gh.comments_list if private in c["body"]])

    def test_a_withheld_retry_reports_the_attempt_that_ran(self):  # R13-F3
        check = {"argv": [sys.executable, "-c", "print('checked')"], "timeout_minutes": 5}
        env = self.make(SAVE_LOAD, gates={"smoke": SMOKE, "check": check})
        ctl = env.controller()
        ctl.state["project"]["required_gates"] = ["check"]
        ctl.save()
        env.commit("feature.txt", "fixed\n", "repair save/load")
        env.push()
        ctl = env.controller()
        save = ctl.run_gate("smoke", ["--scenario", "save_load"])
        checked = ctl.run_gate("check")

        def lose_both():
            for run in (save, checked):
                (ctl.dir / "evidence" / run["log"]).unlink(missing_ok=True)
        env.reviewer.during_run = lose_both
        env.reviewer.script = [{"decision": "ready_for_owner_review", "exit_code": 1}]  # a retryable failure
        code, out = self.review(env)
        self.assertEqual(1, len(env.reviewer.calls))
        self.assertEqual({}, env.controller().state["rounds_completed"])
        self.assertIn("no further reviewer attempt was launched", str(out))
        self.assertNotIn("no reviewer was launched", str(out))
        notices = [c["body"] for c in env.gh.comments_list if "— paused —" in c["body"]]
        self.assertTrue(notices and "no further reviewer attempt was launched" in notices[-1], notices[-1:])

    def test_the_integrity_cause_is_saved_before_retirement_is_attempted(self):  # R13-F4
        env = self.fixed()
        ctl = env.controller()
        ctl.run_gate("smoke", ["--scenario", "save_load"])  # the local scenario stays valid
        env.reviewer.script = [{"decision": "ready_for_owner_review"}]
        code, out = self.review(env)
        self.assertEqual(0, code, out)
        enrollment = env.controller().state["enrollment_id"]

        def crash_after_receipt(record):  # the handoff receipt is posted, then finalization is interrupted
            if "awaiting owner review" in record["body"]:
                env.gh.on_post = None
                raise KeyboardInterrupt("simulated interruption after the handoff receipt was posted")
        env.gh.on_post = crash_after_receipt
        with self.assertRaises(KeyboardInterrupt):
            t.run_cli(env, ["finalize", "--enrollment", enrollment])
        ctl = env.controller()
        ctl.state["limits"]["max_review_rounds_per_checkpoint"] = 1  # at the cap
        ctl.save()
        request = next(c for c in env.gh.comments_list if "review request — round 1" in c["body"])
        request["body"] += "\nedited on GitHub after it was posted"  # SIMULATED: an altered published record
        post = env.gh.post_comment
        refused = {"on": True}

        def refuse_corrections(number, body_file):
            if refused["on"] and "correction" in Path(body_file).read_text(encoding="utf-8"):
                raise ar.NotDelivered("simulated rejection of the retirement correction")
            return post(number, body_file)
        env.gh.post_comment = refuse_corrections
        t.run_cli(env, ["finalize", "--enrollment", enrollment])  # the restarted finalization
        state = env.controller().state  # reloaded
        self.assertTrue(any("missing or altered" in c for c in state.get("held_causes") or []))
        refused["on"] = False
        t.run_cli(env, ["settle-publications", "--enrollment", enrollment])
        amendment = env.root / "amendment.md"
        amendment.write_bytes(b"Owner amendment (simulated): also add a CHANGELOG entry.\n")
        ar.resume_command(env.controller(), "an unrelated amendment", amendment_file=str(amendment))
        state = env.controller().state
        self.assertEqual(1, state["amendments"]["current"])
        self.assertEqual("BLOCKED", state["status"])
        for cause in ("missing or altered", "exhausted"):
            self.assertIn(cause, state["status_reason"])

    def test_private_diagnostics_never_reach_public_text(self):  # R13-F2 (rounds 14, 15)
        env, enrollment = self.capped_superseded_handoff()
        private = "PRIVATE-DIAGNOSTIC-" + "9c1e"
        real_edit, real_post = env.gh.edit_body, env.gh.post_comment
        rejections = {"edit": 0, "post": 0}
        refused = {"on": True}

        def rejected_edit(number, body_file):
            if not refused["on"] or rejections["edit"]:  # the first edit fails; the rest are delivered
                return real_edit(number, body_file)
            rejections["edit"] += 1
            raise ar.CommandError(["gh", "pr", "edit", "7", "--body-file", "x"],
                                  argparse.Namespace(stderr=f"HTTP 502 {private}", stdout="", returncode=1))

        def rejected_correction(number, body_file):
            if refused["on"] and "correction" in Path(body_file).read_text(encoding="utf-8"):
                rejections["post"] += 1
                raise ar.CommandError(["gh", "api", "comments"],
                                      argparse.Namespace(stderr=f"HTTP 502 {private}", stdout="", returncode=1))
            return real_post(number, body_file)
        env.gh.edit_body, env.gh.post_comment = rejected_edit, rejected_correction
        for attempt in (1, 2):  # the same correction POST fails on two capped resumes (the second as instructed)
            before = dict(rejections)
            t.run_cli(env, ["resume", "--enrollment", enrollment, "--reason", f"retry {attempt}"]
                      + (["--resend-undelivered"] if attempt == 2 else []))
            self.assertGreater(rejections["post"], before["post"], attempt)  # the POST was rejected on this resume
        refused["on"] = False  # delivery restored
        for _ in (1, 2):
            t.run_cli(env, ["settle-publications", "--enrollment", enrollment])
        state = env.controller().state
        self.assertEqual("BLOCKED", state["status"])
        bodies = [c["body"] for c in env.gh.comments_list]
        self.assertTrue(any("delivery of final-status-" in b and "-retired" in b for b in bodies))  # the operation
        self.assertTrue(any("missing or altered" in b and "exhausted" in b for b in bodies))  # and the held causes
        outbox = "".join(q.read_text(encoding="utf-8") for q in (env.controller().dir / "outbox").glob("*.md"))
        self.assertNotIn(private, outbox)
        self.assertFalse([b for b in bodies if private in b])
        self.assertNotIn(private, env.gh.body)

    def test_a_late_hosted_check_failure_stays_private(self):  # R13-F2 (round 15)
        env = self.fixed()
        ctl = env.controller()
        ctl.run_gate("smoke", ["--scenario", "save_load"])
        env.reviewer.script = [{"decision": "ready_for_owner_review"}]
        code, out = self.review(env)
        self.assertEqual(0, code, out)
        private = "PRIVATE-DIAGNOSTIC-" + "4b7d"

        def failing_lookup(sha):
            raise ar.CommandError(["gh", "api", "check-runs"],
                                  argparse.Namespace(stderr=f"HTTP 502 {private}", stdout="", returncode=1))
        env.gh.commit_checks = failing_lookup
        enrollment = env.controller().state["enrollment_id"]
        t.run_cli(env, ["finalize", "--enrollment", enrollment])
        for _ in (1, 2):
            t.run_cli(env, ["settle-publications", "--enrollment", enrollment])
        bodies = [c["body"] for c in env.gh.comments_list]
        self.assertTrue(any("hosted-check inventory unavailable" in b for b in bodies + [env.gh.body]))
        self.assertFalse([b for b in bodies if private in b])
        self.assertNotIn(private, env.gh.body)
        outbox = "".join(q.read_text(encoding="utf-8") for q in (env.controller().dir / "outbox").glob("*.md"))
        self.assertNotIn(private, outbox)
        self.assertIn(private, json.dumps(env.controller().state))  # the diagnostic is kept in local state

    def test_the_final_check_opens_every_staged_pair(self):  # R14-F1
        check = {"argv": [sys.executable, "-c", "print('checked')"], "timeout_minutes": 5}
        env = self.make(SAVE_LOAD, gates={"smoke": SMOKE, "check": check})
        ctl = env.controller()
        ctl.state["project"]["required_gates"] = ["check"]
        ctl.save()
        env.commit("feature.txt", "fixed\n", "repair save/load")
        env.push()
        ctl = env.controller()
        ctl.run_gate("smoke", ["--scenario", "save_load"])
        checked = ctl.run_gate("check")
        real = ar.Controller.staged_evidence_changes
        seen = {}

        def lose_staged_then_compare(controller, *args, **kwargs):  # only the independent gate's snapshot log
            if not seen.get("lost"):
                seen["lost"] = True
                (controller._staged["inbox"] / "evidence" / checked["log"]).unlink()
            return real(controller, *args, **kwargs)
        env.reviewer.script = [{"decision": "ready_for_owner_review"}]
        with mock.patch.object(ar.Controller, "staged_evidence_changes", lose_staged_then_compare):
            code, out = self.review(env)
        self.assertTrue(seen.get("lost"))
        self.assertEqual((ar.EXIT_PAUSED, 0), (code, len(env.reviewer.calls)), out)  # the gate pause
        enrollment = env.controller().state["enrollment_id"]
        t.run_cli(env, ["resume", "--enrollment", enrollment, "--reason", "recover"])
        files = {}
        env.reviewer.during_run = lambda: files.update(
            {p.name: p.read_bytes() for p in (Path(env.reviewer.calls[-1]["workdir"]) / ".agent-review-inputs"
                                              / "evidence").iterdir()})
        code, out = self.review(env)
        self.assertEqual(0, code, out)
        self.assertIn(checked["log"], files)  # both pairs readable at dispatch
        self.assertTrue(any(name.endswith(".log") and name != checked["log"] for name in files))

    def test_total_loss_of_the_sole_scenario_run_recovers_in_the_same_run(self):  # R14-F2
        env = self.headless_env()
        ctl = env.controller()
        ctl.state["project"]["required_gates"] = ["smoke"]
        ctl.save()
        runs = []

        def work(e):
            e.commit("feature.txt", "fixed\n", "repair save/load")
            e.push()
            runs.append(e.controller().run_gate("smoke", ["--scenario", "save_load"]))
            return t.report(e, "final")

        def reverify(e):
            runs.append(e.controller().run_gate("smoke", ["--scenario", "save_load"]))
            return t.report(e, "final")
        env.developer.script = [work, reverify]
        env.reviewer.script = [{"decision": "ready_for_owner_review"}]
        real = ar.Controller.staged_evidence_changes
        done = {"lost": False}

        def lose_everything_then_compare(controller, *args, **kwargs):  # receipt, log and start marker
            if not done["lost"]:
                done["lost"] = True
                evidence = env.dir / "evidence"
                (evidence / runs[0]["log"]).unlink()
                (evidence / (runs[0]["log"][:-len(".log")] + ".json")).unlink()
                for marker in evidence.glob("*.pending"):
                    if ar.read_json(marker).get("run_id") == runs[0]["run_id"]:
                        marker.unlink()
            return real(controller, *args, **kwargs)
        with mock.patch.object(ar.Controller, "staged_evidence_changes", lose_everything_then_compare):
            code, out = t.run_cli(env, ["run", "--enrollment", env.controller().state["enrollment_id"]])
        self.assertEqual(0, code, out)
        self.assertEqual((2, 1), (len(env.developer.calls), len(env.reviewer.calls)))  # re-verified, then dispatched

    def test_an_interrupted_preparation_is_never_reported_as_a_reviewer_run(self):  # R14-F3
        check = {"argv": [sys.executable, "-c", "print('checked')"], "timeout_minutes": 5}
        env = self.make(SAVE_LOAD, gates={"smoke": SMOKE, "check": check})
        ctl = env.controller()
        ctl.state["project"]["required_gates"] = ["check"]
        ctl.save()
        env.commit("feature.txt", "fixed\n", "repair save/load")
        env.push()
        ctl = env.controller()
        save = ctl.run_gate("smoke", ["--scenario", "save_load"])
        checked = ctl.run_gate("check")

        def interrupted(controller, *args, **kwargs):  # the attempt is saved; preparation is interrupted
            raise KeyboardInterrupt("simulated interruption during reviewer input preparation")
        self.assertIsNone(ctl.accept_report(t.report(env, "final")))
        ctl.transition("review", "t")
        with mock.patch.object(ar.Controller, "write_review_inputs", interrupted), \
                self.assertRaises(KeyboardInterrupt):
            ctl.review_round()
        for run in (save, checked):
            (ctl.dir / "evidence" / run["log"]).unlink()
        enrollment = env.controller().state["enrollment_id"]
        code, out = t.run_cli(env, ["resume", "--enrollment", enrollment, "--reason", "recover after interruption"])
        self.assertEqual(0, len(env.reviewer.calls))
        self.assertNotIn("an earlier attempt ran", str(out))
        notices = [c["body"] for c in env.gh.comments_list if "— paused —" in c["body"] or "— blocked —" in c["body"]]
        self.assertFalse([b for b in notices if "an earlier attempt ran" in b])

    def test_a_late_integrity_failure_queues_its_retraction(self):  # R14-F4
        env = self.fixed()
        ctl = env.controller()
        ctl.run_gate("smoke", ["--scenario", "save_load"])  # the local scenario stays valid
        env.reviewer.script = [{"decision": "ready_for_owner_review"}]
        code, out = self.review(env)
        self.assertEqual(0, code, out)
        ctl = env.controller()
        ctl.state["limits"]["max_review_rounds_per_checkpoint"] = 1
        ctl.save()
        edit = env.gh.edit_body
        phase = {"edits": 0, "reject": True}

        def edits(number, body_file):
            phase["edits"] += 1
            if phase["edits"] == 1:  # the awaiting-owner-review edit succeeds; the request is then altered
                edit(number, body_file)
                request = next(c for c in env.gh.comments_list if "review request — round 1" in c["body"])
                request["body"] += "\nedited on GitHub after it was posted"
                return
            if phase["reject"]:  # the corrective edit is rejected
                raise ar.CommandError(["gh", "pr", "edit"], argparse.Namespace(stderr="HTTP 502", stdout="",
                                                                                returncode=1))
            edit(number, body_file)
        env.gh.edit_body = edits
        enrollment = env.controller().state["enrollment_id"]
        code, out = t.run_cli(env, ["finalize", "--enrollment", enrollment])
        self.assertNotEqual(0, code, out)
        state = env.controller().state
        self.assertTrue(any("missing or altered" in c for c in state.get("held_causes") or []))
        phase["reject"] = False  # delivery restored
        for _ in (1, 2):
            t.run_cli(env, ["settle-publications", "--enrollment", enrollment])
        self.assertNotIn("awaiting owner review", env.gh.body.split("agent-review:status:start")[-1].split(
            "agent-review:status:end")[0])  # the PR status is corrected
        state = env.controller().state
        receipts = [k for k in state["publications"] if k.startswith("final-status-") and ar.VERDICT_KEY_RE.match(k)]
        self.assertTrue(receipts and all(state["publications"][k]["state"] == "superseded" for k in receipts))
        corrections = [c for c in env.gh.comments_list if "is not current" in c["body"]]
        self.assertEqual(len(receipts), len(corrections))  # one retraction per retired receipt
        self.assertIsNone(state.get("ready_review"))
        amendment = env.root / "amendment.md"
        amendment.write_bytes(b"Owner amendment (simulated): also add a CHANGELOG entry.\n")
        ar.resume_command(env.controller(), "an unrelated amendment", amendment_file=str(amendment))
        state = env.controller().state
        self.assertEqual(1, state["amendments"]["current"])
        self.assertIn("missing or altered", state["status_reason"])

    def test_an_interruption_after_the_retraction_is_queued_completes_it(self):  # R14-F4 (round 15)
        env = self.fixed()
        ctl = env.controller()
        ctl.run_gate("smoke", ["--scenario", "save_load"])
        env.reviewer.script = [{"decision": "ready_for_owner_review"}]
        code, out = self.review(env)
        self.assertEqual(0, code, out)
        edit = env.gh.edit_body

        def edit_then_alter(number, body_file):  # the awaiting-owner-review edit lands; the request is altered
            edit(number, body_file)
            env.gh.edit_body = edit
            request = next(c for c in env.gh.comments_list if "review request — round 1" in c["body"])
            request["body"] += "\nedited on GitHub after it was posted"
        env.gh.edit_body = edit_then_alter
        real_settle = ar.Controller.settle_publications

        def crash_once_queued(controller, *args, **kwargs):
            if any(k.endswith("-retired") for k in controller.state.get("publications", {})):
                ar.Controller.settle_publications = real_settle
                raise KeyboardInterrupt("simulated interruption after the retraction was queued")
            return real_settle(controller, *args, **kwargs)
        enrollment = env.controller().state["enrollment_id"]
        with mock.patch.object(ar.Controller, "settle_publications", crash_once_queued), \
                self.assertRaises(KeyboardInterrupt):
            t.run_cli(env, ["finalize", "--enrollment", enrollment])
        state = env.controller().state  # reloaded
        receipts = [k for k in state["publications"] if k.startswith("final-status-") and ar.VERDICT_KEY_RE.match(k)]
        self.assertTrue(receipts and all(state["publications"][k]["state"] == "superseded" for k in receipts))
        self.assertIsNone(state.get("ready_review"))
        for _ in (1, 2):
            t.run_cli(env, ["settle-publications", "--enrollment", enrollment])
        corrections = [c for c in env.gh.comments_list if "is not current" in c["body"]]
        self.assertEqual(len(receipts), len(corrections))
        section = env.gh.body.split("agent-review:status:start")[-1].split("agent-review:status:end")[0]
        self.assertNotIn("awaiting owner review", section)

    def test_a_missing_sibling_invocation_pauses_dispatch(self):  # R15-F1
        env = self.make(SAVE_LOAD, gates={"smoke": SMOKE})
        ctl = env.controller()
        ctl.state["project"]["required_gates"] = ["smoke"]
        ctl.save()
        env.commit("feature.txt", "fixed\n", "repair save/load")
        env.push()
        ctl = env.controller()
        ctl.run_gate("smoke", ["--scenario", "save_load"])
        whole = ctl.run_gate("smoke")  # the unfiltered invocation of the same required gate
        evidence = ctl.dir / "evidence"
        receipt = evidence / (whole["log"][:-len(".log")] + ".json")
        markers = [m for m in evidence.glob("*.pending") if ar.read_json(m).get("run_id") == whole["run_id"]]
        kept = {path: path.read_bytes() for path in [receipt] + markers}
        real = ar.Controller.staged_evidence_changes
        seen = {}

        def lose_then_compare(controller, *args, **kwargs):  # its receipt and start marker, at the final comparison
            if not seen.get("lost"):
                seen["lost"] = True
                for path in kept:
                    path.unlink()
            return real(controller, *args, **kwargs)
        env.reviewer.script = [{"decision": "ready_for_owner_review"}]
        with mock.patch.object(ar.Controller, "staged_evidence_changes", lose_then_compare):
            code, out = self.review(env)
        self.assertTrue(seen.get("lost"))
        self.assertEqual((ar.EXIT_PAUSED, 0), (code, len(env.reviewer.calls)), out)
        for path, data in kept.items():  # restored
            path.write_bytes(data)
        enrollment = env.controller().state["enrollment_id"]
        t.run_cli(env, ["resume", "--enrollment", enrollment, "--reason", "evidence restored"])
        code, out = self.review(env)
        self.assertEqual((0, 1), (code, len(env.reviewer.calls)), out)

    def test_the_reviewer_request_file_carries_the_scenarios(self):  # R15-F2
        env = self.headless_env()
        ctl = env.controller()
        ctl.state["project"]["required_gates"] = ["smoke"]
        ctl.save()

        def work(e):
            e.commit("feature.txt", "fixed\n", "repair save/load")
            e.push()
            e.controller().run_gate("smoke", ["--scenario", "save_load"])
            return t.report(e, "final")

        def reverify(e):
            e.controller().run_gate("smoke", ["--scenario", "save_load"])
            return t.report(e, "final")
        env.developer.script = [work, reverify]
        env.reviewer.script = [{"decision": "ready_for_owner_review"}]
        seen = {}
        env.reviewer.during_run = lambda: seen.update(json.loads(
            (Path(env.reviewer.calls[-1]["workdir"]) / ".agent-review-inputs" / "request.json").read_text(
                encoding="utf-8")))
        real = ar.Controller.staged_evidence_changes
        done = {"edited": False}

        def drop_reference_then_compare(controller, *args, **kwargs):  # only the reviewer's copy of the request
            if not done["edited"]:
                done["edited"] = True
                staged = controller._staged["inbox"] / "request.json"
                data = json.loads(staged.read_text(encoding="utf-8"))
                data["required_scenarios"] = []
                staged.write_text(json.dumps(data), encoding="utf-8")
            return real(controller, *args, **kwargs)
        with mock.patch.object(ar.Controller, "staged_evidence_changes", drop_reference_then_compare):
            code, out = t.run_cli(env, ["run", "--enrollment", env.controller().state["enrollment_id"]])
        self.assertEqual(0, code, out)
        self.assertEqual((2, 1), (len(env.developer.calls), len(env.reviewer.calls)))  # refused, then dispatched
        bound = seen.get("required_scenarios") or []
        self.assertTrue(bound and bound[0].get("observations"))  # read from the reviewer's own workspace
        self.assertTrue(any("save/load round trip: ok" in json.dumps(o) for o in bound[0]["observations"]))

    def test_a_restarted_finalization_corrects_an_advertised_handoff(self):  # R15-F3
        env = self.fixed()
        ctl = env.controller()
        ctl.run_gate("smoke", ["--scenario", "save_load"])  # the local scenario stays valid
        env.reviewer.script = [{"decision": "ready_for_owner_review"}]
        code, out = self.review(env)
        self.assertEqual(0, code, out)
        edit = env.gh.edit_body

        def edit_then_crash(number, body_file):  # GitHub applies the edit; the controller is interrupted
            edit(number, body_file)
            if "awaiting owner review" in Path(body_file).read_text(encoding="utf-8"):
                env.gh.edit_body = edit
                raise KeyboardInterrupt("simulated interruption after the awaiting-owner-review edit")
        env.gh.edit_body = edit_then_crash
        enrollment = env.controller().state["enrollment_id"]
        with self.assertRaises(KeyboardInterrupt):
            t.run_cli(env, ["finalize", "--enrollment", enrollment])
        self.assertIn("awaiting owner review", env.gh.body)
        request = next(c for c in env.gh.comments_list if "review request — round 1" in c["body"])
        request["body"] += "\nedited on GitHub after it was posted"  # SIMULATED: an altered published record
        t.run_cli(env, ["finalize", "--enrollment", enrollment])  # the restarted finalization
        for _ in (1, 2):
            t.run_cli(env, ["settle-publications", "--enrollment", enrollment])
        section = env.gh.body.split("agent-review:status:start")[-1].split("agent-review:status:end")[0]
        self.assertNotIn("awaiting owner review", section)
        state = env.controller().state
        receipts = [k for k in state["publications"] if k.startswith("final-status-") and ar.VERDICT_KEY_RE.match(k)]
        self.assertTrue(receipts and all(state["publications"][k]["state"] == "superseded" for k in receipts))

    def test_a_timed_out_edit_never_publishes_its_command_line(self):  # R13-F2 (round 16)
        env, enrollment = self.capped_superseded_handoff()
        real_edit = env.gh.edit_body
        timeouts, paths = {"on": True, "count": 0}, []

        def timed_out(number, body_file):
            if not timeouts["on"]:
                return real_edit(number, body_file)
            timeouts["count"] += 1
            paths.append(str(body_file))
            raise subprocess.TimeoutExpired(["gh", "pr", "edit", str(number), "--body-file", str(body_file)], 120)
        env.gh.edit_body = timed_out
        for attempt in (1, 2):  # the queued edit times out, including on the second capped resume
            t.run_cli(env, ["resume", "--enrollment", enrollment, "--reason", f"retry {attempt}"]
                      + (["--resend-undelivered"] if attempt == 2 else []))
        self.assertTrue(timeouts["count"] and paths)
        timeouts["on"] = False
        for _ in (1, 2):
            t.run_cli(env, ["settle-publications", "--enrollment", enrollment])
        bodies = [c["body"] for c in env.gh.comments_list]
        self.assertTrue(any("TimeoutExpired" in b for b in bodies))  # the failed operation is identified
        self.assertTrue(any("missing or altered" in b for b in bodies))  # with the held causes
        public = "".join(bodies) + env.gh.body + "".join(
            q.read_text(encoding="utf-8") for q in (env.controller().dir / "outbox").glob("*.md"))
        for path in set(paths):
            self.assertNotIn(path, public)
            self.assertNotIn(Path(path).name, public)
        self.assertNotIn("--body-file", public)
        label = ar.CommandError(["git", "-C", "C:/private/WORKTREE-MARKER", "diff", "--stat"],
                                argparse.Namespace(stderr="", stdout="", returncode=1)).command
        self.assertEqual("git diff", label)

    def handoff_edit_then_crash(self, env):
        edit = env.gh.edit_body

        def edit_then_crash(number, body_file):  # GitHub applies the edit; the controller is interrupted
            edit(number, body_file)
            if "awaiting owner review" in Path(body_file).read_text(encoding="utf-8"):
                env.gh.edit_body = edit
                raise KeyboardInterrupt("simulated interruption after the awaiting-owner-review edit")
        env.gh.edit_body = edit_then_crash
        enrollment = env.controller().state["enrollment_id"]
        with self.assertRaises(KeyboardInterrupt):
            t.run_cli(env, ["finalize", "--enrollment", enrollment])
        self.assertIn("awaiting owner review", env.gh.body)
        return enrollment

    def assert_handoff_retracted(self, env, enrollment):
        for _ in (1, 2):
            t.run_cli(env, ["settle-publications", "--enrollment", enrollment])
        section = env.gh.body.split("agent-review:status:start")[-1].split("agent-review:status:end")[0]
        self.assertNotIn("awaiting owner review", section)
        state = env.controller().state
        receipts = [k for k in state["publications"] if k.startswith("final-status-") and ar.VERDICT_KEY_RE.match(k)]
        self.assertTrue(receipts and all(state["publications"][k]["state"] == "superseded" for k in receipts))
        retractions = [c for c in env.gh.comments_list if "is not current" in c["body"]]
        self.assertEqual(len(receipts), len(retractions))  # one per receipt

    def ready_fixture(self):
        env = self.fixed()
        ctl = env.controller()
        ctl.run_gate("smoke", ["--scenario", "save_load"])  # the local scenario stays valid
        env.reviewer.script = [{"decision": "ready_for_owner_review"}]
        code, out = self.review(env)
        self.assertEqual(0, code, out)
        return env

    def handed_off_scenario(self):
        env = self.ready_fixture()
        enrollment = env.controller().state["enrollment_id"]
        code, out = t.run_cli(env, ["finalize", "--enrollment", enrollment])
        self.assertEqual((0, "AWAITING_OWNER_REVIEW"), (code, out.get("result")), out)
        return env, enrollment, env.controller().state["handoff"], len(env.reviewer.calls)

    @contextlib.contextmanager
    def origin_unavailable(self, env):
        """A real transport outage: the disposable bare origin is moved away (both the feature and target refs
        become unreadable), while the simulated GitHub keeps serving its last PR view."""
        real_pr, last, away = env.gh.pr, {}, env.origin.with_name("origin-away.git")

        def pr(number):
            if env.origin.exists():
                last["data"] = real_pr(number)
            return dict(last["data"])
        env.gh.pr = pr
        pr(env.controller().state["pr"]["number"])
        env.origin.rename(away)
        try:
            yield
        finally:
            away.rename(env.origin)
            env.gh.pr = real_pr

    @staticmethod
    def bound_logs_removed(env):
        for log in (env.controller().dir / "evidence").glob("gate-smoke-*.log"):
            log.unlink()  # the completed handoff's bound save/load log is gone

    def assert_retired_once(self, env, enrollment, reviews):
        for _ in (1, 2):
            t.run_cli(env, ["settle-publications", "--enrollment", enrollment])
        state = env.controller().state
        self.assertIsNone(state.get("handoff"))
        self.assertEqual(1, len([c for c in env.gh.comments_list if "is not current" in c["body"]]))
        self.assertEqual(reviews, len(env.reviewer.calls))

    def test_an_unreadable_branch_still_lets_lost_evidence_retire_a_handoff(self):  # R27-F1, R29-F4
        env, enrollment, handoff, reviews = self.handed_off_scenario()
        with self.origin_unavailable(env):
            code, out = t.run_cli(env, ["resume", "--enrollment", enrollment, "--reason", "check"])
        self.assertEqual(ar.EXIT_USAGE, code, out)  # the outage alone: held, the handoff unchanged
        self.assertEqual(handoff, env.controller().state["handoff"])
        self.assertEqual(0, len([c for c in env.gh.comments_list if "is not current" in c["body"]]))
        self.bound_logs_removed(env)
        with self.origin_unavailable(env):
            code, out = t.run_cli(env, ["status", "--enrollment", enrollment, "--remote"])
            self.assertIs(False, out["handoff_current"], out)  # stale despite the unreadable repository
            t.run_cli(env, ["resume", "--enrollment", enrollment, "--reason", "check again"])
        self.assert_retired_once(env, enrollment, reviews)

    def shallow_at(self, env, commit):
        common = Path(t.git(env.work, "rev-parse", "--git-common-dir"))
        path = (common if common.is_absolute() else env.work / common) / "shallow"
        path.write_text(commit + "\n", encoding="utf-8")  # SIMULATED: a real shallow boundary at this commit
        return path

    def test_a_hidden_merge_base_alone_holds_the_handoff(self):  # R27-F1 (round 29)
        env, enrollment, handoff, reviews = self.handed_off_scenario()
        shallow = self.shallow_at(env, handoff["H"])  # the target tip stays readable; H's ancestry is hidden
        try:
            self.assertNotEqual(0, subprocess.run(["git", "-C", str(env.work), "merge-base", handoff["H"], "master"],
                                                  capture_output=True).returncode)
            code, out = t.run_cli(env, ["resume", "--enrollment", enrollment, "--reason", "check"])
            self.assertEqual(ar.EXIT_USAGE, code, out)  # inconclusive alone: held
            self.assertEqual(handoff, env.controller().state["handoff"])
            self.bound_logs_removed(env)
            code, out = t.run_cli(env, ["status", "--enrollment", enrollment, "--remote"])
            self.assertIs(False, out["handoff_current"], out)
            t.run_cli(env, ["resume", "--enrollment", enrollment, "--reason", "check again"])
        finally:
            shallow.unlink()
        self.assert_retired_once(env, enrollment, reviews)

    def test_an_unreadable_comparison_tree_holds_or_retires_by_the_evidence(self):  # R27-F1 (round 30)
        env, enrollment, handoff, reviews = self.handed_off_scenario()
        tree = t.git(env.work, "rev-parse", f"{handoff['H']}^{{tree}}")
        common = Path(t.git(env.work, "rev-parse", "--git-common-dir"))
        loose = (common if common.is_absolute() else env.work / common) / "objects" / tree[:2] / tree[2:]
        self.assertTrue(loose.is_file())
        hidden = loose.with_name(loose.name + ".away")
        loose.rename(hidden)  # SIMULATED: the reviewed source's tree cannot be read (a real Git failure)
        try:
            code, out = t.run_cli(env, ["resume", "--enrollment", enrollment, "--reason", "check"])
            self.assertEqual(ar.EXIT_USAGE, code, out)  # inconclusive alone: held
            self.assertEqual(handoff, env.controller().state["handoff"])
            self.bound_logs_removed(env)
            code, out = t.run_cli(env, ["status", "--enrollment", enrollment, "--remote"])
            self.assertIs(False, out["handoff_current"], out)
            t.run_cli(env, ["resume", "--enrollment", enrollment, "--reason", "check again"])
        finally:
            hidden.rename(loose)
        self.assert_retired_once(env, enrollment, reviews)

    def test_only_the_exact_branch_decides_a_receipt(self):  # R30-F1
        env = self.ready_fixture()
        enrollment, receipts = self.interrupt_during_receipt_post(env)  # the enrolled branch stays at its archive
        other = env.root / "other"
        subprocess.run(["git", "clone", "--quiet", "-b", env.branch, str(env.origin), str(other)], check=True)
        (other / "x.txt").write_text("x", encoding="utf-8")
        t.git(other, "add", "x.txt")
        t.git(other, "-c", "user.name=T", "-c", "user.email=t@e.invalid", "commit", "--quiet", "-m", "elsewhere")
        backup = f"refs/heads/backup/refs/heads/{env.branch}"  # a suffix-matching branch, listed first
        t.git(other, "push", "--quiet", "origin", f"HEAD:{backup}")
        listed = t.git(env.work, "ls-remote", "--heads", "origin", f"refs/heads/{env.branch}").splitlines()
        self.assertEqual(backup, listed[0].split("\t")[1])
        for _ in (1, 2):
            code, out = t.run_cli(env, ["settle-publications", "--enrollment", enrollment])
            self.assertEqual("settled", out["result"], out)
        self.assertEqual(0, self.corrections(env))
        self.assertEqual("posted", env.controller().state["publications"][receipts[-1]]["state"])
        t.git(other, "push", "--quiet", "origin", f"HEAD:refs/heads/{env.branch}")  # the enrolled branch moves
        for _ in (1, 2):
            t.run_cli(env, ["settle-publications", "--enrollment", enrollment])
        self.assertEqual(1, self.corrections(env))

    def test_a_hidden_merge_base_never_hides_genuine_movement(self):  # R27-F1 (round 29)
        env, enrollment, handoff, reviews = self.handed_off_scenario()
        other = env.root / "other"
        subprocess.run(["git", "clone", "--quiet", "-b", env.branch, str(env.origin), str(other)], check=True)
        (other / "x.txt").write_text("x", encoding="utf-8")
        t.git(other, "add", "x.txt")
        t.git(other, "-c", "user.name=T", "-c", "user.email=t@e.invalid", "commit", "--quiet", "-m", "material")
        t.git(other, "push", "--quiet", "origin", env.branch)
        shallow = self.shallow_at(env, handoff["H"])
        try:
            t.run_cli(env, ["resume", "--enrollment", enrollment, "--reason", "check"])
        finally:
            shallow.unlink()
        self.assert_retired_once(env, enrollment, reviews)

    @staticmethod
    def alter_request(env):
        request = next(c for c in env.gh.comments_list if "review request — round 1" in c["body"])
        request["body"] += "\nedited on GitHub after it was posted"  # SIMULATED: an altered published record

    def test_a_restart_corrects_the_handoff_without_reading_the_body(self):  # R15-F3 (round 16)
        env = self.ready_fixture()
        enrollment = self.handoff_edit_then_crash(env)
        self.alter_request(env)
        real_pr = env.gh.pr
        failed = {"once": False}

        def pr_once_failing(number):  # the body lookup fails once during the restart
            if not failed["once"] and any(f.function == "finalize" for f in __import__("inspect").stack()):
                failed["once"] = True
                raise ar.CommandError(["gh", "pr", "view"], argparse.Namespace(stderr="HTTP 502", stdout="",
                                                                                returncode=1))
            return real_pr(number)
        env.gh.pr = pr_once_failing
        t.run_cli(env, ["finalize", "--enrollment", enrollment])
        self.assertTrue(failed["once"])  # the restart stopped on the failed read; settlement alone must correct it
        self.assert_handoff_retracted(env, enrollment)

    def test_a_restart_detected_by_the_post_receipt_check_corrects_the_handoff(self):  # R15-F3 (round 16)
        env = self.ready_fixture()
        enrollment = self.handoff_edit_then_crash(env)
        real_publish = ar.Controller.publish
        done = {"altered": False}

        def publish_then_alter(controller, key, *args, **kwargs):  # after the first readiness check passed
            out = real_publish(controller, key, *args, **kwargs)
            if key.startswith("final-status-") and not done["altered"]:
                done["altered"] = True
                self.alter_request(env)
            return out
        with mock.patch.object(ar.Controller, "publish", publish_then_alter):
            t.run_cli(env, ["finalize", "--enrollment", enrollment])
        self.assertTrue(done["altered"])
        state = env.controller().state  # reloaded
        self.assertIsNone(state.get("ready_review"))
        self.assert_handoff_retracted(env, enrollment)

    def test_a_staged_request_naming_another_candidate_is_never_reviewed(self):  # R16-F1
        env = self.headless_env()
        ctl = env.controller()
        ctl.state["project"]["required_gates"] = ["smoke"]
        ctl.save()

        def work(e):
            e.commit("feature.txt", "fixed\n", "repair save/load")
            e.push()
            e.controller().run_gate("smoke", ["--scenario", "save_load"])
            return t.report(e, "final")

        def reverify(e):
            e.controller().run_gate("smoke", ["--scenario", "save_load"])
            return t.report(e, "final")
        env.developer.script = [work, reverify]
        env.reviewer.script = [{"decision": "ready_for_owner_review"}]
        seen = {}
        env.reviewer.during_run = lambda: seen.update(json.loads(
            (Path(env.reviewer.calls[-1]["workdir"]) / ".agent-review-inputs" / "request.json").read_text(
                encoding="utf-8")))
        real = ar.Controller.staged_evidence_changes
        done = {"edited": False}

        def rename_candidate_then_compare(controller, *args, **kwargs):  # only H, in the reviewer's request copy
            if not done["edited"]:
                done["edited"] = True
                staged = controller._staged["inbox"] / "request.json"
                data = json.loads(staged.read_text(encoding="utf-8"))
                data["H"] = "0" * 40
                staged.write_text(json.dumps(data), encoding="utf-8")
            return real(controller, *args, **kwargs)
        with mock.patch.object(ar.Controller, "staged_evidence_changes", rename_candidate_then_compare):
            code, out = t.run_cli(env, ["run", "--enrollment", env.controller().state["enrollment_id"]])
        self.assertEqual(0, code, out)
        self.assertEqual((2, 1), (len(env.developer.calls), len(env.reviewer.calls)))  # refused, then dispatched
        state = env.controller().state
        self.assertEqual(state["rounds"][-1]["H"], seen.get("H"))  # the reviewer read the right candidate
        self.assertTrue(any("save/load round trip: ok" in json.dumps(o)
                            for o in (seen.get("required_scenarios") or [{}])[0].get("observations", [])))

    def test_an_interrupted_late_invalidation_holds_further_work(self):  # R16-F2
        env = self.ready_fixture()
        edit = env.gh.edit_body

        def edit_then_alter(number, body_file):
            edit(number, body_file)
            env.gh.edit_body = edit
            self.alter_request(env)
        env.gh.edit_body = edit_then_alter
        real_settle = ar.Controller.settle_publications

        def crash_once_queued(controller, *args, **kwargs):
            if any(k.endswith("-retired") for k in controller.state.get("publications", {})):
                ar.Controller.settle_publications = real_settle
                raise KeyboardInterrupt("simulated interruption after the retraction was queued")
            return real_settle(controller, *args, **kwargs)
        enrollment = env.controller().state["enrollment_id"]
        with mock.patch.object(ar.Controller, "settle_publications", crash_once_queued), \
                self.assertRaises(KeyboardInterrupt):
            t.run_cli(env, ["finalize", "--enrollment", enrollment])
        state = env.controller().state  # reloaded, with review allowance left
        self.assertEqual("PAUSED", state["status"])
        self.assertTrue(any("missing or altered" in c for c in state.get("held_causes") or []))
        for _ in (1, 2):
            t.run_cli(env, ["settle-publications", "--enrollment", enrollment])
        developer, reviewer = len(env.developer.calls), len(env.reviewer.calls)
        code, out = t.run_cli(env, ["run", "--enrollment", enrollment])  # ordinary work before an owner resume
        self.assertNotEqual(0, code, out)
        code, out = self.review(env)
        self.assertNotEqual(0, code, out)
        self.assertEqual((developer, reviewer), (len(env.developer.calls), len(env.reviewer.calls)))
        state = env.controller().state
        self.assertEqual("PAUSED", state["status"])
        self.assertIn("material change after the ready review", state["status_reason"])

    def test_a_failed_receipt_lookup_cannot_roll_back_a_detected_failure(self):  # R17-F1
        env = self.ready_fixture()
        enrollment = env.controller().state["enrollment_id"]

        def crash_after_receipt(record):  # the handoff receipt is stored, then finalization is interrupted
            if "awaiting owner review" in record["body"]:
                env.gh.on_post = None
                raise KeyboardInterrupt("simulated interruption after the handoff receipt was posted")
        env.gh.on_post = crash_after_receipt
        with self.assertRaises(KeyboardInterrupt):
            t.run_cli(env, ["finalize", "--enrollment", enrollment])
        self.alter_request(env)
        real_readiness, real_comments = ar.Controller.readiness, env.gh.comments
        armed = {"on": False, "failed": 0}

        def readiness(controller, *args, **kwargs):  # once the alteration is detected, the next lookup fails
            reasons, notes = real_readiness(controller, *args, **kwargs)
            if reasons and not armed["failed"]:
                armed["on"] = True
            return reasons, notes

        def comments(number):  # the receipt reconciliation's GitHub listing
            if armed["on"]:
                armed.update(on=False, failed=1)
                raise ar.CommandError(["gh", "api", "comments"], argparse.Namespace(stderr="HTTP 502", stdout="",
                                                                                     returncode=1))
            return real_comments(number)
        env.gh.comments = comments
        with mock.patch.object(ar.Controller, "readiness", readiness):
            t.run_cli(env, ["finalize", "--enrollment", enrollment])  # the restarted finalization
        self.assertEqual(1, armed["failed"])  # the lookup after detection did fail
        env.gh.comments = real_comments
        state = env.controller().state  # reloaded
        self.assertTrue(any("missing or altered" in c for c in state.get("held_causes") or []))
        self.assert_handoff_retracted(env, enrollment)
        self.assertTrue(any("missing or altered" in c for c in env.controller().state.get("held_causes") or []))

    def test_a_failed_check_after_the_receipt_retracts_it(self):  # R17-F2
        env = self.ready_fixture()
        enrollment = env.controller().state["enrollment_id"]
        log = next(iter((env.controller().dir / "evidence").glob("gate-smoke-*.log")))
        real_pr = env.gh.pr
        armed = {"on": False}

        def lose_on_receipt(record):  # SIMULATED: the bound log is lost while the receipt is stored
            if "awaiting owner review" in record["body"]:
                env.gh.on_post = None
                log.unlink()
                armed["on"] = True

        def pr_once_failing(number):  # the next PR lookup fails once
            if armed["on"]:
                armed["on"] = False
                raise ar.CommandError(["gh", "pr", "view"], argparse.Namespace(stderr="HTTP 502", stdout="",
                                                                                returncode=1))
            return real_pr(number)
        env.gh.on_post, env.gh.pr = lose_on_receipt, pr_once_failing
        code, out = t.run_cli(env, ["finalize", "--enrollment", enrollment])
        self.assertNotEqual(0, code, out)
        for _ in (1, 2):  # reads restored
            t.run_cli(env, ["settle-publications", "--enrollment", enrollment])
        state = env.controller().state
        receipts = [k for k in state["publications"] if k.startswith("final-status-") and ar.VERDICT_KEY_RE.match(k)]
        self.assertTrue(receipts and all(state["publications"][k]["state"] == "superseded" for k in receipts))
        self.assertEqual(1, len([c for c in env.gh.comments_list if "is not current" in c["body"]]))
        self.assertIsNone(state.get("handoff"))
        self.assertNotEqual("AWAITING_OWNER_REVIEW", state["status"])

    def test_source_movement_on_replay_is_invalidated_durably(self):  # R17-F3
        env = self.ready_fixture()
        enrollment = self.handoff_edit_then_crash(env)
        env.commit("feature.txt", "late\n", "a source change after the handoff edit")
        env.push()
        real_settle = ar.Controller.settle_publications

        def crash_once_queued(controller, *args, **kwargs):  # interrupted right after the invalidation save
            if any(k.endswith("-retired") for k in controller.state.get("publications", {})):
                ar.Controller.settle_publications = real_settle
                raise KeyboardInterrupt("simulated interruption after the invalidation was saved")
            return real_settle(controller, *args, **kwargs)
        with mock.patch.object(ar.Controller, "settle_publications", crash_once_queued), \
                self.assertRaises(KeyboardInterrupt):
            t.run_cli(env, ["finalize", "--enrollment", enrollment])
        state = env.controller().state  # reloaded
        self.assertEqual("PAUSED", state["status"])
        self.assertIsNone(state.get("ready_review"))
        self.assert_handoff_retracted(env, enrollment)
        developer, reviewer = len(env.developer.calls), len(env.reviewer.calls)
        code, out = t.run_cli(env, ["run", "--enrollment", enrollment])  # before an owner resume
        self.assertNotEqual(0, code, out)
        self.assertEqual((developer, reviewer), (len(env.developer.calls), len(env.reviewer.calls)))
        self.assertEqual("PAUSED", env.controller().state["status"])

    def test_a_staged_request_naming_another_checkpoint_type_is_never_reviewed(self):  # R17-F4
        env = self.headless_env()
        ctl = env.controller()
        ctl.state["project"]["required_gates"] = ["smoke"]
        ctl.save()

        def work(e):
            e.commit("feature.txt", "fixed\n", "repair save/load")
            e.push()
            e.controller().run_gate("smoke", ["--scenario", "save_load"])
            return t.report(e, "final")

        def reverify(e):
            e.controller().run_gate("smoke", ["--scenario", "save_load"])
            return t.report(e, "final")
        env.developer.script = [work, reverify]
        env.reviewer.script = [{"decision": "ready_for_owner_review"}]
        seen = {}
        env.reviewer.during_run = lambda: seen.update(json.loads(
            (Path(env.reviewer.calls[-1]["workdir"]) / ".agent-review-inputs" / "request.json").read_text(
                encoding="utf-8")))
        real = ar.Controller.staged_evidence_changes
        done = {"edited": False}

        def retype_then_compare(controller, *args, **kwargs):  # only checkpoint_type, in the reviewer's copy
            if not done["edited"]:
                done["edited"] = True
                staged = controller._staged["inbox"] / "request.json"
                data = json.loads(staged.read_text(encoding="utf-8"))
                self.assertEqual("final", data["checkpoint_type"])
                data["checkpoint_type"] = "intermediate"
                staged.write_text(json.dumps(data), encoding="utf-8")
            return real(controller, *args, **kwargs)
        with mock.patch.object(ar.Controller, "staged_evidence_changes", retype_then_compare):
            code, out = t.run_cli(env, ["run", "--enrollment", env.controller().state["enrollment_id"]])
        self.assertEqual(0, code, out)
        self.assertEqual((2, 1), (len(env.developer.calls), len(env.reviewer.calls)))  # refused, then dispatched
        self.assertEqual("final", seen.get("checkpoint_type"))

    def test_an_ambiguous_receipt_keeps_its_retirement_obligation(self):  # R18-F1
        env = self.ready_fixture()
        enrollment = env.controller().state["enrollment_id"]
        log = next(iter((env.controller().dir / "evidence").glob("gate-smoke-*.log")))
        real_comments = env.gh.comments
        hidden = {"on": False}

        def store_then_lose(record):  # SIMULATED: GitHub stores the receipt, the response is lost, listing lags
            if "awaiting owner review" in record["body"]:
                env.gh.on_post = None
                hidden["on"] = True
                log.unlink()  # the bound evidence disappears meanwhile
                raise ar.CommandError(["gh", "api", "comments"], argparse.Namespace(stderr="connection reset",
                                                                                     stdout="", returncode=1))

        def lagging(number):
            listed = real_comments(number)
            return [c for c in listed if "awaiting owner review" not in c["body"]] if hidden["on"] else listed
        env.gh.on_post, env.gh.comments = store_then_lose, lagging
        code, out = t.run_cli(env, ["finalize", "--enrollment", enrollment])
        self.assertNotEqual(0, code, out)
        state = env.controller().state
        self.assertIsNone(state.get("handoff"))
        receipts = [k for k in state["publications"] if k.startswith("final-status-") and ar.VERDICT_KEY_RE.match(k)]
        self.assertTrue(receipts)
        self.assertTrue(any(state["publications"][k].get("retire_when_delivered") for k in receipts))
        hidden["on"] = False  # the stored receipt becomes visible
        for _ in (1, 2):
            t.run_cli(env, ["settle-publications", "--enrollment", enrollment])
        state = env.controller().state  # reloaded
        self.assertTrue(all(state["publications"][k]["state"] == "superseded" for k in receipts))
        self.assertEqual(1, len([c for c in env.gh.comments_list if "is not current" in c["body"]]))
        self.assertIsNone(state.get("handoff"))
        self.assertNotEqual("AWAITING_OWNER_REVIEW", state["status"])

    def test_a_remote_push_after_the_handoff_edit_is_invalidated_durably(self):  # R18-F2
        env = self.ready_fixture()
        enrollment = self.handoff_edit_then_crash(env)
        other = env.root / "other"
        subprocess.run(["git", "clone", "--quiet", "-b", env.branch, str(env.origin), str(other)], check=True)
        (other / "x.txt").write_text("x", encoding="utf-8")
        t.git(other, "add", "x.txt")
        t.git(other, "-c", "user.name=T", "-c", "user.email=t@e.invalid", "commit", "--quiet", "-m", "remote only")
        t.git(other, "push", "--quiet", "origin", env.branch)
        real_settle = ar.Controller.settle_publications

        def crash_once_retired(controller, *args, **kwargs):  # interrupted right after the retirement save
            if any(k.endswith("-retired") for k in controller.state.get("publications", {})):
                ar.Controller.settle_publications = real_settle
                raise KeyboardInterrupt("simulated interruption after the retirement was saved")
            return real_settle(controller, *args, **kwargs)
        with mock.patch.object(ar.Controller, "settle_publications", crash_once_retired), \
                self.assertRaises(KeyboardInterrupt):
            t.run_cli(env, ["finalize", "--enrollment", enrollment])
        state = env.controller().state  # reloaded
        self.assertEqual("PAUSED", state["status"])
        self.assertIn("not the pushed head", state["status_reason"])  # the recorded source mismatch
        self.assertIsNone(state.get("ready_review"))
        self.assert_handoff_retracted(env, enrollment)  # settles twice: corrected body, one retraction per receipt
        self.assertEqual("PAUSED", env.controller().state["status"])

    def test_booleans_never_stand_in_for_integer_request_fields(self):  # R18-F3
        env = t.Env("headless", plan=plan(BOOT), cfg_overrides={"gates": {"smoke": SMOKE}},
                    extra_files={"runner.py": RUNNER})
        self.addCleanup(env.cleanup)
        ctl = env.controller()
        ctl.state["project"]["required_gates"] = ["smoke"]
        ctl.save()

        def work(e):
            e.commit("feature.txt", "fixed\n", "repair save/load")
            e.push()
            e.controller().run_gate("smoke", ["--scenario", "save_load"])
            return t.report(e, "final")

        def reverify(e):
            e.controller().run_gate("smoke", ["--scenario", "save_load"])
            return t.report(e, "final")
        env.developer.script = [work, reverify, reverify]
        env.reviewer.script = [{"decision": "ready_for_owner_review"}]
        seen = {}
        env.reviewer.during_run = lambda: seen.update(json.loads(
            (Path(env.reviewer.calls[-1]["workdir"]) / ".agent-review-inputs" / "request.json").read_text(
                encoding="utf-8")))
        real = ar.Controller.staged_evidence_changes
        edits = []

        def booleanize_then_compare(controller, *args, **kwargs):  # one field per attempt, in the reviewer's copy
            if len(edits) < 2:
                staged = controller._staged["inbox"] / "request.json"
                data = json.loads(staged.read_text(encoding="utf-8"))
                if not edits:  # round 1 (a refused request is followed by a new round)
                    self.assertIs(1, data["round"])
                    data["round"] = True
                    edits.append("round")
                else:
                    observation = data["required_scenarios"][0]["observations"][0]
                    self.assertIs(1, observation["line"])  # a valid observation on line 1
                    observation["line"] = True
                    edits.append("line")
                staged.write_text(json.dumps(data), encoding="utf-8")
            return real(controller, *args, **kwargs)
        with mock.patch.object(ar.Controller, "staged_evidence_changes", booleanize_then_compare):
            code, out = t.run_cli(env, ["run", "--enrollment", env.controller().state["enrollment_id"]])
        self.assertEqual(0, code, out)
        self.assertEqual(["round", "line"], edits)
        self.assertEqual((3, 1), (len(env.developer.calls), len(env.reviewer.calls)))  # two refused, then dispatched
        self.assertIsInstance(seen["round"], int)  # the dispatched request carries integers, not Booleans
        self.assertNotIsInstance(seen["round"], bool)
        self.assertIs(1, seen["required_scenarios"][0]["observations"][0]["line"])

    def interrupt_during_receipt_post(self, env):
        """SIMULATED: GitHub stores the handoff receipt and the controller ends before recording the response (no
        command guard runs)."""
        def store_then_end(record):
            if "awaiting owner review" in record["body"]:
                env.gh.on_post = None
                raise KeyboardInterrupt("simulated termination during the receipt POST")
        env.gh.on_post = store_then_end
        enrollment = env.controller().state["enrollment_id"]
        with self.assertRaises(KeyboardInterrupt):
            t.run_cli(env, ["finalize", "--enrollment", enrollment])
        state = env.controller().state  # reloaded: what the interrupted finalization left
        receipts = [k for k in state["publications"] if k.startswith("final-status-") and ar.VERDICT_KEY_RE.match(k)]
        self.assertTrue(state.get("handoff_receipt_at") and receipts)
        self.assertFalse(any(state["publications"][k].get("retire_when_delivered") for k in receipts))  # no guard ran
        self.assertEqual(1, len([c for c in env.gh.comments_list if "awaiting owner review" in c["body"]]))
        return enrollment, receipts

    def test_standalone_settlement_retires_an_interrupted_receipt_whose_evidence_is_gone(self):  # R19-F1
        env = self.ready_fixture()
        enrollment, receipts = self.interrupt_during_receipt_post(env)
        for log in (env.controller().dir / "evidence").glob("gate-smoke-*.log"):
            log.unlink()  # the bound scenario log disappears before standalone settlement
        for _ in (1, 2):  # without resuming finalization
            t.run_cli(env, ["settle-publications", "--enrollment", enrollment])
        state = env.controller().state  # reloaded
        self.assertTrue(all(state["publications"][k]["state"] == "superseded" for k in receipts))
        self.assertTrue(any(p.get("comment_id") for k in receipts for p in state["publications"][k]["parts"]))
        self.assertEqual(1, len([c for c in env.gh.comments_list if "is not current" in c["body"]]))
        self.assertIsNone(state.get("handoff"))
        self.assertIsNone(state.get("handoff_receipt_at"))

    def test_standalone_settlement_leaves_a_supported_interrupted_receipt_to_finalize(self):  # R19-F1
        env = self.ready_fixture()
        enrollment, receipts = self.interrupt_during_receipt_post(env)
        for _ in (1, 2):  # the evidence still verifies: authenticated delivery is recorded, nothing is retracted
            t.run_cli(env, ["settle-publications", "--enrollment", enrollment])
        state = env.controller().state
        self.assertEqual("posted", state["publications"][receipts[-1]]["state"])
        self.assertTrue(state.get("handoff_receipt_at"))
        self.assertEqual(0, len([c for c in env.gh.comments_list if "is not current" in c["body"]]))
        code, out = t.run_cli(env, ["finalize", "--enrollment", enrollment])  # finalization re-checks and completes
        self.assertEqual(0, code, out)
        self.assertEqual("AWAITING_OWNER_REVIEW", env.controller().state["status"])
        self.assertEqual(1, len([c for c in env.gh.comments_list if "awaiting owner review" in c["body"]]))

    def test_standalone_settlement_retires_an_interrupted_receipt_when_the_branch_moved(self):  # R20-F2
        env = self.ready_fixture()
        enrollment, receipts = self.interrupt_during_receipt_post(env)  # the bound log stays intact
        other = env.root / "other"
        subprocess.run(["git", "clone", "--quiet", "-b", env.branch, str(env.origin), str(other)], check=True)
        (other / "x.txt").write_text("x", encoding="utf-8")
        t.git(other, "add", "x.txt")
        t.git(other, "-c", "user.name=T", "-c", "user.email=t@e.invalid", "commit", "--quiet", "-m", "material")
        t.git(other, "push", "--quiet", "origin", env.branch)  # beyond the advertised archive
        for _ in (1, 2):
            t.run_cli(env, ["settle-publications", "--enrollment", enrollment])
        state = env.controller().state
        self.assertTrue(any(p.get("comment_id") for k in receipts for p in state["publications"][k]["parts"]))
        self.assertTrue(all(state["publications"][k]["state"] == "superseded" for k in receipts))
        self.assertEqual(1, len([c for c in env.gh.comments_list if "is not current" in c["body"]]))
        self.assertIsNone(state.get("handoff"))
        self.assertIsNone(state.get("handoff_receipt_at"))

    @staticmethod
    def corrections(env):
        return len([c for c in env.gh.comments_list if "is not current" in c["body"]])

    def test_standalone_settlement_never_trusts_an_unapproved_origin(self):  # R21-F2
        env = self.ready_fixture()
        enrollment, receipts = self.interrupt_during_receipt_post(env)  # log intact, branch still at the archive
        stranger = env.root / "stranger.git"  # SIMULATED: the worktree now points at an unrelated repository
        subprocess.run(["git", "init", "--quiet", "--bare", str(stranger)], check=True)
        approved = t.git(env.work, "remote", "get-url", "origin")
        t.git(env.work, "remote", "set-url", "origin", str(stranger))
        for _ in (1, 2):
            code, out = t.run_cli(env, ["settle-publications", "--enrollment", enrollment])
            self.assertEqual("incomplete", out["result"], out)  # an unchecked branch is never reported as settled
            self.assertTrue(any("not an approved remote" in u for u in out["unresolved"]), out)
        state = env.controller().state
        self.assertEqual(0, self.corrections(env))  # no false correction on the real PR
        self.assertEqual("posted", state["publications"][receipts[-1]]["state"])  # authenticated delivery recorded
        self.assertTrue(state.get("handoff_receipt_at"))
        t.git(env.work, "remote", "set-url", "origin", approved)
        code, out = t.run_cli(env, ["settle-publications", "--enrollment", enrollment])
        self.assertEqual("settled", out["result"], out)  # verified: still at the archive, evidence intact
        self.assertEqual(0, self.corrections(env))

    def test_an_unavailable_branch_is_reported_then_a_real_advance_retracts_once(self):  # R21-F2
        env = self.ready_fixture()
        enrollment, receipts = self.interrupt_during_receipt_post(env)
        other = env.root / "other"
        subprocess.run(["git", "clone", "--quiet", "-b", env.branch, str(env.origin), str(other)], check=True)
        (other / "x.txt").write_text("x", encoding="utf-8")
        t.git(other, "add", "x.txt")
        t.git(other, "-c", "user.name=T", "-c", "user.email=t@e.invalid", "commit", "--quiet", "-m", "material")
        t.git(other, "push", "--quiet", "origin", env.branch)  # a real advance
        away = env.root / "origin-away.git"
        env.origin.rename(away)  # the approved origin is genuinely unavailable
        try:
            code, out = t.run_cli(env, ["settle-publications", "--enrollment", enrollment])
        finally:
            away.rename(env.origin)  # access returns
        self.assertEqual("incomplete", out["result"], out)
        self.assertTrue(any("could not be read" in u for u in out["unresolved"]), out)
        self.assertEqual(0, self.corrections(env))
        for _ in (1, 2):
            t.run_cli(env, ["settle-publications", "--enrollment", enrollment])
        state = env.controller().state
        self.assertTrue(all(state["publications"][k]["state"] == "superseded" for k in receipts))
        self.assertEqual(1, self.corrections(env))
        self.assertIsNone(state.get("handoff_receipt_at"))

    def test_settlement_reads_the_branch_from_the_url_it_approved(self):  # R21-F2 (round 22)
        env = self.ready_fixture()
        enrollment, receipts = self.interrupt_during_receipt_post(env)  # the enrolled branch stays at its archive
        stranger = env.root / "stranger.git"
        subprocess.run(["git", "init", "--quiet", "--bare", str(stranger)], check=True)
        real_url = ar.Git.remote_url
        approved = t.git(env.work, "remote", "get-url", "origin")

        def approve_then_switch(git_):  # SIMULATED: origin changes between URL validation and the ref read
            url = real_url(git_)
            if any(f.function == "retire_interrupted_handoff_intent" for f in __import__("inspect").stack()):
                t.git(env.work, "remote", "set-url", "origin", str(stranger))
            return url
        with mock.patch.object(ar.Git, "remote_url", approve_then_switch):
            code, out = t.run_cli(env, ["settle-publications", "--enrollment", enrollment])
        t.git(env.work, "remote", "set-url", "origin", approved)
        self.assertEqual("incomplete", out["result"], out)  # a detected identity change: retryable, nothing decided
        state = env.controller().state
        self.assertEqual(0, self.corrections(env))  # the valid receipt is left intact
        self.assertEqual("posted", state["publications"][receipts[-1]]["state"])
        self.assertTrue(state.get("handoff_receipt_at"))
        code, out = t.run_cli(env, ["settle-publications", "--enrollment", enrollment])
        self.assertEqual("settled", out["result"], out)  # the approved repository answers: still at the archive
        self.assertEqual(0, self.corrections(env))

    def test_settlement_never_reads_a_lookalike_endpoint(self):  # R33-F1
        env = self.ready_fixture()
        enrollment, receipts = self.interrupt_during_receipt_post(env)  # the enrolled branch stays at its archive
        approved = t.git(env.work, "remote", "get-url", "origin")
        lookalike = approved + "\u00a0"  # a repository without the branch, differing only by a terminal U+00A0
        subprocess.run(["git", "init", "--quiet", "--bare", lookalike], check=True)
        t.git(env.work, "remote", "set-url", "origin", lookalike)
        for _ in (1, 2):
            code, out = t.run_cli(env, ["settle-publications", "--enrollment", enrollment])
            self.assertEqual("incomplete", out["result"], out)  # unapproved: nothing decided, retryable
        self.assertEqual(0, self.corrections(env))
        self.assertEqual("posted", env.controller().state["publications"][receipts[-1]]["state"])
        t.git(env.work, "remote", "set-url", "origin", approved)
        code, out = t.run_cli(env, ["settle-publications", "--enrollment", enrollment])
        self.assertEqual("settled", out["result"], out)
        self.assertEqual(0, self.corrections(env))

    @unittest.skipIf(os.name == "nt", "Windows paths cannot end in a carriage return")
    def test_settlement_never_reads_an_endpoint_differing_by_a_carriage_return(self):  # R33-F1 (round 34)
        env = self.ready_fixture()
        enrollment, receipts = self.interrupt_during_receipt_post(env)  # the enrolled branch stays at its archive
        approved = t.git(env.work, "remote", "get-url", "origin")
        lookalike = approved + "\r"  # a repository without the branch, differing only by a terminal carriage return
        subprocess.run(["git", "init", "--quiet", "--bare", lookalike], check=True)
        subprocess.run(["git", "-C", str(env.work), "remote", "set-url", "origin", lookalike], check=True)
        for _ in (1, 2):
            code, out = t.run_cli(env, ["settle-publications", "--enrollment", enrollment])
            self.assertEqual("incomplete", out["result"], out)
        self.assertEqual(0, self.corrections(env))
        self.assertEqual("posted", env.controller().state["publications"][receipts[-1]]["state"])
        t.git(env.work, "remote", "set-url", "origin", approved)
        code, out = t.run_cli(env, ["settle-publications", "--enrollment", enrollment])
        self.assertEqual("settled", out["result"], out)
        self.assertEqual(0, self.corrections(env))

    def test_an_interrupted_finalization_with_hidden_ancestry_holds_or_reopens(self):  # R34-F1
        env = self.ready_fixture()
        enrollment = self.handoff_edit_then_crash(env)  # the archive is recorded; finalization was interrupted
        head = t.git(env.work, "rev-parse", "HEAD")
        common = Path(t.git(env.work, "rev-parse", "--git-common-dir"))
        grafts = (common if common.is_absolute() else env.work / common) / "info" / "grafts"
        grafts.parent.mkdir(parents=True, exist_ok=True)
        grafts.write_text(head + "\n", encoding="utf-8")  # SIMULATED: a static graft hides H behind archive A
        try:
            code, out = t.run_cli(env, ["finalize", "--enrollment", enrollment])
            self.assertNotEqual(0, code, out)
            state = env.controller().state
            self.assertTrue(state.get("ready_review"))  # intact evidence: the verdict is held for retry
            self.assertEqual("finalize", state["phase"])
            self.bound_logs_removed(env)
            t.run_cli(env, ["resume", "--enrollment", enrollment, "--reason", "retry"])
        finally:
            grafts.unlink()
        state = env.controller().state
        self.assertIsNone(state.get("ready_review"))  # lost evidence: development reopened for a new review
        self.assertEqual("develop", state["phase"])
        self.assert_handoff_retracted(env, enrollment)

    def test_an_interrupted_finalization_during_an_outage_holds_or_reopens(self):  # R34-F1 (round 35)
        env = self.ready_fixture()
        enrollment = self.handoff_edit_then_crash(env)  # the archive is recorded; finalization was interrupted
        with self.origin_unavailable(env):  # the approved transport fails; GitHub keeps serving the PR
            code, out = t.run_cli(env, ["finalize", "--enrollment", enrollment])
            self.assertNotEqual(0, code, out)
            state = env.controller().state
            self.assertTrue(state.get("ready_review"))  # intact evidence: held for retry
            self.assertEqual("finalize", state["phase"])
            self.bound_logs_removed(env)
            t.run_cli(env, ["resume", "--enrollment", enrollment, "--reason", "retry during the outage"])
            state = env.controller().state
            self.assertIsNone(state.get("ready_review"))  # lost evidence: reopened despite the outage
            self.assertEqual("develop", state["phase"])
        self.assert_handoff_retracted(env, enrollment)

    def test_a_reopen_after_hidden_ancestry_keeps_an_independent_gate_failure(self):  # R35-F2
        env = self.fixed()
        flag = env.root / "fail-other"
        other = {"argv": [sys.executable, "-c", f"import os, sys; sys.exit(1 if os.path.exists({str(flag)!r}) else 0)"],
                 "timeout_minutes": 5}
        ctl = env.controller()
        ctl.state["project"]["gates"]["other"] = other
        ctl.state["project"]["required_gates"] = ["other"]  # a separately required gate
        ctl.save()
        ctl = env.controller()
        ctl.run_gate("smoke", ["--scenario", "save_load"])
        passed_other = ctl.run_gate("other")
        self.assertTrue(passed_other["passed"])
        env.reviewer.script = [{"decision": "ready_for_owner_review"}]
        code, out = self.review(env)
        self.assertEqual(0, code, out)
        enrollment = self.handoff_edit_then_crash(env)
        head = t.git(env.work, "rev-parse", "HEAD")
        common = Path(t.git(env.work, "rev-parse", "--git-common-dir"))
        grafts = (common if common.is_absolute() else env.work / common) / "info" / "grafts"
        grafts.parent.mkdir(parents=True, exist_ok=True)
        grafts.write_text(head + "\n", encoding="utf-8")  # SIMULATED: a static graft hides H
        (env.controller().dir / "evidence" / passed_other["log"]).unlink()  # the separate gate's passing log is gone
        self.bound_logs_removed(env)  # and the bound save/load log too
        try:
            t.run_cli(env, ["finalize", "--enrollment", enrollment])
        finally:
            grafts.unlink()
        state = env.controller().state  # reloaded
        self.assertEqual(("BLOCKED", "develop", None), (state["status"], state["phase"], state["ready_review"]))
        for cause in ("other", "scenario evidence cannot be verified"):
            self.assertIn(cause, state["status_reason"])
        self.assertEqual(1, len(env.reviewer.calls))  # nothing further dispatched

    def push_wrapper(self, env, code):
        """A configured push wrapper (fixture): code runs in place of the push."""
        ctl = env.controller()
        ctl.cfg["push_command"] = [sys.executable, "-c", code]
        ctl.save()

    def test_a_failed_archive_push_during_an_outage_holds_or_reopens(self):  # R34-F1 (round 36)
        env = self.ready_fixture()
        enrollment = env.controller().state["enrollment_id"]
        away = env.origin.with_name("origin-away.git")
        outage = (f"import os, sys; os.rename({str(env.origin)!r}, {str(away)!r}); "
                  "sys.exit(1)")  # SIMULATED: the transport is lost during the push and its confirming read
        real_pr, last = env.gh.pr, {}

        def pr(number):
            if env.origin.exists():
                last["data"] = real_pr(number)
            return dict(last["data"])
        env.gh.pr = pr
        self.push_wrapper(env, outage)
        try:
            code, out = t.run_cli(env, ["finalize", "--enrollment", enrollment])  # the parent read succeeds first
            self.assertNotEqual(0, code, out)
            state = env.controller().state
            self.assertTrue(state.get("ready_review") and state["archive_pending"])  # intact: held for retry
            away.rename(env.origin)
            self.bound_logs_removed(env)
            t.run_cli(env, ["resume", "--enrollment", enrollment, "--reason", "retry"])
        finally:
            if away.exists():
                away.rename(env.origin)
            env.gh.pr = real_pr
        state = env.controller().state
        self.assertEqual(("develop", None), (state["phase"], state.get("ready_review")))  # lost: reopened
        self.assertIsNone(state.get("archive_pending"))  # its inventory kept for reconciliation instead
        self.assertTrue(state["superseded_archive_intents"][-1]["files"])
        self.assertEqual(0, self.corrections(env))  # no receipt had been posted

    def test_a_reopen_keeps_a_landed_archive_for_the_successor(self):  # R36-F1
        env = self.ready_fixture()
        enrollment = env.controller().state["enrollment_id"]
        self.push_wrapper(env, "import subprocess, sys; subprocess.run(['git', 'push', '--quiet', 'origin', "
                               "'HEAD:refs/heads/" + env.branch + "'], check=True); sys.stderr.write('failed after pushing'); "
                               "sys.exit(1)")  # lands, then reports failure
        code, out = t.run_cli(env, ["finalize", "--enrollment", enrollment])
        self.assertNotEqual(0, code, out)
        pending = env.controller().state["archive_pending"]
        self.assertEqual(pending["commit"], t.git(env.origin, "rev-parse", f"refs/heads/{env.branch}"))  # landed
        self.bound_logs_removed(env)
        with self.origin_unavailable(env):  # reopened during a transport outage
            t.run_cli(env, ["resume", "--enrollment", enrollment, "--reason", "retry"])
        state = env.controller().state
        self.assertEqual(("develop", None), (state["phase"], state.get("ready_review")))
        self.assertIsNone(state["superseded_archive_intents"][-1]["resolution"])  # kept, unresolved
        self.push_wrapper(env, "import subprocess, sys; sys.exit(subprocess.run(['git', 'push', '--quiet', 'origin', "
                               "'HEAD:refs/heads/" + env.branch + "']).returncode)")
        t.run_cli(env, ["resume", "--enrollment", enrollment, "--reason", "transport restored"])
        env.controller().run_gate("smoke", ["--scenario", "save_load"])  # fresh evidence on the candidate carrying A
        env.reviewer.script = [{"decision": "ready_for_owner_review"}]
        reviews = len(env.reviewer.calls)
        code, out = self.review(env)
        self.assertEqual(0, code, out)  # admitted: the landed records were registered
        self.assertEqual(reviews + 1, len(env.reviewer.calls))
        state = env.controller().state
        self.assertEqual("landed", state["superseded_archive_intents"][-1]["resolution"])
        self.assertTrue(all(state["archived"].get(f["rel"]) == f["sha256"] for f in pending["files"]))

    def test_a_later_lookup_failure_keeps_an_observed_runtime_hold(self):  # R36-F2
        env = self.ready_fixture()
        enrollment = env.controller().state["enrollment_id"]
        lock = Path(env.controller().cfg["runtime_lock_paths"][0])
        lock.write_text("held\n", encoding="utf-8")  # a real configured runtime lock
        self.bound_logs_removed(env)
        real_comments, failed = env.gh.comments, {"n": 0}

        def comments_once_failing(number):  # SIMULATED GitHub: the comment listing fails once during readiness
            if not failed["n"] and any(f.function == "missing_publications" for f in __import__("inspect").stack()):
                failed["n"] += 1
                raise ar.CommandError(["gh", "api"], argparse.Namespace(stderr="HTTP 502", stdout="", returncode=1))
            return real_comments(number)
        env.gh.comments = comments_once_failing
        reviews = len(env.reviewer.calls)
        try:
            t.run_cli(env, ["finalize", "--enrollment", enrollment])
        finally:
            env.gh.comments = real_comments
            lock.unlink()
        self.assertEqual(1, failed["n"])
        state = env.controller().state
        self.assertEqual(("BLOCKED", "develop", None), (state["status"], state["phase"], state["ready_review"]))
        for cause in ("runtime transaction lock", "scenario evidence cannot be verified"):
            self.assertIn(cause, state["status_reason"])
        self.assertEqual(reviews, len(env.reviewer.calls))

    def test_an_interrupted_receipt_during_an_outage_reopens_and_keeps_its_obligation(self):  # R34-F1 (r37)
        env = self.ready_fixture()
        enrollment, receipts = self.interrupt_during_receipt_post(env)  # the controller exited during the POST
        self.bound_logs_removed(env)
        with self.origin_unavailable(env):
            t.run_cli(env, ["finalize", "--enrollment", enrollment])
        state = env.controller().state  # reloaded
        self.assertEqual(("develop", None), (state["phase"], state.get("ready_review")))
        for _ in (1, 2):
            t.run_cli(env, ["settle-publications", "--enrollment", enrollment])
        self.assertEqual(1, self.corrections(env))  # delivery confirmed: exactly one correction

    def test_a_failed_envelope_read_keeps_an_observed_runtime_hold(self):  # R36-F2 (round 37)
        env = self.ready_fixture()
        enrollment = self.handoff_edit_then_crash(env)  # the archive is recorded; readiness reads the envelope
        lock = Path(env.controller().cfg["runtime_lock_paths"][0])
        lock.write_text("held\n", encoding="utf-8")  # a real configured runtime lock
        self.bound_logs_removed(env)
        state = env.controller().state
        envelope = Path(next(r for r in state["rounds"] if r["round"] == state["ready_review"]["round"])["envelope_path"])
        saved = envelope.read_bytes()
        envelope.write_text("{ unreadable", encoding="utf-8")  # SIMULATED: the accepted envelope cannot be read
        reviews = len(env.reviewer.calls)
        try:
            t.run_cli(env, ["finalize", "--enrollment", enrollment])
        finally:
            envelope.write_bytes(saved)
            lock.unlink()
        state = env.controller().state
        self.assertEqual(("BLOCKED", "develop", None), (state["status"], state["phase"], state["ready_review"]))
        for cause in ("runtime transaction lock", "scenario evidence cannot be verified"):
            self.assertIn(cause, state["status_reason"])
        self.assertEqual(reviews, len(env.reviewer.calls))

    def test_a_failed_archive_push_keeps_local_archive_work_recoverable(self):  # R37-F1
        env = self.ready_fixture()
        enrollment = env.controller().state["enrollment_id"]
        self.push_wrapper(env, "import sys; sys.stderr.write('push refused'); sys.exit(1)")  # never lands
        t.run_cli(env, ["finalize", "--enrollment", enrollment])
        pending = env.controller().state["archive_pending"]
        self.assertTrue(pending["commit"])  # A exists locally only
        self.bound_logs_removed(env)
        t.run_cli(env, ["resume", "--enrollment", enrollment, "--reason", "retry"])  # reopened; remote still at H
        state = env.controller().state
        self.assertEqual(("develop", None), (state["phase"], state.get("ready_review")))
        self.push_wrapper(env, "import subprocess, sys; sys.exit(subprocess.run(['git', 'push', '--quiet', 'origin', "
                               "'HEAD:refs/heads/" + env.branch + "']).returncode)")
        t.run_cli(env, ["resume", "--enrollment", enrollment, "--reason", "continue"])
        self.assertEqual("unlanded", env.controller().state["superseded_archive_intents"][-1]["resolution"])
        t.git(env.work, "push", "--quiet", "origin", f"HEAD:refs/heads/{env.branch}")  # the exact A, fast-forward
        env.controller().run_gate("smoke", ["--scenario", "save_load"])
        env.reviewer.script = [{"decision": "ready_for_owner_review"}]
        reviews = len(env.reviewer.calls)
        code, out = self.review(env)
        self.assertEqual(0, code, out)  # admitted: A's records now registered
        self.assertEqual(reviews + 1, len(env.reviewer.calls))
        state = env.controller().state
        self.assertEqual("landed", state["superseded_archive_intents"][-1]["resolution"])
        self.assertTrue(all(state["archived"].get(f["rel"]) == f["sha256"] for f in pending["files"]))

    def test_controller_staged_records_are_cleaned_when_the_archive_commit_failed(self):  # R37-F1
        env = self.ready_fixture()
        enrollment = env.controller().state["enrollment_id"]
        hook = env.work / ".git" / "hooks" / "pre-commit"
        hook.write_text("#!/bin/sh\nexit 1\n", encoding="utf-8")  # SIMULATED: the archive commit fails
        hook.chmod(0o755)
        try:
            t.run_cli(env, ["finalize", "--enrollment", enrollment])
            self.assertIsNone(env.controller().state["archive_pending"]["commit"])
            self.assertNotEqual("", t.git(env.work, "status", "--porcelain"))  # controller records staged
            self.bound_logs_removed(env)
            t.run_cli(env, ["resume", "--enrollment", enrollment, "--reason", "retry"])
        finally:
            hook.unlink()
        state = env.controller().state
        self.assertEqual(("develop", None, None), (state["phase"], state.get("ready_review"), state.get("archive_pending")))
        self.assertEqual("", t.git(env.work, "status", "--porcelain"))  # a clean candidate again

    def test_a_flapping_evidence_read_never_publishes_private_push_output(self):  # R37-F3
        env = self.ready_fixture()
        enrollment = env.controller().state["enrollment_id"]
        marker = "PRIVATE-PUSH-OUTPUT-" + uuid.uuid4().hex
        self.push_wrapper(env, f"import sys; sys.stderr.write('{marker}'); sys.exit(1)")
        real, reads = ar.Controller.ready_scenario_problems, {"n": 0}

        def flapping(ctl, ready, **kwargs):  # SIMULATED: unreadable on the recovery decision's read, readable after
            if any(f.function == "finalize" for f in __import__("inspect").stack()[1:3]) and not reads["n"]:
                reads["n"] += 1
                return ["the bound log cannot be read (simulated)"]
            return real(ctl, ready, **kwargs)
        with mock.patch.object(ar.Controller, "ready_scenario_problems", flapping):
            t.run_cli(env, ["finalize", "--enrollment", enrollment])
        state = env.controller().state
        self.assertEqual(1, reads["n"])  # one decision, from one read
        self.assertEqual(("develop", None), (state["phase"], state.get("ready_review")))  # reopened on that read
        public = [c["body"] for c in env.gh.comments_list] + [env.gh.body]
        public += [p.read_text(encoding="utf-8") for p in (env.controller().dir / "outbox").rglob("*") if p.is_file()]
        self.assertFalse([text[:200] for text in public if marker in text])

    def graft_head(self, env):
        common = Path(t.git(env.work, "rev-parse", "--git-common-dir"))
        grafts = (common if common.is_absolute() else env.work / common) / "info" / "grafts"
        grafts.parent.mkdir(parents=True, exist_ok=True)
        grafts.write_text(t.git(env.work, "rev-parse", "HEAD") + "\n", encoding="utf-8")  # SIMULATED: H hidden
        return grafts

    def test_a_replacement_only_pass_cannot_reach_a_reviewer(self):  # R38-F1
        env = self.make(SAVE_LOAD)  # recorded H still fails save/load
        head = t.git(env.work, "rev-parse", "HEAD")
        t.git(env.work, "checkout", "--quiet", "--detach", head)
        (env.work / "feature.txt").write_text("fixed\n", encoding="utf-8")
        t.git(env.work, "commit", "--quiet", "-am", "replacement tree that would pass")
        fake = t.git(env.work, "rev-parse", "HEAD")
        t.git(env.work, "checkout", "--quiet", env.branch)
        t.git(env.work, "replace", head, fake)  # SIMULATED: a stable tree-changing replacement for H
        t.git(env.work, "reset", "--quiet", "--hard", "HEAD")  # the checkout is populated through the replacement
        self.assertEqual("", t.git(env.work, "status", "--porcelain"))  # clean, and HEAD still names H
        self.assertEqual(head, t.git(env.work, "rev-parse", "HEAD"))
        try:
            with self.assertRaises(ar.UsageError) as refused:
                env.controller().run_gate("smoke", ["--scenario", "save_load"])
            self.assertIn("nothing was recorded", str(refused.exception))
            env.reviewer.script = [{"decision": "ready_for_owner_review"}]
            code, out = self.review(env)
            self.assertNotEqual(0, code, out)
            self.assertEqual(0, len(env.reviewer.calls))  # no reviewer for a replacement-only pass
        finally:
            t.git(env.work, "replace", "-d", head)
            t.git(env.work, "reset", "--quiet", "--hard", "HEAD")

    def test_a_possibly_committed_archive_survives_reopening(self):  # R38-F2
        env = self.ready_fixture()
        enrollment = env.controller().state["enrollment_id"]
        t.CrashFixture.crash_finalize_at(self, env, "post-commit")  # A exists; its SHA was never saved
        archive = t.git(env.work, "rev-parse", "HEAD")
        pending = env.controller().state["archive_pending"]
        self.assertIsNone(pending["commit"])
        common = Path(t.git(env.work, "rev-parse", "--git-common-dir"))
        shallow = (common if common.is_absolute() else env.work / common) / "shallow"
        shallow.write_text(archive + "\n", encoding="utf-8")  # SIMULATED: a shallow boundary hides A's parent
        self.bound_logs_removed(env)
        try:
            t.run_cli(env, ["finalize", "--enrollment", enrollment])
        finally:
            shallow.unlink()
        state = env.controller().state
        self.assertEqual(("develop", None, None), (state["phase"], state.get("ready_review"), state.get("archive_pending")))
        intent = state["superseded_archive_intents"][-1]
        self.assertEqual((None, True), (intent["resolution"], intent.get("commit_unknown")))  # kept, unresolved
        tracked = t.git(env.work, "ls-files", "--", "docs/agent-reviews").split()
        self.assertTrue(all(f["rel"] in tracked for f in pending["files"]))  # A's files intact
        self.assertEqual("", t.git(env.work, "status", "--porcelain"))
        t.run_cli(env, ["resume", "--enrollment", enrollment, "--reason", "history restored"])  # A located
        t.git(env.work, "push", "--quiet", "origin", f"HEAD:refs/heads/{env.branch}")  # the exact A lands
        env.controller().run_gate("smoke", ["--scenario", "save_load"])
        env.reviewer.script = [{"decision": "ready_for_owner_review"}]
        reviews = len(env.reviewer.calls)
        code, out = self.review(env)
        self.assertEqual(0, code, out)
        self.assertEqual(reviews + 1, len(env.reviewer.calls))
        state = env.controller().state
        self.assertEqual((archive, "landed"), (state["superseded_archive_intents"][-1]["commit"],
                                               state["superseded_archive_intents"][-1]["resolution"]))

    def test_a_locked_index_keeps_staged_archive_work_for_a_retry(self):  # R37-F1
        env = self.ready_fixture()
        enrollment = env.controller().state["enrollment_id"]
        hook = env.work / ".git" / "hooks" / "pre-commit"
        hook.write_text("#!/bin/sh\nexit 1\n", encoding="utf-8")  # SIMULATED: the archive commit fails
        hook.chmod(0o755)
        lock = env.work / ".git" / "index.lock"
        unrelated = env.work / "unrelated-notes.txt"
        try:
            t.run_cli(env, ["finalize", "--enrollment", enrollment])
            files = env.controller().state["archive_pending"]["files"]
            self.bound_logs_removed(env)
            unrelated.write_text("the user's own work\n", encoding="utf-8")
            lock.write_text("", encoding="utf-8")  # SIMULATED: the index cannot be written during recovery
            t.run_cli(env, ["resume", "--enrollment", enrollment, "--reason", "retry"])
            state = env.controller().state  # reloaded while the index is still locked
            self.assertEqual(("develop", None), (state["phase"], state.get("ready_review")))  # retired durably
            self.assertEqual([f["rel"] for f in files], [f["rel"] for f in state["archive_cleanup"]["files"]])
            lock.unlink()
            mine = files[0]["rel"]
            (env.work / mine).write_text("the user's own version\n", encoding="utf-8")
            t.git(env.work, "add", "--", mine)  # a differently staged version at an intended path
            t.run_cli(env, ["resume", "--enrollment", enrollment, "--reason", "index available"])
        finally:
            hook.unlink()
            if lock.exists():
                lock.unlink()
        state = env.controller().state
        self.assertIsNone(state.get("archive_cleanup"))
        self.assertEqual([mine], t.git(env.work, "diff", "--cached", "--name-only").split())  # the user's entry
        self.assertEqual("the user's own version\n", t.git(env.work, "show", f":{mine}") + "\n")
        for f in files[1:]:  # the controller's own records are gone from the index and the worktree
            self.assertFalse((env.work / f["rel"]).exists(), f["rel"])
        self.assertEqual("the user's own work\n", unrelated.read_text(encoding="utf-8"))

    def test_a_later_landing_with_a_pending_registration_is_retryable(self):  # R38-F3
        env = self.ready_fixture()
        enrollment = env.controller().state["enrollment_id"]
        self.push_wrapper(env, "import sys; sys.stderr.write('push refused'); sys.exit(1)")
        t.run_cli(env, ["finalize", "--enrollment", enrollment])
        pending = env.controller().state["archive_pending"]
        self.bound_logs_removed(env)
        t.run_cli(env, ["resume", "--enrollment", enrollment, "--reason", "retry"])
        self.push_wrapper(env, "import subprocess, sys; sys.exit(subprocess.run(['git', 'push', '--quiet', 'origin', "
                               "'HEAD:refs/heads/" + env.branch + "']).returncode)")
        t.run_cli(env, ["resume", "--enrollment", enrollment, "--reason", "continue"])
        self.assertEqual("unlanded", env.controller().state["superseded_archive_intents"][-1]["resolution"])
        t.git(env.work, "push", "--quiet", "origin", f"HEAD:refs/heads/{env.branch}")  # the exact A lands later
        env.controller().run_gate("smoke", ["--scenario", "save_load"])
        ctl = env.controller()
        ledger = ar.records_ledger_path(ctl.cfg["repository"], ctl.state["pr"]["number"])
        real_write = ar.atomic_write_json

        def ledger_unavailable(path, data, *args, **kwargs):  # SIMULATED: the ledger cannot be written
            if Path(path) == Path(ledger):
                raise PermissionError(13, "simulated: the records ledger is unavailable", str(path))
            return real_write(path, data, *args, **kwargs)
        env.reviewer.script = [{"decision": "ready_for_owner_review"}]
        reviews = len(env.reviewer.calls)
        with mock.patch.object(ar, "atomic_write_json", ledger_unavailable):
            code, out = self.review(env)
        self.assertNotEqual(0, code, out)
        self.assertEqual(reviews, len(env.reviewer.calls))
        self.assertIn("registration has not completed", json.dumps(out) + env.controller().state["status_reason"])
        t.run_cli(env, ["resume", "--enrollment", enrollment, "--reason", "ledger available"])
        code, out = self.review(env) if env.controller().state["phase"] == "develop" else (0, {})
        state = env.controller().state
        self.assertEqual("landed", state["superseded_archive_intents"][-1]["resolution"])
        self.assertTrue(all(state["archived"].get(f["rel"]) == f["sha256"] for f in pending["files"]))
        self.assertEqual(reviews + 1, len(env.reviewer.calls))

    def test_hidden_ancestry_keeps_an_ambiguous_receipt_obligation(self):  # R38-F5
        for delivered in (True, False):
            with self.subTest(delivered=delivered):
                env = self.ready_fixture()
                enrollment, receipts = self.interrupt_during_receipt_post(env)
                if not delivered:  # SIMULATED: the POST was never stored after all
                    env.gh.comments_list[:] = [c for c in env.gh.comments_list
                                               if "awaiting owner review" not in c["body"]]
                grafts = self.graft_head(env)
                self.bound_logs_removed(env)
                try:
                    t.run_cli(env, ["finalize", "--enrollment", enrollment])
                finally:
                    grafts.unlink()
                state = env.controller().state
                self.assertEqual(("develop", None), (state["phase"], state.get("ready_review")))
                self.assertEqual(0, self.corrections(env))  # nothing retracted before delivery is known
                self.assertTrue(any(state["publications"][k].get("retire_when_delivered") for k in receipts))
                command = ["settle-publications", "--enrollment", enrollment] + ([] if delivered else ["--confirm-absent"])
                for _ in (1, 2):
                    t.run_cli(env, command)
                self.assertEqual(1 if delivered else 0, self.corrections(env))

    def test_a_non_object_envelope_keeps_the_observed_causes(self):  # R36-F2 (round 38)
        env = self.ready_fixture()
        enrollment = self.handoff_edit_then_crash(env)
        lock = Path(env.controller().cfg["runtime_lock_paths"][0])
        lock.write_text("held\n", encoding="utf-8")
        self.bound_logs_removed(env)
        request = next(c for c in env.gh.comments_list if "review request \u2014 round 1" in c["body"])
        request["body"] += "\nedited on GitHub after it was posted"  # SIMULATED: an altered published record
        state = env.controller().state
        envelope = Path(next(r for r in state["rounds"] if r["round"] == state["ready_review"]["round"])["envelope_path"])
        saved = envelope.read_bytes()
        envelope.write_text("[]", encoding="utf-8")  # SIMULATED: a parseable but non-object envelope
        try:
            t.run_cli(env, ["finalize", "--enrollment", enrollment])
        finally:
            envelope.write_bytes(saved)
            lock.unlink()
        state = env.controller().state
        self.assertEqual(("BLOCKED", "develop", None), (state["status"], state["phase"], state["ready_review"]))
        for cause in ("runtime transaction lock", "published records are missing or altered on the PR: r01-request",
                      "scenario evidence cannot be verified"):
            self.assertIn(cause, state["status_reason"])

    def test_reopening_keeps_the_private_push_diagnostic_locally(self):  # R37-F3 (round 38)
        env = self.ready_fixture()
        enrollment = env.controller().state["enrollment_id"]
        marker = "PRIVATE-PUSH-OUTPUT-" + uuid.uuid4().hex
        self.push_wrapper(env, f"import sys; sys.stderr.write('{marker}'); sys.exit(1)")
        self.bound_logs_removed(env)  # the bound evidence is genuinely unavailable
        t.run_cli(env, ["finalize", "--enrollment", enrollment])
        state = env.controller().state
        self.assertEqual(("develop", None), (state["phase"], state.get("ready_review")))
        self.assertTrue(any(marker in note for note in state.get("notes", [])))  # kept privately
        public = [c["body"] for c in env.gh.comments_list] + [env.gh.body]
        public += [p.read_text(encoding="utf-8") for p in (env.controller().dir / "outbox").rglob("*") if p.is_file()]
        self.assertFalse([text[:200] for text in public if marker in text])

    def test_a_hidden_local_fix_earns_no_receipt_or_review(self):  # R39-F1
        for mark, clear in (("--assume-unchanged", "--no-assume-unchanged"), ("--skip-worktree", "--no-skip-worktree")):
            with self.subTest(mark=mark):
                env = self.make(SAVE_LOAD)  # recorded H fails save/load
                (env.work / "feature.txt").write_text("fixed\n", encoding="utf-8")  # a local fix
                t.git(env.work, "update-index", mark, "feature.txt")  # SIMULATED: kept out of ordinary status
                self.assertEqual("", t.git(env.work, "status", "--porcelain"))
                with self.assertRaises(ar.UsageError) as refused:
                    env.controller().run_gate("smoke", ["--scenario", "save_load"])
                self.assertIn("nothing was recorded", str(refused.exception))
                self.assertIn("feature.txt", str(refused.exception))
                self.assertEqual([], list((env.controller().dir / "evidence").glob("gate-smoke-*.json")))
                env.reviewer.script = [{"decision": "ready_for_owner_review"}]
                code, out = self.review(env)
                self.assertNotEqual(0, code, out)
                self.assertEqual(0, len(env.reviewer.calls))  # no reviewer for a local-only pass
                t.git(env.work, "update-index", clear, "feature.txt")
                t.git(env.work, "commit", "--quiet", "-am", "the fix, committed")
                t.git(env.work, "push", "--quiet", "origin", f"HEAD:refs/heads/{env.branch}")
                self.assertTrue(env.controller().run_gate("smoke", ["--scenario", "save_load"])["passed"])
                code, out = self.review(env)
                self.assertEqual(0, code, out)
                self.assertEqual(1, len(env.reviewer.calls))  # the committed correction is reviewed

    @unittest.skipIf(os.name == "nt", "an executable bit is a POSIX file mode")
    def test_a_hidden_executable_mode_earns_no_receipt(self):  # R39-F1
        env = self.make(SAVE_LOAD)
        os.chmod(env.work / "runner.py", 0o755)  # H records the helper as 100644
        t.git(env.work, "update-index", "--assume-unchanged", "runner.py")  # SIMULATED: the mode change is hidden
        self.assertEqual("", t.git(env.work, "status", "--porcelain"))
        with self.assertRaises(ar.UsageError) as refused:
            env.controller().run_gate("smoke", ["--scenario", "save_load"])
        self.assertIn("runner.py", str(refused.exception))
        t.git(env.work, "update-index", "--no-assume-unchanged", "runner.py")
        t.git(env.work, "commit", "--quiet", "-am", "the helper is executable")
        self.assertIn("100755", t.git(env.work, "ls-tree", "HEAD", "runner.py"))
        env.controller().run_gate("smoke", ["--scenario", "save_load"])  # a receipt for the committed mode

    def test_an_ignored_submodule_at_another_commit_earns_no_receipt(self):  # R39-F1
        env = self.make(SAVE_LOAD)
        (env.work / "feature.txt").write_text("fixed\n", encoding="utf-8")
        t.git(env.work, "commit", "--quiet", "-am", "save/load fixed")
        library = env.root / "library"
        subprocess.run(["git", "init", "--quiet", str(library)], check=True)
        for text in ("one\n", "two\n"):
            (library / "data.txt").write_text(text, encoding="utf-8")
            t.git(library, "add", "data.txt")
            t.git(library, "-c", "user.name=t", "-c", "user.email=t@example.invalid", "commit", "--quiet", "-m", text)
        first = t.git(library, "rev-parse", "HEAD~1")
        t.git(env.work, "-c", "protocol.file.allow=always", "submodule", "--quiet", "add", str(library), "library")
        t.git(env.work, "commit", "--quiet", "-m", "add the library at its second commit")
        t.git(env.work, "push", "--quiet", "origin", f"HEAD:refs/heads/{env.branch}")
        t.git(env.work / "library", "checkout", "--quiet", first)  # the checkout the gate would read differs
        t.git(env.work, "config", "submodule.library.ignore", "all")  # SIMULATED: stable configuration hides it
        self.assertEqual("", t.git(env.work, "status", "--porcelain"))
        with self.assertRaises(ar.UsageError) as refused:
            env.controller().run_gate("smoke", ["--scenario", "save_load"])
        self.assertIn("nothing was recorded", str(refused.exception))
        env.reviewer.script = [{"decision": "ready_for_owner_review"}]
        code, out = self.review(env)
        self.assertNotEqual(0, code, out)
        self.assertEqual(0, len(env.reviewer.calls))
        t.git(env.work, "add", "library")  # the submodule commit, committed
        t.git(env.work, "commit", "--quiet", "-m", "pin the library at its first commit")
        t.git(env.work, "push", "--quiet", "origin", f"HEAD:refs/heads/{env.branch}")
        self.assertTrue(env.controller().run_gate("smoke", ["--scenario", "save_load"])["passed"])
        code, out = self.review(env)
        self.assertEqual(0, code, out)
        self.assertEqual(1, len(env.reviewer.calls))

    def add_library(self, env, pinned="HEAD"):
        """A real submodule `library` (two commits) recorded at `pinned` of its history; returns its commits."""
        library = env.root / "library-src"
        subprocess.run(["git", "init", "--quiet", str(library)], check=True)
        commits = []
        for text in ("one\n", "two\n", "three\n"):
            (library / "data.txt").write_text(text, encoding="utf-8")
            t.git(library, "add", "data.txt")
            t.git(library, "-c", "user.name=t", "-c", "user.email=t@example.invalid", "commit", "--quiet", "-m", text)
            commits.append(t.git(library, "rev-parse", "HEAD"))
        t.git(env.work, "-c", "protocol.file.allow=always", "submodule", "--quiet", "add", str(library), "library")
        t.git(env.work / "library", "checkout", "--quiet", commits[0])
        t.git(env.work, "add", "library")
        t.git(env.work, "commit", "--quiet", "-m", "add the library")
        t.git(env.work, "push", "--quiet", "origin", f"HEAD:refs/heads/{env.branch}")
        return commits

    def test_a_marked_edit_inside_a_submodule_earns_no_receipt(self):  # R39-F1
        env = self.fixed()
        self.add_library(env)
        sub = env.work / "library"
        (sub / "data.txt").write_text("edited only here\n", encoding="utf-8")
        t.git(sub, "update-index", "--assume-unchanged", "data.txt")  # SIMULATED: hidden in the submodule's index
        self.assertEqual("", t.git(env.work, "status", "--porcelain", "--ignore-submodules=none"))
        with self.assertRaises(ar.UsageError) as refused:
            env.controller().run_gate("smoke", ["--scenario", "save_load"])
        self.assertIn("submodule library", str(refused.exception))
        env.reviewer.script = [{"decision": "ready_for_owner_review"}]
        code, out = self.review(env)
        self.assertNotEqual(0, code, out)
        self.assertEqual(0, len(env.reviewer.calls))
        t.git(sub, "update-index", "--no-assume-unchanged", "data.txt")
        t.git(sub, "checkout", "--quiet", "--", "data.txt")  # the recorded source again
        self.assertTrue(env.controller().run_gate("smoke", ["--scenario", "save_load"])["passed"])
        code, out = self.review(env)
        self.assertEqual(0, code, out)
        self.assertEqual(1, len(env.reviewer.calls))

    @unittest.skipIf(os.name == "nt", "an executable bit is a POSIX file mode")
    def test_an_executable_mode_hidden_by_filemode_earns_no_receipt(self):  # R39-F1
        env = self.make(SAVE_LOAD)
        t.git(env.work, "config", "core.fileMode", "false")  # SIMULATED: Git ignores executable bits here
        os.chmod(env.work / "runner.py", 0o755)  # H records the helper as 100644
        self.assertEqual("", t.git(env.work, "status", "--porcelain"))
        with self.assertRaises(ar.UsageError) as refused:
            env.controller().run_gate("smoke", ["--scenario", "save_load"])
        self.assertIn("runner.py", str(refused.exception))
        env.reviewer.script = [{"decision": "ready_for_owner_review"}]
        code, out = self.review(env)
        self.assertEqual(0, len(env.reviewer.calls))
        t.git(env.work, "update-index", "--chmod=+x", "runner.py")
        t.git(env.work, "commit", "--quiet", "-m", "the helper is executable")
        self.assertIn("100755", t.git(env.work, "ls-tree", "HEAD", "runner.py"))
        env.controller().run_gate("smoke", ["--scenario", "save_load"])  # a receipt for the committed mode

    def test_a_gitlink_change_reaches_the_review_and_retires_readiness(self):  # R41-F2
        env = self.fixed()
        commits = self.add_library(env)
        t.git(env.work, "config", "diff.ignoreSubmodules", "all")  # SIMULATED: a stable display setting
        t.git(env.work / "library", "checkout", "--quiet", commits[1])
        t.git(env.work, "add", "library")
        t.git(env.work, "commit", "--quiet", "-m", "pin the library at its second commit")
        t.git(env.work, "push", "--quiet", "origin", f"HEAD:refs/heads/{env.branch}")
        env.controller().run_gate("smoke", ["--scenario", "save_load"])
        env.reviewer.script = [{"decision": "ready_for_owner_review"}]
        code, out = self.review(env)
        self.assertEqual(0, code, out)
        rnd_dir = env.controller().dir / "rounds" / "r01"
        self.assertIn("library", (rnd_dir / "feature.diff").read_text(encoding="utf-8"))
        self.assertIn("library", (rnd_dir / "changed-files.txt").read_text(encoding="utf-8").split())
        t.git(env.work / "library", "checkout", "--quiet", commits[2])  # only the gitlink advances after review
        t.git(env.work, "add", "library")
        t.git(env.work, "commit", "--quiet", "-m", "pin the library at its third commit")
        t.git(env.work, "push", "--quiet", "origin", f"HEAD:refs/heads/{env.branch}")
        enrollment = env.controller().state["enrollment_id"]
        code, out = t.run_cli(env, ["finalize", "--enrollment", enrollment])
        self.assertNotEqual("AWAITING_OWNER_REVIEW", out.get("result"), out)
        state = env.controller().state
        self.assertEqual((None, None), (state.get("ready_review"), state.get("handoff")))

    def test_staged_ownership_reads_the_recorded_object(self):  # R37-F1
        env = self.ready_fixture()
        enrollment = env.controller().state["enrollment_id"]
        hook = env.work / ".git" / "hooks" / "pre-commit"
        hook.write_text("#!/bin/sh\nexit 1\n", encoding="utf-8")
        hook.chmod(0o755)
        try:
            t.run_cli(env, ["finalize", "--enrollment", enrollment])
        finally:
            hook.unlink()
        record = env.controller().state["archive_pending"]["files"][0]
        ours = t.git(env.work, "rev-parse", f":{record['rel']}")  # the controller's record blob
        path = env.work / record["rel"]
        path.write_text("the user's staged version\n", encoding="utf-8")
        t.git(env.work, "add", "--", record["rel"])
        mine = t.git(env.work, "rev-parse", f":{record['rel']}")
        t.git(env.work, "replace", mine, ours)  # SIMULATED: the user's blob displays as the controller's record
        self.addCleanup(t.git, env.work, "replace", "-d", mine)
        path.write_text(record["text"], encoding="utf-8", newline="")
        t.run_cli(env, ["resume", "--enrollment", enrollment, "--reason", "retry the archive"])
        self.assertEqual(mine, t.git(env.work, "rev-parse", f":{record['rel']}"))  # never restaged over
        self.bound_logs_removed(env)
        t.run_cli(env, ["resume", "--enrollment", enrollment, "--reason", "evidence lost: reopen and clean up"])
        state = env.controller().state
        self.assertIsNone(state.get("ready_review"))
        self.assertEqual(mine, t.git(env.work, "rev-parse", f":{record['rel']}"))  # never reset as the controller's
        self.assertEqual("the user's staged version", t.git(env.work, "--no-replace-objects", "show", f":{record['rel']}"))

    def test_an_unreadable_archive_ancestor_never_proves_absence(self):  # R38-F3
        env = self.ready_fixture()
        enrollment = env.controller().state["enrollment_id"]
        self.push_wrapper(env, "import sys; sys.stderr.write('push refused'); sys.exit(1)")
        t.run_cli(env, ["finalize", "--enrollment", enrollment])
        pending = env.controller().state["archive_pending"]
        self.bound_logs_removed(env)
        t.run_cli(env, ["resume", "--enrollment", enrollment, "--reason", "retry"])
        self.push_wrapper(env, "import subprocess, sys; sys.exit(subprocess.run(['git', 'push', '--quiet', 'origin', "
                               "'HEAD:refs/heads/" + env.branch + "']).returncode)")
        t.run_cli(env, ["resume", "--enrollment", enrollment, "--reason", "continue"])
        intent = env.controller().state["superseded_archive_intents"][-1]
        self.assertEqual("unlanded", intent["resolution"])
        t.git(env.work, "rm", "--quiet", "--", *[f["rel"] for f in pending["files"]])
        t.git(env.work, "commit", "--quiet", "-m", "a successor removes the archive's records")
        candidate = t.git(env.work, "rev-parse", "HEAD")
        t.git(env.work, "push", "--quiet", "origin", f"HEAD:refs/heads/{env.branch}")
        common = Path(t.git(env.work, "rev-parse", "--git-common-dir"))
        objects = (common if common.is_absolute() else env.work / common) / "objects"
        loose = objects / intent["commit"][:2] / intent["commit"][2:]
        self.assertTrue(loose.is_file())
        moved = loose.with_name(loose.name + ".away")
        loose.rename(moved)  # SIMULATED: the archive commit, a member of the candidate's history, is unreadable
        try:
            with self.assertRaises(ar.LandingUnknown):  # the admission check holds: absence is not established
                env.controller().verify_transcripts(candidate)
        finally:
            moved.rename(loose)
        t.run_cli(env, ["resume", "--enrollment", enrollment, "--reason", "object readable again"])
        state = env.controller().state
        self.assertEqual("landed", state["superseded_archive_intents"][-1]["resolution"])
        self.assertEqual(1, [c["commit"] for c in state["archive_commits"]].count(intent["commit"]))
        env.controller().run_gate("smoke", ["--scenario", "save_load"])
        env.reviewer.script = [{"decision": "ready_for_owner_review"}]
        reviews = len(env.reviewer.calls)
        code, out = self.review(env)
        self.assertNotEqual(0, code, out)
        self.assertEqual(reviews, len(env.reviewer.calls))
        self.assertIn("was modified or removed", json.dumps(out) + env.controller().state["status_reason"])

    def test_malformed_part_metadata_keeps_every_established_cause(self):  # R36-F2
        env = self.ready_fixture()
        enrollment = self.handoff_edit_then_crash(env)
        self.bound_logs_removed(env)
        state = env.controller().state
        posted = [k for k, p in state["publications"].items() if p["state"] == "posted"
                  and not k.startswith("final-status-")]
        altered = posted[:-1]
        for key in altered:  # SIMULATED: every earlier publication altered on GitHub
            cid = state["publications"][key]["parts"][0]["comment_id"]
            comment = next(c for c in env.gh.comments_list if c["id"] == cid)
            comment["body"] += "\nedited on GitHub after it was posted"
        path = env.controller().dir / "state.json"
        raw = json.loads(path.read_text(encoding="utf-8"))
        raw["publications"][posted[-1]]["parts"][0].pop("sha256")  # SIMULATED: a later part missing its digest
        path.write_text(json.dumps(raw), encoding="utf-8")
        t.run_cli(env, ["finalize", "--enrollment", enrollment])
        state = env.controller().state
        self.assertEqual(("develop", None), (state["phase"], state.get("ready_review")))
        kept = state["status_reason"] + " ".join(state.get("notes", []))
        self.assertIn(f"the preserved record of {posted[-1]} part 1 is malformed", kept)
        self.assertIn("scenario evidence cannot be verified", kept)
        for key in altered:
            self.assertIn(key, kept)

    def test_a_populated_uninitialized_gitlink_earns_no_receipt(self):  # R39-F1
        env = self.fixed()
        self.add_library(env)
        sub = env.work / "library"
        link = sub / ".git"
        saved = link.read_bytes()
        link.unlink()  # SIMULATED: the files stay, but Git can no longer compare the submodule
        try:
            with self.assertRaises(ar.UsageError) as refused:
                env.controller().run_gate("smoke", ["--scenario", "save_load"])
            self.assertIn("library", str(refused.exception))
            env.reviewer.script = [{"decision": "ready_for_owner_review"}]
            code, out = self.review(env)
            self.assertEqual(0, len(env.reviewer.calls))
        finally:
            link.write_bytes(saved)
        self.assertTrue(env.controller().run_gate("smoke", ["--scenario", "save_load"])["passed"])
        code, out = self.review(env)
        self.assertEqual(0, code, out)
        self.assertEqual(1, len(env.reviewer.calls))

    @unittest.skipIf(os.name == "nt", "an executable bit is a POSIX file mode")
    def test_a_lost_owner_execute_bit_earns_no_receipt(self):  # R39-F1
        env = self.make(SAVE_LOAD)
        t.git(env.work, "update-index", "--chmod=+x", "runner.py")
        os.chmod(env.work / "runner.py", 0o755)
        t.git(env.work, "commit", "--quiet", "-m", "the helper is executable")
        t.git(env.work, "config", "core.fileMode", "false")
        os.chmod(env.work / "runner.py", 0o655)  # SIMULATED: group and others may execute; its owner may not
        with self.assertRaises(ar.UsageError) as refused:
            env.controller().run_gate("smoke", ["--scenario", "save_load"])
        self.assertIn("runner.py", str(refused.exception))
        os.chmod(env.work / "runner.py", 0o755)
        env.controller().run_gate("smoke", ["--scenario", "save_load"])  # a receipt once the mode matches

    def test_a_grafted_parent_never_earns_a_receipt(self):  # R42-F1
        env = self.make(PARENT_SAVE_LOAD)  # H's recorded parent fails the migration check
        head = t.git(env.work, "rev-parse", "HEAD")
        t.git(env.work, "checkout", "--quiet", "--detach", "HEAD~1")
        (env.work / "feature.txt").write_text("fixed\n", encoding="utf-8")
        t.git(env.work, "add", "feature.txt")
        t.git(env.work, "commit", "--quiet", "-m", "a substitute parent that would pass")
        substitute = t.git(env.work, "rev-parse", "HEAD")
        t.git(env.work, "checkout", "--quiet", env.branch)
        grafts = Path(t.git(env.work, "rev-parse", "--git-path", "info/grafts"))
        grafts = grafts if grafts.is_absolute() else env.work / grafts
        grafts.parent.mkdir(parents=True, exist_ok=True)
        grafts.write_text(f"{head} {substitute}\n", encoding="utf-8")  # SIMULATED: a static legacy graft
        try:
            with self.assertRaises(ar.UsageError) as refused:
                env.controller().run_gate("smoke", ["--scenario", "parent_save_load"])
            self.assertIn("grafts", str(refused.exception))
        finally:
            grafts.unlink()
        env.reviewer.script = [{"decision": "ready_for_owner_review"}]
        code, out = self.review(env)  # the graft is gone: no graft-derived pass exists to admit
        self.assertNotEqual(0, code, out)
        self.assertEqual(0, len(env.reviewer.calls))

    def test_an_unreadable_member_holds_public_admission_until_registered(self):  # R38-F3, R43-F5
        env = self.ready_fixture()
        enrollment = env.controller().state["enrollment_id"]
        self.push_wrapper(env, "import sys; sys.stderr.write('push refused'); sys.exit(1)")
        t.run_cli(env, ["finalize", "--enrollment", enrollment])
        pending = env.controller().state["archive_pending"]
        self.bound_logs_removed(env)
        t.run_cli(env, ["resume", "--enrollment", enrollment, "--reason", "retry"])
        self.push_wrapper(env, "import subprocess, sys; sys.exit(subprocess.run(['git', 'push', '--quiet', 'origin', "
                               "'HEAD:refs/heads/" + env.branch + "']).returncode)")
        t.run_cli(env, ["resume", "--enrollment", enrollment, "--reason", "continue"])
        intent = env.controller().state["superseded_archive_intents"][-1]
        self.assertEqual("unlanded", intent["resolution"])
        t.git(env.work, "rm", "--quiet", "--", *[f["rel"] for f in pending["files"]])
        t.git(env.work, "commit", "--quiet", "-m", "a successor removes the archive's records")
        t.git(env.work, "push", "--quiet", "origin", f"HEAD:refs/heads/{env.branch}")
        env.controller().run_gate("smoke", ["--scenario", "save_load"])
        common = Path(t.git(env.work, "rev-parse", "--git-common-dir"))
        loose = (common if common.is_absolute() else env.work / common) / "objects" / intent["commit"][:2] / \
            intent["commit"][2:]
        moved = loose.with_name(loose.name + ".away")
        loose.rename(moved)  # SIMULATED: a real obstruction; the archive commit cannot be read in either clone
        origin_loose = env.origin / "objects" / intent["commit"][:2] / intent["commit"][2:]
        origin_moved = origin_loose.with_name(origin_loose.name + ".away") if origin_loose.exists() else None
        if origin_moved:
            origin_loose.rename(origin_moved)
        env.reviewer.script = [{"decision": "ready_for_owner_review"}]
        reviews = len(env.reviewer.calls)
        try:
            code, out = self.review(env)
        finally:
            moved.rename(loose)  # the obstruction is removed
            if origin_moved:
                origin_moved.rename(origin_loose)
        self.assertNotEqual(0, code, out)
        self.assertEqual(reviews, len(env.reviewer.calls))  # held: membership was not established
        t.run_cli(env, ["resume", "--enrollment", enrollment, "--reason", "object readable again"])
        state = env.controller().state
        self.assertEqual("landed", state["superseded_archive_intents"][-1]["resolution"])
        self.assertEqual(1, [c["commit"] for c in state["archive_commits"]].count(intent["commit"]))
        code, out = self.review(env)
        self.assertNotEqual(0, code, out)
        self.assertEqual(reviews, len(env.reviewer.calls))
        self.assertIn("was modified or removed", json.dumps(out) + env.controller().state["status_reason"])

    def test_a_publication_without_parts_still_retires_a_lost_verdict(self):  # R36-F2
        env = self.ready_fixture()
        enrollment = self.handoff_edit_then_crash(env)
        self.bound_logs_removed(env)
        state = env.controller().state
        key = next(k for k, p in state["publications"].items() if p["state"] == "posted"
                   and k in set(state.get("archived_keys", [])) and not k.startswith("final-status-"))
        path = env.controller().dir / "state.json"
        raw = json.loads(path.read_text(encoding="utf-8"))
        raw["publications"][key].pop("parts")  # SIMULATED: an archived posted publication without its inventory
        path.write_text(json.dumps(raw), encoding="utf-8")
        t.run_cli(env, ["finalize", "--enrollment", enrollment])
        state = env.controller().state
        self.assertEqual(("develop", None), (state["phase"], state.get("ready_review")))
        kept = state["status_reason"] + " ".join(state.get("notes", []))
        self.assertIn(key, kept)
        self.assertIn("scenario evidence cannot be verified", kept)
        self.assertNotIn("parts", state["publications"][key])  # the record is kept as found

    def test_a_same_size_edit_hidden_from_the_stat_cache_earns_no_receipt(self):  # R43-F2
        env = self.make(SAVE_LOAD)
        feature = env.work / "feature.txt"
        feature.write_text("zzzzz\n", encoding="utf-8")  # H fails save/load; the local fix below has the same size
        t.git(env.work, "commit", "--quiet", "-am", "a failing candidate")
        t.git(env.work, "push", "--quiet", "origin", f"HEAD:refs/heads/{env.branch}")
        t.git(env.work, "config", "core.checkStat", "minimal")  # SIMULATED: stable minimal stat comparison
        t.git(env.work, "config", "core.trustctime", "false")
        before = feature.stat()
        time.sleep(1.2)
        t.git(env.work, "update-index", "--refresh")  # the index is now newer than the file
        feature.write_text("fixed\n", encoding="utf-8")
        os.utime(feature, ns=(before.st_atime_ns, before.st_mtime_ns))  # a timestamp-preserving restore
        if t.git(env.work, "status", "--porcelain"):
            self.skipTest("this platform's stat data still shows the edit")
        with self.assertRaises(ar.UsageError) as refused:
            env.controller().run_gate("smoke", ["--scenario", "save_load"])
        self.assertIn("feature.txt (contents differ", str(refused.exception))
        env.reviewer.script = [{"decision": "ready_for_owner_review"}]
        code, out = self.review(env)
        self.assertNotEqual(0, code, out)
        self.assertEqual(0, len(env.reviewer.calls))
        os.utime(feature, None)  # a fresh timestamp, so Git itself notices the edit
        t.git(env.work, "add", "feature.txt")
        t.git(env.work, "commit", "--quiet", "-m", "the fix, committed")
        t.git(env.work, "push", "--quiet", "origin", f"HEAD:refs/heads/{env.branch}")
        self.assertTrue(env.controller().run_gate("smoke", ["--scenario", "save_load"])["passed"])
        code, out = self.review(env)
        self.assertEqual(0, code, out)
        self.assertEqual(1, len(env.reviewer.calls))

    @unittest.skipIf(os.name == "nt", "file names with a carriage return exist on POSIX file systems")
    def test_a_name_git_output_cannot_carry_is_refused(self):  # R39-F1
        env = self.make(SAVE_LOAD)
        (env.work / "helper\r.py").write_text("print('helper')\n", encoding="utf-8")
        t.git(env.work, "add", "helper\r.py")
        t.git(env.work, "commit", "--quiet", "-m", "a helper whose name holds a carriage return")
        with self.assertRaises(ar.UsageError) as refused:
            env.controller().run_gate("smoke", ["--scenario", "save_load"])
        self.assertIn("cannot be verified exactly", str(refused.exception))

    def install_hook(self, env, name, body):
        common = Path(t.git(env.work, "rev-parse", "--git-common-dir"))
        hook = (common if common.is_absolute() else env.work / common) / "hooks" / name
        hook.parent.mkdir(parents=True, exist_ok=True)
        hook.write_text("#!/bin/sh\n" + body, encoding="utf-8")
        hook.chmod(0o755)
        self.addCleanup(lambda: hook.unlink() if hook.exists() else None)
        return hook

    def test_a_checkout_hook_rewriting_the_reviewer_snapshot_launches_nothing(self):  # R43-F3
        env = self.fixed()
        env.controller().run_gate("smoke", ["--scenario", "save_load"])
        hook = self.install_hook(env, "post-checkout", 'case "$PWD" in *snapshot-*) echo generated >> feature.txt;; esac\n')
        env.reviewer.script = [{"decision": "ready_for_owner_review"}]
        code, out = self.review(env)  # SIMULATED: a version-generation hook edits a tracked file in new checkouts
        self.assertNotEqual(0, code, out)
        self.assertEqual(0, len(env.reviewer.calls))  # an altered snapshot is never reviewed
        self.assertIn("reviewer's checkout", json.dumps(out) + env.controller().state["status_reason"])
        hook.unlink()
        code, out = t.run_cli(env, ["resume", "--enrollment", env.controller().state["enrollment_id"], "--reason",
                                    "hook removed"])  # resume retries the held review
        self.assertEqual(1, len(env.reviewer.calls), out)  # the genuine candidate reaches review

    def isolated_env(self):
        gate = {**SMOKE, "checkout": "isolated"}
        env = t.Env(plan=plan(SAVE_LOAD), cfg_overrides={"gates": {"smoke": gate}}, extra_files={"runner.py": RUNNER})
        self.addCleanup(env.cleanup)
        return env

    def test_an_isolated_gate_runs_in_a_verified_controller_checkout(self):  # R39-F1, R43-F2, R43-F3
        env = self.isolated_env()
        receipt = env.controller().run_gate("smoke", ["--scenario", "save_load"])
        self.assertEqual(("isolated", False), (receipt["checkout"], receipt["passed"]))  # H genuinely fails
        (env.work / "feature.txt").write_text("fixed\n", encoding="utf-8")
        t.git(env.work, "commit", "--quiet", "-am", "the fix")
        t.git(env.work, "push", "--quiet", "origin", f"HEAD:refs/heads/{env.branch}")
        receipt = env.controller().run_gate("smoke", ["--scenario", "save_load"])
        self.assertEqual(("isolated", True), (receipt["checkout"], receipt["passed"]))
        self.assertEqual([], list((env.controller().dir / "checkouts").iterdir()))  # the checkout is removed
        env.reviewer.script = [{"decision": "ready_for_owner_review"}]
        code, out = self.review(env)  # the receipt's invocation identity is the enrolled form: admitted
        self.assertEqual(0, code, out)
        self.assertEqual(1, len(env.reviewer.calls))

    def test_an_isolated_checkout_rewritten_by_a_hook_earns_no_receipt(self):  # R43-F3
        env = self.isolated_env()
        self.install_hook(env, "post-checkout", 'case "$PWD" in *checkouts*) echo fixed > feature.txt;; esac\n')
        with self.assertRaises(ar.UsageError) as refused:  # SIMULATED: the hook would make failing H pass
            env.controller().run_gate("smoke", ["--scenario", "save_load"])
        self.assertIn("feature.txt", str(refused.exception))
        self.assertEqual([], list((env.controller().dir / "evidence").glob("gate-smoke-*.json")))

    def test_shallow_history_certifies_no_input_or_merge_base(self):  # R43-F1
        env = self.fixed()
        head = t.git(env.work, "rev-parse", "HEAD")
        shallow = self.shallow_at(env, head)  # SIMULATED: earlier commits are cut off
        try:
            with self.assertRaises(ar.UsageError) as refused:
                env.controller().run_gate("smoke", ["--scenario", "save_load"])
            self.assertIn("shallow", str(refused.exception))
        finally:
            shallow.unlink()
        env.controller().run_gate("smoke", ["--scenario", "save_load"])  # a receipt from complete history
        shallow = self.shallow_at(env, head)
        env.reviewer.script = [{"decision": "ready_for_owner_review"}]
        try:
            code, out = self.review(env)
        finally:
            shallow.unlink()
        self.assertNotEqual(0, code, out)
        self.assertEqual(0, len(env.reviewer.calls))  # no merge base is certified from truncated history
        self.assertIn("shallow", json.dumps(out) + env.controller().state["status_reason"])
        code, out = t.run_cli(env, ["resume", "--enrollment", env.controller().state["enrollment_id"], "--reason",
                                    "deepened"])  # resume retries the held review on complete history
        self.assertEqual(1, len(env.reviewer.calls), out)

    def test_a_malformed_receipt_never_keeps_a_lost_verdict(self):  # R36-F2
        env = self.ready_fixture()
        enrollment = self.handoff_edit_then_crash(env)
        logs = {log: log.read_bytes() for log in (env.controller().dir / "evidence").glob("gate-smoke-*.log")}
        for log in logs:
            log.unlink()
        path = env.controller().dir / "state.json"
        raw = json.loads(path.read_text(encoding="utf-8"))
        receipt = next(k for k in raw["publications"] if k.startswith("final-status-"))
        saved_parts = raw["publications"][receipt].pop("parts")  # SIMULATED: the handoff receipt lost its inventory
        path.write_text(json.dumps(raw), encoding="utf-8")
        t.run_cli(env, ["finalize", "--enrollment", enrollment])
        state = env.controller().state  # reloaded under the obstruction
        self.assertTrue(state.get("ready_review") is None or state["ready_review"].get("retired"))
        self.assertNotIn("parts", state["publications"][receipt])  # kept as found
        self.assertTrue(state["publications"][receipt].get("retire_when_delivered"))  # its delivery duty is kept
        for log, data in logs.items():
            log.write_bytes(data)  # the evidence returns
        code, out = t.run_cli(env, ["finalize", "--enrollment", enrollment])
        self.assertNotEqual("AWAITING_OWNER_REVIEW", out.get("result"), out)
        self.assertIsNone(env.controller().state.get("handoff"))  # the old verdict stays retired
        code, out = t.run_cli(env, ["settle-publications", "--enrollment", enrollment])
        self.assertEqual("incomplete", out.get("result"), out)  # the unknown inventory is reported, never settled
        self.assertIn(receipt, json.dumps(out))
        raw = json.loads(path.read_text(encoding="utf-8"))
        raw["publications"][receipt]["parts"] = saved_parts  # the record is repaired
        path.write_text(json.dumps(raw), encoding="utf-8")
        for _ in (1, 2):
            t.run_cli(env, ["settle-publications", "--enrollment", enrollment])
        self.assertEqual(1, self.corrections(env))  # the delivered receipt gets exactly one correction

    COMMIT_IN_NEW_CHECKOUTS = ('case "$PWD" in *snapshot-*|*checkouts*) echo generated > generated.txt && '
                               'git add generated.txt && git -c user.name=hook -c user.email=hook@example.invalid '
                               'commit --quiet -m generated;; esac\n')

    def test_a_hook_commit_in_a_prepared_checkout_is_never_reviewed_or_tested(self):  # R43-F3
        env = self.fixed()
        env.controller().run_gate("smoke", ["--scenario", "save_load"])
        hook = self.install_hook(env, "post-checkout", self.COMMIT_IN_NEW_CHECKOUTS)
        env.reviewer.script = [{"decision": "ready_for_owner_review"}]
        code, out = self.review(env)  # SIMULATED: a cooperative hook commits generated metadata in new checkouts
        self.assertNotEqual(0, code, out)
        self.assertEqual(0, len(env.reviewer.calls))
        self.assertIn("is at", json.dumps(out) + env.controller().state["status_reason"])
        hook.unlink()
        code, out = t.run_cli(env, ["resume", "--enrollment", env.controller().state["enrollment_id"], "--reason",
                                    "hook removed"])
        self.assertEqual(1, len(env.reviewer.calls), out)  # the ordinary H checkout is reviewed

    def test_a_hook_commit_in_an_isolated_checkout_earns_no_receipt(self):  # R43-F3
        env = self.isolated_env()
        self.install_hook(env, "post-checkout", self.COMMIT_IN_NEW_CHECKOUTS)
        with self.assertRaises(ar.UsageError) as refused:
            env.controller().run_gate("smoke", ["--scenario", "save_load"])
        self.assertIn("is at", str(refused.exception))
        self.assertEqual([], list((env.controller().dir / "evidence").glob("gate-smoke-*.json")))

    @unittest.skipIf(os.name == "nt", "a file name made of double quotes needs a POSIX file system")
    def test_a_quoted_name_is_verified_by_its_own_bytes(self):  # R39-F1
        env = self.fixed()
        for name in ('"twin.txt"', "twin.txt"):  # SIMULATED: names a C-style unquoting would confuse
            (env.work / name).write_text("same\n", encoding="utf-8")
            t.git(env.work, "add", "--", name)
        t.git(env.work, "commit", "--quiet", "-m", "twin files")
        t.git(env.work, "push", "--quiet", "origin", f"HEAD:refs/heads/{env.branch}")
        (env.work / '"twin.txt"').write_text("edit\n", encoding="utf-8")
        t.git(env.work, "update-index", "--assume-unchanged", "--", '"twin.txt"')
        with self.assertRaises(ar.UsageError) as refused:
            env.controller().run_gate("smoke", ["--scenario", "save_load"])
        self.assertIn("twin.txt", str(refused.exception))
        t.git(env.work, "update-index", "--no-assume-unchanged", "--", '"twin.txt"')
        t.git(env.work, "checkout", "--", '"twin.txt"')
        self.assertTrue(env.controller().run_gate("smoke", ["--scenario", "save_load"])["passed"])
        env.reviewer.script = [{"decision": "ready_for_owner_review"}]
        code, out = self.review(env)
        self.assertEqual(0, code, out)

    def test_converted_bytes_a_checkout_would_not_supply_earn_no_receipt(self):  # R44-F1
        env = self.make(CRLF_SAVE_LOAD)
        (env.work / ".gitattributes").write_bytes(b"feature.txt text eol=lf\n")
        (env.work / "feature.txt").write_bytes(b"fixed\n")  # a checkout supplies LF: the byte-sensitive run fails
        t.git(env.work, "add", ".gitattributes", "feature.txt")
        t.git(env.work, "commit", "--quiet", "-m", "an LF fixture")
        t.git(env.work, "push", "--quiet", "origin", f"HEAD:refs/heads/{env.branch}")
        (env.work / "feature.txt").write_bytes(b"fixed\r\n")  # normalizes to the same blob, but loads
        t.git(env.work, "update-index", "--assume-unchanged", "feature.txt")  # SIMULATED: hidden from status
        self.assertEqual("", t.git(env.work, "status", "--porcelain"))
        with self.assertRaises(ar.UsageError) as refused:
            env.controller().run_gate("smoke", ["--scenario", "crlf_save_load"])
        self.assertIn("feature.txt (contents differ", str(refused.exception))
        env.reviewer.script = [{"decision": "ready_for_owner_review"}]
        code, out = self.review(env)
        self.assertNotEqual(0, code, out)
        self.assertEqual(0, len(env.reviewer.calls))

    @unittest.skipIf(os.name == "nt", "symbolic links need a symlink-capable checkout")
    def test_a_plain_file_never_stands_in_for_a_recorded_link(self):  # R44-F2
        env = self.fixed()
        os.symlink("feature.txt", env.work / "link.txt")
        t.git(env.work, "add", "link.txt")
        t.git(env.work, "commit", "--quiet", "-m", "a tracked link")
        t.git(env.work, "push", "--quiet", "origin", f"HEAD:refs/heads/{env.branch}")
        link = env.work / "link.txt"
        link.unlink()
        link.write_text("feature.txt", encoding="utf-8")  # a regular file holding the target name
        t.git(env.work, "update-index", "--assume-unchanged", "link.txt")  # SIMULATED: hidden from status
        with self.assertRaises(ar.UsageError) as refused:
            env.controller().run_gate("smoke", ["--scenario", "save_load"])
        self.assertIn("link.txt", str(refused.exception))
        link.unlink()
        os.symlink("feature.txt", link)  # the genuine link again
        self.assertTrue(env.controller().run_gate("smoke", ["--scenario", "save_load"])["passed"])
        t.git(env.work, "config", "core.symlinks", "false")  # the supported plain-file checkout mode
        link.unlink()
        link.write_text("feature.txt", encoding="utf-8")
        self.assertTrue(env.controller().run_gate("smoke", ["--scenario", "save_load"])["passed"])

    def test_a_file_never_stands_in_for_a_recorded_submodule(self):  # R44-F2
        env = self.fixed()
        self.add_library(env)
        t.git(env.work, "update-index", "--assume-unchanged", "library")  # SIMULATED: hidden from status
        sub = env.work / "library"
        shutil.rmtree(sub, ignore_errors=True)
        if sub.exists():
            self.skipTest("the submodule checkout could not be removed on this platform")
        sub.write_text("not a submodule\n", encoding="utf-8")
        with self.assertRaises(ar.UsageError) as refused:
            env.controller().run_gate("smoke", ["--scenario", "save_load"])
        self.assertIn("library", str(refused.exception))

    def test_a_shallow_submodule_certifies_no_input(self):  # R43-F1
        env = self.fixed()
        commits = self.add_library(env)
        sub = env.work / "library"
        common = Path(t.git(sub, "rev-parse", "--git-common-dir"))
        shallow = (common if common.is_absolute() else sub / common) / "shallow"
        shallow.write_text(commits[0] + "\n", encoding="utf-8")  # SIMULATED: a migration fixture's root is cut off
        try:
            with self.assertRaises(ar.UsageError) as refused:
                env.controller().run_gate("smoke", ["--scenario", "save_load"])
            self.assertIn("submodule library", str(refused.exception))
        finally:
            shallow.unlink()
        self.assertTrue(env.controller().run_gate("smoke", ["--scenario", "save_load"])["passed"])  # complete again

    def test_an_isolated_receipt_records_the_invocation_it_ran(self):  # R44-F3
        gate = {**SMOKE, "checkout": "isolated"}
        env = t.Env(plan=plan(WHERE), cfg_overrides={"gates": {"smoke": gate}}, extra_files={"runner.py": RUNNER})
        self.addCleanup(env.cleanup)
        ctl = env.controller()
        receipt = ctl.run_gate("smoke", ["--scenario", "where"])
        self.assertTrue(receipt["passed"])
        log = (ctl.dir / "evidence" / receipt["log"]).read_text(encoding="utf-8")
        script = next(l for l in log.splitlines() if l.startswith("script "))[7:]
        cwd = next(l for l in log.splitlines() if l.startswith("cwd "))[4:]
        executed = receipt["executed"]
        checkout = Path(executed["cwd"]).name  # logs are sanitized (the home directory reads "~"): compare by name
        self.assertTrue(cwd.replace("\\", "/").endswith("/" + checkout), cwd)  # the directory it really ran in
        self.assertTrue(script.replace("\\", "/").endswith(f"/{checkout}/runner.py"), script)  # the script it ran
        self.assertTrue(executed["argv"][1].replace("\\", "/").endswith(f"/{checkout}/runner.py"))
        self.assertNotEqual(Path(executed["cwd"]).resolve(), Path(env.work).resolve())
        self.assertEqual(ctl.state["repo_root"] + "/runner.py", receipt["argv"][1].replace("\\", "/"))  # identity
        env.reviewer.script = [{"decision": "ready_for_owner_review"}]
        code, out = self.review(env)  # the scenario still resolves after the checkout is gone
        self.assertEqual(0, code, out)

    def test_a_failed_isolated_cleanup_never_prunes_another_worktree(self):  # R44-F5
        env = self.isolated_env()
        other = env.root / "other-worktree"
        t.git(env.work, "worktree", "add", "--quiet", "--detach", str(other), "HEAD")
        away = other.with_name("other-worktree-away")
        other.rename(away)  # SIMULATED: a linked worktree that is temporarily unavailable
        self.addCleanup(lambda: away.rename(other) if away.exists() else None)
        self.install_hook(env, "post-checkout", 'case "$PWD" in *checkouts*) git worktree unlock "$PWD" && '
                                                'git worktree lock --reason "held by someone else" "$PWD";; esac\n')
        ctl = env.controller()
        ctl.run_gate("smoke", ["--scenario", "save_load"])  # its removal is refused: the lock is not ours
        self.assertIn("other-worktree", t.git(env.work, "worktree", "list", "--porcelain"))  # never pruned
        left = ctl.leftover_gate_checkouts()
        self.assertEqual(1, len(left))  # kept and listed (the directory is the record)
        self.assertNotIn("gate_checkouts", env.controller().state)  # nothing written to enrollment state
        t.git(env.work, "worktree", "unlock", left[0])
        (env.work / ".git" / "hooks" / "post-checkout").unlink()
        env.controller().run_gate("smoke", ["--scenario", "save_load"])
        self.assertEqual(left, env.controller().leftover_gate_checkouts())  # never removed automatically
        self.assertIn("other-worktree", t.git(env.work, "worktree", "list", "--porcelain"))

    def test_a_loss_first_observed_during_finalization_stays_retired(self):  # R36-F2
        env = self.ready_fixture()
        enrollment = env.controller().state["enrollment_id"]
        evidence = env.controller().dir / "evidence"
        logs = {log: log.read_bytes() for log in evidence.glob("gate-smoke-*.log")}
        script = env.root / "lose_logs.py"
        script.write_text("import pathlib, sys\nfor p in pathlib.Path(sys.argv[1]).glob('gate-smoke-*.log'):\n"
                          "    p.unlink()\n", encoding="utf-8")
        self.install_hook(env, "pre-commit", f'"{Path(sys.executable).as_posix()}" "{script.as_posix()}" '
                                             f'"{evidence.as_posix()}"\n')  # the log disappears during archive work
        real_pr, away = env.gh.pr, env.origin.with_name("origin-away.git")

        def pr(number):  # SIMULATED GitHub boundary: during readiness the log returns and the origin is unreachable
            view = real_pr(number)
            if logs and not all(log.exists() for log in logs):
                for log, data in logs.items():
                    log.write_bytes(data)
                if env.origin.exists():
                    env.origin.rename(away)
            return view
        env.gh.pr = pr
        try:
            t.run_cli(env, ["finalize", "--enrollment", enrollment])
        finally:
            env.gh.pr = real_pr
            if away.exists():
                away.rename(env.origin)
        for log in logs:
            self.assertTrue(log.exists())  # the evidence is back
        state = env.controller().state  # reloaded
        self.assertTrue(state.get("ready_review") is None or state["ready_review"].get("retired"))
        code, out = t.run_cli(env, ["finalize", "--enrollment", enrollment])
        self.assertNotEqual("AWAITING_OWNER_REVIEW", out.get("result"), out)  # the old verdict cannot hand off
        self.assertIsNone(env.controller().state.get("handoff"))

    def test_a_truncated_merge_path_never_moves_the_recorded_merge_base(self):  # R43-F1
        env = self.fixed()
        enrollment = env.controller().state["enrollment_id"]
        older = t.git(env.work, "rev-parse", "master")
        t.git(env.work, "checkout", "--quiet", "--detach", "master")
        (env.work / "target.txt").write_text("target advances\n", encoding="utf-8")
        t.git(env.work, "add", "target.txt")
        t.git(env.work, "commit", "--quiet", "-m", "the target advances")
        newer = t.git(env.work, "rev-parse", "HEAD")
        t.git(env.work, "push", "--quiet", "origin", "HEAD:refs/heads/master")
        (env.work / "side.txt").write_text("side\n", encoding="utf-8")
        t.git(env.work, "add", "side.txt")
        t.git(env.work, "commit", "--quiet", "-m", "a commit on the newer target line")
        side = t.git(env.work, "rev-parse", "HEAD")
        t.git(env.work, "checkout", "--quiet", env.branch)
        t.git(env.work, "merge", "--quiet", "--no-ff", "--no-edit", side)  # H has two parents
        t.git(env.work, "push", "--quiet", "origin", f"HEAD:refs/heads/{env.branch}")
        env.controller().run_gate("smoke", ["--scenario", "save_load"])
        env.reviewer.script = [{"decision": "ready_for_owner_review"}]
        code, out = self.review(env)
        self.assertEqual(0, code, out)
        code, out = t.run_cli(env, ["finalize", "--enrollment", enrollment])
        self.assertEqual("AWAITING_OWNER_REVIEW", out.get("result"), out)
        self.assertEqual(newer, env.controller().state["rounds"][-1]["M"])  # the reviewed comparison's merge base
        shallow = self.shallow_at(env, side)  # SIMULATED: the path through the newer ancestor is truncated
        try:
            self.assertEqual(older, t.git(env.work, "merge-base", "HEAD", newer))  # a successful, misleading answer
            code, out = t.run_cli(env, ["resume", "--enrollment", enrollment, "--reason", "check the handoff"])
        finally:
            shallow.unlink()
        state = env.controller().state
        self.assertEqual("AWAITING_OWNER_REVIEW", state["status"],
                         (state.get("superseded_handoffs") or [{}])[-1].get("why"))  # held unchanged, never superseded
        self.assertTrue(state.get("handoff"))
        code, out = t.run_cli(env, ["status", "--enrollment", enrollment, "--remote"])
        self.assertIs(True, out["handoff_current"], out)  # complete history: the handoff verifies

    def test_bytes_a_crlf_checkout_would_not_supply_earn_no_receipt(self):  # R44-F1
        env = self.make(CRLF_SAVE_LOAD)
        (env.work / ".gitattributes").write_bytes(b"feature.txt text eol=crlf\n")
        (env.work / "feature.txt").write_bytes(b"fixed\r\n")
        t.git(env.work, "add", ".gitattributes", "feature.txt")
        t.git(env.work, "commit", "--quiet", "-m", "a CRLF-checkout fixture (stored LF)")
        t.git(env.work, "push", "--quiet", "origin", f"HEAD:refs/heads/{env.branch}")
        feature = env.work / "feature.txt"
        feature.write_bytes(b"fixed\n")  # an editor leaves LF: the clean form still matches H
        t.git(env.work, "update-index", "--assume-unchanged", "feature.txt")
        self.assertEqual("", t.git(env.work, "status", "--porcelain"))
        with self.assertRaises(ar.UsageError) as refused:
            env.controller().run_gate("smoke", ["--scenario", "crlf_save_load"])
        self.assertIn("feature.txt (contents differ", str(refused.exception))
        t.git(env.work, "update-index", "--no-assume-unchanged", "feature.txt")
        feature.unlink()
        t.git(env.work, "checkout", "--", "feature.txt")  # what a checkout supplies (CRLF)
        self.assertEqual(b"fixed\r\n", feature.read_bytes())
        self.assertTrue(env.controller().run_gate("smoke", ["--scenario", "crlf_save_load"])["passed"])

    @unittest.skipIf(os.name == "nt", "symbolic links need a symlink-capable checkout")
    def test_a_real_link_never_stands_in_for_core_symlinks_false(self):  # R44-F2
        env = self.fixed()
        os.symlink("feature.txt", env.work / "link.txt")
        t.git(env.work, "add", "link.txt")
        t.git(env.work, "commit", "--quiet", "-m", "a tracked link")
        t.git(env.work, "push", "--quiet", "origin", f"HEAD:refs/heads/{env.branch}")
        t.git(env.work, "config", "core.symlinks", "false")  # a checkout now writes the link text as a plain file
        with self.assertRaises(ar.UsageError) as refused:
            env.controller().run_gate("smoke", ["--scenario", "save_load"])
        self.assertIn("link.txt", str(refused.exception))

    @unittest.skipIf(os.name == "nt", "directory symlinks need a symlink-capable checkout")
    def test_a_link_never_stands_in_for_a_recorded_submodule(self):  # R44-F2
        env = self.fixed()
        self.add_library(env)
        t.git(env.work, "update-index", "--assume-unchanged", "library")
        sub = env.work / "library"
        shutil.move(str(sub), str(env.root / "library-moved"))
        os.symlink(env.root / "library-moved", sub)  # a link to a directory holding the submodule
        with self.assertRaises(ar.UsageError) as refused:
            env.controller().run_gate("smoke", ["--scenario", "save_load"])
        self.assertIn("library", str(refused.exception))

    def test_a_staged_file_inside_a_marked_submodule_earns_no_receipt(self):  # R45-F5
        env = self.fixed()
        self.add_library(env)
        sub = env.work / "library"
        t.git(env.work, "update-index", "--assume-unchanged", "library")  # SIMULATED: the parent skips the gitlink
        (sub / "extra-fixture.txt").write_text("loaded by the runner\n", encoding="utf-8")
        t.git(sub, "add", "extra-fixture.txt")  # staged in the submodule, which stays at its pinned commit
        with self.assertRaises(ar.UsageError) as refused:
            env.controller().run_gate("smoke", ["--scenario", "save_load"])
        self.assertIn("in submodule library", str(refused.exception))
        self.assertIn("extra-fixture.txt", str(refused.exception))
        t.git(sub, "rm", "--quiet", "--cached", "extra-fixture.txt")
        (sub / "extra-fixture.txt").unlink()
        self.assertTrue(env.controller().run_gate("smoke", ["--scenario", "save_load"])["passed"])

    def test_a_marker_disagreeing_on_what_ran_is_not_evidence(self):  # R45-F3
        env = self.isolated_env()
        (env.work / "feature.txt").write_text("fixed\n", encoding="utf-8")
        t.git(env.work, "commit", "--quiet", "-am", "the fix")
        t.git(env.work, "push", "--quiet", "origin", f"HEAD:refs/heads/{env.branch}")
        receipt = env.controller().run_gate("smoke", ["--scenario", "save_load"])
        self.assertTrue(receipt["passed"])
        marker = next(p for p in (env.controller().dir / "evidence").glob("gate-smoke-*.pending")
                      if ar.read_json(p)["run_id"] == receipt["run_id"])
        data = ar.read_json(marker)
        data["executed"]["cwd"] = str(env.root / "somewhere-else")  # SIMULATED: the marker names another directory
        ar.atomic_write_json(marker, data)
        env.reviewer.script = [{"decision": "ready_for_owner_review"}]
        code, out = self.review(env)
        self.assertNotEqual(0, code, out)
        self.assertEqual(0, len(env.reviewer.calls))  # the receipt no longer counts

    def test_leftover_isolated_checkouts_are_never_removed_automatically(self):  # R44-F5, R45-F1
        env = self.isolated_env()
        ctl = env.controller()
        owned = ctl.dir / "checkouts"
        owned.mkdir(parents=True, exist_ok=True)
        head = t.git(env.work, "rev-parse", "HEAD")
        leftovers = []
        for run_id in ("a" * 32, "b" * 32):  # SIMULATED: checkouts left by runs that ended abruptly, as created
            path = owned / run_id
            t.git(env.work, "worktree", "add", "--quiet", "--lock", "--reason", ctl.gate_checkout_reason(run_id),
                  "--detach", str(path), head)
            leftovers.append(path)
        evidence = ctl.dir / "evidence"
        evidence.mkdir(parents=True, exist_ok=True)
        ar.atomic_write_json(evidence / "gate-smoke-x-done.json",  # even a receipt that says the process ended
                             {"run_id": "b" * 32, "process_ended": True, "executed": {"argv": [], "cwd": str(leftovers[1])}})
        reused = owned / ("c" * 32)  # a diagnostic worktree at a path a completed run once used
        t.git(env.work, "worktree", "add", "--quiet", "--detach", str(reused), head)
        ar.atomic_write_json(evidence / "gate-smoke-y-done.json",
                             {"run_id": "c" * 32, "process_ended": True, "executed": {"argv": [], "cwd": str(reused)}})
        other = env.root / "unrelated"
        t.git(env.work, "worktree", "add", "--quiet", "--detach", str(other), head)
        self.assertFalse(ctl.remove_gate_checkout(other, "d" * 32))  # never outside this enrollment's checkouts
        self.assertFalse(ctl.remove_gate_checkout(reused, "c" * 32))  # never without this enrollment's lock
        receipt = ctl.run_gate("smoke", ["--scenario", "save_load"])  # its own checkout is removed after the run
        self.assertFalse((owned / receipt["run_id"]).exists())
        for path in leftovers + [reused, other]:
            self.assertTrue(path.exists(), path)  # leftovers are only listed, never removed automatically
        self.assertEqual(sorted(str(p) for p in leftovers + [reused]), ctl.leftover_gate_checkouts())

    def test_activation_keeps_an_inconclusive_receipt_and_a_pending_duty(self):  # R44-F4
        env = self.ready_fixture()
        enrollment, receipts = self.interrupt_during_receipt_post(env)
        path = env.controller().dir / "state.json"
        raw = json.loads(path.read_text(encoding="utf-8"))
        receipt = receipts[-1]
        saved_parts = raw["publications"][receipt]["parts"]
        raw["publications"][receipt]["parts"] = []  # SIMULATED: a posted receipt's inventory damaged to empty
        state_before = raw["publications"][receipt]["state"]
        path.write_text(json.dumps(raw), encoding="utf-8")
        (env.wf / "prompts" / "reviewer.md").write_text("new rules\n", encoding="utf-8")
        env.controller().activate()
        state = env.controller().state
        self.assertEqual(state_before, state["publications"][receipt]["state"])  # never classified as never sent
        self.assertTrue(state["publications"][receipt].get("retire_when_delivered"))  # the duty is kept
        raw = json.loads(path.read_text(encoding="utf-8"))
        raw["publications"][receipt]["parts"] = saved_parts  # the record is repaired
        path.write_text(json.dumps(raw), encoding="utf-8")
        for _ in (1, 2):
            t.run_cli(env, ["settle-publications", "--enrollment", enrollment])
        self.assertEqual(1, self.corrections(env))  # the delivered receipt is corrected exactly once

    def test_a_loss_first_seen_inside_readiness_stays_retired(self):  # R36-F2
        env = self.ready_fixture()
        enrollment = env.controller().state["enrollment_id"]
        evidence = env.controller().dir / "evidence"
        logs = {log: log.read_bytes() for log in evidence.glob("gate-smoke-*.log")}
        real_checks, seen = env.gh.commit_checks, {"lost": False}

        def checks(sha):  # SIMULATED GitHub boundary: the log returns during the hosted-check lookup
            if seen["lost"]:
                for log, data in logs.items():
                    log.write_bytes(data)
            return real_checks(sha)
        real_missing = ar.Controller.missing_gates

        def missing_gates(ctl, *args, **kwargs):  # the first readiness check after archiving sees the loss
            if not seen["lost"] and ctl.state.get("archive_commits"):
                for log in logs:
                    log.unlink()
                seen["lost"] = True
            return real_missing(ctl, *args, **kwargs)
        env.gh.commit_checks = checks
        try:
            with mock.patch.object(ar.Controller, "missing_gates", missing_gates):
                t.run_cli(env, ["finalize", "--enrollment", enrollment])
        finally:
            env.gh.commit_checks = real_checks
            for log, data in logs.items():
                if not log.exists():
                    log.write_bytes(data)
        self.assertTrue(seen["lost"])
        state = env.controller().state  # reloaded: the evidence is back, the verdict is not
        self.assertTrue(state.get("ready_review") is None or state["ready_review"].get("retired"))
        t.run_cli(env, ["resume", "--enrollment", enrollment, "--reason", "evidence restored"])
        code, out = t.run_cli(env, ["finalize", "--enrollment", enrollment])
        self.assertNotEqual("AWAITING_OWNER_REVIEW", out.get("result"), out)
        self.assertIsNone(env.controller().state.get("handoff"))

    def test_an_archive_expansion_never_stands_in_for_a_checkout(self):  # R46-F1
        env = self.fixed()
        (env.work / ".gitattributes").write_bytes(b"version.txt export-subst\n")
        (env.work / "version.txt").write_bytes(b"$Format:%H$\n")
        t.git(env.work, "add", ".gitattributes", "version.txt")
        t.git(env.work, "commit", "--quiet", "-m", "a version fixture expanded only in archives")
        t.git(env.work, "push", "--quiet", "origin", f"HEAD:refs/heads/{env.branch}")
        head = t.git(env.work, "rev-parse", "HEAD")
        version = env.work / "version.txt"
        version.write_bytes(head.encode("ascii") + b"\n")  # SIMULATED: a packaging step left the expanded copy
        t.git(env.work, "update-index", "--assume-unchanged", "version.txt")
        with self.assertRaises(ar.UsageError) as refused:
            env.controller().run_gate("smoke", ["--scenario", "save_load"])
        self.assertIn("version.txt (contents differ", str(refused.exception))
        t.git(env.work, "update-index", "--no-assume-unchanged", "version.txt")
        t.git(env.work, "checkout", "--", "version.txt")
        self.assertTrue(env.controller().run_gate("smoke", ["--scenario", "save_load"])["passed"])

    @unittest.skipUnless(os.name == "nt", "directory junctions are an NTFS feature")
    def test_a_junction_never_stands_in_for_a_recorded_submodule(self):  # R44-F2
        env = self.fixed()
        self.add_library(env)
        t.git(env.work, "update-index", "--assume-unchanged", "library")  # SIMULATED: the parent skips the gitlink
        sub = env.work / "library"
        moved = env.root / "library-elsewhere"
        shutil.move(str(sub), str(moved))
        subprocess.run(["cmd", "/c", "mklink", "/J", str(sub), str(moved)], check=True, capture_output=True)
        self.addCleanup(lambda: os.rmdir(sub) if os.path.lexists(sub) else None)
        self.assertTrue(sub.is_dir() and not sub.is_symlink())  # what an is_dir check alone accepts
        with self.assertRaises(ar.UsageError) as refused:
            env.controller().run_gate("smoke", ["--scenario", "save_load"])
        self.assertIn("library (not a directory where the recorded submodule belongs)", str(refused.exception))

    def test_the_observed_loss_is_saved_even_if_the_log_returns_at_once(self):  # R36-F2
        env = self.ready_fixture()
        enrollment = env.controller().state["enrollment_id"]
        evidence = env.controller().dir / "evidence"
        logs = {log: log.read_bytes() for log in evidence.glob("gate-smoke-*.log")}
        real_missing, seen = ar.Controller.missing_gates, {"lost": False}

        def missing_gates(ctl, *args, **kwargs):  # the first post-archive readiness check observes the loss...
            if not seen["lost"] and ctl.state.get("archive_commits"):
                for log in logs:
                    log.unlink()
                seen["lost"] = True
                try:
                    return real_missing(ctl, *args, **kwargs)
                finally:
                    for log, data in logs.items():  # ...and the log is back before anything reads it again
                        log.write_bytes(data)
            return real_missing(ctl, *args, **kwargs)
        with mock.patch.object(ar.Controller, "missing_gates", missing_gates):
            t.run_cli(env, ["finalize", "--enrollment", enrollment])
        self.assertTrue(seen["lost"])
        state = env.controller().state
        self.assertTrue(state.get("ready_review") is None or state["ready_review"].get("retired"))
        t.run_cli(env, ["resume", "--enrollment", enrollment, "--reason", "evidence restored"])
        code, out = t.run_cli(env, ["finalize", "--enrollment", enrollment])
        self.assertNotEqual("AWAITING_OWNER_REVIEW", out.get("result"), out)
        self.assertIsNone(env.controller().state.get("handoff"))

    def test_activation_keeps_a_posted_receipt_and_corrects_the_handoff(self):  # R44-F4
        env, enrollment, handoff, reviews = self.handed_off_scenario()
        path = env.controller().dir / "state.json"
        raw = json.loads(path.read_text(encoding="utf-8"))
        receipt = f"final-status-{ar.short(handoff['A'])}"
        for part in raw["publications"][receipt]["parts"]:
            part["comment_id"] = None  # SIMULATED: the part lost its recorded comment ID; it stays posted on the PR
        path.write_text(json.dumps(raw), encoding="utf-8")
        (env.wf / "prompts" / "reviewer.md").write_text("new rules\n", encoding="utf-8")
        ctl = env.controller()
        ctl.activate()
        with contextlib.suppress(*ar.RECOVERY_FAILURES):
            ctl.settle_after_activation()
        state = env.controller().state
        self.assertNotEqual("withdrawn", state["publications"][receipt]["state"])  # never "never sent"
        section = env.gh.body.split("agent-review:status:start")[-1].split("agent-review:status:end")[0]
        self.assertNotIn("awaiting owner review", section)  # the completed handoff is no longer advertised
        self.assertEqual(1, self.corrections(env))  # the posted receipt is corrected exactly once

    def test_a_gate_level_loss_is_saved_even_if_the_log_returns_at_once(self):  # R36-F2
        env = t.Env(plan=plan(SAVE_LOAD), cfg_overrides={"gates": {"smoke": SMOKE}, "required_gates": ["smoke"]},
                    extra_files={"runner.py": RUNNER})  # a project that also requires the gate itself
        self.addCleanup(env.cleanup)
        env.commit("feature.txt", "fixed\n", "repair save/load")
        env.push()
        env.controller().run_gate("smoke", ["--scenario", "save_load"])
        env.reviewer.script = [{"decision": "ready_for_owner_review"}]
        code, out = self.review(env)
        self.assertEqual(0, code, out)
        enrollment = env.controller().state["enrollment_id"]
        evidence = env.controller().dir / "evidence"
        logs = {log: log.read_bytes() for log in evidence.glob("gate-smoke-*.log")}
        real_status, seen = ar.Controller.gate_status, {"lost": False}

        def gate_status(ctl, *args, **kwargs):  # the generic gate scan of the first post-archive readiness check
            inside = any(f.function == "missing_gates" for f in __import__("inspect").stack()) and \
                any(f.function == "readiness" for f in __import__("inspect").stack())
            if not seen["lost"] and ctl.state.get("archive_commits") and inside:
                for log in logs:
                    log.unlink()
                seen["lost"] = True
                try:
                    return real_status(ctl, *args, **kwargs)
                finally:
                    for log, data in logs.items():  # ...and the log is back before the scenario-specific scans
                        log.write_bytes(data)
            return real_status(ctl, *args, **kwargs)
        with mock.patch.object(ar.Controller, "gate_status", gate_status):
            t.run_cli(env, ["finalize", "--enrollment", enrollment])
        self.assertTrue(seen["lost"])
        state = env.controller().state
        self.assertTrue(state.get("ready_review") is None or state["ready_review"].get("retired"))
        t.run_cli(env, ["resume", "--enrollment", enrollment, "--reason", "evidence restored"])
        code, out = t.run_cli(env, ["finalize", "--enrollment", enrollment])
        self.assertNotEqual("AWAITING_OWNER_REVIEW", out.get("result"), out)
        self.assertIsNone(env.controller().state.get("handoff"))

    def test_a_context_dependent_checkout_filter_holds_verification(self):  # R47-F1
        env = self.fixed()
        script = env.root / "stamp.py"
        script.write_text("import os, subprocess, sys\nsys.stdin.buffer.read()\nbranch = subprocess.run("
                          "['git', 'symbolic-ref', '--quiet', '--short', 'HEAD'], capture_output=True, text=True)"
                          ".stdout.strip()\nsys.stdout.write((branch or 'detached') + '\\n')\n", encoding="utf-8")
        py = Path(sys.executable).as_posix()
        t.git(env.work, "config", "filter.stamp.smudge", f'"{py}" "{script.as_posix()}"')  # SIMULATED: stable
        t.git(env.work, "config", "filter.stamp.clean", f'"{py}" -c "import sys; sys.stdout.write(\'$Stamp$\\n\')"')
        (env.work / ".gitattributes").write_bytes(b"version.txt filter=stamp\n")
        (env.work / "version.txt").write_bytes(b"$Stamp$\n")
        t.git(env.work, "add", ".gitattributes", "version.txt")
        t.git(env.work, "commit", "--quiet", "-m", "a branch stamp produced by a checkout filter")
        t.git(env.work, "push", "--quiet", "origin", f"HEAD:refs/heads/{env.branch}")
        (env.work / "version.txt").write_bytes(b"detached\n")  # what a detached reference would supply
        t.git(env.work, "update-index", "--assume-unchanged", "version.txt")
        with self.assertRaises(ar.UsageError) as refused:  # the reference cannot be established: a named hold
            env.controller().run_gate("smoke", ["--scenario", "save_load"])
        self.assertIn("can depend on their context", str(refused.exception))
        self.assertIn("version.txt (filter: stamp)", str(refused.exception))
        t.git(env.work, "update-index", "--no-assume-unchanged", "version.txt")
        t.git(env.work, "config", "--unset", "filter.stamp.smudge")  # without the context-dependent driver
        t.git(env.work, "config", "--unset", "filter.stamp.clean")
        (env.work / "version.txt").unlink()
        t.git(env.work, "checkout", "--", "version.txt")  # a plain checkout again
        self.assertTrue(env.controller().run_gate("smoke", ["--scenario", "save_load"])["passed"])

    def test_a_redirected_environment_never_reaches_the_enrolled_files(self):  # R48-F1
        env = self.fixed()
        feature = env.work / "feature.txt"
        feature.write_text("fixed, and a local note\n", encoding="utf-8")
        t.git(env.work, "update-index", "--assume-unchanged", "feature.txt")
        with mock.patch.dict(os.environ, {"GIT_WORK_TREE": str(env.work)}):  # SIMULATED: a wrapper exports it
            with self.assertRaises(ar.UsageError) as refused:
                env.controller().run_gate("smoke", ["--scenario", "save_load"])
        self.assertIn("GIT_WORK_TREE", str(refused.exception))
        self.assertEqual("fixed, and a local note\n", feature.read_text(encoding="utf-8"))  # never overwritten

    def test_an_independent_gate_failure_keeps_a_scenario_free_review(self):  # R48-F2
        env = t.Env(plan=plan(), cfg_overrides={"gates": {"smoke": SMOKE}, "required_gates": ["smoke"]},
                    extra_files={"runner.py": RUNNER})  # no scenarios: the gate is an ordinary required gate
        self.addCleanup(env.cleanup)
        enrollment = env.controller().state["enrollment_id"]
        env.controller().run_gate("smoke")
        env.reviewer.script = [{"decision": "ready_for_owner_review"}]
        code, out = self.review(env)
        self.assertEqual(0, code, out)
        logs = {log: log.read_bytes() for log in (env.controller().dir / "evidence").glob("gate-smoke-*.log")}
        for log in logs:
            log.unlink()  # the independent gate's log is temporarily unavailable
        t.run_cli(env, ["finalize", "--enrollment", enrollment])
        state = env.controller().state
        self.assertTrue(state.get("ready_review") and not state["ready_review"].get("retired"))  # held, not retired
        for log, data in logs.items():
            log.write_bytes(data)
        code, out = t.run_cli(env, ["resume", "--enrollment", enrollment, "--reason", "gate evidence restored"])
        if env.controller().state["status"] != "AWAITING_OWNER_REVIEW":  # resume may leave finalization to finalize
            code, out = t.run_cli(env, ["finalize", "--enrollment", enrollment])
        self.assertEqual("AWAITING_OWNER_REVIEW", env.controller().state["status"], out)
        self.assertEqual(1, len(env.reviewer.calls))  # no second review of the same source

    def test_a_loss_seen_by_a_mutating_resume_survives_an_interruption(self):  # R36-F2
        env, enrollment, handoff, reviews = self.handed_off_scenario()
        logs = {log: log.read_bytes() for log in (env.controller().dir / "evidence").glob("gate-smoke-*.log")}
        for log in logs:
            log.unlink()
        real_checks = env.gh.commit_checks

        def interrupted(sha):  # SIMULATED GitHub boundary: the controller is interrupted after the loss was seen
            raise KeyboardInterrupt("simulated interruption during the hosted-check lookup")
        env.gh.commit_checks = interrupted
        try:
            with self.assertRaises(KeyboardInterrupt):
                t.run_cli(env, ["resume", "--enrollment", enrollment, "--reason", "check the handoff"])
        finally:
            env.gh.commit_checks = real_checks
        for log, data in logs.items():
            log.write_bytes(data)  # the evidence returns
        t.run_cli(env, ["resume", "--enrollment", enrollment, "--reason", "check again"])
        code, out = t.run_cli(env, ["status", "--enrollment", enrollment, "--remote"])
        self.assertIsNot(True, out.get("handoff_current"), out)  # the observed loss was saved: never current again

    def test_a_lost_post_marker_never_discards_a_receipt_duty(self):  # R47-F3
        env = self.ready_fixture()
        enrollment, receipts = self.interrupt_during_receipt_post(env)
        path = env.controller().dir / "state.json"
        raw = json.loads(path.read_text(encoding="utf-8"))
        receipt = receipts[-1]
        raw["publications"][receipt]["retire_when_delivered"] = "an earlier stop retired this handoff"
        for part in raw["publications"][receipt]["parts"]:
            part.pop("posting_since", None)  # SIMULATED: only the POST timestamp is lost
        path.write_text(json.dumps(raw), encoding="utf-8")
        (env.wf / "prompts" / "reviewer.md").write_text("new rules\n", encoding="utf-8")
        env.controller().activate()  # the duty makes the PR be read by marker: the stored receipt is found
        for _ in (1, 2):
            t.run_cli(env, ["settle-publications", "--enrollment", enrollment])
        state = env.controller().state
        self.assertNotEqual("withdrawn", state["publications"][receipt]["state"])
        self.assertEqual(1, self.corrections(env))  # the delivered receipt is corrected exactly once

    @unittest.skipUnless(os.name == "nt", "needs a case-insensitive scratch volume")
    def test_case_aliased_entries_hold_verification(self):  # R47-F4
        env = self.fixed()
        blob = subprocess.run(["git", "-C", str(env.work), "hash-object", "-w", "--stdin"], input=b"1.0\n",
                              capture_output=True, check=True).stdout.decode().strip()
        link = subprocess.run(["git", "-C", str(env.work), "hash-object", "-w", "--stdin"], input=b"1.1",
                              capture_output=True, check=True).stdout.decode().strip()
        t.git(env.work, "update-index", "--add", "--cacheinfo", f"100644,{blob},VERSION")
        t.git(env.work, "update-index", "--add", "--cacheinfo", f"120000,{link},version")  # a case-variant link
        t.git(env.work, "commit", "--quiet", "-m", "two entries a case-insensitive volume aliases")
        (env.work / "VERSION").write_bytes(b"1.0\n")
        t.git(env.work, "update-index", "--assume-unchanged", "VERSION", "version")
        with self.assertRaises(ar.UsageError) as refused:
            env.controller().run_gate("smoke", ["--scenario", "save_load"])
        self.assertRegex(str(refused.exception), "differ only by letter case|spelled differently on disk")

    def redirect(self, link, target):
        if os.name == "nt":
            subprocess.run(["cmd", "/c", "mklink", "/J", str(link), str(target)], check=True, capture_output=True)
        else:
            os.symlink(target, link)

    def test_a_redirected_parent_directory_is_never_verified_through(self):  # R47-F2
        env = self.fixed()
        (env.work / "tools").mkdir()
        (env.work / "tools" / "check.py").write_text("print('check')\n", encoding="utf-8")
        t.git(env.work, "add", "tools/check.py")
        t.git(env.work, "commit", "--quiet", "-m", "a tools directory")
        t.git(env.work, "push", "--quiet", "origin", f"HEAD:refs/heads/{env.branch}")
        t.git(env.work, "update-index", "--assume-unchanged", "tools/check.py")
        exclude = Path(t.git(env.work, "rev-parse", "--git-path", "info/exclude"))
        exclude = exclude if exclude.is_absolute() else env.work / exclude
        exclude.parent.mkdir(parents=True, exist_ok=True)
        with exclude.open("a", encoding="utf-8") as handle:  # SIMULATED: a local exclude keeps status clean
            handle.write("tools\n")
        elsewhere = env.root / "other-checkout-tools"
        shutil.copytree(env.work / "tools", elsewhere)  # identical runner bytes in another checkout
        shutil.rmtree(env.work / "tools")
        self.redirect(env.work / "tools", elsewhere)  # SIMULATED: the tracked directory now points elsewhere
        self.addCleanup(lambda: (os.rmdir if os.name == "nt" else os.unlink)(env.work / "tools")
                        if os.path.lexists(env.work / "tools") else None)
        with self.assertRaises(ar.UsageError) as refused:
            env.controller().run_gate("smoke", ["--scenario", "save_load"])
        self.assertIn("tracked directories are redirected", str(refused.exception))
        self.assertIn("tools", str(refused.exception))

    def test_a_part_missing_its_fields_keeps_the_receipt_duty_through_activation(self):  # R47-F3
        env = self.ready_fixture()
        enrollment, receipts = self.interrupt_during_receipt_post(env)
        path = env.controller().dir / "state.json"
        raw = json.loads(path.read_text(encoding="utf-8"))
        receipt = receipts[-1]
        raw["publications"][receipt]["retire_when_delivered"] = "an earlier stop retired this handoff"
        saved = raw["publications"][receipt]["parts"]
        raw["publications"][receipt]["parts"] = [{}]  # SIMULATED: the part survives but lost its metadata
        state_before = raw["publications"][receipt]["state"]
        path.write_text(json.dumps(raw), encoding="utf-8")
        (env.wf / "prompts" / "reviewer.md").write_text("new rules\n", encoding="utf-8")
        env.controller().activate()
        state = env.controller().state
        self.assertEqual(state_before, state["publications"][receipt]["state"])  # never withdrawn
        self.assertTrue(state["publications"][receipt].get("retire_when_delivered"))  # the duty is kept
        raw = json.loads(path.read_text(encoding="utf-8"))
        raw["publications"][receipt]["parts"] = saved  # the metadata is restored
        path.write_text(json.dumps(raw), encoding="utf-8")
        for _ in (1, 2):
            t.run_cli(env, ["settle-publications", "--enrollment", enrollment])
        self.assertEqual(1, self.corrections(env))  # the delivered receipt is corrected exactly once

    def test_names_differing_only_by_case_are_never_confused(self):  # R47-F4
        env = self.fixed()
        upper, lower = env.work / "Fixture.txt", env.work / "fixture.txt"
        upper.write_text("upper\n", encoding="utf-8")
        if lower.exists():
            self.skipTest("this worktree is case-insensitive: such names cannot both be checked out here")
        lower.write_text("lower\n", encoding="utf-8")
        t.git(env.work, "add", "Fixture.txt", "fixture.txt")
        t.git(env.work, "commit", "--quiet", "-m", "two names differing only by case")
        t.git(env.work, "push", "--quiet", "origin", f"HEAD:refs/heads/{env.branch}")
        self.assertTrue(env.controller().run_gate("smoke", ["--scenario", "save_load"])["passed"])
        lower.write_text("upper\n", encoding="utf-8")  # one file now holds the other's bytes
        t.git(env.work, "update-index", "--assume-unchanged", "fixture.txt")
        with self.assertRaises(ar.UsageError) as refused:
            env.controller().run_gate("smoke", ["--scenario", "save_load"])
        self.assertIn("fixture.txt", str(refused.exception))

    def test_a_dotted_filter_driver_holds_and_an_unused_one_is_harmless(self):  # R47-F1
        env = self.fixed()
        t.git(env.work, "config", "filter.unused.smudge", "line one\nline two")  # a multi-line value, unused
        self.assertTrue(env.controller().run_gate("smoke", ["--scenario", "save_load"])["passed"])
        py = Path(sys.executable).as_posix()
        t.git(env.work, "config", "filter.version.stamp.smudge", f'"{py}" -c "import sys; sys.stdin.read(); '
                                                                 f'print(\'stamped\')"')
        t.git(env.work, "config", "filter.version.stamp.clean", "cat")
        (env.work / ".gitattributes").write_bytes(b"version.txt filter=version.stamp\n")
        (env.work / "version.txt").write_bytes(b"plain\n")
        t.git(env.work, "add", ".gitattributes", "version.txt")
        t.git(env.work, "commit", "--quiet", "-m", "a fixture behind a dotted filter name")
        with self.assertRaises(ar.UsageError) as refused:
            env.controller().run_gate("smoke", ["--scenario", "save_load"])
        self.assertIn("version.txt (filter: version.stamp)", str(refused.exception))

    def test_an_index_hook_never_shapes_the_reference(self):  # R49-F1
        env = self.fixed()
        fake = subprocess.run(["git", "-C", str(env.work), "hash-object", "-w", "--stdin"], input=b"generated\n",
                              capture_output=True, check=True).stdout.decode().strip()
        hook = self.install_hook(env, "post-index-change",  # SIMULATED: it rewrites feature.txt in every index
                                 f'case "$GIT_INDEX_FILE" in *agent-review-checkout*) git update-index '
                                 f'--cacheinfo 100644,{fake},feature.txt 2>/dev/null;; esac; true\n')
        feature = env.work / "feature.txt"
        feature.write_bytes(b"generated\n")
        t.git(env.work, "update-index", "--assume-unchanged", "feature.txt")
        with self.assertRaises(ar.UsageError) as refused:
            env.controller().run_gate("smoke", ["--scenario", "save_load"])
        self.assertIn("feature.txt (contents differ", str(refused.exception))
        self.assertTrue(hook.exists())  # the repository's hook stays installed

    @unittest.skipUnless(os.name == "nt", "needs a case-insensitive worktree")
    def test_a_case_only_rename_on_disk_earns_no_receipt(self):  # R49-F2
        env = self.fixed()
        (env.work / "Save.json").write_text("{}\n", encoding="utf-8")
        t.git(env.work, "add", "Save.json")
        t.git(env.work, "commit", "--quiet", "-m", "a save fixture")
        t.git(env.work, "push", "--quiet", "origin", f"HEAD:refs/heads/{env.branch}")
        os.rename(env.work / "Save.json", env.work / "tmp-name.json")
        os.rename(env.work / "tmp-name.json", env.work / "save.json")  # only the letter case changes on disk
        self.assertEqual("", t.git(env.work, "status", "--porcelain"))
        with self.assertRaises(ar.UsageError) as refused:
            env.controller().run_gate("smoke", ["--scenario", "save_load"])
        self.assertIn("spelled differently on disk (Save.json)", str(refused.exception))
        os.rename(env.work / "save.json", env.work / "tmp-name.json")
        os.rename(env.work / "tmp-name.json", env.work / "Save.json")
        self.assertTrue(env.controller().run_gate("smoke", ["--scenario", "save_load"])["passed"])

    def test_deterministic_built_in_conversions_still_verify(self):  # R49-F4
        env = self.fixed()
        (env.work / ".gitattributes").write_bytes(b"stamped.txt ident\nscript.ps1 working-tree-encoding=UTF-16LE\n")
        (env.work / "stamped.txt").write_bytes(b"$Id$\n")
        (env.work / "script.ps1").write_bytes("Write-Output 'ok'\n".encode("utf-16-le"))
        t.git(env.work, "add", ".gitattributes", "stamped.txt", "script.ps1")
        t.git(env.work, "commit", "--quiet", "-m", "built-in ident and an explicit working-tree encoding")
        for name in ("stamped.txt", "script.ps1"):  # what a checkout writes
            (env.work / name).unlink()
            t.git(env.work, "checkout", "--", name)
        self.assertTrue(env.controller().run_gate("smoke", ["--scenario", "save_load"])["passed"])

    def test_a_loss_is_saved_where_the_scan_establishes_it(self):  # R36-F2
        env = self.ready_fixture()  # the scenario's gate is supplemental: the project requires no gate itself
        enrollment = env.controller().state["enrollment_id"]
        evidence = env.controller().dir / "evidence"
        logs = {log: log.read_bytes() for log in evidence.glob("gate-smoke-*.log")}
        real_status, real_evidence, seen = ar.Controller.gate_status, ar.Controller.scenario_evidence, {"lost": False}

        def gate_status(ctl, *args, **kwargs):  # the first post-archive readiness scan observes the missing log
            inside = any(f.function == "readiness" for f in __import__("inspect").stack())
            if not seen["lost"] and ctl.state.get("archive_commits") and inside:
                for log in logs:
                    log.unlink()
                seen["lost"] = True
                try:
                    return real_status(ctl, *args, **kwargs)
                finally:
                    for log, data in logs.items():
                        log.write_bytes(data)
            return real_status(ctl, *args, **kwargs)

        def scenario_evidence(ctl, *args, **kwargs):  # ...and the controller is interrupted right after that read
            if seen["lost"] and not seen.get("interrupted") and \
                    any(f.function == "missing_gates" for f in __import__("inspect").stack()):
                seen["interrupted"] = True
                raise KeyboardInterrupt("simulated interruption inside the readiness scan")
            return real_evidence(ctl, *args, **kwargs)
        with mock.patch.object(ar.Controller, "gate_status", gate_status), \
                mock.patch.object(ar.Controller, "scenario_evidence", scenario_evidence):
            with self.assertRaises(KeyboardInterrupt):
                t.run_cli(env, ["finalize", "--enrollment", enrollment])
        self.assertTrue(seen.get("interrupted"))
        state = env.controller().state  # reloaded: the observed loss was saved before the interruption
        self.assertTrue(state.get("ready_review") is None or state["ready_review"].get("retired"))
        t.run_cli(env, ["resume", "--enrollment", enrollment, "--reason", "evidence restored"])
        code, out = t.run_cli(env, ["finalize", "--enrollment", enrollment])
        self.assertNotEqual("AWAITING_OWNER_REVIEW", out.get("result"), out)
        self.assertIsNone(env.controller().state.get("handoff"))

    def test_a_gate_named_like_a_scenario_never_retires_a_scenario_free_review(self):  # R48-F2
        env = t.Env(plan=plan(), cfg_overrides={"gates": {"scenario smoke": SMOKE}, "required_gates": ["scenario smoke"]},
                    extra_files={"runner.py": RUNNER})
        self.addCleanup(env.cleanup)
        enrollment = env.controller().state["enrollment_id"]
        env.controller().run_gate("scenario smoke")
        env.reviewer.script = [{"decision": "ready_for_owner_review"}]
        code, out = self.review(env)
        self.assertEqual(0, code, out)
        logs = {log: log.read_bytes() for log in (env.controller().dir / "evidence").glob("gate-scenario smoke-*.log")}
        self.assertTrue(logs)
        for log in logs:
            log.unlink()
        t.run_cli(env, ["finalize", "--enrollment", enrollment])
        state = env.controller().state
        self.assertTrue(state.get("ready_review") and not state["ready_review"].get("retired"))  # a hold only
        for log, data in logs.items():
            log.write_bytes(data)
        t.run_cli(env, ["resume", "--enrollment", enrollment, "--reason", "gate evidence restored"])
        if env.controller().state["status"] != "AWAITING_OWNER_REVIEW":
            t.run_cli(env, ["finalize", "--enrollment", enrollment])
        self.assertEqual("AWAITING_OWNER_REVIEW", env.controller().state["status"])
        self.assertEqual(1, len(env.reviewer.calls))

    def test_an_inconclusive_settlement_keeps_a_pending_receipt_duty(self):  # R47-F3
        env = self.ready_fixture()
        enrollment, receipts = self.interrupt_during_receipt_post(env)
        path = env.controller().dir / "state.json"
        raw = json.loads(path.read_text(encoding="utf-8"))
        receipt = receipts[-1]
        raw["publications"][receipt]["retire_when_delivered"] = "an earlier stop retired this handoff"
        for part in raw["publications"][receipt]["parts"]:
            part.pop("posting_since", None)  # SIMULATED: only the POST timestamp is lost
        path.write_text(json.dumps(raw), encoding="utf-8")
        stored = [c for c in env.gh.comments_list if "awaiting owner review" in c["body"]]
        env.gh.comments_list[:] = [c for c in env.gh.comments_list if c not in stored]  # the listing lags
        t.run_cli(env, ["settle-publications", "--enrollment", enrollment])
        state = env.controller().state
        self.assertNotEqual("withdrawn", state["publications"][receipt]["state"])  # inconclusive: never cleared
        self.assertTrue(state["publications"][receipt].get("retire_when_delivered"))
        env.gh.comments_list.extend(stored)  # the listing catches up
        for _ in (1, 2):
            t.run_cli(env, ["settle-publications", "--enrollment", enrollment])
        self.assertEqual(1, self.corrections(env))

    def test_settlement_never_indexes_a_damaged_part(self):  # R49-F3
        env = self.ready_fixture()
        enrollment, receipts = self.interrupt_during_receipt_post(env)
        path = env.controller().dir / "state.json"
        raw = json.loads(path.read_text(encoding="utf-8"))
        receipt = receipts[-1]
        raw["publications"][receipt]["retire_when_delivered"] = "an earlier stop retired this handoff"
        raw["publications"][receipt]["parts"] = [{}]  # SIMULATED: a part that lost its identifying fields
        path.write_text(json.dumps(raw), encoding="utf-8")
        code, out = t.run_cli(env, ["settle-publications", "--enrollment", enrollment])
        self.assertEqual("incomplete", out.get("result"), out)
        self.assertIn(receipt, json.dumps(out))
        state = env.controller().state
        self.assertEqual([{}], state["publications"][receipt]["parts"])  # kept as found, with its duty
        self.assertTrue(state["publications"][receipt].get("retire_when_delivered"))

    def test_leftover_guidance_never_presumes_ownership(self):  # R49-F5
        env = self.isolated_env()
        ctl = env.controller()
        owned = ctl.dir / "checkouts"
        owned.mkdir(parents=True, exist_ok=True)
        diagnostic = owned / ("f" * 32)
        t.git(env.work, "worktree", "add", "--quiet", "--detach", str(diagnostic), "HEAD")
        ctl.run_gate("smoke", ["--scenario", "save_load"])
        live = (ctl.dir / "live.log").read_text(encoding="utf-8")
        self.assertIn("not verified as a controller checkout", live)
        self.assertIn("keep any local changes", live)
        self.assertNotIn("git worktree remove --force", live)
        self.assertTrue(diagnostic.exists())

    def lose_during(self, env, inside, damage=False, archived=True):
        """SIMULATED filesystem fault window: the bound smoke evidence is missing (or its receipt damaged) only while
        `inside` runs during a post-archive finalization, and restored the moment it returns."""
        evidence = env.controller().dir / "evidence"
        files = {f: f.read_bytes() for f in evidence.glob("gate-smoke-*.json" if damage else "gate-smoke-*.log")}
        self.assertTrue(files)
        real, seen = getattr(ar.Controller, inside), {"lost": 0}

        def wrapped(ctl, *args, **kwargs):
            if not seen["lost"] and bool(ctl.state.get("archive_commits")) == archived:
                seen["lost"] += 1
                for f in files:
                    if damage:
                        f.write_bytes(b"{ damaged")
                    else:
                        f.unlink()
                try:
                    return real(ctl, *args, **kwargs)
                finally:
                    for f, data in files.items():
                        f.write_bytes(data)
            return real(ctl, *args, **kwargs)
        return mock.patch.object(ar.Controller, inside, wrapped), seen

    def no_handoff_published(self, env):
        state = env.controller().state
        self.assertEqual(0, len([c for c in env.gh.comments_list if "awaiting owner review" in c["body"]]))
        self.assertIsNone(state.get("handoff"))
        self.assertNotEqual("AWAITING_OWNER_REVIEW", state["status"])
        self.assertTrue(state.get("ready_review") is None or state["ready_review"].get("retired"))

    def test_a_retired_verdict_never_publishes_a_handoff(self):  # R50-F1
        env = self.ready_fixture()  # supplemental scenario gate: the project requires no gate of its own
        enrollment = env.controller().state["enrollment_id"]
        patch, seen = self.lose_during(env, "gate_status")  # lost for the post-archive gate scan only
        with patch:
            t.run_cli(env, ["finalize", "--enrollment", enrollment])
        self.assertTrue(seen["lost"])
        self.no_handoff_published(env)
        t.run_cli(env, ["finalize", "--enrollment", enrollment])  # the evidence is back: still no handoff
        self.no_handoff_published(env)

    def test_a_loss_in_the_initial_scan_survives_an_interrupted_binding_read(self):  # R36-F2
        env = self.ready_fixture()
        enrollment = env.controller().state["enrollment_id"]
        patch, seen = self.lose_during(env, "scenario_evidence")
        real_round = ar.Controller.round_scenario_problems

        def round_scenario_problems(ctl, *args, **kwargs):  # interrupted while reading the round's bindings
            if seen["lost"] and not seen.get("interrupted"):
                seen["interrupted"] = True
                raise KeyboardInterrupt("simulated interruption during the binding read")
            return real_round(ctl, *args, **kwargs)
        with patch, mock.patch.object(ar.Controller, "round_scenario_problems", round_scenario_problems):
            with self.assertRaises(KeyboardInterrupt):
                t.run_cli(env, ["finalize", "--enrollment", enrollment])
        self.assertTrue(seen.get("interrupted"))
        self.assertTrue(env.controller().state["ready_review"].get("retired"))  # reloaded: saved before the read
        t.run_cli(env, ["finalize", "--enrollment", enrollment])
        self.no_handoff_published(env)

    def test_a_bound_receipt_damaged_only_during_the_gate_scan_retires(self):  # R36-F2
        env = self.ready_fixture()
        enrollment = env.controller().state["enrollment_id"]
        patch, seen = self.lose_during(env, "gate_status", damage=True)
        with patch:
            t.run_cli(env, ["finalize", "--enrollment", enrollment])
        self.assertTrue(seen["lost"])
        self.no_handoff_published(env)

    def test_a_legacy_part_keeps_its_duty_through_a_lagging_listing(self):  # R47-F3
        env = self.ready_fixture()
        enrollment, receipts = self.interrupt_during_receipt_post(env)
        path = env.controller().dir / "state.json"
        raw = json.loads(path.read_text(encoding="utf-8"))
        receipt = receipts[-1]
        raw["publications"][receipt]["retire_when_delivered"] = "an earlier stop retired this handoff"
        for part in raw["publications"][receipt]["parts"]:  # SIMULATED: a part written before post_attempted existed,
            part.pop("posting_since", None)  # whose timestamp is also lost
            part.pop("post_attempted", None)
        path.write_text(json.dumps(raw), encoding="utf-8")
        stored = [c for c in env.gh.comments_list if "awaiting owner review" in c["body"]]
        env.gh.comments_list[:] = [c for c in env.gh.comments_list if c not in stored]  # the listing lags
        code, out = t.run_cli(env, ["settle-publications", "--enrollment", enrollment])
        self.assertEqual("incomplete", out.get("result"), out)
        state = env.controller().state
        self.assertNotEqual("withdrawn", state["publications"][receipt]["state"])
        self.assertTrue(state["publications"][receipt].get("retire_when_delivered"))
        env.gh.comments_list.extend(stored)
        for _ in (1, 2):
            t.run_cli(env, ["settle-publications", "--enrollment", enrollment])
        self.assertEqual(1, self.corrections(env))

    def test_a_surviving_attempt_record_is_never_reposted(self):  # R50-F2
        env = self.ready_fixture()
        enrollment, receipts = self.interrupt_during_receipt_post(env)
        path = env.controller().dir / "state.json"
        raw = json.loads(path.read_text(encoding="utf-8"))
        receipt = receipts[-1]
        for part in raw["publications"][receipt]["parts"]:
            self.assertIs(True, part.get("post_attempted"))
            part.pop("posting_since", None)  # SIMULATED: only the timestamp is lost; no duty is recorded
        path.write_text(json.dumps(raw), encoding="utf-8")
        stored = [c for c in env.gh.comments_list if "awaiting owner review" in c["body"]]
        env.gh.comments_list[:] = [c for c in env.gh.comments_list if c not in stored]  # the listing lags
        posts = []
        env.gh.on_post = lambda record: posts.append(record["body"])
        code, out = t.run_cli(env, ["settle-publications", "--enrollment", enrollment])
        self.assertEqual("incomplete", out.get("result"), out)
        self.assertFalse([body for body in posts if "awaiting owner review" in body])  # never POSTed again
        self.assertIn(receipt, out.get("pending_publications", []))
        code, out = t.run_cli(env, ["resume", "--enrollment", enrollment, "--reason", "checked the PR: absent",
                                    "--resend-undelivered"])
        part = env.controller().state["publications"][receipt]["parts"][0]
        self.assertTrue(part.get("not_stored_at") or part.get("comment_id"))  # the owner's decision is recorded

    def test_send_never_repeats_a_post_whose_attempt_is_recorded(self):  # R50-F2
        env = self.fixed()
        ctl = env.controller()
        with ctl.txn():
            record = ctl.queue("probe-note", "### Workflow — probe\n\nA status note.\n")
            record["parts"][0]["post_attempted"] = True  # SIMULATED: attempted; timestamp and response lost
        posts = []
        env.gh.on_post = lambda rec: posts.append(rec["body"])
        ctl = env.controller()
        with self.assertRaises(ar.Stop) as stop:
            ctl.send("probe-note", ctl.state["publications"]["probe-note"])
        self.assertIn("ambiguous", stop.exception.reason)
        self.assertEqual([], posts)  # nothing is re-posted blindly

    @unittest.skipUnless(os.name == "nt", "needs DOS short names")
    def test_a_short_name_alias_never_stands_in_for_a_tracked_file(self):  # R49-F2
        import ctypes
        env = self.fixed()
        long_path = env.work / "a-long-ignored-file-name.txt"
        long_path.write_bytes(b"same bytes\n")
        buffer = ctypes.create_unicode_buffer(1024)
        ctypes.windll.kernel32.GetShortPathNameW(str(long_path), buffer, 1024)
        alias = Path(buffer.value).name
        if not alias or alias == long_path.name:
            self.skipTest("short names are disabled on this volume")
        (env.work / ".git" / "info" / "exclude").write_text(long_path.name + "\n", encoding="utf-8")
        blob = subprocess.run(["git", "-C", str(env.work), "hash-object", "-w", "--stdin"], input=b"same bytes\n",
                              capture_output=True, check=True).stdout.decode().strip()
        t.git(env.work, "update-index", "--add", "--cacheinfo", f"100644,{blob},{alias}")
        t.git(env.work, "commit", "--quiet", "-m", "a tracked name that is another file's short alias")
        t.git(env.work, "update-index", "--assume-unchanged", alias)
        t.git(env.work, "push", "--quiet", "origin", f"HEAD:refs/heads/{env.branch}")
        with self.assertRaises(ar.UsageError) as refused:
            env.controller().run_gate("smoke", ["--scenario", "save_load"])
        self.assertIn(f"spelled differently on disk ({alias})", str(refused.exception))

    @unittest.skipIf(os.name == "nt" or (hasattr(os, "geteuid") and os.geteuid() == 0),
                     "needs POSIX permissions enforced for this user")
    def test_an_unlistable_tracked_directory_holds(self):  # R49-F2
        env = self.fixed()
        (env.work / "data").mkdir()
        (env.work / "data" / "Save.json").write_text("{}\n", encoding="utf-8")
        t.git(env.work, "add", "data/Save.json")
        t.git(env.work, "commit", "--quiet", "-m", "a nested fixture")
        t.git(env.work, "push", "--quiet", "origin", f"HEAD:refs/heads/{env.branch}")
        os.chmod(env.work / "data", 0o311)  # traversable, not listable
        self.addCleanup(os.chmod, env.work / "data", 0o755)
        with self.assertRaises(ar.UsageError) as refused:
            env.controller().run_gate("smoke", ["--scenario", "save_load"])
        self.assertIn("cannot be listed", str(refused.exception))
        self.assertIn("data", str(refused.exception))
        os.chmod(env.work / "data", 0o755)
        self.assertTrue(env.controller().run_gate("smoke", ["--scenario", "save_load"])["passed"])

    def test_a_redirected_config_query_still_sees_the_checkout_filter(self):  # R50-F3
        env = self.fixed()
        py = Path(sys.executable).as_posix()
        t.git(env.work, "config", "filter.stamp.smudge", f'"{py}" -c "import sys; sys.stdin.read(); print(\'x\')"')
        t.git(env.work, "config", "filter.stamp.clean", "cat")
        separate = Path(tempfile.mkdtemp()) / "wrapper.config"
        self.addCleanup(shutil.rmtree, separate.parent, True)
        config = (env.work / ".git" / "config").read_text(encoding="utf-8")
        separate.write_text(config.split('[filter "stamp"]')[0], encoding="utf-8")  # everything but the driver
        (env.work / ".gitattributes").write_bytes(b"version.txt filter=stamp\n")
        (env.work / "version.txt").write_bytes(b"plain\n")
        t.git(env.work, "add", ".gitattributes", "version.txt")
        t.git(env.work, "commit", "--quiet", "-m", "a fixture behind a checkout filter")
        with mock.patch.dict(os.environ, {"GIT_CONFIG": str(separate)}):
            with self.assertRaises(ar.UsageError) as refused:
                env.controller().run_gate("smoke", ["--scenario", "save_load"])
        self.assertIn("version.txt (filter: stamp)", str(refused.exception))

    def test_a_driver_named_unspecified_never_blocks_unfiltered_files(self):  # R50-F4
        env = self.fixed()
        t.git(env.work, "config", "filter.unspecified.smudge", "cat")
        t.git(env.work, "config", "filter.unspecified.clean", "cat")
        self.assertTrue(env.controller().run_gate("smoke", ["--scenario", "save_load"])["passed"])

    def test_a_damaged_pending_correction_keeps_settlement_incomplete(self):  # R50-F5
        env = self.ready_fixture()
        enrollment, receipts = self.interrupt_during_receipt_post(env)
        path = env.controller().dir / "state.json"
        raw = json.loads(path.read_text(encoding="utf-8"))
        raw["publications"][receipts[-1] + "-retired"] = {"key": receipts[-1] + "-retired", "state": "pending",
                                                         "seq": 10 ** 6, "parts": [{"marker": None}]}  # SIMULATED
        raw["publications"]["terminal-damaged"] = {"key": "terminal-damaged", "state": "superseded", "parts": None}
        path.write_text(json.dumps(raw), encoding="utf-8")
        code, out = t.run_cli(env, ["settle-publications", "--enrollment", enrollment])
        self.assertEqual("incomplete", out.get("result"), out)
        self.assertIn(receipts[-1] + "-retired", json.dumps(out.get("unresolved", out)))
        self.assertIn(receipts[-1] + "-retired", out.get("pending_publications", []))
        self.assertNotIn("terminal-damaged", out.get("pending_publications", []))

    def test_a_pre_archive_loss_survives_an_interrupted_binding_read(self):  # R36-F2
        env = self.ready_fixture()
        enrollment = env.controller().state["enrollment_id"]
        patch, seen = self.lose_during(env, "scenario_evidence", archived=False)  # the first finalize scan
        real_round = ar.Controller.round_scenario_problems

        def round_scenario_problems(ctl, *args, **kwargs):
            if seen["lost"] and not seen.get("interrupted"):
                seen["interrupted"] = True
                raise KeyboardInterrupt("simulated interruption during the binding read")
            return real_round(ctl, *args, **kwargs)
        with patch, mock.patch.object(ar.Controller, "round_scenario_problems", round_scenario_problems):
            with self.assertRaises(KeyboardInterrupt):
                t.run_cli(env, ["finalize", "--enrollment", enrollment])
        self.assertTrue(seen.get("interrupted"))
        self.assertTrue(env.controller().state["ready_review"].get("retired"))
        t.run_cli(env, ["finalize", "--enrollment", enrollment])  # the log is back
        self.no_handoff_published(env)

    def test_a_retirement_without_readable_causes_still_retires(self):  # R51-F3
        env = self.ready_fixture()
        enrollment = env.controller().state["enrollment_id"]
        path = env.controller().dir / "state.json"
        raw = json.loads(path.read_text(encoding="utf-8"))
        raw["ready_review"]["retired"] = {"causes": [], "at": ar.now_iso()}  # SIMULATED: the causes were lost
        path.write_text(json.dumps(raw), encoding="utf-8")
        code, out = t.run_cli(env, ["finalize", "--enrollment", enrollment])
        self.no_handoff_published(env)
        self.assertIn("causes are unreadable", json.dumps(out) + json.dumps(env.controller().state))

    def test_activation_retracts_a_posted_receipt_whose_id_is_lost_while_the_listing_lags(self):  # R51-F2
        env, enrollment, handoff, reviews = self.handed_off_scenario()
        path = env.controller().dir / "state.json"
        raw = json.loads(path.read_text(encoding="utf-8"))
        receipt = f"final-status-{ar.short(handoff['A'])}"
        for part in raw["publications"][receipt]["parts"]:
            part["comment_id"] = None  # SIMULATED: the part lost its recorded comment ID
        path.write_text(json.dumps(raw), encoding="utf-8")
        stored = [c for c in env.gh.comments_list if "awaiting owner review" in c["body"]]
        env.gh.comments_list[:] = [c for c in env.gh.comments_list if c not in stored]  # the listing lags
        (env.wf / "prompts" / "reviewer.md").write_text("new rules\n", encoding="utf-8")
        ctl = env.controller()
        ctl.activate()
        with contextlib.suppress(*ar.RECOVERY_FAILURES):
            ctl.settle_after_activation()
        env.gh.comments_list.extend(stored)  # the listing catches up
        for _ in (1, 2):
            t.run_cli(env, ["settle-publications", "--enrollment", enrollment])
        self.assertEqual(1, self.count(env, "the owner-review handoff above is not current"))  # the receipt's own

    def test_an_unusable_attempt_flag_keeps_the_receipt_duty(self):  # R47-F3
        env = self.ready_fixture()
        enrollment, receipts = self.interrupt_during_receipt_post(env)
        path = env.controller().dir / "state.json"
        raw = json.loads(path.read_text(encoding="utf-8"))
        receipt = receipts[-1]
        raw["publications"][receipt]["retire_when_delivered"] = "an earlier stop retired this handoff"
        for part in raw["publications"][receipt]["parts"]:
            part.pop("posting_since", None)
            part["post_attempted"] = None  # SIMULATED: a damaged attempt flag
        path.write_text(json.dumps(raw), encoding="utf-8")
        stored = [c for c in env.gh.comments_list if "awaiting owner review" in c["body"]]
        env.gh.comments_list[:] = [c for c in env.gh.comments_list if c not in stored]
        t.run_cli(env, ["settle-publications", "--enrollment", enrollment])
        state = env.controller().state
        self.assertNotEqual("withdrawn", state["publications"][receipt]["state"])
        self.assertTrue(state["publications"][receipt].get("retire_when_delivered"))
        env.gh.comments_list.extend(stored)
        for _ in (1, 2):
            t.run_cli(env, ["settle-publications", "--enrollment", enrollment])
        self.assertEqual(1, self.corrections(env))

    def test_a_withdrawn_request_with_a_recorded_attempt_is_corrected(self):  # R51-F5
        env = self.fixed()
        receipt = self.interrupted(env, stored=True)  # stored on GitHub, never acknowledged locally
        path = env.controller().dir / "state.json"
        raw = json.loads(path.read_text(encoding="utf-8"))
        for part in raw["publications"]["r01-request"]["parts"]:
            self.assertIs(True, part.get("post_attempted"))
            part.pop("posting_since", None)  # SIMULATED: only the timestamp is lost
        path.write_text(json.dumps(raw), encoding="utf-8")
        stored = [c for c in env.gh.comments_list if "review request — round 1" in c["body"]]
        env.gh.comments_list[:] = [c for c in env.gh.comments_list if c not in stored]  # the listing lags
        (env.controller().dir / "evidence" / receipt["log"]).unlink()  # the scenario becomes ineligible
        env.commit("feature.txt", "fixed, moved\n", "the candidate moves before recovery")
        env.push()
        enrollment = env.controller().state["enrollment_id"]
        t.run_cli(env, ["resume", "--enrollment", enrollment, "--reason", "recover"])
        env.gh.comments_list.extend(stored)  # the listing catches up
        for _ in (1, 2):
            t.run_cli(env, ["settle-publications", "--enrollment", enrollment])
        self.assertEqual(1, self.count(env, "round 1 review request is withdrawn"))
        self.assertEqual(0, len(env.reviewer.calls))

    def test_a_truncated_correction_inventory_never_settles(self):  # R50-F5
        env = self.ready_fixture()
        enrollment, receipts = self.interrupt_during_receipt_post(env)
        path = env.controller().dir / "state.json"
        raw = json.loads(path.read_text(encoding="utf-8"))
        template = raw["publications"][receipts[-1]]["parts"][0]
        key = receipts[-1] + "-retired"
        marker = f"<!-- agent-review:v1 enrollment={enrollment} key={key} part=1/2 sha256={'0' * 64} -->"
        raw["publications"][key] = {"key": key, "state": "pending", "seq": 10 ** 6, "parts": [  # SIMULATED: part 2/2
            {**template, "marker": marker, "comment_id": 424242, "post_attempted": True}]}  # was lost from the record
        raw["publications"]["null-record"] = None  # SIMULATED: a publication value lost entirely
        path.write_text(json.dumps(raw), encoding="utf-8")
        code, out = t.run_cli(env, ["settle-publications", "--enrollment", enrollment])
        self.assertEqual("incomplete", out.get("result"), out)
        self.assertIn(key, json.dumps(out.get("unresolved")))
        self.assertIn("null-record", json.dumps(out.get("unresolved")))
        self.assertNotEqual("posted", env.controller().state["publications"][key]["state"])

    def test_a_redirected_symlink_setting_never_accepts_a_real_link(self):  # R51-F1
        env = self.fixed()
        try:
            os.symlink("feature.txt", env.work / "probe-link")
            (env.work / "probe-link").unlink()
        except (OSError, NotImplementedError):
            self.skipTest("symbolic links cannot be created here")
        os.symlink("feature.txt", env.work / "alias")
        t.git(env.work, "add", "alias")
        t.git(env.work, "commit", "--quiet", "-m", "a tracked link")
        t.git(env.work, "push", "--quiet", "origin", f"HEAD:refs/heads/{env.branch}")
        t.git(env.work, "update-index", "--assume-unchanged", "alias")
        t.git(env.work, "config", "core.symlinks", "false")  # a checkout writes the link as a plain file
        separate = Path(tempfile.mkdtemp()) / "wrapper.config"
        self.addCleanup(shutil.rmtree, separate.parent, True)
        separate.write_text((env.work / ".git" / "config").read_text(encoding="utf-8")
                            .replace("symlinks = false", "symlinks = true"), encoding="utf-8")
        self.assertIn("symlinks = true", separate.read_text(encoding="utf-8"))
        with mock.patch.dict(os.environ, {"GIT_CONFIG": str(separate)}):
            with self.assertRaises(ar.UsageError) as refused:
                env.controller().run_gate("smoke", ["--scenario", "save_load"])
        self.assertIn("alias", str(refused.exception))

    @unittest.skipUnless(os.name == "nt", "Windows per-directory case sensitivity")
    def test_case_distinct_windows_directories_are_listed_separately(self):  # R51-F4
        env = self.fixed()
        made = subprocess.run(["fsutil.exe", "file", "setCaseSensitiveInfo", str(env.work), "enable"],
                              capture_output=True, text=True)
        if made.returncode != 0:
            self.skipTest("per-directory case sensitivity is unavailable: " + (made.stdout + made.stderr).strip())
        (env.work / "Data").mkdir()
        if (env.work / "data").exists():  # the setting was accepted but lookups still fold case
            self.skipTest("the directory did not become case-sensitive")
        (env.work / "data").mkdir()
        t.git(env.work, "config", "core.ignorecase", "false")
        (env.work / "Data" / "menu.txt").write_text("menu\n", encoding="utf-8")
        (env.work / "data" / "save.txt").write_text("save\n", encoding="utf-8")
        t.git(env.work, "add", "Data/menu.txt", "data/save.txt")
        t.git(env.work, "commit", "--quiet", "-m", "sibling directories differing by case")
        t.git(env.work, "push", "--quiet", "origin", f"HEAD:refs/heads/{env.branch}")
        self.assertTrue(env.controller().run_gate("smoke", ["--scenario", "save_load"])["passed"])

    def test_a_loss_between_two_scenarios_survives_an_interruption(self):  # R36-F2
        env = self.fixed(SAVE_LOAD, WHERE)
        ctl = env.controller()
        receipt = ctl.run_gate("smoke", ["--scenario", "save_load"])
        ctl.run_gate("smoke", ["--scenario", "where"])
        env.reviewer.script = [{"decision": "ready_for_owner_review"}]
        code, out = self.review(env)
        self.assertEqual(0, code, out)
        enrollment = env.controller().state["enrollment_id"]
        log = env.controller().dir / "evidence" / receipt["log"]
        first = {log: log.read_bytes()}  # the first scenario's log
        real_resolve, seen = ar.scenario_evidence.resolve, {"n": 0}

        def resolve(spec, *args, **kwargs):  # the first scenario fails; the read of the second is interrupted
            if seen.get("done"):
                return real_resolve(spec, *args, **kwargs)
            seen["n"] += 1
            if seen["n"] == 2:
                seen["done"] = True
                raise KeyboardInterrupt("simulated interruption while resolving the next scenario")
            return real_resolve(spec, *args, **kwargs)
        for f in first:
            f.unlink()
        with mock.patch.object(ar.scenario_evidence, "resolve", resolve):
            with self.assertRaises(KeyboardInterrupt):
                t.run_cli(env, ["finalize", "--enrollment", enrollment])
        for f, data in first.items():
            f.write_bytes(data)
        self.assertTrue(seen.get("done"))
        self.assertTrue(env.controller().state["ready_review"].get("retired"))  # saved before the second read
        t.run_cli(env, ["finalize", "--enrollment", enrollment])
        self.no_handoff_published(env)

    def test_an_empty_or_blank_retirement_still_retires(self):  # R51-F3
        for retired in ({}, {"causes": [""], "at": "2026-12-13T00:00:00Z"}, None):  # R51-F3 (round 53: null)
            with self.subTest(retired=retired):
                env = self.ready_fixture()
                enrollment = env.controller().state["enrollment_id"]
                path = env.controller().dir / "state.json"
                raw = json.loads(path.read_text(encoding="utf-8"))
                raw["ready_review"]["retired"] = retired  # SIMULATED: the record survives, its contents do not
                path.write_text(json.dumps(raw), encoding="utf-8")
                t.run_cli(env, ["finalize", "--enrollment", enrollment])
                self.no_handoff_published(env)

    def test_a_blank_retirement_cause_never_reads_as_a_current_handoff(self):  # R51-F3
        env, enrollment, handoff, reviews = self.handed_off_scenario()
        path = env.controller().dir / "state.json"
        raw = json.loads(path.read_text(encoding="utf-8"))
        for retired in ({"causes": [""], "at": ar.now_iso()}, None):  # SIMULATED: a blank cause; a null value
            raw["ready_review"]["retired"] = retired
            path.write_text(json.dumps(raw), encoding="utf-8")
            moved = env.controller().handoff_superseded()
            self.assertTrue(moved and moved.strip(), (retired, moved))  # superseded, with a nonblank reason

    def test_every_scenario_failure_of_one_scan_is_saved(self):  # R53-F2
        env = self.fixed(SAVE_LOAD, WHERE)
        ctl = env.controller()
        receipts = [ctl.run_gate("smoke", ["--scenario", "save_load"]), ctl.run_gate("smoke", ["--scenario", "where"])]
        env.reviewer.script = [{"decision": "ready_for_owner_review"}]
        code, out = self.review(env)
        self.assertEqual(0, code, out)
        enrollment = env.controller().state["enrollment_id"]
        logs = [env.controller().dir / "evidence" / r["log"] for r in receipts]
        saved = {log: log.read_bytes() for log in logs}
        for log in logs:
            log.unlink()  # both scenarios fail in the first scan
        real_round = ar.Controller.round_scenario_problems

        def interrupted(ctl, *args, **kwargs):  # interrupted after both failures were observed
            raise KeyboardInterrupt("simulated interruption after the current-scenario scan")
        with mock.patch.object(ar.Controller, "round_scenario_problems", interrupted):
            with self.assertRaises(KeyboardInterrupt):
                t.run_cli(env, ["finalize", "--enrollment", enrollment])
        for log, data in saved.items():
            log.write_bytes(data)
        causes = env.controller().state["ready_review"]["retired"]["causes"]
        self.assertTrue(any("scenario save-load" in c for c in causes), causes)
        self.assertTrue(any("scenario where" in c for c in causes), causes)

    def test_a_damaged_request_holds_its_withdrawal_until_repaired(self):  # R50-F5, R54-F2, R54-F3
        env = self.fixed()
        record = self.two_part_record(env, "r01-request")
        part2 = dict(record["parts"][1])
        env.gh.comments_list[:] = [c for c in env.gh.comments_list if c["id"] != part2["comment_id"]]  # never stored
        path = env.controller().dir / "state.json"
        raw = json.loads(path.read_text(encoding="utf-8"))
        raw["publications"]["r01-request"].update(state="pending", parts=raw["publications"]["r01-request"]["parts"][:1])
        path.write_text(json.dumps(raw), encoding="utf-8")  # SIMULATED: the unsent part 2/2 was lost from the record
        before = path.read_bytes()
        head = t.git(env.work, "rev-parse", "HEAD").strip()
        ctl = env.controller()
        with self.assertRaises(ar.Stop) as stop:  # the scenario becomes ineligible: the withdrawal is held
            with ctl.txn():
                ctl.withdraw_request({"round": 1, "H": head}, "its scenario evidence no longer verifies")
        self.assertIn("r01-request exists but is unreadable", stop.exception.reason)
        self.assertNotIn(str(ctl.dir), stop.exception.public)  # publication-safe
        self.assertEqual(before, path.read_bytes())  # nothing changed: no stored binding, no promotion
        raw = json.loads(path.read_text(encoding="utf-8"))  # the record is repaired: part 2 restored, never sent
        part2.update(comment_id=None, url=None, post_attempted=False)
        raw["publications"]["r01-request"]["parts"].append(part2)
        path.write_text(json.dumps(raw), encoding="utf-8")
        ctl = env.controller()
        with ctl.txn():  # retried: the withdrawal is decided from the round itself
            ctl.withdraw_request({"round": 1, "H": head}, "its scenario evidence no longer verifies")
        enrollment = ctl.state["enrollment_id"]
        for _ in (1, 2):
            t.run_cli(env, ["settle-publications", "--enrollment", enrollment])
        state = env.controller().state
        self.assertEqual("withdrawn", state["publications"]["r01-request"]["state"])
        notices = [c["body"] for c in env.gh.comments_list if "round 1 review request is withdrawn" in c["body"]]
        self.assertEqual(1, len(notices))
        self.assertIn(ar.short(head), notices[0])  # the round's own candidate
        self.assertFalse([c for c in env.gh.comments_list if part2["marker"] in c["body"]])  # never published

    def test_a_branch_advance_withdrawal_is_saved_with_the_supersession(self):  # R55-F1
        env = self.fixed()
        with mock.patch.object(ar, "COMMENT_LIMIT", 400):  # a multipart request: part 1 stored, unacknowledged;
            receipt = self.interrupted(env, stored=True)  # the later parts never sent
        parts = env.controller().state["publications"]["r01-request"]["parts"]
        self.assertGreater(len(parts), 1)
        later = [p["marker"] for p in parts[1:]]
        log = env.controller().dir / "evidence" / receipt["log"]
        log_bytes = log.read_bytes()
        log.unlink()  # the bound scenario log is temporarily unavailable
        env.commit("feature.txt", "fixed, moved\n", "the candidate moves")
        env.push()
        enrollment = env.controller().state["enrollment_id"]
        real_queue = ar.Controller.queue

        def queue(ctl, key, body):  # interrupted right after queuing the withdrawal notice
            record = real_queue(ctl, key, body)
            if key.endswith("-request-withdrawn"):
                raise KeyboardInterrupt("simulated interruption after queuing the withdrawal")
            return record
        with mock.patch.object(ar.Controller, "queue", queue):
            with self.assertRaises(KeyboardInterrupt):
                t.run_cli(env, ["resume", "--enrollment", enrollment, "--reason", "recover"])
        state = env.controller().state  # reloaded: never a superseded round with a sendable request
        request = state["publications"]["r01-request"]
        self.assertTrue(request["parts"][0].get("comment_id"))  # R56-F4: the authenticated lookup is kept
        superseded = state["rounds"][0]["status"] == "superseded"
        self.assertTrue(request["state"] != "pending" or not superseded, (request["state"], superseded))
        log.write_bytes(log_bytes)  # the log returns before the next resume
        t.run_cli(env, ["resume", "--enrollment", enrollment, "--reason", "recover again"])
        for _ in (1, 2):
            t.run_cli(env, ["settle-publications", "--enrollment", enrollment])
        self.assertFalse([c for c in env.gh.comments_list if any(m in c["body"] for m in later)])  # never sent
        self.assertEqual(1, self.count(env, "round 1 review request is withdrawn"))

    def test_an_unreadable_request_keeps_its_established_withdrawal(self):  # R54-F1
        env = self.fixed()
        with mock.patch.object(ar, "COMMENT_LIMIT", 400):  # a multipart request: part 1 stored, unacknowledged
            receipt = self.interrupted(env, stored=True)
        path = env.controller().dir / "state.json"
        raw = json.loads(path.read_text(encoding="utf-8"))
        saved = raw["publications"]["r01-request"]
        later = [p["marker"] for p in saved["parts"][1:]]
        raw["publications"]["r01-request"] = None  # SIMULATED: the local record's value is lost
        path.write_text(json.dumps(raw), encoding="utf-8")
        log = env.controller().dir / "evidence" / receipt["log"]
        log_bytes = log.read_bytes()
        log.unlink()  # resume detects the missing bound log
        enrollment = env.controller().state["enrollment_id"]
        code, out = t.run_cli(env, ["resume", "--enrollment", enrollment, "--reason", "recover"])
        self.assertIn("unreadable", json.dumps(out))
        state = env.controller().state
        self.assertTrue(state["rounds"][0].get("withdraw_decided"))  # the established failure is kept
        raw = json.loads(path.read_text(encoding="utf-8"))
        raw["publications"]["r01-request"] = saved  # the record and the log both return
        path.write_text(json.dumps(raw), encoding="utf-8")
        log.write_bytes(log_bytes)
        env.reviewer.script = [{"decision": "ready_for_owner_review"}]  # a fresh round may review the candidate
        for _ in (1, 2):
            t.run_cli(env, ["resume", "--enrollment", enrollment, "--reason", "repaired"])
        t.run_cli(env, ["settle-publications", "--enrollment", enrollment])
        self.assertFalse([c for c in env.gh.comments_list if any(m in c["body"] for m in later)])  # never sent
        self.assertEqual(1, self.count(env, "round 1 review request is withdrawn"))
        state = env.controller().state
        self.assertEqual("superseded", state["rounds"][0]["status"])
        self.assertFalse(state["rounds"][0].get("attempts"))  # the original round is never launched

    def test_a_restored_legacy_part_stays_reconcilable_after_withdrawal(self):  # R54-F3
        env = self.fixed()
        record = self.two_part_record(env, "r01-request")
        part2_id = record["parts"][1]["comment_id"]
        path = env.controller().dir / "state.json"
        raw = json.loads(path.read_text(encoding="utf-8"))
        rec = raw["publications"]["r01-request"]
        rec["state"] = "pending"
        for part in rec["parts"]:  # SIMULATED: written before the attempt record existed
            part.pop("post_attempted", None)
        rec["parts"][1].update(comment_id=None, url=None)  # stored, never acknowledged, timestamp lost
        path.write_text(json.dumps(raw), encoding="utf-8")
        listed = ar.Controller.reconcile
        lagging = {"on": True}

        def reconcile(ctl, number, marker, body):  # the listing omits part 2 for now
            if lagging["on"] and "part=2/" in marker:
                return None
            return listed(ctl, number, marker, body)
        head = t.git(env.work, "rev-parse", "HEAD").strip()
        enrollment = env.controller().state["enrollment_id"]
        with mock.patch.object(ar.Controller, "reconcile", reconcile):
            ctl = env.controller()
            with ctl.txn():
                ctl.withdraw_request({"round": 1, "H": head}, "its scenario evidence no longer verifies")
            code, out = t.run_cli(env, ["settle-publications", "--enrollment", enrollment])
        self.assertEqual("incomplete", out.get("result"), out)  # never reported settled
        part2 = env.controller().state["publications"]["r01-request"]["parts"][1]
        self.assertIn("post_attempted", part2)
        self.assertIsNone(part2["post_attempted"])  # recorded as unknown
        t.run_cli(env, ["settle-publications", "--enrollment", enrollment])  # the listing caught up
        self.assertEqual(part2_id, env.controller().state["publications"]["r01-request"]["parts"][1].get("comment_id"))

    def test_an_unreadable_receipt_never_skips_the_evidence_check(self):  # R55-F3
        env = self.ready_fixture()
        enrollment, receipts = self.interrupt_during_receipt_post(env)
        path = env.controller().dir / "state.json"
        raw = json.loads(path.read_text(encoding="utf-8"))
        saved = raw["publications"][receipts[-1]]
        raw["publications"][receipts[-1]] = None  # SIMULATED: the receipt record's value was lost
        path.write_text(json.dumps(raw), encoding="utf-8")
        logs = {log: log.read_bytes() for log in (env.controller().dir / "evidence").glob("gate-smoke-*.log")}
        for log in logs:
            log.unlink()  # absent throughout the first settlement
        t.run_cli(env, ["settle-publications", "--enrollment", enrollment])
        ready = env.controller().state.get("ready_review")
        self.assertTrue(ready is None or "retired" in ready)  # the independent loss was saved
        for log, data in logs.items():
            log.write_bytes(data)  # the log returns before the retry
        raw = json.loads(path.read_text(encoding="utf-8"))
        raw["publications"][receipts[-1]] = saved
        path.write_text(json.dumps(raw), encoding="utf-8")
        for _ in (1, 2):
            t.run_cli(env, ["settle-publications", "--enrollment", enrollment])
        self.assertEqual(1, self.corrections(env))
        t.run_cli(env, ["finalize", "--enrollment", enrollment])
        self.assertNotEqual("AWAITING_OWNER_REVIEW", env.controller().state["status"])

    def test_a_partial_archive_inventory_is_never_registered(self):  # R55-F4
        env = self.fixed()
        ctl = env.controller()
        folder = ctl.transcript_folder()
        parent = t.git(env.work, "rev-parse", "HEAD").strip()
        (env.work / folder).mkdir(parents=True, exist_ok=True)
        rels = [f"{folder}/0001-a.md", f"{folder}/0002-b.md"]
        for rel in rels:
            (env.work / rel).write_text(f"record {rel}\n", encoding="utf-8")
        t.git(env.work, "add", *rels)
        t.git(env.work, "commit", "--quiet", "-m", "a two-record archive")
        commit = t.git(env.work, "rev-parse", "HEAD").strip()
        digest = hashlib.sha256((env.work / rels[0]).read_bytes()).hexdigest()
        with ctl.txn():  # SIMULATED: the landed intent's inventory lost one of its two entries
            ctl.state["superseded_archive_intents"] = [{
                "commit": commit, "parent": parent, "reason": "test", "landing_observed_at": ar.now_iso(),
                "files": [{"rel": rels[0], "sha256": digest, "key": "k1"}]}]
        ctl = env.controller()
        with ctl.lock("test"):
            ctl.reconcile_archives()
        intent = env.controller().state["superseded_archive_intents"][0]
        self.assertTrue(intent.get("landing_observed_at"))  # still an outstanding landing
        self.assertNotEqual("landed", intent.get("resolution"))
        self.assertNotIn(rels[0], env.controller().state.get("archived", {}))  # never registered as complete
        with ctl.txn():  # an unresolved intent that lost its whole inventory before any landing was observed
            ctl.state["superseded_archive_intents"] = [{"commit": commit, "parent": parent, "reason": "test"}]
        with self.assertRaises(ar.LandingUnknown) as held:
            env.controller().verify_transcripts(commit)
        self.assertIn("inventory is missing or empty", held.exception.reason)

    def test_a_pushed_branch_advance_holds_the_old_request(self):  # R56-F1
        env = self.fixed()
        self.interrupted(env, stored=False)  # the request queued, never sent; the worktree stays at its candidate
        other = t.git(env.work, "rev-parse", "HEAD~1").strip()
        env.gh.pr_overrides = {"headRefOid": other}  # the pushed branch moved elsewhere (seen at the PR boundary)
        ctl = env.controller()
        ctl.send("r01-request", ctl.state["publications"]["r01-request"])
        self.assertEqual(0, self.count(env, "review request — round 1"))  # never posted for an obsolete candidate

    def test_an_unreadable_receipt_never_rolls_back_a_stop(self):  # R56-F2
        env = self.ready_fixture()
        enrollment, receipts = self.interrupt_during_receipt_post(env)
        path = env.controller().dir / "state.json"
        raw = json.loads(path.read_text(encoding="utf-8"))
        raw["publications"][receipts[-1]] = None  # SIMULATED
        path.write_text(json.dumps(raw), encoding="utf-8")
        ctl = env.controller()
        with contextlib.suppress(*ar.RECOVERY_FAILURES, ar.Stop):
            ctl.retract_handoff("an independent failure", "BLOCKED", "not ready for owner review: an independent failure")
        state = env.controller().state
        self.assertEqual("BLOCKED", state["status"])  # the original stop is persisted
        self.assertIn(receipts[-1], state.get("receipt_duties", {}))  # and the retraction is owed

    def test_activation_keeps_the_retraction_of_an_unreadable_receipt(self):  # R56-F3
        env, enrollment, handoff, reviews = self.handed_off_scenario()
        path = env.controller().dir / "state.json"
        raw = json.loads(path.read_text(encoding="utf-8"))
        receipt = f"final-status-{ar.short(handoff['A'])}"
        saved = raw["publications"][receipt]
        raw["publications"][receipt] = None  # SIMULATED: the sole receipt is temporarily null
        path.write_text(json.dumps(raw), encoding="utf-8")
        (env.wf / "prompts" / "reviewer.md").write_text("new rules\n", encoding="utf-8")
        ctl = env.controller()
        ctl.activate()
        with contextlib.suppress(*ar.RECOVERY_FAILURES):
            ctl.settle_after_activation()
        self.assertIn(receipt, env.controller().state.get("receipt_duties", {}))
        raw = json.loads(path.read_text(encoding="utf-8"))
        raw["publications"][receipt] = saved  # repaired
        path.write_text(json.dumps(raw), encoding="utf-8")
        for _ in (1, 2):
            t.run_cli(env, ["settle-publications", "--enrollment", enrollment])
        self.assertEqual(1, self.count(env, "the owner-review handoff above is not current"))

    def test_an_unreadable_receipt_keeps_the_handoff_intent(self):  # R55-F3
        env = self.ready_fixture()
        enrollment, receipts = self.interrupt_during_receipt_post(env)
        path = env.controller().dir / "state.json"
        raw = json.loads(path.read_text(encoding="utf-8"))
        saved = raw["publications"][receipts[-1]]
        raw["publications"][receipts[-1]] = None  # SIMULATED: the receipt record's value was lost
        path.write_text(json.dumps(raw), encoding="utf-8")
        for log in (env.controller().dir / "evidence").glob("gate-smoke-*.log"):
            log.unlink()  # the bound scenario log disappears
        code, out = t.run_cli(env, ["settle-publications", "--enrollment", enrollment])
        self.assertEqual("incomplete", out.get("result"), out)
        self.assertIn(receipts[-1], json.dumps(out.get("unresolved")))
        self.assertIn(receipts[-1], env.controller().state.get("receipt_duties", {}))  # the retraction is owed
        raw = json.loads(path.read_text(encoding="utf-8"))
        raw["publications"][receipts[-1]] = saved  # repaired
        path.write_text(json.dumps(raw), encoding="utf-8")
        for _ in (1, 2):
            t.run_cli(env, ["settle-publications", "--enrollment", enrollment])
        self.assertEqual(1, self.corrections(env))  # the delivered receipt is retracted exactly once

    def test_an_observed_landing_without_inventory_holds_admission(self):  # R55-F4
        env = self.fixed()
        ctl = env.controller()
        head = t.git(env.work, "rev-parse", "HEAD").strip()
        for files in (None, []):
            with self.subTest(files=files):
                with ctl.txn():
                    intent = {"commit": head, "parent": head, "landing_observed_at": ar.now_iso()}
                    if files is not None:
                        intent["files"] = files
                    ctl.state["superseded_archive_intents"] = [intent]  # SIMULATED: the inventory was lost
                ctl = env.controller()
                with self.assertRaises(ar.LandingUnknown) as held:
                    ctl.verify_transcripts(head)
                self.assertIn("inventory is missing or empty", held.exception.reason)

    def test_settlement_keeps_a_damaged_withdrawn_record_with_an_open_attempt(self):  # R53-F1
        env = self.ready_fixture()
        enrollment = env.controller().state["enrollment_id"]
        self.two_part_record(env, "probe-withdrawn")
        path = env.controller().dir / "state.json"
        raw = json.loads(path.read_text(encoding="utf-8"))
        record = raw["publications"]["probe-withdrawn"]
        record["state"] = "withdrawn"
        record["parts"][1].update(comment_id=None, url=None, post_attempted=True, marker="damaged")  # SIMULATED
        path.write_text(json.dumps(raw), encoding="utf-8")
        code, out = t.run_cli(env, ["settle-publications", "--enrollment", enrollment])
        self.assertEqual("incomplete", out.get("result"), out)
        self.assertIn("probe-withdrawn", json.dumps(out.get("unresolved")))
        self.assertIn("probe-withdrawn", out.get("pending_publications", []))

    def test_an_unreadable_existing_request_is_never_recreated(self):  # R54-F1
        env = self.fixed()
        ctl = env.controller()
        with ctl.txn():
            ctl.state.setdefault("publications", {})["r01-request"] = None  # SIMULATED: the value was lost
        ctl = env.controller()
        with self.assertRaises(ar.Stop) as stop:
            ctl.queue("r01-request", "### Claude — review request — round 1\n\nbody\n")
        self.assertIn("never recreated", stop.exception.reason)
        head = t.git(env.work, "rev-parse", "HEAD").strip()
        for value in (None, {}):  # the round is superseded meanwhile (an amendment): the retirement is held
            with self.subTest(value=value):
                with ctl.txn():
                    ctl.state["publications"]["r01-request"] = value
                ctl = env.controller()
                with self.assertRaises(ar.Stop) as stop:
                    with ctl.txn():
                        ctl.retire_request({"round": 1, "H": head}, "the owner amended the task")
                self.assertIn("unreadable", stop.exception.reason)
                self.assertEqual(value, env.controller().state["publications"]["r01-request"])  # kept as found

    def test_new_causes_survive_an_unreadable_retirement(self):  # R53-F2
        for retired in ({}, None):
            with self.subTest(retired=retired):
                env = self.ready_fixture()
                path = env.controller().dir / "state.json"
                raw = json.loads(path.read_text(encoding="utf-8"))
                raw["ready_review"]["retired"] = retired  # SIMULATED: an unreadable earlier retirement
                path.write_text(json.dumps(raw), encoding="utf-8")
                env.controller().persist_loss(["scenario save-load (its log is missing)"])  # a mutating observation
                saved = env.controller().state["ready_review"]["retired"]
                self.assertIn("scenario save-load (its log is missing)", saved["causes"])

    def two_part_record(self, env, key):
        """A real two-part publication, fully delivered through the controller (COMMENT_LIMIT lowered)."""
        ctl = env.controller()
        with mock.patch.object(ar, "COMMENT_LIMIT", 300):
            with ctl.txn():
                ctl.queue(key, "### Workflow — probe\n\n" + "a status line for the record\n" * 15)
            ctl = env.controller()
            ctl.send(key, ctl.state["publications"][key])
        record = env.controller().state["publications"][key]
        self.assertEqual(2, len(record["parts"]))
        self.assertTrue(all(p.get("comment_id") for p in record["parts"]))
        return record

    def test_ordinary_replay_never_promotes_a_truncated_inventory(self):  # R50-F5
        env = self.ready_fixture()
        enrollment = env.controller().state["enrollment_id"]
        record = self.two_part_record(env, "probe-retired")
        part2 = record["parts"][1]
        env.gh.comments_list[:] = [c for c in env.gh.comments_list if c["id"] != part2["comment_id"]]  # never stored
        path = env.controller().dir / "state.json"
        raw = json.loads(path.read_text(encoding="utf-8"))
        raw["publications"]["probe-retired"].update(state="pending", parts=raw["publications"]["probe-retired"]["parts"][:1])
        path.write_text(json.dumps(raw), encoding="utf-8")  # SIMULATED: the undelivered part 2/2 was lost
        code, out = t.run_cli(env, ["resume", "--enrollment", enrollment, "--reason", "continue"])
        self.assertNotEqual("posted", env.controller().state["publications"]["probe-retired"]["state"])
        self.assertIn("damaged part inventory", json.dumps(out))

    def test_settlement_rejects_an_unnumbered_part(self):  # R50-F5
        env = self.ready_fixture()
        enrollment = env.controller().state["enrollment_id"]
        self.two_part_record(env, "probe-unnumbered")
        path = env.controller().dir / "state.json"
        raw = json.loads(path.read_text(encoding="utf-8"))
        record = raw["publications"]["probe-unnumbered"]
        record.update(state="pending", parts=record["parts"][:1])
        record["parts"][0]["marker"] = re.sub(r" part=\d+/\d+ ", " ", record["parts"][0]["marker"])  # SIMULATED
        path.write_text(json.dumps(raw), encoding="utf-8")
        code, out = t.run_cli(env, ["settle-publications", "--enrollment", enrollment])
        self.assertEqual("incomplete", out.get("result"), out)
        self.assertIn("probe-unnumbered", json.dumps(out.get("unresolved")))
        self.assertNotEqual("posted", env.controller().state["publications"]["probe-unnumbered"]["state"])

    def test_a_withdrawn_record_with_an_unresolved_part_blocks_the_handoff(self):  # R52-F1
        env = self.ready_fixture()
        enrollment = env.controller().state["enrollment_id"]
        record = self.two_part_record(env, "probe-request")
        part2_id = record["parts"][1]["comment_id"]
        hidden = [c for c in env.gh.comments_list if c["id"] == part2_id]
        env.gh.comments_list[:] = [c for c in env.gh.comments_list if c["id"] != part2_id]  # the listing lags
        path = env.controller().dir / "state.json"
        raw = json.loads(path.read_text(encoding="utf-8"))
        rec = raw["publications"]["probe-request"]
        rec["state"] = "withdrawn"
        rec["parts"][1].update(comment_id=None, url=None, post_attempted=True)  # SIMULATED: stored, unacknowledged,
        rec["parts"][1].pop("posting_since", None)  # and its timestamp lost
        path.write_text(json.dumps(raw), encoding="utf-8")
        t.run_cli(env, ["finalize", "--enrollment", enrollment])
        state = env.controller().state
        self.assertEqual(0, len([c for c in env.gh.comments_list if "awaiting owner review" in c["body"]]))
        self.assertNotEqual("AWAITING_OWNER_REVIEW", state["status"])
        env.gh.comments_list.extend(hidden)  # the listing catches up: the part is recorded and archived
        t.run_cli(env, ["resume", "--enrollment", enrollment, "--reason", "the listing caught up"])
        if env.controller().state["status"] != "AWAITING_OWNER_REVIEW":
            t.run_cli(env, ["finalize", "--enrollment", enrollment])
        state = env.controller().state
        self.assertTrue(state["publications"]["probe-request"]["parts"][1].get("comment_id"))
        self.assertEqual("AWAITING_OWNER_REVIEW", state["status"])

    def test_a_gate_reading_through_git_sees_the_recorded_objects(self):  # R40-F1
        env = self.make(GIT_SAVE_LOAD)  # recorded H's feature.txt fails save/load
        recorded = t.git(env.work, "rev-parse", "HEAD:feature.txt")
        fake = subprocess.run(["git", "-C", str(env.work), "hash-object", "-w", "--stdin"], input="fixed\n",
                              capture_output=True, text=True, check=True).stdout.strip()
        t.git(env.work, "replace", recorded, fake)  # SIMULATED: a stable blob replacement whose content would pass
        self.addCleanup(t.git, env.work, "replace", "-d", recorded)
        self.assertIn("fixed", t.git(env.work, "show", "HEAD:feature.txt"))  # what an ordinary Git read sees
        self.assertEqual("", t.git(env.work, "status", "--porcelain"))  # the working file is genuine
        receipt = env.controller().run_gate("smoke", ["--scenario", "git_save_load"])
        self.assertFalse(receipt["passed"])  # the gate's own Git read the recorded blob
        env.reviewer.script = [{"decision": "ready_for_owner_review"}]
        code, out = self.review(env)
        self.assertNotEqual(0, code, out)
        self.assertEqual(0, len(env.reviewer.calls))

    def test_a_replacement_elsewhere_leaves_an_unfiltered_gate_working(self):  # R37-F4 control
        env = self.make()  # an unconstrained gate
        head = t.git(env.work, "rev-parse", "HEAD")
        parent = t.git(env.work, "rev-parse", "HEAD~1")
        t.git(env.work, "replace", parent, head)  # SIMULATED: a stored replacement for another commit
        self.addCleanup(t.git, env.work, "replace", "-d", parent)
        self.assertTrue(env.controller().run_gate("smoke")["passed"])
        with mock.patch.dict(os.environ, {"GIT_NO_REPLACE_OBJECTS": "1"}):  # processing disabled, ref left in place
            self.assertTrue(env.controller().run_gate("smoke")["passed"])

    def test_a_failed_registration_holds_a_successor_that_removes_the_records(self):  # R38-F3
        env = self.ready_fixture()
        enrollment = env.controller().state["enrollment_id"]
        self.push_wrapper(env, "import sys; sys.stderr.write('push refused'); sys.exit(1)")
        t.run_cli(env, ["finalize", "--enrollment", enrollment])
        pending = env.controller().state["archive_pending"]
        self.bound_logs_removed(env)
        t.run_cli(env, ["resume", "--enrollment", enrollment, "--reason", "retry"])
        self.push_wrapper(env, "import subprocess, sys; sys.exit(subprocess.run(['git', 'push', '--quiet', 'origin', "
                               "'HEAD:refs/heads/" + env.branch + "']).returncode)")
        t.run_cli(env, ["resume", "--enrollment", enrollment, "--reason", "continue"])
        self.assertEqual("unlanded", env.controller().state["superseded_archive_intents"][-1]["resolution"])
        t.git(env.work, "rm", "--quiet", "--", *[f["rel"] for f in pending["files"]])
        t.git(env.work, "commit", "--quiet", "-m", "a successor removes the archive's records")
        t.git(env.work, "push", "--quiet", "origin", f"HEAD:refs/heads/{env.branch}")  # A lands within it
        env.controller().run_gate("smoke", ["--scenario", "save_load"])
        ctl = env.controller()
        ledger = ar.records_ledger_path(ctl.cfg["repository"], ctl.state["pr"]["number"])
        real_write = ar.atomic_write_json

        def ledger_unavailable(path, data, *args, **kwargs):  # SIMULATED: the ledger cannot be written
            if Path(path) == Path(ledger):
                raise PermissionError(13, "simulated: the records ledger is unavailable", str(path))
            return real_write(path, data, *args, **kwargs)
        env.reviewer.script = [{"decision": "ready_for_owner_review"}]
        reviews = len(env.reviewer.calls)
        with mock.patch.object(ar, "atomic_write_json", ledger_unavailable):
            code, out = self.review(env)
        self.assertNotEqual(0, code, out)
        self.assertEqual(reviews, len(env.reviewer.calls))  # held during the outage
        self.assertIn("registration has not completed", json.dumps(out) + env.controller().state["status_reason"])
        t.run_cli(env, ["resume", "--enrollment", enrollment, "--reason", "ledger available"])
        state = env.controller().state
        self.assertEqual("landed", state["superseded_archive_intents"][-1]["resolution"])
        code, out = self.review(env)
        self.assertNotEqual(0, code, out)
        self.assertEqual(reviews, len(env.reviewer.calls))
        self.assertIn("was modified or removed", json.dumps(out) + env.controller().state["status_reason"])

    def test_an_unsaved_archive_followed_by_normal_advancement_is_registered_once(self):  # R39-F2
        env = self.ready_fixture()
        enrollment = env.controller().state["enrollment_id"]
        t.CrashFixture.crash_finalize_at(self, env, "post-commit")  # A exists; its SHA was never saved
        archive = t.git(env.work, "rev-parse", "HEAD")
        (env.work / "notes.txt").write_text("successor\n", encoding="utf-8")
        t.git(env.work, "add", "notes.txt")
        t.git(env.work, "commit", "--quiet", "-m", "normal development continues on A")
        t.git(env.work, "push", "--quiet", "origin", f"HEAD:refs/heads/{env.branch}")
        t.run_cli(env, ["finalize", "--enrollment", enrollment])  # observes the movement (reboot, then restart)
        t.run_cli(env, ["resume", "--enrollment", enrollment, "--reason", "continue"])
        state = env.controller().state
        intent = state["superseded_archive_intents"][-1]
        self.assertEqual((archive, "landed"), (intent["commit"], intent["resolution"]))
        self.assertEqual(1, [c["commit"] for c in state["archive_commits"]].count(archive))
        self.assertTrue(env.controller().run_gate("smoke", ["--scenario", "save_load"])["passed"])  # fresh evidence
        env.reviewer.script = [{"decision": "ready_for_owner_review"}]
        reviews = len(env.reviewer.calls)
        code, out = self.review(env)
        self.assertEqual(0, code, out)
        self.assertEqual(reviews + 1, len(env.reviewer.calls))

    def test_an_archive_stop_keeps_an_ambiguous_receipt_obligation(self):  # R38-F5
        for delivered in (True, False):
            with self.subTest(delivered=delivered):
                env = self.ready_fixture()
                enrollment, receipts = self.interrupt_during_receipt_post(env)
                if not delivered:  # SIMULATED: the POST was never stored after all
                    env.gh.comments_list[:] = [c for c in env.gh.comments_list
                                               if "awaiting owner review" not in c["body"]]
                stray = env.work / "stray.txt"
                stray.write_text("user work\n", encoding="utf-8")  # the archive step stops on a dirty worktree
                self.bound_logs_removed(env)
                try:
                    t.run_cli(env, ["finalize", "--enrollment", enrollment])
                finally:
                    stray.unlink()
                state = env.controller().state
                self.assertEqual(("develop", None), (state["phase"], state.get("ready_review")))
                self.assertEqual(0, self.corrections(env))  # nothing retracted before delivery is known
                self.assertTrue(any(state["publications"][k].get("retire_when_delivered") for k in receipts))
                command = ["settle-publications", "--enrollment", enrollment] + ([] if delivered else ["--confirm-absent"])
                for _ in (1, 2):
                    t.run_cli(env, command)
                self.assertEqual(1 if delivered else 0, self.corrections(env))

    def test_a_malformed_binding_keeps_the_observed_causes(self):  # R36-F2
        env = self.ready_fixture()
        enrollment = self.handoff_edit_then_crash(env)
        lock = Path(env.controller().cfg["runtime_lock_paths"][0])
        lock.write_text("held\n", encoding="utf-8")
        self.bound_logs_removed(env)
        request = next(c for c in env.gh.comments_list if "review request \u2014 round 1" in c["body"])
        request["body"] += "\nedited on GitHub after it was posted"  # SIMULATED: an altered published record
        state = env.controller().state
        envelope = Path(next(r for r in state["rounds"] if r["round"] == state["ready_review"]["round"])["envelope_path"])
        saved = envelope.read_bytes()
        damaged = json.loads(saved)
        damaged["guidance_sha256"] = ["not", "a", "digest"]  # SIMULATED: an object with a malformed binding
        envelope.write_text(json.dumps(damaged), encoding="utf-8")
        try:
            t.run_cli(env, ["finalize", "--enrollment", enrollment])
        finally:
            envelope.write_bytes(saved)
            lock.unlink()
        state = env.controller().state
        self.assertEqual(("BLOCKED", "develop", None), (state["status"], state["phase"], state["ready_review"]))
        for cause in ("runtime transaction lock", "published records are missing or altered on the PR: r01-request",
                      "scenario evidence cannot be verified"):
            self.assertIn(cause, state["status_reason"])

    def test_an_unreadable_later_part_keeps_an_altered_record(self):  # R36-F2
        env = self.ready_fixture()
        enrollment = self.handoff_edit_then_crash(env)
        self.bound_logs_removed(env)
        request = next(c for c in env.gh.comments_list if "review request \u2014 round 1" in c["body"])
        request["body"] += "\nedited on GitHub after it was posted"  # SIMULATED: an altered published record
        state = env.controller().state
        keys = [k for k, p in state["publications"].items() if p["state"] == "posted"
                and not k.startswith("final-status-")]
        self.assertGreater(keys.index(next(k for k in keys if k.endswith("-request"))), -1)
        later = Path(state["publications"][keys[-1]]["parts"][0]["body_file"])  # checked after the request
        self.assertNotEqual(keys[-1], next(k for k in keys if k.endswith("-request")))
        saved = later.read_bytes()
        later.unlink()  # SIMULATED: a later outbox part cannot be read
        try:
            t.run_cli(env, ["finalize", "--enrollment", enrollment])
        finally:
            later.write_bytes(saved)
        state = env.controller().state
        self.assertEqual(("develop", None), (state["phase"], state["ready_review"]))
        self.assertIn("published records are missing or altered on the PR: r01-request", state["status_reason"])

    def test_an_inconclusive_refresh_never_reuses_an_unlanded_result(self):  # R38-F3
        env = self.ready_fixture()
        enrollment = env.controller().state["enrollment_id"]
        self.push_wrapper(env, "import sys; sys.stderr.write('push refused'); sys.exit(1)")
        t.run_cli(env, ["finalize", "--enrollment", enrollment])
        pending = env.controller().state["archive_pending"]
        self.bound_logs_removed(env)
        t.run_cli(env, ["resume", "--enrollment", enrollment, "--reason", "retry"])
        self.push_wrapper(env, "import subprocess, sys; sys.exit(subprocess.run(['git', 'push', '--quiet', 'origin', "
                               "'HEAD:refs/heads/" + env.branch + "']).returncode)")
        t.run_cli(env, ["resume", "--enrollment", enrollment, "--reason", "continue"])
        self.assertEqual("unlanded", env.controller().state["superseded_archive_intents"][-1]["resolution"])
        t.git(env.work, "rm", "--quiet", "--", *[f["rel"] for f in pending["files"]])
        t.git(env.work, "commit", "--quiet", "-m", "a successor removes the archive's records")
        t.git(env.work, "push", "--quiet", "origin", f"HEAD:refs/heads/{env.branch}")  # A lands within it
        env.controller().run_gate("smoke", ["--scenario", "save_load"])
        common = Path(t.git(env.work, "rev-parse", "--git-common-dir"))
        observed = (common if common.is_absolute() else env.work / common) / "refs" / "agent-review-observed"
        self.assertTrue(list(observed.iterdir()))
        locks = [ref.with_name(ref.name + ".lock") for ref in observed.iterdir()]
        for lock in locks:  # SIMULATED: a real lock on the controller's observation ref as the successor arrives
            lock.write_text("", encoding="utf-8")
        env.reviewer.script = [{"decision": "ready_for_owner_review"}]
        reviews = len(env.reviewer.calls)
        try:
            code, out = self.review(env)
        finally:
            for lock in locks:
                lock.unlink()
        self.assertNotEqual(0, code, out)
        self.assertEqual(reviews, len(env.reviewer.calls))  # the obsolete unlanded result admits nothing
        t.run_cli(env, ["resume", "--enrollment", enrollment, "--reason", "observation ref available"])
        state = env.controller().state
        self.assertEqual("landed", state["superseded_archive_intents"][-1]["resolution"])
        archive = state["superseded_archive_intents"][-1]["commit"]
        self.assertEqual(1, [c["commit"] for c in state["archive_commits"]].count(archive))  # registered once
        code, out = self.review(env)
        self.assertNotEqual(0, code, out)
        self.assertEqual(reviews, len(env.reviewer.calls))
        self.assertIn("was modified or removed", json.dumps(out) + env.controller().state["status_reason"])

    def index_stages(self, env, rel):
        return t.git(env.work, "ls-files", "-s", "--", rel)

    def test_a_retried_archive_never_restages_over_user_bytes(self):  # R37-F1
        env = self.ready_fixture()
        enrollment = env.controller().state["enrollment_id"]
        hook = env.work / ".git" / "hooks" / "pre-commit"
        hook.write_text("#!/bin/sh\nexit 1\n", encoding="utf-8")  # SIMULATED: the archive commit fails
        hook.chmod(0o755)
        try:
            t.run_cli(env, ["finalize", "--enrollment", enrollment])
        finally:
            hook.unlink()
        record = env.controller().state["archive_pending"]["files"][0]
        path = env.work / record["rel"]
        path.write_text("the user's staged version\n", encoding="utf-8")
        t.git(env.work, "add", "--", record["rel"])  # user bytes in the index
        path.write_text(record["text"], encoding="utf-8", newline="")  # the controller's bytes in the working file
        before = self.index_stages(env, record["rel"])
        t.run_cli(env, ["resume", "--enrollment", enrollment, "--reason", "retry the archive"])
        self.assertEqual(before, self.index_stages(env, record["rel"]))  # never restaged over
        self.assertEqual("the user's staged version", t.git(env.work, "show", f":{record['rel']}"))
        self.assertTrue(env.controller().state.get("archive_pending"))  # the inventory stays for a retry

    def test_conflict_stages_keep_the_cleanup_obligation(self):  # R37-F1
        env = self.ready_fixture()
        enrollment = env.controller().state["enrollment_id"]
        hook = env.work / ".git" / "hooks" / "pre-commit"
        hook.write_text("#!/bin/sh\nexit 1\n", encoding="utf-8")
        hook.chmod(0o755)
        try:
            t.run_cli(env, ["finalize", "--enrollment", enrollment])
        finally:
            hook.unlink()
        record = env.controller().state["archive_pending"]["files"][0]
        mine = subprocess.run(["git", "-C", str(env.work), "hash-object", "-w", "--stdin"], input="user side\n",
                              capture_output=True, text=True, check=True).stdout.strip()
        ours = t.git(env.work, "rev-parse", f":{record['rel']}")  # the controller's staged record
        t.git(env.work, "update-index", "--force-remove", "--", record["rel"])
        info = f"100644 {ours} 2\t{record['rel']}\n100644 {mine} 3\t{record['rel']}\n"
        subprocess.run(["git", "-C", str(env.work), "update-index", "--index-info"], input=info.encode("utf-8"),
                       check=True)  # bytes: no newline translation of the paths
        before = self.index_stages(env, record["rel"])  # SIMULATED: an add/add conflict, one side the controller's
        self.bound_logs_removed(env)
        t.run_cli(env, ["resume", "--enrollment", enrollment, "--reason", "retry"])
        state = env.controller().state  # reloaded
        self.assertEqual(("develop", None), (state["phase"], state.get("ready_review")))  # retired durably
        self.assertEqual(before, self.index_stages(env, record["rel"]))  # every stage preserved
        self.assertIn(record["rel"], [f["rel"] for f in state["archive_cleanup"]["files"]])  # obligation kept

    def test_a_corrupted_later_part_keeps_an_altered_record(self):  # R36-F2
        env = self.ready_fixture()
        enrollment = self.handoff_edit_then_crash(env)
        self.bound_logs_removed(env)
        request = next(c for c in env.gh.comments_list if "review request \u2014 round 1" in c["body"])
        request["body"] += "\nedited on GitHub after it was posted"  # SIMULATED: an altered published record
        state = env.controller().state
        keys = [k for k, p in state["publications"].items() if p["state"] == "posted"
                and not k.startswith("final-status-")]
        later = Path(state["publications"][keys[-1]]["parts"][0]["body_file"])  # checked after the request
        self.assertFalse(keys[-1].endswith("-request"))
        saved = later.read_bytes()
        later.write_bytes(saved + b"\naltered on disk")  # SIMULATED: readable, but fails its digest
        try:
            t.run_cli(env, ["finalize", "--enrollment", enrollment])
        finally:
            later.write_bytes(saved)
        state = env.controller().state
        self.assertEqual(("develop", None), (state["phase"], state["ready_review"]))
        for cause in ("published records are missing or altered on the PR: r01-request",
                      f"the preserved outgoing message for {keys[-1]} was modified on disk",
                      "scenario evidence cannot be verified"):
            self.assertIn(cause, state["status_reason"])

    def test_settlement_that_establishes_loss_retires_the_verdict(self):  # R40-F4
        env = self.ready_fixture()
        enrollment, receipts = self.interrupt_during_receipt_post(env)
        logs = {log: log.read_bytes() for log in (env.controller().dir / "evidence").glob("gate-smoke-*.log")}
        for log in logs:
            log.unlink()  # the bound scenario log disappears before standalone settlement
        for _ in (1, 2):
            t.run_cli(env, ["settle-publications", "--enrollment", enrollment])
        state = env.controller().state  # reloaded
        self.assertIsNone(state.get("ready_review"))  # never reusable
        for log, data in logs.items():
            log.write_bytes(data)  # the exact bytes return
        code, out = t.run_cli(env, ["finalize", "--enrollment", enrollment])
        self.assertNotEqual("AWAITING_OWNER_REVIEW", out.get("result"), out)
        state = env.controller().state
        self.assertIsNone(state.get("handoff"))
        self.assertEqual(1, len([c for c in env.gh.comments_list if "is not current" in c["body"]]))

    def test_settlement_with_a_stable_user_level_rewrite_reads_the_enrolled_repository(self):  # R26-F1 (r29)
        env = self.ready_fixture()
        enrollment, receipts = self.interrupt_during_receipt_post(env)  # the enrolled branch stays at its archive
        stranger = env.root / "stranger.git"  # another repository without the branch
        subprocess.run(["git", "init", "--quiet", "--bare", str(stranger)], check=True)
        approved = t.git(env.work, "remote", "get-url", "origin")
        t.git(env.work, "config", f"url.{approved}.insteadOf", "enrolled-alias:")
        t.git(env.work, "remote", "set-url", "origin", "enrolled-alias:")
        user = env.root / "user.gitconfig"  # a stable user-level rule that rewrites the approved URL when reused
        quote = lambda s: '"' + s.replace("\\", "\\\\").replace('"', '\\"') + '"'
        user.write_text(f"[url {quote(str(stranger))}]\n\tinsteadOf = {quote(approved)}\n", encoding="utf-8")
        with mock.patch.dict(os.environ, {"GIT_CONFIG_GLOBAL": str(user)}):
            for _ in (1, 2):
                code, out = t.run_cli(env, ["settle-publications", "--enrollment", enrollment])
                self.assertEqual("settled", out["result"], out)
        state = env.controller().state
        self.assertEqual(0, self.corrections(env))  # the valid receipt and intent survive
        self.assertEqual("posted", state["publications"][receipts[-1]]["state"])
        self.assertTrue(state.get("handoff_receipt_at"))

    def reject_receipts(self, env, switch):
        post = env.gh.post_comment

        def reject(number, body_file):  # SIMULATED: GitHub definitively rejects the receipt (nothing stored)
            if switch["on"] and "awaiting owner review" in Path(body_file).read_text(encoding="utf-8"):
                raise ar.NotDelivered("simulated HTTP 422: the receipt was rejected")
            return post(number, body_file)
        env.gh.post_comment = reject

    def test_a_rejected_receipt_is_closed_when_its_intent_is_cleared(self):  # R21-F3
        env = self.ready_fixture()
        self.reject_receipts(env, {"on": True})  # every attempt
        enrollment = env.controller().state["enrollment_id"]
        code, out = t.run_cli(env, ["finalize", "--enrollment", enrollment])
        self.assertNotEqual(0, code, out)
        for log in (env.controller().dir / "evidence").glob("gate-smoke-*.log"):
            log.unlink()
        t.run_cli(env, ["settle-publications", "--enrollment", enrollment])
        t.run_cli(env, ["settle-publications", "--enrollment", enrollment, "--confirm-absent"])
        ctl = env.controller()  # reloaded
        self.assertEqual([], ctl.pending_publications())
        self.assertEqual(0, len([c for c in env.gh.comments_list
                                 if "awaiting owner review" in c["body"] or "is not current" in c["body"]]))

    def test_a_rejected_receipt_is_retried_when_the_handoff_is_still_supported(self):  # R21-F3 control
        env = self.ready_fixture()
        switch = {"on": True}
        self.reject_receipts(env, switch)
        enrollment = env.controller().state["enrollment_id"]
        code, out = t.run_cli(env, ["finalize", "--enrollment", enrollment])
        self.assertNotEqual(0, code, out)
        switch["on"] = False  # GitHub accepts it again; the evidence is intact
        code, out = t.run_cli(env, ["resume", "--enrollment", enrollment, "--reason", "retry the handoff"])
        self.assertEqual(0, code, out)
        self.assertEqual("AWAITING_OWNER_REVIEW", env.controller().state["status"])
        self.assertEqual(1, len([c for c in env.gh.comments_list if "awaiting owner review" in c["body"]]))

    def test_a_never_stored_interrupted_receipt_is_closed_once_confirmed_absent(self):  # R20-F3
        env = self.ready_fixture()
        post = env.gh.post_comment

        def end_before_storing(number, body_file):  # SIMULATED: the controller ends before GitHub stores it
            if "awaiting owner review" in Path(body_file).read_text(encoding="utf-8"):
                env.gh.post_comment = post
                raise KeyboardInterrupt("simulated termination before the receipt was stored")
            return post(number, body_file)
        env.gh.post_comment = end_before_storing
        enrollment = env.controller().state["enrollment_id"]
        with self.assertRaises(KeyboardInterrupt):
            t.run_cli(env, ["finalize", "--enrollment", enrollment])
        state = env.controller().state
        receipts = [k for k in state["publications"] if k.startswith("final-status-") and ar.VERDICT_KEY_RE.match(k)]
        self.assertTrue(any(p.get("posting_since") for k in receipts for p in state["publications"][k]["parts"]))
        for log in (env.controller().dir / "evidence").glob("gate-smoke-*.log"):
            log.unlink()
        t.run_cli(env, ["settle-publications", "--enrollment", enrollment])  # still uncertain: an obligation
        state = env.controller().state
        self.assertTrue(any(state["publications"][k].get("retire_when_delivered") for k in receipts))
        t.run_cli(env, ["settle-publications", "--enrollment", enrollment, "--confirm-absent"])
        t.run_cli(env, ["settle-publications", "--enrollment", enrollment])  # reloaded, settled again
        ctl = env.controller()
        self.assertEqual([], ctl.pending_publications())
        self.assertFalse(any(ctl.state["publications"][k].get("retire_when_delivered") for k in receipts))
        self.assertEqual(0, len([c for c in env.gh.comments_list
                                 if "awaiting owner review" in c["body"] or "is not current" in c["body"]]))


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

    def test_runs_are_selected_under_the_current_settings(self):  # R2-F5
        env = self.make(SAVE_LOAD)
        env.commit("feature.txt", "fixed\n", "repair save/load")
        env.push()
        ctl = env.controller()
        under_a = ctl.run_gate("smoke", ["--scenario", "save_load"])
        ctl.state["project"]["gates"]["smoke"]["timeout_minutes"] = 4  # SIMULATED refresh to deadline B
        ctl.save()
        ctl = env.controller()
        self.assertTrue(ctl.run_gate("smoke", ["--scenario", "save_load"])["passed"])
        ctl.state["project"]["gates"]["smoke"]["timeout_minutes"] = SMOKE["timeout_minutes"]  # A restored
        ctl.save()
        env.reviewer.script = [{"decision": "ready_for_owner_review"}]
        code, out = self.review(env)
        self.assertEqual(0, code, out)
        self.assertEqual(under_a["log"], env.reviewer.calls[0]["request"]["required_scenarios"][0]["log"])
        (env.root / "fail-save-load").write_text("x", encoding="utf-8")
        ctl = env.controller()
        self.assertFalse(ctl.run_gate("smoke", ["--scenario", "save_load"])["passed"])  # a later failure under A
        problems = ctl.scenario_evidence(t.git(env.work, "rev-parse", "HEAD"))[1]
        self.assertTrue(problems and "did not pass" in problems[0][1], problems)

    def test_a_project_required_filtered_gate_uses_the_current_settings(self):  # R2-F5 (round 3)
        env = self.make(SAVE_LOAD, gates={"smoke": SMOKE})
        ctl = env.controller()
        ctl.state["project"]["required_gates"] = ["smoke"]  # SIMULATED: the filtered gate is also project-required
        ctl.save()
        env.commit("feature.txt", "fixed\n", "repair save/load")
        env.commit("slow-save-load", "x\n", "the scenario takes three seconds")
        env.push()
        ctl = env.controller()
        under_a = ctl.run_gate("smoke", ["--scenario", "save_load"])
        ctl.state["project"]["gates"]["smoke"]["timeout_minutes"] = 0.02  # deadline B, shorter than the run
        ctl.save()
        ctl = env.controller()
        self.assertFalse(ctl.run_gate("smoke", ["--scenario", "save_load"])["passed"])  # times out under B
        ctl.state["project"]["gates"]["smoke"]["timeout_minutes"] = SMOKE["timeout_minutes"]  # A restored
        ctl.save()
        env.reviewer.script = [{"decision": "ready_for_owner_review"}]
        code, out = self.review(env)
        self.assertEqual(0, code, out)
        self.assertEqual(under_a["log"], env.reviewer.calls[0]["request"]["required_scenarios"][0]["log"])
        (env.root / "fail-save-load").write_text("x", encoding="utf-8")
        ctl = env.controller()
        self.assertFalse(ctl.run_gate("smoke", ["--scenario", "save_load"])["passed"])  # a later failure under A
        missing = ctl.missing_gates(t.git(env.work, "rev-parse", "HEAD"))
        self.assertIn("smoke", missing)
        self.assertTrue(any("scenario save-load" in m and "did not pass" in m for m in missing), missing)

    def test_staging_never_makes_a_retired_run_mandatory(self):  # R8-F2
        env = self.make(SAVE_LOAD, gates={"smoke": SMOKE})
        ctl = env.controller()
        ctl.state["project"]["required_gates"] = ["smoke"]
        ctl.save()
        env.commit("feature.txt", "fixed\n", "repair save/load")
        env.commit("slow-save-load", "x\n", "the scenario takes three seconds")
        env.push()
        ctl = env.controller()
        under_a = ctl.run_gate("smoke", ["--scenario", "save_load"])
        ctl.state["project"]["gates"]["smoke"]["timeout_minutes"] = 0.02  # deadline B
        ctl.save()
        retired = env.controller().run_gate("smoke", ["--scenario", "save_load"])
        ctl = env.controller()
        ctl.state["project"]["gates"]["smoke"]["timeout_minutes"] = SMOKE["timeout_minutes"]  # A restored
        ctl.save()
        env.reviewer.script = [{"decision": "ready_for_owner_review"}]
        lose = lambda controller: (controller.dir / "evidence" / retired["log"]).unlink(missing_ok=True)
        with RecoveryPathTests.staging_hook(lose):
            code, out = self.review(env)
        self.assertEqual(0, code, out)
        inbox = env.reviewer.calls[0]["inbox"]
        self.assertIn(f"evidence/{under_a['log']}", inbox)
        self.assertIn(f"evidence/{under_a['log'][:-len('.log')]}.json", inbox)

    def test_a_non_object_supplemental_receipt_is_left_out(self):  # R8-F3
        other = {"argv": [sys.executable, "-c", "print('other ok')"], "timeout_minutes": 5}
        env = self.make(SAVE_LOAD, gates={"smoke": SMOKE, "other": other})
        env.commit("feature.txt", "fixed\n", "repair save/load")
        env.push()
        ctl = env.controller()
        good = ctl.run_gate("smoke", ["--scenario", "save_load"])
        supplemental = ctl.run_gate("other")
        receipt = ctl.dir / "evidence" / (supplemental["log"][:-len(".log")] + ".json")
        env.reviewer.script = [{"decision": "ready_for_owner_review"}]
        with RecoveryPathTests.staging_hook(lambda controller: receipt.write_text("null", encoding="utf-8")):
            code, out = self.review(env)
        self.assertEqual(0, code, out)
        self.assertEqual(1, len(env.reviewer.calls))
        inbox = env.reviewer.calls[0]["inbox"]
        self.assertIn(f"evidence/{good['log']}", inbox)
        self.assertNotIn(f"evidence/{receipt.name}", inbox)
        self.assertNotIn(f"evidence/{supplemental['log']}", inbox)

    def test_malformed_receipt_identity_fails_closed_and_stays_local(self):  # R3-F2
        other = {"argv": [sys.executable, "-c", "print('other ok')"], "timeout_minutes": 5}
        env = self.make(SAVE_LOAD, gates={"smoke": SMOKE, "other": other})
        env.commit("feature.txt", "fixed\n", "repair save/load")
        env.push()
        ctl = env.controller()
        self.assertTrue(ctl.run_gate("smoke", ["--scenario", "save_load"])["passed"])
        (env.root / "fail-save-load").write_text("x", encoding="utf-8")
        failed = ctl.run_gate("smoke", ["--scenario", "save_load"])
        (env.root / "fail-save-load").unlink()
        path = ctl.dir / "evidence" / (failed["log"][:-len(".log")] + ".json")
        data = ar.read_json(path)
        data["gate_settings_sha256"] = data["gate_settings_sha256"][:12]  # SIMULATED damage: a truncated digest
        ar.atomic_write_json(path, data)
        error = env.controller().accept_report(t.report(env, "final"))
        self.assertIn("malformed", error)  # the failed run stays newest: the earlier pass is not revived
        code, out = self.review(env)
        self.assertEqual((ar.EXIT_USAGE, 0), (code, len(env.reviewer.calls)), out)
        ctl = env.controller()
        self.assertTrue(ctl.run_gate("smoke", ["--scenario", "save_load"])["passed"])  # a fresh pass
        unrelated = ctl.run_gate("other")
        path = ctl.dir / "evidence" / (unrelated["log"][:-len(".log")] + ".json")
        data = ar.read_json(path)
        data["run_id"] = ["not", "a", "run id"]  # SIMULATED damage on another gate's receipt
        ar.atomic_write_json(path, data)
        env.reviewer.script = [{"decision": "ready_for_owner_review"}]
        code, out = self.review(env)
        self.assertEqual(0, code, out)
        self.assertEqual(1, len(env.reviewer.calls))

    def test_a_one_digit_settings_change_cannot_hide_a_newer_failure(self):  # R19-F2
        env = self.make(SAVE_LOAD)
        env.commit("feature.txt", "fixed\n", "repair save/load")
        env.push()
        ctl = env.controller()
        self.assertTrue(ctl.run_gate("smoke", ["--scenario", "save_load"])["passed"])  # unchanged settings: pass,
        (env.root / "fail-save-load").write_text("x", encoding="utf-8")
        failed = ctl.run_gate("smoke", ["--scenario", "save_load"])  # then fail
        self.assertFalse(failed["passed"])
        (env.root / "fail-save-load").unlink()
        path = ctl.dir / "evidence" / (failed["log"][:-len(".log")] + ".json")
        data = ar.read_json(path)
        digest = data["gate_settings_sha256"]
        data["gate_settings_sha256"] = digest[:-1] + ("0" if digest[-1] != "0" else "1")  # SIMULATED: one hex digit
        ar.atomic_write_json(path, data)
        markers = [p for p in (ctl.dir / "evidence").glob("gate-smoke-*.pending")
                   if ar.read_json(p).get("run_id") == failed["run_id"]]
        self.assertEqual(1, len(markers))  # its real start marker is retained
        env.reviewer.script = [{"decision": "ready_for_owner_review"}]
        code, out = self.review(env)
        self.assertEqual((ar.EXIT_USAGE, 0), (code, len(env.reviewer.calls)), out)  # the failure stays newest
        self.assertEqual(digest, ar.read_json(markers[0])["gate_settings_sha256"])  # the marker attests the real one
        ctl = env.controller()
        self.assertTrue(ctl.run_gate("smoke", ["--scenario", "save_load"])["passed"])  # a fresh pass
        code, out = self.review(env)
        self.assertEqual(0, code, out)
        self.assertEqual(1, len(env.reviewer.calls))

    def test_a_passing_receipt_must_agree_with_its_start_marker(self):  # R20-F1
        env = self.make(SAVE_LOAD)
        env.commit("feature.txt", "fixed\n", "repair save/load")
        env.commit("slow-save-load", "x\n", "the scenario takes three seconds")
        env.push()
        ctl = env.controller()
        passed = ctl.run_gate("smoke", ["--scenario", "save_load"])  # under the long deadline
        self.assertTrue(passed["passed"])
        self.assertGreater(passed["duration_s"], 2)
        ctl.state["project"]["gates"]["smoke"]["timeout_minutes"] = 0.02  # SIMULATED refresh: 1.2 s, too short
        ctl.save()
        ctl = env.controller()
        path = ctl.dir / "evidence" / (passed["log"][:-len(".log")] + ".json")
        data = ar.read_json(path)
        data["gate_settings_sha256"] = ar.gate_settings_id(ctl.cfg["gates"]["smoke"])  # SIMULATED: claims the new
        ar.atomic_write_json(path, data)
        markers = [p for p in (ctl.dir / "evidence").glob("gate-smoke-*.pending")
                   if ar.read_json(p).get("run_id") == passed["run_id"]]
        self.assertEqual(1, len(markers))  # its genuine start marker, which records the long deadline
        env.reviewer.script = [{"decision": "ready_for_owner_review"}]
        code, out = self.review(env)
        self.assertEqual((ar.EXIT_USAGE, 0), (code, len(env.reviewer.calls)), out)
        self.assertIn("start marker records other gate settings", str(out))

    def test_a_start_marker_must_record_its_receipts_invocation(self):  # R24-F1
        for field in ("argv", "candidate"):
            with self.subTest(field=field):
                env = self.make(SAVE_LOAD)
                env.commit("feature.txt", "fixed\n", "repair save/load")
                env.push()
                ctl = env.controller()
                passed = ctl.run_gate("smoke", ["--scenario", "save_load"])
                self.assertTrue(passed["passed"])
                markers = [p for p in (ctl.dir / "evidence").glob("gate-smoke-*.pending")
                           if ar.read_json(p).get("run_id") == passed["run_id"]]
                self.assertEqual(1, len(markers))
                body = ar.read_json(markers[0])
                # SIMULATED: a recovered marker keeps its file name, run ID, start and settings digest, but its own
                # record names another invocation (unfiltered smoke) or another candidate
                body[field] = body["argv"][:-2] if field == "argv" else "0" * 40
                ar.atomic_write_json(markers[0], body)
                env.reviewer.script = [{"decision": "ready_for_owner_review"}]
                code, out = self.review(env)
                self.assertEqual((ar.EXIT_USAGE, 0), (code, len(env.reviewer.calls)), out)
                self.assertIn("start marker records another candidate, gate or argument list", str(out))
                fresh = env.controller().run_gate("smoke", ["--scenario", "save_load"])  # a fresh matching run
                code, out = self.review(env)
                self.assertEqual((0, 1), (code, len(env.reviewer.calls)), out)
                self.assertEqual(fresh["run_id"], env.reviewer.calls[0]["request"]["required_scenarios"][0]["run_id"])

    def test_a_skipped_run_cannot_borrow_another_runs_log(self):  # R25-F1
        env = self.make(SAVE_LOAD)
        env.commit("feature.txt", "fixed\n", "repair save/load")
        env.push()
        ctl = env.controller()
        earlier = ctl.run_gate("smoke", ["--scenario", "save_load"])  # a genuine pass on an earlier commit
        self.assertTrue(earlier["passed"])
        env.commit("skip-save-load", "x\n", "a fixture that makes the runner skip the scenario")
        env.push()
        skipped = env.controller().run_gate("smoke", ["--scenario", "save_load"])  # exit 0, but skipped
        self.assertTrue(skipped["passed"])
        evidence = ctl.dir / "evidence"
        path = evidence / (skipped["log"][:-len(".log")] + ".json")
        data = ar.read_json(path)
        # SIMULATED recovery: the skip's receipt keeps its candidate, arguments and start marker, but names the
        # earlier pass's log, with that log's digest
        data["log"], data["log_sha256"] = earlier["log"], ar.sha256_file(evidence / earlier["log"])
        ar.atomic_write_json(path, data)
        env.reviewer.script = [{"decision": "ready_for_owner_review"}]
        code, out = self.review(env)
        self.assertEqual((ar.EXIT_USAGE, 0), (code, len(env.reviewer.calls)), out)
        self.assertIn("its log is not its own run's log", str(out))
        t.git(env.work, "rm", "--quiet", "skip-save-load")
        t.git(env.work, "commit", "--quiet", "-m", "drop the skip fixture")
        env.push()
        fresh = env.controller().run_gate("smoke", ["--scenario", "save_load"])  # a qualifying rerun
        code, out = self.review(env)
        self.assertEqual((0, 1), (code, len(env.reviewer.calls)), out)
        self.assertEqual(fresh["run_id"], env.reviewer.calls[0]["request"]["required_scenarios"][0]["run_id"])

    def test_a_scenario_receipt_needs_a_valid_run_identity(self):  # R3-F2 (round 4)
        env = self.make(SAVE_LOAD)
        env.commit("feature.txt", "fixed\n", "repair save/load")
        env.push()
        ctl = env.controller()
        damaged = ctl.run_gate("smoke", ["--scenario", "save_load"])
        path = ctl.dir / "evidence" / (damaged["log"][:-len(".log")] + ".json")
        for bad in (damaged["run_id"][:8], [damaged["run_id"]]):
            data = ar.read_json(path)
            data["run_id"] = bad  # SIMULATED damage on the newest passing receipt; its start marker stays
            ar.atomic_write_json(path, data)
            code, out = self.review(env)
            self.assertEqual(ar.EXIT_USAGE, code, out)
            self.assertIn("run identity", str(out))
            self.assertEqual(0, len(env.reviewer.calls))
        fresh = env.controller().run_gate("smoke", ["--scenario", "save_load"])
        env.reviewer.script = [{"decision": "ready_for_owner_review"}]
        code, out = self.review(env)
        self.assertEqual(0, code, out)
        self.assertEqual(fresh["run_id"], env.reviewer.calls[0]["request"]["required_scenarios"][0]["run_id"])

    def test_a_malformed_log_name_stays_with_its_own_receipt(self):  # R4-F3
        other = {"argv": [sys.executable, "-c", "print('other ok')"], "timeout_minutes": 5}
        env = self.make(SAVE_LOAD, gates={"smoke": SMOKE, "other": other})
        env.commit("feature.txt", "fixed\n", "repair save/load")
        env.push()
        ctl = env.controller()
        good = ctl.run_gate("smoke", ["--scenario", "save_load"])
        unrelated = ctl.run_gate("other")
        path = ctl.dir / "evidence" / (unrelated["log"][:-len(".log")] + ".json")
        data = ar.read_json(path)
        data["log"] = ""  # SIMULATED damage on a supplemental gate's receipt
        ar.atomic_write_json(path, data)
        env.reviewer.script = [{"decision": "changes_required", "findings": [t.finding("R1-F1")]}]
        code, out = self.review(env)
        self.assertEqual(0, code, out)
        self.assertEqual(good["log"], env.reviewer.calls[0]["request"]["required_scenarios"][0]["log"])
        required = ctl.dir / "evidence" / (good["log"][:-len(".log")] + ".json")
        data = ar.read_json(required)
        data["log"] = ""  # the same damage on the required receipt
        ar.atomic_write_json(required, data)
        error = env.controller().accept_report(t.report(env, "final", [t.fixed("R1-F1", "HEAD")]))
        self.assertIn("its log name is malformed", error)
        self.assertEqual(1, len(env.reviewer.calls))

    def test_a_marker_is_settled_only_by_its_own_invocation(self):  # R5-F4
        other = {"argv": [sys.executable, "-c", "print('other ok')"], "timeout_minutes": 5}
        env = self.make(SAVE_LOAD, gates={"smoke": SMOKE, "other": other})
        env.commit("feature.txt", "fixed\n", "repair save/load")
        env.push()
        ctl = env.controller()
        passed = ctl.run_gate("smoke", ["--scenario", "save_load"])
        supplemental = ctl.run_gate("other")
        evidence = ctl.dir / "evidence"
        markers = {m: ar.read_json(m) for m in evidence.glob("*.pending")}
        save_marker = next(m for m, d in markers.items() if d.get("run_id") == passed["run_id"])
        other_marker = next(m for m, d in markers.items() if d.get("run_id") == supplemental["run_id"])
        newer = save_marker.name.rsplit("-", 1)[0] + "-" + \
            ar.dt.datetime.now(ar.dt.timezone.utc).strftime("%Y%m%dT%H%M%S%fZ") + ".pending"
        (evidence / newer).write_bytes(other_marker.read_bytes())  # SIMULATED recovery: misplaced marker contents
        code, out = self.review(env)
        self.assertEqual((ar.EXIT_USAGE, 0), (code, len(env.reviewer.calls)), out)
        self.assertIn("has not completed", str(out))
        self.assertTrue(env.controller().run_gate("smoke", ["--scenario", "save_load"])["passed"])
        env.reviewer.script = [{"decision": "ready_for_owner_review"}]
        code, out = self.review(env)
        self.assertEqual(0, code, out)

    def test_an_older_completion_cannot_settle_a_later_start(self):  # R6-F1
        env = self.make(SAVE_LOAD)
        env.commit("feature.txt", "fixed\n", "repair save/load")
        env.push()
        ctl = env.controller()
        passed = ctl.run_gate("smoke", ["--scenario", "save_load"])
        evidence = ctl.dir / "evidence"
        marker = next(m for m in evidence.glob("*.pending") if ar.read_json(m).get("run_id") == passed["run_id"])
        newer = marker.name.rsplit("-", 1)[0] + "-" + \
            ar.dt.datetime.now(ar.dt.timezone.utc).strftime("%Y%m%dT%H%M%S%fZ") + ".pending"
        (evidence / newer).write_bytes(marker.read_bytes())  # SIMULATED recovery: the earlier start, a later name
        code, out = self.review(env)
        self.assertEqual((ar.EXIT_USAGE, 0), (code, len(env.reviewer.calls)), out)
        self.assertIn("has not completed", str(out))
        self.assertTrue(env.controller().run_gate("smoke", ["--scenario", "save_load"])["passed"])
        env.reviewer.script = [{"decision": "ready_for_owner_review"}]
        code, out = self.review(env)
        self.assertEqual(0, code, out)

    def test_a_supplemental_record_without_a_start_stays_local(self):  # R7-F3
        other = {"argv": [sys.executable, "-c", "print('other ok')"], "timeout_minutes": 5}
        env = self.make(SAVE_LOAD, gates={"smoke": SMOKE, "other": other})
        env.commit("feature.txt", "fixed\n", "repair save/load")
        env.push()
        ctl = env.controller()
        good = ctl.run_gate("smoke", ["--scenario", "save_load"])
        supplemental = ctl.run_gate("other")
        evidence = ctl.dir / "evidence"
        receipt = evidence / (supplemental["log"][:-len(".log")] + ".json")
        marker = next(m for m in evidence.glob("*.pending") if ar.read_json(m).get("run_id") == supplemental["run_id"])
        for path in (receipt, marker):  # SIMULATED recovery: both records lost their start field
            data = ar.read_json(path)
            data.pop("started", None)
            ar.atomic_write_json(path, data)
        env.reviewer.script = [{"decision": "ready_for_owner_review"}]
        code, out = self.review(env)
        self.assertEqual(0, code, out)
        self.assertEqual(good["log"], env.reviewer.calls[0]["request"]["required_scenarios"][0]["log"])

    def test_an_unreadable_log_stays_with_its_own_receipt(self):  # R5-F5
        other = {"argv": [sys.executable, "-c", "print('other ok')"], "timeout_minutes": 5}
        env = self.make(SAVE_LOAD, gates={"smoke": SMOKE, "other": other})
        env.commit("feature.txt", "fixed\n", "repair save/load")
        env.push()
        ctl = env.controller()
        good = ctl.run_gate("smoke", ["--scenario", "save_load"])
        unrelated = ctl.run_gate("other")
        real_digest = ar.sha256_file
        denied = {unrelated["log"]}

        def digest(path):  # SIMULATED: the log is a visible regular file whose contents cannot be read
            if Path(path).name in denied:
                raise PermissionError(13, "Permission denied", str(path))
            return real_digest(path)
        env.reviewer.script = [{"decision": "changes_required", "findings": [t.finding("R1-F1")]}]
        with mock.patch.object(ar, "sha256_file", digest):
            code, out = self.review(env)
            self.assertEqual(0, code, out)
            self.assertEqual(good["log"], env.reviewer.calls[0]["request"]["required_scenarios"][0]["log"])
            denied.add(good["log"])  # the same condition on the required log
            error = env.controller().accept_report(t.report(env, "final", [t.fixed("R1-F1", "HEAD")]))
        self.assertIn("cannot be read", error)
        self.assertEqual(1, len(env.reviewer.calls))

    def test_ids_due_together_must_be_distinct(self):  # R2-F4
        at_plan = {**BOOT, "id": "save-load"}
        fixture = plan(SAVE_LOAD)
        fixture["required_scenarios"] = [at_plan]
        env = t.Env(plan=fixture, cfg_overrides={"gates": {"smoke": SMOKE}}, extra_files={"runner.py": RUNNER},
                    auto_enroll=False)
        self.addCleanup(env.cleanup)
        with self.assertRaisesRegex(ar.UsageError, "duplicate scenario ID 'save-load'"):
            ar.enroll(env.args(), github=env.gh, root=env.wf, developer=env.developer)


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

    def test_a_shared_invocation_is_shown_once_with_exact_arguments(self):  # R2-F6
        gate = {**SMOKE, "extra_args_pattern": "--scenario [a-z_ ]+"}
        first = {"id": "loads", "gate": "smoke", "args": ["--scenario", "save load"], "observations": ["^a$"]}
        second = {"id": "boots", "gate": "smoke", "args": ["--scenario", "save load"], "observations": ["^b$"]}
        env = t.Env("headless", plan=plan(first, second), cfg_overrides={"gates": {"smoke": gate}},
                    extra_files={"runner.py": RUNNER})
        self.addCleanup(env.cleanup)
        env.developer.script = []
        try:
            env.controller().develop_step()
        except (ar.Stop, IndexError):
            pass
        prompt = env.developer.calls[0]["prompt"]
        self.assertEqual(1, prompt.count("--gate smoke --"))
        self.assertIn("--gate smoke -- --scenario 'save load'", prompt)
        self.assertIn('["--scenario", "save load"]', prompt)
        self.assertIn("for `loads`: `^a$`; for `boots`: `^b$`", prompt)


if __name__ == "__main__":
    unittest.main()
