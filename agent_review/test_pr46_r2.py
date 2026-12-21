"""Regression cases from the second PR 46 review. Real Git, gate processes and controller state.
The only simulated boundaries are the model and GitHub responses.
"""
import contextlib
import io
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_continuation as tc
import test_pr46 as fixtures
from test_continuation import FINAL, LANDMARKS, ar
from test_agent_review import Env, finding, fixed, report
from test_review_convergence import ConvergenceFixture
from test_staged_validation import STAGED, StagedFixture


class RecoveryCases(unittest.TestCase):
    def setUp(self):
        self.job = fixtures.Recovery()
        self.job.setUp()
        self.addCleanup(self.job.doCleanups)
        self.env = self.job.env

    def require_restoration_hold(self, worker):
        # The first return explicitly says restoration is pending. No live lock exists.
        # A second scripted response would allow handoff if the controller dispatches.
        self.env.developer.script = [worker, lambda e: report(e, "final")]
        code, result = self.job.cli("run")
        self.assertEqual((1, 0),
                         (len(self.env.developer.calls), len(self.env.reviewer.calls)),
                         result.get("status"))
        self.assertIn(code, (ar.EXIT_PAUSED, ar.EXIT_BLOCKED))
        self.job.cli("resume", "--reason", "inspect the job again")
        self.job.recover(1)
        self.assertEqual((1, 0), (len(self.env.developer.calls), len(self.env.reviewer.calls)))
        self.assertFalse(self.env.controller().state.get("handoff"))

    def test_control_valid_pending_restoration_stays_parked(self):
        self.require_restoration_hold(lambda e: report(e, "final", restoration="pending"))

    def test_pending_restoration_survives_wrong_checkpoint(self):
        self.require_restoration_hold(lambda e: report(e, "wrong", restoration="pending"))

    def test_pending_restoration_survives_malformed_report(self):
        self.require_restoration_hold(lambda e: {"runtime_restoration": "pending"})

    def test_valid_pause_after_repair_does_not_strand_the_job(self):
        self.env.developer.script = [lambda e: {}] * 3 + [
            lambda e: report(e, "final", status="paused"), lambda e: report(e, "final")]
        self.assertEqual(ar.EXIT_BLOCKED, self.job.cli("run")[0])
        self.assertEqual(ar.EXIT_PAUSED, self.job.recover(3)[0])
        self.assertEqual(4, len(self.env.developer.calls))
        code, result = self.job.cli("resume", "--reason", "owner resolved the valid pause")
        self.assertEqual(ar.EXIT_OK, code, result.get("reason"))
        self.assertEqual((5, 1), (len(self.env.developer.calls), len(self.env.reviewer.calls)))
        self.assertEqual(3, len(self.env.controller().state["developer"]["report_failures"]))

    def check_pending_instruction_change(self, option):
        self.env.developer.script = [lambda e: report(e, "final"), lambda e: report(e, "final")]
        with self.env.controller().helper_lock("busy-helper"):
            self.assertNotEqual(ar.EXIT_OK, self.job.cli("run")[0])
        prior = self.env.controller().state["developer"]["launch"]
        self.assertTrue(prior["returned"])
        self.assertFalse(prior.get("settled"))
        self.assertEqual(ar.EXIT_PAUSED, self.job.cli("resume", "--reason", "inspect the job")[0])
        document = self.env.root / "decision.md"
        document.write_text("Check the inverse case before the next handoff.", encoding="utf-8")
        before = self.env.controller().state
        code, result = self.job.cli("resume", option, str(document), "--reason", "changed instruction")
        # A refusal before changing bindings preserves recovery. An explicit
        # supersession may instead settle the interrupted launch and do fresh work.
        if code == ar.EXIT_USAGE:
            self.assertEqual(before, self.env.controller().state)
            self.assertEqual(ar.EXIT_OK, self.job.recover(1)[0])
            self.assertEqual(1, len(self.env.developer.calls))
        elif code != ar.EXIT_OK:
            code, result = self.job.recover(1)
            self.assertEqual(ar.EXIT_OK, code, result.get("refused") or result.get("reason"))
        self.assertEqual(1, len(self.env.reviewer.calls))

    def test_guidance_does_not_strand_a_returned_report(self):
        self.check_pending_instruction_change("--guidance")

    def test_amendment_does_not_strand_a_returned_report(self):
        self.check_pending_instruction_change("--amend-mission")

    def test_reconcile_exact_hold_only_with_matching_snapshots_and_no_live_operation(self):
        self.require_restoration_hold(lambda e: {"runtime_restoration": "pending"})
        hold = self.env.controller().status()["restoration_hold"]["id"]
        before, after = self.env.root / "baseline", self.env.root / "observed"
        before.write_bytes(b"original")
        after.write_bytes(b"still modified")

        def confirm(token=hold, observation=after):
            return self.job.cli("confirm-restoration", "--hold", token, "--before", str(before),
                                "--after", str(observation), "--reason", "checked the owning fixture")

        self.assertEqual(ar.EXIT_USAGE, confirm()[0])
        after.write_bytes(before.read_bytes())
        self.assertEqual(ar.EXIT_USAGE, confirm("different")[0])
        self.assertEqual(ar.EXIT_USAGE, confirm(observation=before)[0])
        lock = self.env.root / "runtime.lock"
        lock.touch()
        self.assertEqual(ar.EXIT_USAGE, confirm()[0])
        lock.unlink()
        self.assertEqual(ar.EXIT_OK, self.job.cli("stop")[0])
        code, result = confirm()
        self.assertEqual(ar.EXIT_OK, code, result)
        self.assertTrue((self.env.dir / "STOP").exists())
        self.assertEqual(ar.EXIT_USAGE, confirm()[0])
        self.assertEqual(1, len(self.env.developer.calls))
        self.assertEqual(0, len(self.env.reviewer.calls))
        code, result = self.job.cli("resume", "--reason", "continue after restoration")
        self.assertEqual(ar.EXIT_OK, code, result)
        state = self.env.controller().state
        self.assertEqual(hold, state["restorations"][0]["id"])
        self.assertEqual(1, len(state["developer"]["report_failures"]))
        self.assertEqual((2, 1), (len(self.env.developer.calls), len(self.env.reviewer.calls)))

    def test_bad_foreground_report_cannot_be_replaced_with_clean_one(self):
        t = tc.Progress()
        self.addCleanup(t.doCleanups)
        env = t.fixture()
        path = env.root / "warning.json"
        path.write_text(json.dumps({"runtime_restoration": "pending"}), encoding="utf8")
        code, out = t.cli(env, "review", "--report", str(path))
        self.assertEqual(ar.EXIT_PAUSED, code, out)
        hold = out["restoration_hold"]
        self.assertEqual(ar.EXIT_PAUSED, t.cli(env, "resume", "--reason", "recheck")[0])
        self.assertNotEqual(ar.EXIT_OK, t.review(env)[0])
        self.assertEqual(hold, env.controller().status()["restoration_hold"])
        self.assertFalse(env.reviewer.calls)


class StopAndLimits(unittest.TestCase):
    def setUp(self):
        self.t = tc.Progress()
        self.addCleanup(self.t.doCleanups)
        self.env = self.t.fixture()
        self.env.reviewer.script.append({"decision": "ready_for_owner_review"})
        code, result = self.t.review(self.env)
        self.assertEqual(tc.ar.EXIT_OK, code, result)
        self.assertEqual("finalize", self.t.state(self.env)["phase"])

    def test_finalization_honors_stop_before_first_handoff(self):
        env = self.env
        observed = []
        original = env.gh.required_checks

        def checks(*args, **kwargs):
            if not observed:
                stop = tc.ar.build_parser().parse_args(
                    ["stop", "--enrollment", self.t.eid(env), "--reason", "stop before handoff"])
                with contextlib.redirect_stdout(io.StringIO()) as output:
                    code = tc.ar.dispatch(stop, env.wf)
                observed.append((code, json.loads(output.getvalue())["stop_requested"],
                                 len([p for p in env.gh.headings() if "awaiting owner review" in p])))
            return original(*args, **kwargs)

        env.gh.required_checks = checks
        code, out = self.t.cli(env, "finalize")
        self.assertEqual([(tc.ar.EXIT_OK, True, 0)], observed)
        self.assertTrue((env.dir / "STOP").is_file())
        self.assertEqual((tc.ar.EXIT_PAUSED, 0), (code, len([p for p in env.gh.headings()
                        if "awaiting owner review" in p])), out.get("status"))
        self.assertFalse(self.t.state(env).get("handoff"))
        code, out = self.t.cli(env, "resume", "--reason", "confirmed resume")
        self.assertEqual(tc.ar.EXIT_OK, code, out)
        self.assertEqual("AWAITING_OWNER_REVIEW", out["status"])
        self.assertEqual(1, len(env.reviewer.calls))
        self.assertEqual(1, len([p for p in env.gh.headings() if "awaiting owner review" in p]))

    def test_maximum_on_an_unchanged_handoff_is_not_silently_lost(self):
        env = self.env
        code, out = self.t.cli(env, "finalize")
        self.assertEqual(tc.ar.EXIT_OK, code, out)
        self.assertEqual("AWAITING_OWNER_REVIEW", out["status"])
        before = self.t.state(env)
        code, out = self.t.cli(env, "resume", "--max-rounds", "2", "--reason", "owner imposes a limit")
        self.assertEqual(tc.ar.EXIT_OK, code, out)
        self.assertEqual(before["handoff"], self.t.state(env)["handoff"])
        terms = self.t.state(env)["continuation"]
        self.assertEqual("resume --max-rounds", terms[ar.ROUND_CAP]["source"])
        self.assertEqual("owner imposes a limit", terms["history"][-1]["reason"])
        amendment = env.root / "amendment.md"
        amendment.write_text("Change escape behavior for a held actor.", encoding="utf-8")
        code, out = self.t.cli(env, "resume", "--amend-mission", str(amendment),
                               "--reason", "owner changes scope")
        self.assertEqual(tc.ar.EXIT_OK, code, out)
        env.developer.show(json.dumps(out))
        cite = out["effective_task"]["amendments"]["report_citation"]
        self.t.change(env, text="changed behavior\n")
        env.reviewer.script.append({"decision": "changes_required", "findings": [tc.finding("R2-F1")]})
        code, out = self.t.review(env, cite=cite)
        if code != tc.ar.EXIT_BLOCKED:
            self.assertEqual(tc.ar.EXIT_OK, code, out)
            head = self.t.change(env, text="corrected behavior\n")
            env.reviewer.script.append({"decision": "ready_for_owner_review",
                                        "assessments": [("R2-F1", "fix_verified")]})
            code, out = self.t.review(env, [tc.fixed("R2-F1", head)], cite=cite)
        self.assertEqual(2, len(env.reviewer.calls), "review three ran under an explicit maximum of two")
        self.assertEqual(2, env.controller().status()["round_limit"])


    def test_current_handoff_maximum_still_allows_passing_last_round(self):
        env = self.env
        self.assertEqual(ar.EXIT_OK, self.t.cli(env, "finalize")[0])
        self.assertEqual(ar.EXIT_OK, self.t.cli(env, "resume", "--max-rounds", "2", "--reason", "limit")[0])
        amendment = env.root / "amendment.md"
        amendment.write_text("Also correct a boundary case.", encoding="utf8")
        code, out = self.t.cli(env, "resume", "--amend-mission", str(amendment), "--reason", "scope")
        self.assertEqual(ar.EXIT_OK, code, out)
        env.developer.show(json.dumps(out))
        self.t.change(env, text="new behavior\n")
        env.reviewer.script.append({"decision": "ready_for_owner_review"})
        cite = out["effective_task"]["amendments"]["report_citation"]
        self.assertEqual(ar.EXIT_OK, self.t.review(env, cite=cite)[0])
        code, out = self.t.cli(env, "finalize")
        self.assertEqual(ar.EXIT_OK, code, out)
        self.assertEqual("AWAITING_OWNER_REVIEW", out["status"])
        self.assertEqual(2, len(env.reviewer.calls))


class StopAndPush(unittest.TestCase):
    def test_control_clean_push_advances_the_disposable_origin(self):
        t = tc.Progress()
        self.addCleanup(t.doCleanups)
        env = t.fixture(push_command=None)
        old_head = env.gh.pr(7)["headRefOid"]
        new_head = env.commit("feature.txt", "local change\n", "pending push")
        self.assertNotEqual(old_head, new_head)
        code, out = t.cli(env, "push")
        self.assertEqual(tc.ar.EXIT_OK, code, out)
        self.assertEqual(new_head, env.gh.pr(7)["headRefOid"])

    def test_stop_after_git_preflight_begins_blocks_pending_push(self):
        t = tc.Progress()
        self.addCleanup(t.doCleanups)
        env = t.fixture(push_command=None)
        original_pr = env.gh.pr
        old_head = original_pr(7)["headRefOid"]
        new_head = env.commit("feature.txt", "local change\n", "pending push")
        observed = []

        def pr(*args, **kwargs):
            data = original_pr(*args, **kwargs)
            if not observed:
                stop = tc.ar.build_parser().parse_args(
                    ["stop", "--enrollment", t.eid(env), "--reason", "stop before pushing"])
                with contextlib.redirect_stdout(io.StringIO()) as output:
                    code = tc.ar.dispatch(stop, env.wf)
                observed.append((code, json.loads(output.getvalue())["stop_requested"],
                                 data["headRefOid"] == old_head))
            return data

        env.gh.pr = pr
        code, out = t.cli(env, "push")
        self.assertEqual([(tc.ar.EXIT_OK, True, True)], observed)
        self.assertTrue((env.dir / "STOP").is_file())
        self.assertNotEqual(old_head, new_head)
        self.assertEqual((True, old_head), (code != tc.ar.EXIT_OK, original_pr(7)["headRefOid"]), out)
