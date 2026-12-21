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
