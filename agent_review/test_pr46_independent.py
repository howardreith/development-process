"""Independent PR 46 review. Real locks, subprocesses, receipts and Git remotes.
Only model responses and the GitHub boundary are simulated.
"""
import contextlib
import datetime as dt
import io
import json
import os
import subprocess
import sys
import time
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_agent_review as fixtures
import test_continuation as tc
import test_pr46_r2 as r2
from test_agent_review import finding, fixed, report, review_result, run_cli
from test_continuation import ar
from test_review_convergence import ConvergenceFixture, item, rebutted, unresolved


class Boundaries(ConvergenceFixture, unittest.TestCase):
    def setUp(self):
        self.t = tc.Progress()
        self.addCleanup(self.t.doCleanups)

    def confirm(self, env):
        before, after = env.root / "before", env.root / "after"
        before.write_bytes(b"unchanged")
        after.write_bytes(b"unchanged")
        hold = self.state(env)["restoration_hold"]["id"]
        code, out = self.cli(env, "confirm-restoration", "--hold", hold, "--before", str(before),
                             "--after", str(after), "--reason", "verified fixture")
        self.assertEqual(ar.EXIT_OK, code, out)

    def warning_during_preflight(self, push):
        env = self.t.fixture(push_command=None, gates={"quick": {"argv": [
            sys.executable, "-c", "from pathlib import Path; Path('../ran').touch()"]}}, required_gates=[])
        old = env.gh.pr(7)["headRefOid"]
        args = ("verify", "--gate", "quick")
        if push:
            args = ("push",)
            head = env.commit("feature.txt", "incoming\n", "pending push")
        path = env.root / "warning.json"
        ar.atomic_write_json(path, {"runtime_restoration": "pending"})
        original = env.gh.pr

        def preflight(number):
            env.gh.pr = original
            # The first invocation holds helper.lock. A second controller records
            # the warning under its writer lock before it encounters the busy helper.
            with contextlib.redirect_stdout(io.StringIO()), self.assertRaises(ar.UsageError):
                ar.review_command(env.controller(), path)
            return original(number)

        env.gh.pr = preflight
        code, out = self.cli(env, *args)
        self.assertNotEqual(ar.EXIT_OK, code, out)
        self.assertEqual(old, original(7)["headRefOid"])
        self.assertFalse((env.root / "ran").exists())
        self.assertTrue(self.state(env)["restoration_hold"])
        self.confirm(env)
        self.assertEqual(ar.EXIT_OK, self.cli(env, "resume", "--reason", "restored")[0])
        self.assertEqual(ar.EXIT_OK, self.cli(env, *args)[0])
        if push:
            self.assertEqual(head, original(7)["headRefOid"])
        else:
            self.assertTrue((env.root / "ran").exists())

    def test_push_reads_concurrent_restoration_before_dispatch(self):
        self.warning_during_preflight(True)

    def test_verify_reads_concurrent_restoration_before_release(self):
        self.warning_during_preflight(False)

    def test_manual_archive_cannot_strand_a_restoration(self):
        env = self.t.fixture("headless")
        env.developer.script = [lambda e: {"runtime_restoration": "pending"}, lambda e: report(e, "final")]
        env.reviewer.script = [{"decision": "ready_for_owner_review"}]
        self.assertEqual(ar.EXIT_PAUSED, self.cli(env, "run")[0])
        head = env.controller().git.head()
        self.assertTrue(env.gh.comments_list)
        self.assertNotEqual(ar.EXIT_OK, self.cli(env, "archive")[0])
        self.assertIsNone(self.state(env).get("archive_pending"))
        self.assertTrue(env.controller().git.clean())
        self.assertEqual(head, env.controller().git.head())
        self.confirm(env)
        code, out = self.cli(env, "resume", "--reason", "restored")
        self.assertEqual(ar.EXIT_OK, code, out)
        self.assertEqual("AWAITING_OWNER_REVIEW", out["status"])

    def test_stop_during_interrupted_archive_after_restoration(self):
        env = self.t.fixture()
        owner = env.controller()
        parent = owner.git.head()
        # Create an archivable pause, then interrupt the real archive at push admission.
        self.assertEqual(ar.EXIT_PAUSED, self.cli(env, "review", "--report", self.pause_file(env))[0])

        def before_push(argv):
            if "ls-remote" in argv and self.state(env).get("archive_pending"):
                owner.request_stop(self.eid(env), "before archive push")
                return True

        with self.during_process_creation(before_push):
            code, out = self.cli(env, "archive")
        self.assertEqual(ar.EXIT_PAUSED, code, out)
        commit = owner.git.head()
        self.assertNotEqual(parent, commit)
        self.assertEqual(parent, env.gh.pr(7)["headRefOid"])
        # A preserved warning from an older operation, independent of the STOP.
        env.controller().remember_restoration({"runtime_restoration": "pending"})
        self.confirm(env)
        self.assertEqual(ar.EXIT_PAUSED, self.cli(env, "archive")[0])
        self.assertEqual(parent, env.gh.pr(7)["headRefOid"])
        with self.during_process_creation(before_push):
            code, out = self.cli(env, "resume", "--reason", "allow only the outstanding archive")
        self.assertEqual(ar.EXIT_PAUSED, code, out)
        self.assertTrue(owner.stop_path.exists())
        self.assertEqual(parent, env.gh.pr(7)["headRefOid"])
        code, out = self.cli(env, "resume", "--reason", "checked the replacement STOP")
        self.assertEqual(ar.EXIT_OK, code, out)
        self.assertEqual(commit, env.gh.pr(7)["headRefOid"])
        state = self.state(env)
        self.assertIsNone(state["archive_pending"])
        self.assertEqual([commit], [a["commit"] for a in state["archive_commits"]])
        self.assertEqual("PAUSED", state["status"])
        self.assertFalse(env.developer.calls or env.reviewer.calls)
        self.assertEqual(ar.EXIT_OK, self.cli(env, "resume", "--reason", "continue development")[0])

    def pause_file(self, env):
        path = env.root / "paused.json"
        ar.atomic_write_json(path, report(env, "final", status="paused"))
        return str(path)

    def test_unresolved_disposition_crash_keeps_block(self):
        env = self.t.fixture("headless")

        def blocked(e):
            original = env.gh.comments

            def interrupted(number):
                env.gh.comments = original
                raise KeyboardInterrupt

            env.gh.comments = interrupted
            return report(e, "final", [unresolved("R1-F1")])

        env.developer.script = [lambda e: report(e, "final"), blocked]
        env.reviewer.script = [{"decision": "changes_required", "findings": [finding("R1-F1")]}]
        with self.assertRaises(KeyboardInterrupt):
            self.cli(env, "run")
        state = self.state(env)
        self.assertEqual("BLOCKED", state["status"])
        self.assertIn("unresolved blocker", state["status_reason"])
        self.assertTrue(state["developer"]["launch"]["settled"])
        self.assertEqual(1, len(state["findings"]["R1-F1"]["dispositions"]))
        for _ in range(2):
            self.assertEqual(ar.EXIT_USAGE, self.cli(env, "run")[0])
            self.assertEqual(ar.EXIT_OK, self.cli(env, "settle-publications")[0])
        self.assertEqual("BLOCKED", self.state(env)["status"])
        self.assertEqual(1, sum("finding dispositions" in h for h in env.gh.headings()))
        self.assertEqual((2, 1), (len(env.developer.calls), len(env.reviewer.calls)))

    def terminal_return(self, status, expected, interrupt):
        env = self.t.fixture("headless")

        def terminal(e):
            original = env.gh.comments

            def outage(number):
                if interrupt:
                    env.gh.comments = original
                    raise KeyboardInterrupt
                raise OSError("simulated publication outage")

            env.gh.comments = outage
            env.restore_listing = original
            return dict(report(e, "final", [unresolved("R1-F1")], status=status),
                        **{"blocker" if status == "blocked" else "owner_decision_needed": "owner input necessary"})

        env.developer.script = [lambda e: report(e, "final"), terminal]
        env.reviewer.script = [{"decision": "changes_required", "findings": [finding("R1-F1")]}]
        if interrupt:
            with self.assertRaises(KeyboardInterrupt):
                self.cli(env, "run")
        else:
            self.assertEqual(ar.EXIT_BLOCKED, self.cli(env, "run")[0])
        env.gh.comments = env.restore_listing
        state = self.state(env)
        self.assertEqual(expected, state["status"])
        self.assertIn("owner input necessary", state["status_reason"])
        self.assertTrue(state["developer"]["launch"]["settled"])
        for _ in range(2):
            self.assertEqual(ar.EXIT_OK, self.cli(env, "settle-publications")[0])
            self.assertEqual(ar.EXIT_USAGE, self.cli(env, "run")[0])
        self.assertEqual(expected, self.state(env)["status"])
        self.assertEqual(1, sum("finding dispositions" in h for h in env.gh.headings()))
        self.assertEqual(1, sum("owner input necessary" in c["body"] for c in env.gh.comments_list))
        self.assertEqual((2, 1), (len(env.developer.calls), len(env.reviewer.calls)))

    def test_terminal_blocker_survives_interrupted_send(self):
        self.terminal_return("blocked", "BLOCKED", True)

    def test_terminal_owner_decision_survives_interrupted_send(self):
        self.terminal_return("needs_owner_decision", "PAUSED", True)

    def test_terminal_blocker_survives_github_outage(self):
        self.terminal_return("blocked", "BLOCKED", False)

    def settlement(self, crash):
        env = self.t.fixture("headless")
        ctl = env.controller()
        ctl.state["limits"][ar.CALL_CAP] = 2
        ctl.state["continuation"][ar.CALL_CAP].update(kind="hard", value=2, source="--max-invocations")
        ctl.save()

        def correction(e):
            head = self.change(e, text="fixed the failure\n")
            original = env.gh.comments

            def offline(number):
                if crash:
                    raise KeyboardInterrupt
                raise OSError("simulated GitHub outage")
            env.gh.comments = offline
            env.restore_comments = original
            return report(e, "final", [fixed("R1-F1", head)])

        env.developer.script = [lambda e: report(e, "final"), correction]
        env.reviewer.script = [{"decision": "changes_required", "findings": [finding("R1-F1")]},
                               {"decision": "ready_for_owner_review", "assessments": [("R1-F1", "fix_verified")]}]
        if crash:
            with self.assertRaises(KeyboardInterrupt):
                self.cli(env, "run")
        else:
            self.assertEqual(ar.EXIT_PAUSED, self.cli(env, "run")[0])
        env.gh.comments = env.restore_comments
        self.assertEqual("review", self.state(env)["phase"])
        code, out = self.cli(env, "resume", "--reason", "service restored")
        self.assertEqual(ar.EXIT_OK, code, out)
        self.assertEqual(2, self.state(env)["developer"]["invocations"])
        self.assertEqual((2, 2), (len(env.developer.calls), len(env.reviewer.calls)))
        self.assertEqual(1, len(self.state(env)["findings"]["R1-F1"]["dispositions"]))
        self.assertEqual(1, sum("finding dispositions" in h for h in env.gh.headings()))

    def test_accepted_correction_survives_github_outage(self):
        self.settlement(False)

    def test_accepted_correction_survives_exit_before_disposition_post(self):
        self.settlement(True)

    def test_grant_is_consumed_even_when_old_cap_is_restored(self):
        env = self.t.fixture("headless", maximum=5)
        env.developer.script = [lambda e: report(e, "final", status="paused")] * 4
        self.assertEqual(ar.EXIT_PAUSED, self.cli(env, "run")[0])
        guidance, path = env.root / "guidance.md", env.root / "grant.json"
        guidance.write_text("Exercise the nearby case.", encoding="utf8")
        terms = dict(enrollment=self.eid(env), previous_max_rounds=5, max_rounds=7,
                     guidance_sha256=ar.sha256_file(guidance))
        ar.atomic_write_json(path, terms)
        cmd = ["resume", "--guidance", str(guidance), "--guidance-grant", str(path),
               "--max-rounds", "7", "--reason", "owner decision"]
        self.assertEqual(ar.EXIT_PAUSED, self.cli(env, *cmd)[0])
        code, out = self.cli(env, "resume", "--max-rounds", "5", "--reason", "tighten")
        self.assertEqual(ar.EXIT_PAUSED, code, out)
        before = self.state(env)
        self.assertEqual(ar.EXIT_USAGE, self.cli(env, *cmd)[0])
        self.assertEqual(before, self.state(env))
        self.assertEqual(3, len(env.developer.calls))
        ar.atomic_write_json(path, dict(terms, authorization_revision=out["authorization_revision"]))
        code, out = self.cli(env, *cmd)
        self.assertEqual(ar.EXIT_PAUSED, code, out)
        self.assertEqual(7, out["round_limit"])
        self.assertEqual(3, out["authorization_revision"])
        self.assertEqual(2, self.state(env)["continuation"]["history"][-1]["grant"]["authorization_revision"])

    def stop_during_body(self, at_last_read):
        env = self.t.fixture()
        env.reviewer.script = [{"decision": "ready_for_owner_review"}]
        self.assertEqual(ar.EXIT_OK, self.review(env)[0])
        owner = env.controller()
        calls = []
        checks, pr = env.gh.required_checks, env.gh.pr

        def stop_before_edit(number):
            env.gh.pr = pr
            owner.request_stop(self.eid(env), "before awaiting-owner body")
            return pr(number)

        def required(target):
            calls.append(target)
            if len(calls) == 2:
                if at_last_read:
                    env.gh.pr = stop_before_edit
                else:
                    owner.request_stop(self.eid(env), "during readiness")
            return checks(target)

        env.gh.required_checks = required
        code, out = self.cli(env, "finalize")
        self.assertEqual(ar.EXIT_PAUSED, code, out)
        self.assertNotIn("awaiting owner review", env.gh.body)
        self.assertFalse(self.state(env).get("handoff"))
        code, out = self.cli(env, "resume", "--reason", "confirmed")
        self.assertEqual(ar.EXIT_OK, code, out)
        self.assertEqual("AWAITING_OWNER_REVIEW", out["status"])
        self.assertIn("awaiting owner review", env.gh.body)
        self.assertEqual(1, len(env.reviewer.calls))
        # The pause notice must itself be archived. Any older receipt must have a
        # public correction, with exactly one delivered current receipt on the new A.
        state = self.state(env)
        current = "final-status-" + ar.short(state["handoff"]["A"])
        receipts = {k: p for k, p in state["publications"].items()
                    if k.startswith("final-status-") and ar.VERDICT_KEY_RE.fullmatch(k)}
        self.assertEqual([current], [k for k, p in receipts.items() if p["state"] == "posted"])
        for key in receipts.keys() - {current}:
            self.assertEqual("superseded", receipts[key]["state"])
            self.assertEqual("posted", state["publications"][key + "-retired"]["state"])
        self.assertEqual(1, sum(f"key={current} " in c["body"] for c in env.gh.comments_list))
        self.assertTrue(env.controller().status(remote=True)["handoff_current"])

    def test_stop_during_second_readiness(self):
        self.stop_during_body(False)

    def test_stop_during_last_body_preflight(self):
        self.stop_during_body(True)

    def pause_request(self, env, data=None):
        env.reviewer.script = [{"decision": "ready_for_owner_review"}]
        owner, original = env.controller(), env.gh.pr

        def preflight(number):
            if "r01-request" in self.state(env)["publications"]:
                env.gh.pr = original
                owner.request_stop(self.eid(env), "before request")
            return original(number)

        env.gh.pr = preflight
        path = env.root / "first.json"
        ar.atomic_write_json(path, data or report(env, "final"))
        code, out = self.cli(env, "review", "--report", str(path))
        self.assertEqual(ar.EXIT_PAUSED, code, out)
        self.assertFalse(env.reviewer.calls)
        self.assertFalse(any("key=r01-request " in c["body"] for c in env.gh.comments_list))

    def test_sprint_request_stop_can_resume(self):
        sprint = fixtures.ForegroundSprintTests()
        self.addCleanup(sprint.doCleanups)
        sprint.setUp()
        sprint.create()
        sprint.enroll()
        env = sprint.env
        self.assertTrue(env.controller().run_gate("unit")["passed"])
        self.pause_request(env, sprint.child_report())
        code, out = self.cli(env, "resume", "--reason", "confirmed")
        self.assertEqual(ar.EXIT_OK, code, out)
        self.assertEqual(1, len(env.reviewer.calls))
        self.assertEqual(1, sum("key=r01-request " in c["body"] for c in env.gh.comments_list))

    def test_obsolete_request_withdrawn_before_new_review(self):
        env = self.t.fixture()
        self.pause_request(env)
        self.change(env)
        code, out = self.cli(env, "resume", "--reason", "changed candidate")
        self.assertEqual(ar.EXIT_OK, code, out)
        self.assertEqual("withdrawn", self.state(env)["publications"]["r01-request"]["state"])
        self.assertFalse(env.reviewer.calls)
        self.assertEqual(ar.EXIT_OK, self.review(env)[0])
        self.assertEqual(1, len(env.reviewer.calls))
        self.assertFalse(any("key=r01-request " in c["body"] for c in env.gh.comments_list))
        self.assertEqual(1, sum("key=r02-request " in c["body"] for c in env.gh.comments_list))

    def test_uncertain_request_reconciled_before_supersession(self):
        env = self.t.fixture()

        def interrupt(comment):
            if "key=r01-request " in comment["body"]:
                env.gh.on_post = None
                raise KeyboardInterrupt

        env.gh.on_post = interrupt
        with self.assertRaises(KeyboardInterrupt):
            self.review(env)
        self.change(env)
        code, out = self.cli(env, "resume", "--reason", "superseding a possibly delivered request")
        self.assertEqual(ar.EXIT_OK, code, out)
        self.assertFalse(env.reviewer.calls)
        self.assertFalse(env.controller().pending_publications())
        self.assertEqual(1, sum("key=r01-request " in c["body"] for c in env.gh.comments_list))
        self.assertEqual(1, sum("key=r01-request-withdrawn " in c["body"] for c in env.gh.comments_list))

    def test_changed_head_on_last_request_read(self):
        env = self.t.fixture()
        pr = env.gh.pr

        def advance(number):
            if "r01-request" in self.state(env)["publications"]:
                env.gh.pr = pr
                self.change(env)
            return pr(number)

        env.gh.pr = advance
        code, out = self.review(env)
        self.assertEqual(ar.EXIT_PAUSED, code, out)
        self.assertFalse(env.reviewer.calls)
        self.assertFalse(any("key=r01-request " in c["body"] for c in env.gh.comments_list))
        self.assertEqual(ar.EXIT_OK, self.cli(env, "resume", "--reason", "inspect new head")[0])
        self.assertEqual("withdrawn", self.state(env)["publications"]["r01-request"]["state"])

    def test_wrong_session_cannot_send_request(self):
        env = self.t.fixture()
        self.pause_request(env)
        session = os.environ["CLAUDE_CODE_SESSION_ID"]
        try:
            os.environ["CLAUDE_CODE_SESSION_ID"] = "another-session"
            self.assertEqual(ar.EXIT_USAGE, self.cli(env, "resume", "--reason", "wrong session")[0])
        finally:
            os.environ["CLAUDE_CODE_SESSION_ID"] = session
        self.assertFalse(env.reviewer.calls)
        self.assertFalse(any("key=r01-request " in c["body"] for c in env.gh.comments_list))
        self.assertEqual(ar.EXIT_OK, self.cli(env, "resume", "--reason", "enrolled session")[0])
        self.assertEqual(1, len(env.reviewer.calls))
        self.assertEqual(1, sum("key=r01-request " in c["body"] for c in env.gh.comments_list))

    def test_stop_before_first_review_request(self):
        env = self.t.fixture()
        self.pause_request(env)
        code, out = self.cli(env, "resume", "--reason", "confirmed")
        self.assertEqual(ar.EXIT_OK, code, out)
        self.assertEqual(1, len(env.reviewer.calls))
        self.assertEqual(1, sum("key=r01-request " in c["body"] for c in env.gh.comments_list))

    @contextlib.contextmanager
    def during_process_creation(self, action):
        # Observe a real subprocess launch synchronously. No command is replaced.
        pending = [action]

        def observe(event, args):
            if pending and event == "subprocess.Popen" and pending[0](args[1]):
                pending.clear()

        sys.addaudithook(observe)
        try:
            yield
            self.assertFalse(pending, "the intended process boundary was not reached")
        finally:
            pending.clear()

    def test_stop_before_gate_release_produces_nonstart(self):
        env = self.t.fixture(gates={"quick": {"argv": [
            sys.executable, "-c", "from pathlib import Path; Path('../ran').touch()"]}}, required_gates=[])
        owner = env.controller()

        def stop(argv):
            if list((env.dir / "evidence").glob("*.pending")):
                owner.request_stop(self.eid(env), "stop before gate release")
                return True

        with self.during_process_creation(stop):
            code, out = self.cli(env, "verify", "--gate", "quick")
        self.assertEqual(ar.EXIT_BLOCKED, code, out)
        self.assertFalse((env.root / "ran").exists())
        self.assertEqual("not_started", owner.gate_run_state(owner.git.head(), "quick")[0])
        self.assertEqual(ar.EXIT_OK, self.cli(env, "resume", "--reason", "confirmed")[0])
        self.assertEqual(ar.EXIT_OK, self.cli(env, "verify", "--gate", "quick")[0])
        self.assertTrue((env.root / "ran").exists())

    def test_live_lock_before_offline_launcher_release(self):
        t = r2.GateProof()
        self.addCleanup(t.doCleanups)
        t.setUp()
        lock, ran = t.root / "lab.lock", t.root / "ran"
        t.quick.write_text("from pathlib import Path\nPath(__file__).with_name('ran').touch()", encoding="utf8")
        env = t.fixture()

        def lock_during_launch(argv):
            if list((env.dir / "evidence").glob("*.pending")):
                lock.touch()
                return True

        with self.during_process_creation(lock_during_launch):
            code, out = self.cli(env, "verify", "--gate", "quick")
        self.assertEqual(ar.EXIT_BLOCKED, code, out)
        self.assertFalse(ran.exists())
        ctl = env.controller()
        self.assertEqual("not_started", ctl.gate_run_state(ctl.git.head(), "quick")[0])
        lock.unlink()
        t.verify(env, "quick")
        self.assertTrue(ran.exists())

    def test_live_lock_after_body_withholds_and_recovers_handoff(self):
        env = self.t.fixture()
        env.reviewer.script = [{"decision": "ready_for_owner_review"}]
        self.assertEqual(ar.EXIT_OK, self.review(env)[0])
        lock = env.root / "runtime.lock"
        original = env.gh.commit_checks

        def lock_at_last_check(sha):
            if "awaiting owner review" in env.gh.body:
                lock.touch()
                env.gh.commit_checks = original
            return original(sha)

        env.gh.commit_checks = lock_at_last_check
        code, out = self.cli(env, "finalize")
        self.assertTrue(lock.exists())
        self.assertEqual(ar.EXIT_PAUSED, code, out)
        self.assertNotIn("awaiting owner review", env.gh.body)
        self.assertFalse(self.state(env).get("handoff"))
        self.assertTrue(any("handoff above is not current" in h for h in env.gh.headings()))
        lock.unlink()
        code, out = self.cli(env, "resume", "--reason", "verified release")
        self.assertEqual(ar.EXIT_OK, code, out)
        self.assertTrue(env.controller().status(remote=True)["handoff_current"])
        self.assertEqual(1, len(env.reviewer.calls))

    def test_retired_receipt_cannot_hide_an_ambiguous_body_edit(self):
        env = self.t.fixture()
        env.gh.body = "Owner's draft\n"
        env.reviewer.script = [{"decision": "ready_for_owner_review"}]
        self.assertEqual(ar.EXIT_OK, self.review(env)[0])
        lock = env.root / "runtime.lock"
        original = env.gh.edit_body

        def stored(number, body):
            original(number, body)
            env.gh.edit_body = original
            raise TimeoutError("simulated lost edit response")

        env.gh.edit_body = stored
        self.assertEqual(ar.EXIT_PAUSED, self.cli(env, "finalize")[0])
        self.assertIn("awaiting owner review", env.gh.body)
        first = env.controller().git.head()
        lock.touch()
        code, out = self.cli(env, "resume", "--reason", "inspect missing edit response")
        self.assertEqual(ar.EXIT_PAUSED, code, out)
        self.assertNotEqual(first, env.controller().git.head())
        for _ in range(2):
            self.assertEqual(ar.EXIT_OK, self.cli(env, "settle-publications")[0])
            self.assertFalse(self.state(env).get("handoff"))
            self.assertNotIn("awaiting owner review", env.gh.body)
            self.assertTrue(env.gh.body.startswith("Owner's draft\n"))
            self.assertEqual(1, sum(f"key=final-status-{ar.short(first)}-retired " in c["body"]
                                    for c in env.gh.comments_list))
        lock.unlink()
        code, out = self.cli(env, "resume", "--reason", "verified release")
        self.assertEqual(ar.EXIT_OK, code, out)
        self.assertTrue(env.controller().status(remote=True)["handoff_current"])
        self.assertIn("awaiting owner review", env.gh.body)
        self.assertEqual(1, len(env.reviewer.calls))

    def test_push_rechecks_deadline_after_remote_reads(self):
        env = self.t.fixture(push_command=None)
        old = env.gh.pr(7)["headRefOid"]
        env.commit("feature.txt", "changed\n", "pending")
        ctl = env.controller()
        deadline = dt.datetime.now(dt.timezone.utc) + dt.timedelta(seconds=4)
        ctl.state["continuation"]["deadline_utc"] = deadline.strftime("%Y-%m-%dT%H:%M:%SZ")
        ctl.save()

        def cross_deadline(argv):
            if "ls-remote" in argv:
                time.sleep(max(0, deadline.timestamp() - time.time()))
                return True

        with self.during_process_creation(cross_deadline):
            code, out = self.cli(env, "push")
        self.assertEqual(ar.EXIT_USAGE, code, out)
        self.assertIn("deadline", out["refused"])
        self.assertEqual(old, env.gh.pr(7)["headRefOid"])


class GuardedResults(unittest.TestCase):
    def setUp(self):
        self.t = r2.GateProof()
        self.t.setUp()
        self.addCleanup(self.t.doCleanups)

    def guarded_request(self, *, early=False, delivered=False, last_read=False):
        t = self.t
        env = t.fixture(all_early=early)
        t.verify(env, "quick")
        if early:
            t.verify(env, "full")
        ctl = env.controller()
        head = ctl.git.head()
        proof = t.quick
        original = proof.read_bytes()
        env.reviewer.script = [{"decision": "ready_for_owner_review" if early else r2.STAGED}]
        pr = env.gh.pr

        def interrupt(number):
            if "r01-request" in env.controller().state["publications"]:
                env.gh.pr = pr
                if last_read:
                    proof.write_bytes(b"drift")
                else:
                    ctl.request_stop(t.eid(env), "before request delivery")
            return pr(number)

        if delivered:
            def change_during_attempt():
                env.reviewer.during_run = None
                proof.write_bytes(b"drift")
            env.reviewer.script.insert(0, {"raw": "simulated invalid response"})
            env.reviewer.during_run = change_during_attempt
        else:
            env.gh.pr = interrupt
        code, out = t.review(env)
        if not delivered and not last_read:
            self.assertEqual(ar.EXIT_PAUSED, code, out)
            proof.write_bytes(b"drift")
            code, out = t.cli(env, "resume", "--reason", "inspect proof before retry")
        self.assertNotEqual(ar.EXIT_OK, code, out)
        self.assertEqual(int(delivered), len(env.reviewer.calls))
        self.assertEqual(int(delivered), sum("key=r01-request " in c["body"] for c in env.gh.comments_list))
        self.assertEqual(0, env.controller().state["rounds_completed"].get("final", 0))
        proof.write_bytes(original)
        code, out = t.cli(env, "resume", "--reason", "verified original evidence")
        self.assertEqual(ar.EXIT_OK, code, out)
        self.assertEqual(int(delivered) + 1, len(env.reviewer.calls))
        self.assertEqual(1, sum("key=r01-request " in c["body"] for c in env.gh.comments_list))
        self.assertEqual(1, env.controller().state["rounds_completed"]["final"])
        self.assertEqual(head, env.controller().git.head())

    def test_guarded_request_after_stop_requires_pinned_inputs(self):
        self.guarded_request()

    def test_guarded_request_all_early_requires_pinned_inputs(self):
        self.guarded_request(early=True)

    def pause_before_request(self, env):
        pr = env.gh.pr

        def stop_before_post(number):
            ctl = env.controller()
            if "r01-request" in ctl.state["publications"]:
                env.gh.pr = pr
                ctl.request_stop(self.t.eid(env), "pause pending review")
            return pr(number)

        env.gh.pr = stop_before_post
        self.assertEqual(ar.EXIT_PAUSED, self.t.review(env)[0])

    def lost_proof(self, *, early=False, delivered=False, uncertain=False, corrupt=False):
        t = self.t
        env = t.fixture(all_early=early)
        t.verify(env, "quick")
        if early:
            t.verify(env, "full")
        ctl = env.controller()
        head = ctl.git.head()
        evidence = ctl.gate_status(head)
        receipt = evidence["quick"][1][0]
        log = receipt.with_name(ar.read_json(receipt)["log"])
        env.reviewer.script = [{"decision": "ready_for_owner_review" if early else r2.STAGED}]

        def lose_response(comment):
            if "key=r01-request " in comment["body"]:
                env.gh.on_post = None
                raise KeyboardInterrupt

        if delivered:
            # One real attempt record with a simulated rejected response. Its retry needs intact proof.
            env.reviewer.script.insert(0, {"raw": "simulated invalid response"})
            env.reviewer.during_run = lambda: log.unlink(missing_ok=True)
            code, out = t.review(env)
            env.reviewer.during_run = None
        else:
            if uncertain:
                env.gh.on_post = lose_response
                with self.assertRaises(KeyboardInterrupt):
                    t.review(env)
            else:
                self.pause_before_request(env)
            if corrupt:
                log.write_bytes(b"truncated")
            else:
                log.unlink()
            code, out = t.cli(env, "resume", "--reason", "inspect review evidence")
        self.assertEqual(ar.EXIT_PAUSED, code, out)
        state = env.controller().state
        self.assertEqual(("develop", None, "invalidated"),
                         (state["phase"], state["active_round"], state["rounds"][0]["status"]))
        self.assertEqual(0, state["rounds_completed"].get("final", 0))
        self.assertEqual(int(delivered), len(env.reviewer.calls))
        self.assertEqual(int(delivered), len(state["rounds"][0]["attempts"]))
        self.assertEqual(ar.EXIT_USAGE, t.cli(env, "verify", "--gate", "quick")[0])
        code, out = t.cli(env, "resume", "--reason", "authorize fresh verification")
        self.assertEqual(ar.EXIT_OK, code, out)
        self.assertEqual(ar.EXIT_USAGE, t.review(env)[0])
        t.verify(env, "quick")
        fresh = env.controller().gate_status(head)
        self.assertTrue(fresh["quick"][0])
        self.assertNotIn(receipt, fresh["quick"][1])
        if early:
            self.assertEqual(evidence["full"], fresh["full"])
        self.assertEqual(head, ctl.git.head())
        self.assertEqual(t.eid(env), state["enrollment_id"])
        self.assertEqual(ar.EXIT_OK, t.review(env)[0])
        self.assertEqual(1, env.controller().state["rounds_completed"]["final"])
        self.assertEqual(int(delivered) + 1, len(env.reviewer.calls))
        code, out = t.cli(env, "finalize" if early else "qualify")
        self.assertEqual(ar.EXIT_OK, code, out)
        self.assertEqual(head, env.controller().state["handoff"]["H"])
        self.assertTrue(env.controller().status(remote=True)["handoff_current"])
        for key, expected in [("r01-request", int(delivered or uncertain)),
                              ("r01-request-withdrawn", int(delivered or uncertain)), ("r02-request", 1)]:
            self.assertEqual(expected, sum(f"key={key} " in c["body"] for c in env.gh.comments_list), key)

    def test_guarded_request_requires_intact_log(self):
        self.lost_proof(corrupt=True)

    def test_lost_proof_before_first_request(self):
        self.lost_proof()

    def test_lost_proof_with_all_early_gates(self):
        self.lost_proof(early=True)

    def test_lost_proof_between_attempts(self):
        self.lost_proof(delivered=True)

    def test_lost_proof_with_uncertain_delivery(self):
        self.lost_proof(uncertain=True)

    def damaged_receipt(self, gate, *, damage="truncate"):
        t = self.t
        env = t.fixture()
        other = "full" if gate == "quick" else "quick"
        t.verify(env, other)
        child = Path(__file__).with_name("test_pr46_crash.py")
        subprocess.run([sys.executable, "-B", str(child), "--child", str(env.root), str(env.dir),
                        env.branch, "verify-" + gate], check=True, timeout=90)
        ctl = env.controller()
        head = ctl.git.head()
        proof = ctl.gate_status(head)
        receipt = proof[gate][1][0]
        env.reviewer.script = [{"decision": "ready_for_owner_review"}]
        self.pause_before_request(env)
        rnd = env.controller().state["rounds"][0]
        self.assertEqual(["full"], rnd["gate_plan"]["deferred"])
        self.assertEqual([], rnd["qualification_due"])
        data = ar.read_json(receipt)
        if damage == "log":
            data["log"] = "invalid/path"
        elif damage == "contradiction":
            data["inconclusive"] = "output capture incomplete"
        elif damage == "inconsistent_exit":
            data["exit_code"] = 1  # conflicts with a recorded pass and has no independent failed marker
        elif damage != "truncate":
            data.pop(damage)
        damaged = b'{"gate":' if damage == "truncate" else json.dumps(data).encode()
        receipt.write_bytes(damaged)
        code, out = t.cli(env, "resume", "--reason", "check pending proof")
        self.assertEqual(ar.EXIT_PAUSED, code, out)
        record = next(data for path, data, _ in ctl.current_runs(head, gate) if path == receipt)
        self.assertEqual("unknown", ctl.receipt_kind(receipt, record, head))
        # Truncation also loses the run ID. A recycled helper or gate PID can temporarily
        # keep the unanswered marker live. Observe it without resuming or rerunning anything.
        deadline = time.monotonic() + 10
        while True:
            code, status = t.cli(env, "status")
            self.assertEqual(ar.EXIT_OK, code, status)
            gates = status["staged_validation"]["gates"]
            if gates[gate]["result"] != "running" or time.monotonic() >= deadline:
                break
            self.assertTrue(gates[gate]["evidence"].endswith(".pending"))
            time.sleep(0.2)
        self.assertEqual("evidence invalid or unknown", gates[gate]["result"])
        self.assertEqual(receipt.name, gates[gate]["evidence"])
        self.assertEqual("passed", gates[other]["result"])
        state = env.controller().state
        self.assertEqual(("PAUSED", "develop", None), (state["status"], state["phase"], state["active_round"]))
        self.assertEqual(0, state["rounds_completed"].get("final", 0))
        self.assertEqual([], env.reviewer.calls)
        self.assertFalse(any("key=r01-request " in c["body"] for c in env.gh.comments_list))
        self.assertEqual(ar.EXIT_OK, t.cli(env, "resume", "--reason", "obtain fresh evidence")[0])
        t.verify(env, gate)
        fresh = env.controller().gate_status(head)
        self.assertEqual(proof[other], fresh[other])
        self.assertTrue(fresh[gate][0])
        self.assertNotIn(receipt, fresh[gate][1])
        self.assertEqual(ar.EXIT_OK, t.review(env)[0])
        self.assertEqual(ar.EXIT_OK, t.cli(env, "finalize")[0])
        self.assertEqual(1, len(env.reviewer.calls))
        self.assertEqual(1, env.controller().state["rounds_completed"]["final"])
        self.assertEqual(head, env.controller().state["handoff"]["H"])
        self.assertTrue(env.controller().status(remote=True)["handoff_current"])
        self.assertEqual(damaged, receipt.read_bytes())

    def test_damaged_receipt_for_deferred_gate_credited_early(self):
        self.damaged_receipt("full")

    def test_damaged_receipt_for_required_early_gate(self):
        self.damaged_receipt("quick")

    def test_damaged_receipt_with_invalid_log_name(self):
        self.damaged_receipt("full", damage="log")

    def test_incomplete_outcome_lost_passed_field(self):
        self.damaged_receipt("full", damage="passed")

    def test_incomplete_outcome_lost_exit_field(self):
        self.damaged_receipt("full", damage="exit_code")

    def test_incomplete_outcome_contradicts_passing_claim(self):
        self.damaged_receipt("full", damage="contradiction")

    def test_incomplete_outcome_conflicting_exit_is_unknown(self):
        self.damaged_receipt("full", damage="inconsistent_exit")

    def test_damaged_receipt_does_not_hide_a_prior_failure(self):
        t = self.t
        env = t.make_env()
        head = t.candidate(env, 1)
        t.verify(env, "quick")
        flag = env.launch_log.parent / "fail-full"
        flag.write_text("simulate failure", encoding="utf8")
        t.verify(env, "full", expect=ar.EXIT_BLOCKED)
        flag.unlink()
        failure = env.controller().known_failures(head, ["full"])
        self.assertEqual(1, len(failure))
        t.verify(env, "full")
        damaged = env.controller().gate_status(head)["full"][1][0]
        record = ar.read_json(damaged)
        record.pop("argv")  # Keep the run ID so no outstanding marker could explain a review refusal.
        ar.atomic_write_json(damaged, record)
        code, status = t.cli(env, "status")
        self.assertEqual(ar.EXIT_OK, code, status)
        self.assertTrue(status["staged_validation"]["gates"]["full"]["result"].startswith("failed"))
        t.verify(env, "full")
        self.assertEqual(failure, env.controller().known_failures(head, ["full"]))
        code, out = t.review(env)
        self.assertEqual(ar.EXIT_USAGE, code, out)
        self.assertIn("does not erase it", out["refused"])
        self.assertEqual([], env.reviewer.calls)
        self.assertEqual([], t.handoffs(env))

    def test_guarded_request_rechecks_last_pr_read(self):
        self.guarded_request(last_read=True)

    def test_guarded_request_checks_each_attempt(self):
        self.guarded_request(delivered=True)

    def runtime_overlap(self, code):
        t = self.t
        lock = t.root / "lab.lock"
        script = t.root / "full.py"
        script.write_text("from pathlib import Path\n"
                          "lock = Path(__file__).with_name('lab.lock')\n"
                          "once = lock.with_suffix('.first')\n"
                          "if not once.exists():\n"
                          "    once.touch()\n"
                          "    lock.touch()\n"
                          f"    raise SystemExit({code})\n", encoding="utf8")
        env = t.fixture()
        head = env.controller().git.head()
        t.staged_review(env)
        result, out = t.cli(env, "qualify")
        self.assertTrue(lock.exists())
        self.assertFalse(t.handoffs(env))
        self.assertEqual(1, len(env.reviewer.calls))
        state = env.controller().state
        kind = env.controller().gate_run_state(head, "full")[0]
        self.assertEqual("failed" if code else "inconclusive", kind)
        self.assertEqual(bool(code), bool(state.get("qualification_failures")))
        lock.unlink()
        if code:
            t.verify(env, "full")
            self.assertTrue(env.controller().known_failures(head, ["full"]))
            return
        self.assertEqual(ar.EXIT_PAUSED, result, out)
        self.assertEqual(ar.EXIT_OK, t.cli(env, "resume", "--reason", "verified release")[0])
        result, out = t.cli(env, "qualify")
        self.assertEqual(ar.EXIT_OK, result, out)
        self.assertEqual(head, env.controller().state["handoff"]["H"])
        self.assertEqual(1, len(env.reviewer.calls))

    def test_runtime_overlap_with_success_is_recoverable(self):
        self.runtime_overlap(0)

    def test_runtime_overlap_keeps_a_real_failure(self):
        self.runtime_overlap(1)

    def test_changed_or_missing_input_refuses_verify_cleanly(self):
        t = self.t
        env = t.fixture()
        t.quick.write_text("raise SystemExit(1)", encoding="utf8")
        for missing in (False, True):
            if missing:
                t.quick.unlink()
            code, out = t.cli(env, "verify", "--gate", "quick")
            self.assertEqual(ar.EXIT_USAGE, code, out)
            self.assertIn("policy", out["refused"])
            self.assertEqual([], list((env.dir / "evidence").glob("gate-*")))


class DirectOrigins(ConvergenceFixture, unittest.TestCase):
    def test_second_requirement_binding_is_not_a_fresh_verdict_origin(self):
        env = self.make_env(plan_extra={"acceptance_ids": ["A1", "A2"]})
        submission, ledger = env.root / "report.json", env.root / "ledger.json"
        head = env.controller().git.head()
        args = ["check-review", "--build-context", "--repo", str(env.work), "--base", "master", "--head", head,
                "--dispatch-report", str(submission), "--acceptance-id", "A1", "--acceptance-id", "A2"]

        def admit(n, dispositions, evidence):
            ar.atomic_write_json(submission, report(env, "final", dispositions, evidence_delta=evidence))
            more = []
            if n > 1:
                ar.atomic_write_json(ledger, self.state(env)["findings"])
                more = ["--previous-head", head, "--ledger", str(ledger)]
            code, ctx = run_cli(env, args + ["--round", str(n)] + more)
            self.assertEqual(ar.EXIT_OK, code, ctx)
            path = env.root / f"direct-{n}.json"
            ar.atomic_write_json(path, ctx)
            args.extend(["--prior-context", str(path)])
            return ctx, path

        admit(1, [], [])
        self.first_round(env)
        proof = item("contract", "A1", "restart behavior", ["R1-F1"])
        second = finding("R2-F1", origin="earlier_omission", reference="A2")
        responses = [rebutted("R1-F1")]
        ctx, _ = admit(2, responses, [proof])
        self.assertEqual(["contract:A1"], ctx["new_evidence"])
        env.reviewer.script = [{"decision": "changes_required", "findings": [second],
                                "assessments": [("R1-F1", "rebuttal_accepted")]}]
        self.assertEqual(ar.EXIT_OK, self.review(env, responses, evidence_delta=[proof])[0])
        ctx, path = admit(3, [rebutted("R2-F1")], [dict(proof, finding_ids=["R2-F1"])])
        self.assertEqual([], ctx["new_evidence"])
        verdict = review_result(dict(ctx["request"], H=head), "changes_required", [second],
                                [("R2-F1", "rebuttal_rejected")])
        result = env.root / "result.json"
        check = ["check-review", "--context", str(path), "--result", str(result)]
        ar.atomic_write_json(result, verdict)
        code, out = run_cli(env, check)
        self.assertEqual(ar.EXIT_OK, code, out)
        verdict["findings"].append(finding("R3-F1", origin="new_evidence", reference="A2, evidence:contract:A1"))
        ar.atomic_write_json(result, verdict)
        code, out = run_cli(env, check)
        self.assertEqual(ar.EXIT_BLOCKED, code, out)
        self.assertTrue(any("not new evidence" in reason for reason in out["reasons"]), out)
