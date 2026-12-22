"""PR 46 external R3. Real gates, Git, locks and archives. Simulated GitHub and model responses."""
import subprocess
import sys
import threading
import time
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_pr46_r2 as r2
from test_continuation import ar


class GateHistory(unittest.TestCase):
    def exit_during_restoration(self, code):
        t = r2.GateProof()
        t.setUp()
        self.addCleanup(t.doCleanups)
        lock = t.root / "lab.lock"
        # The first process crosses the three-second deadline under a real lock.
        # Let it exit before releasing the protected restoration.
        (t.root / "full.py").write_text(
            "from pathlib import Path\nimport time\n"
            "p = Path(__file__).with_suffix('.first')\n"
            "if not p.exists():\n"
            "    p.touch()\n"
            "    p.with_name('lab.lock').touch()\n"
            "    time.sleep(3.5)\n"
            f"    raise SystemExit({code})\n", encoding="utf8")
        t.gates["full"]["timeout_minutes"] = 0.05
        env = t.fixture()
        head = env.controller().git.head()
        t.verify(env, "quick")

        def release():
            deadline = time.monotonic() + 30
            while not lock.exists() and time.monotonic() < deadline:
                time.sleep(0.05)
            if lock.exists():
                time.sleep(4.5)
                lock.unlink()

        holder = threading.Thread(target=release)
        holder.start()
        try:
            child = Path(__file__).with_name("test_pr46_crash.py")
            subprocess.run([sys.executable, "-B", str(child), "--child", str(env.root), str(env.dir),
                            env.branch, "fail-full"], check=True, timeout=90)
        finally:
            holder.join()
        receipt, = (env.dir / "evidence").glob("gate-full-*.json")
        data = ar.read_json(receipt)
        self.assertEqual((None, code), (data["exit_code"], data["observed_exit"]))
        ctl = env.controller()
        self.assertEqual("failed" if code else "inconclusive", ctl.receipt_kind(receipt, data, head))
        receipt.unlink()
        t.verify(env, "full")
        self.assertEqual(bool(code), bool(env.controller().known_failures(head, ["full"])))
        if code:
            self.assertEqual(ar.EXIT_USAGE, t.review(env)[0])
            self.assertEqual([], env.reviewer.calls)
            t.candidate(env, 2)
            t.verify(env, "quick")
            t.verify(env, "full")
        env.reviewer.script = [{"decision": "ready_for_owner_review"}]
        self.assertEqual(ar.EXIT_OK, t.review(env)[0])
        self.assertEqual(ar.EXIT_OK, t.cli(env, "finalize")[0])
        self.assertTrue(env.controller().status(remote=True)["handoff_current"])

    def test_exit_during_restoration_failure_survives_receipt_loss(self):
        self.exit_during_restoration(1)

    def test_exit_during_restoration_zero_still_needs_verification(self):
        self.exit_during_restoration(0)

    def exercise(self, *, guarded, truncate, fail=True):
        t = r2.GateProof()
        t.setUp()
        self.addCleanup(t.doCleanups)
        if guarded:
            if fail:
                (t.root / "full.py").write_text(
                    "from pathlib import Path\n"
                    "p = Path(__file__).with_suffix('.first')\n"
                    "if not p.exists():\n"
                    "    p.touch()\n"
                    "    raise SystemExit(1)\n", encoding="utf8")
            env = t.fixture()
        else:
            env = t.make_env()
            flag = env.launch_log.parent / "fail-full"
            if fail:
                flag.touch()
        head = env.controller().git.head()
        t.verify(env, "quick")
        child = Path(__file__).with_name("test_pr46_crash.py")
        subprocess.run([sys.executable, "-B", str(child), "--child", str(env.root), str(env.dir),
                        env.branch, "fail-full" if fail else "verify-full"], check=True, timeout=90)
        if fail and not guarded:
            flag.unlink()
        receipt, = (env.dir / "evidence").glob("gate-full-*.json")
        outcome = ar.read_json(receipt)
        self.assertEqual(int(fail), outcome["exit_code"])
        if fail:
            self.assertEqual(ar.EXIT_USAGE, t.review(env)[0])
            self.assertFalse(env.reviewer.calls)
        if truncate:
            receipt.write_bytes(b'{"schema":')
        else:
            receipt.unlink()
        self.assertTrue(receipt.with_name(outcome["log"]).is_file())
        t.verify(env, "full")
        self.assertEqual(head, env.controller().git.head())
        code, status = t.cli(env, "status")
        self.assertEqual(ar.EXIT_OK, code, status)
        result = status["staged_validation"]["gates"]["full"]["result"]
        if fail:
            self.assertTrue(result.startswith("failed"), result)
            code, out = t.review(env)
            self.assertEqual(ar.EXIT_USAGE, code, out)
            self.assertIn("already failed", out["refused"])
            self.assertEqual([], env.reviewer.calls)
            self.assertEqual([], t.handoffs(env))
            # The failure belongs only to the original candidate.
            new = t.candidate(env, 2)
            self.assertNotEqual(head, new)
            self.assertTrue(env.controller().known_failures(head, ["full"]))
            self.assertFalse(env.controller().known_failures(new, ["full"]))
            t.verify(env, "quick")
            t.verify(env, "full")
        else:
            self.assertEqual("passed", result)
        env.reviewer.script = [{"decision": "ready_for_owner_review"}]
        self.assertEqual(ar.EXIT_OK, t.review(env)[0])
        self.assertEqual(ar.EXIT_OK, t.cli(env, "finalize")[0])
        self.assertTrue(env.controller().status(remote=True)["handoff_current"])
        self.assertEqual(1, len(env.reviewer.calls))

    def test_lost_failed_receipt_on_guarded_gate(self):
        self.exercise(guarded=True, truncate=False)

    def test_truncated_failed_receipt_on_guarded_gate(self):
        self.exercise(guarded=True, truncate=True)

    def test_lost_failed_receipt_on_standard_staged_gate(self):
        self.exercise(guarded=False, truncate=False)

    def test_truncated_failed_receipt_on_standard_staged_gate(self):
        self.exercise(guarded=False, truncate=True)

    def test_lost_success_is_recoverable(self):
        self.exercise(guarded=True, truncate=False, fail=False)


class HandoffFixture:
    staged = True

    def fixture(self):
        t = r2.GateProof()
        t.setUp()
        self.addCleanup(t.doCleanups)
        env = t.fixture() if self.staged else t.make_env(staged=False)
        if self.staged:
            t.staged_review(env)
        else:
            t.verify(env, "quick")
            t.verify(env, "full")
            env.reviewer.script = [{"decision": "ready_for_owner_review"}]
            self.assertEqual(ar.EXIT_OK, t.review(env)[0])
        head = env.controller().git.head()
        env.gh.body = "Owner's draft"
        return t, env, head

    def direct_retry(self, delivered, *, producer=False, outage=False, activate=False):
        t, env, head = self.fixture()
        post, comments = env.gh.post_comment, env.gh.comments
        log = env.controller().gate_status(head)["quick"][1][0].with_suffix(".log")
        pending = []

        def defer(number, path):
            if " key=final-status-" in Path(path).read_text(encoding="utf8").splitlines()[0]:
                pending.append((number, path))
                raise KeyboardInterrupt  # neither an acknowledgement nor a visible comment
            return post(number, path)

        def unavailable(number):
            raise OSError("simulated outage while checking receipt delivery")

        env.gh.post_comment = defer
        with self.assertRaises(KeyboardInterrupt):
            t.cli(env, "qualify" if self.staged else "finalize")
        env.gh.post_comment = post
        self.assertEqual(1, len(pending))
        self.assertEqual("finalize", env.controller().state["phase"])
        owner = env.gh.body = "Keep this owner edit\n" + env.gh.body
        if producer:
            t.quick.write_text("print('different input')", encoding="utf8")
        else:
            log.unlink()
        if outage:
            env.gh.comments = unavailable
        command = "qualify" if producer else "finalize"
        code, out = t.cli(env, command)  # directly retry before settlement
        env.gh.comments = comments
        self.assertNotEqual(ar.EXIT_OK, code, out)
        ctl = env.controller()
        self.assertIsNone(ctl.state["ready_review"])
        self.assertEqual("develop", ctl.state["phase"])
        self.assertEqual(head, ctl.state["superseded_ready"][-1]["H"])
        self.assertFalse(t.handoffs(env))
        self.assertFalse(any("handoff above is not current" in h for h in env.gh.headings()))
        self.assertEqual(owner, env.gh.body)
        if activate:
            prompt = env.wf / "prompts" / "reviewer.md"
            prompt.write_bytes(prompt.read_bytes() + b"\nReviewed new rules (fixture).\n")
            old = ctl.state["workflow"]["fingerprint"]
            code, result = t.cli(env, "activate")
            self.assertEqual((ar.EXIT_PAUSED, "committed_settlement_failed"), (code, result["result"]), result)
            self.assertIn("remains uncertain", result["error"])
            self.assertNotEqual(old, result["workflow_fingerprint"])
            self.assertIsNone(env.controller().state["ready_review"])
            self.assertEqual(owner, env.gh.body)
        code, out = t.cli(env, "settle-publications")
        self.assertEqual(ar.EXIT_PAUSED, code, out)
        self.assertTrue(out["unresolved"])
        self.assertFalse(any("handoff above is not current" in h for h in env.gh.headings()))
        if delivered:
            post(*pending.pop())  # only now does the original request reach the simulated PR
        else:
            code, out = t.cli(env, "settle-publications", "--confirm-absent")
            self.assertEqual(ar.EXIT_OK, code, out)
            self.assertTrue(out["cleared_absent"])
        for _ in range(2):
            code, out = t.cli(env, "settle-publications")
            self.assertEqual(ar.EXIT_OK, code, out)
            self.assertEqual([], out["pending_publications"])
            self.assertEqual(owner, env.gh.body)
            receipts = t.handoffs(env)
            corrections = [c for c in env.gh.comments_list if "handoff above is not current" in c["body"]]
            self.assertEqual((int(delivered), int(delivered)), (len(receipts), len(corrections)))
            if delivered:
                self.assertLess(receipts[0]["id"], corrections[0]["id"])
            self.assertFalse(env.controller().state.get("handoff"))
            self.assertEqual(1, len(env.reviewer.calls))


class FinalRead(HandoffFixture, unittest.TestCase):
    def interrupted_comment(self, fault):
        t, env, head = self.fixture()
        post = env.gh.post_comment
        checks = env.gh.commit_checks
        log = env.controller().gate_status(head)["quick"][1][0].with_suffix(".log")
        delivered = fault != "absent"
        stop = fault != "proof"

        def after_ack(sha):
            env.gh.commit_checks = checks
            raise KeyboardInterrupt

        def interrupt(number, path):
            if " key=final-status-" not in Path(path).read_text(encoding="utf8").splitlines()[0]:
                return post(number, path)
            env.gh.post_comment = post
            if delivered:
                response = post(number, path)
                if fault == "ack":
                    env.gh.commit_checks = after_ack
                    return response
            raise KeyboardInterrupt

        env.gh.post_comment = interrupt
        with self.assertRaises(KeyboardInterrupt):
            t.cli(env, "qualify" if self.staged else "finalize")
        self.assertIs(env.gh.post_comment, post)
        self.assertEqual(int(delivered), len(t.handoffs(env)))
        self.assertEqual("Owner's draft", env.gh.body)
        if stop:
            env.controller().request_stop(t.eid(env), "STOP after interrupted receipt")
        else:
            log.unlink()
        env.gh.body = "Preserve owner edits\n" + env.gh.body
        if not delivered:
            code, out = t.cli(env, "settle-publications")
            self.assertEqual(ar.EXIT_PAUSED, code, out)
            self.assertTrue(out["unresolved"])
            self.assertFalse(any("correction" in h for h in env.gh.headings()))
            self.assertEqual(ar.EXIT_OK, t.cli(env, "settle-publications", "--confirm-absent")[0])
        for _ in range(2):
            code, out = t.cli(env, "settle-publications")
            self.assertEqual(ar.EXIT_OK, code, out)
            self.assertEqual(int(delivered), sum("handoff above is not current" in h for h in env.gh.headings()))
            self.assertEqual("Preserve owner edits\nOwner's draft", env.gh.body)
            ctl = env.controller()
            self.assertFalse(ctl.state.get("handoff"))
            self.assertFalse(ctl.state.get("public_ops"))
            self.assertFalse(any(k.startswith("final-status-") and ar.VERDICT_KEY_RE.fullmatch(k)
                                 and p["state"] == "posted" for k, p in ctl.state["publications"].items()))
            self.assertEqual(stop, (env.dir / "STOP").is_file())
        code, out = t.cli(env, "resume", "--reason", "owner checked interruption")
        if stop:
            self.assertEqual(ar.EXIT_OK, code, out)
            self.assertTrue(env.controller().status(remote=True)["handoff_current"])
            self.assertEqual(int(delivered) + 1, len(t.handoffs(env)))
        else:
            self.assertEqual(ar.EXIT_PAUSED, code, out)
            self.assertEqual("develop", env.controller().state["phase"])
        self.assertEqual(1, len(env.reviewer.calls))

    def test_interrupted_comment_then_stop(self):
        self.interrupted_comment("stop")

    def test_interrupted_comment_then_proof_loss(self):
        self.interrupted_comment("proof")

    def test_interrupted_comment_after_ack(self):
        self.interrupted_comment("ack")

    def test_interrupted_comment_never_stored(self):
        self.interrupted_comment("absent")

    def test_direct_retry_late_receipt(self):
        self.direct_retry(True)

    def test_direct_retry_confirmed_absence(self):
        self.direct_retry(False)

    def test_direct_retry_listing_unavailable(self):
        self.direct_retry(True, outage=True)

    def test_direct_retry_activation_then_delivery(self):
        self.direct_retry(True, activate=True)

    def test_direct_retry_activation_then_absence(self):
        self.direct_retry(False, activate=True)

    def test_direct_retry_after_stored_edit(self):
        self.stored_edit_retry(partial=False)

    def test_proof_loss_after_partial_settlement(self):
        self.stored_edit_retry(partial=True)

    def test_resume_after_partial_settlement_and_proof_loss(self):
        self.stored_edit_retry(partial=True, resume=True)

    def stored_edit_retry(self, *, partial, resume=False):
        t, env, head = self.fixture()
        edit = env.gh.edit_body

        def stored(number, path):
            edit(number, path)
            if resume:
                raise TimeoutError("simulated timeout after storage")
            raise KeyboardInterrupt

        def unavailable(number, path):
            raise OSError("simulated description outage")

        env.gh.edit_body = stored
        if resume:
            self.assertEqual(ar.EXIT_PAUSED, t.cli(env, "qualify" if self.staged else "finalize")[0])
        else:
            with self.assertRaises(KeyboardInterrupt):
                t.cli(env, "qualify" if self.staged else "finalize")
        self.assertIn("awaiting owner review", env.gh.body)
        env.gh.body = "Keep owner changes\n" + env.gh.body
        env.gh.edit_body = unavailable
        if partial:
            code, out = t.cli(env, "settle-publications")
            self.assertEqual((ar.EXIT_PAUSED, "incomplete"), (code, out["result"]))
            state = env.controller().state
            self.assertEqual(["pr_body"], [op["op"] for op in state["public_ops"]])
            self.assertEqual(1, sum("handoff above is not current" in h for h in env.gh.headings()))
            self.assertIn("awaiting owner review", env.gh.body)
            self.assertEqual(head, state["ready_review"]["H"])
        log = env.controller().gate_status(head)["quick"][1][0].with_suffix(".log")
        original = log.read_bytes()
        log.unlink()
        retry = ("resume", "--reason", "owner retries publication") if resume else ("finalize",)
        self.assertNotEqual(ar.EXIT_OK, t.cli(env, *retry)[0])
        state = env.controller().state
        self.assertIsNone(state["ready_review"])
        self.assertIsNone(state.get("qualification"))
        self.assertIsNone(state.get("provisional_review"))
        self.assertEqual("develop", state["phase"])
        self.assertEqual(head, state["superseded_ready"][-1]["H"])
        self.assertEqual(["pr_body"], [op["op"] for op in state["public_ops"]])
        self.assertEqual(["superseded"], [p["state"] for k, p in state["publications"].items()
                                           if k.startswith("final-status-") and ar.VERDICT_KEY_RE.fullmatch(k)])
        if partial:
            log.write_bytes(original)  # evidence returning cannot revive the withdrawn review
        env.gh.edit_body = edit
        for _ in range(2):
            self.assertEqual(ar.EXIT_OK, t.cli(env, "settle-publications")[0])
            self.assertTrue(env.gh.body.startswith("Keep owner changes\nOwner's draft"))
            self.assertNotIn("awaiting owner review", env.gh.body)
            self.assertEqual(1, sum("handoff above is not current" in h for h in env.gh.headings()))
            self.assertFalse(env.controller().state.get("public_ops"))
        if partial:
            self.assertEqual(ar.EXIT_OK, t.cli(env, "resume", "--reason", "check revalidation route")[0])
            self.assertEqual("develop", env.controller().state["phase"])
            self.assertIsNone(env.controller().state["ready_review"])
            self.assertFalse(env.controller().state.get("handoff"))
        self.assertEqual(1, len(env.reviewer.calls))

    def lost_edit(self, stop):
        t, env, head = self.fixture()
        edit = env.gh.edit_body
        log = env.controller().gate_status(head)["quick"][1][0].with_suffix(".log")

        def stored(number, path):
            env.gh.edit_body = edit
            edit(number, path)
            if stop:
                env.controller().request_stop(t.eid(env), "STOP before edit acknowledgement")
            else:
                log.unlink()
            raise TimeoutError("simulated lost edit acknowledgement")

        env.gh.edit_body = stored
        self.assertEqual(ar.EXIT_PAUSED, t.cli(env, "qualify" if self.staged else "finalize")[0])
        self.assertIn("awaiting owner review", env.gh.body)
        env.gh.body = "Preserve this owner edit\n" + env.gh.body
        for _ in range(2):
            self.assertEqual(ar.EXIT_OK, t.cli(env, "settle-publications")[0])
            self.assertTrue(env.gh.body.startswith("Preserve this owner edit\nOwner's draft"))
            self.assertNotIn("awaiting owner review", env.gh.body)
            self.assertEqual(1, sum("handoff above is not current" in h for h in env.gh.headings()))
            self.assertFalse(env.controller().state.get("handoff"))
        self.assertEqual(stop, (env.dir / "STOP").exists())
        code, out = t.cli(env, "resume", "--reason", "owner checked the interruption")
        if stop:
            self.assertEqual(ar.EXIT_OK, code, out)
            self.assertTrue(env.controller().status(remote=True)["handoff_current"])
        else:
            self.assertEqual(ar.EXIT_PAUSED, code, out)
            self.assertEqual("develop", env.controller().state["phase"])
            self.assertNotIn("awaiting owner review", env.gh.body)
        self.assertEqual(1, len(env.reviewer.calls))

    def test_lost_edit_response_and_stop(self):
        self.lost_edit(True)

    def test_lost_edit_response_and_lost_proof(self):
        self.lost_edit(False)

    def exercise(self, fault, interrupt=False):
        t, env, head = self.fixture()
        checks = env.gh.commit_checks
        edit = env.gh.edit_body
        observed = []

        def interrupt_correction(number, path):
            env.gh.edit_body = edit
            raise KeyboardInterrupt

        def last_read(sha):
            if "awaiting owner review" in env.gh.body:
                env.gh.commit_checks = checks
                observed.append(sha)
                ctl = env.controller()
                if fault == "stop":
                    ctl.request_stop(t.eid(env), "owner STOP at final read")
                else:
                    receipt = ctl.gate_status(head)["full" if fault == "alter" else "quick"][1][0]
                    log = receipt.with_name(ar.read_json(receipt)["log"])
                    if fault == "alter":
                        log.write_bytes(b"damaged after publication")
                    else:
                        log.unlink()
                if interrupt:
                    env.gh.edit_body = interrupt_correction
            return checks(sha)

        env.gh.commit_checks = last_read
        command = "qualify" if self.staged else "finalize"
        if interrupt:
            with self.assertRaises(KeyboardInterrupt):
                t.cli(env, command)
            self.assertTrue(env.controller().state["public_ops"])
        else:
            code, out = t.cli(env, command)
            self.assertNotEqual(ar.EXIT_OK, code, out)
        self.assertEqual([head], observed)
        self.assertFalse(env.controller().state.get("handoff"))
        for _ in range(2):
            self.assertEqual(ar.EXIT_OK, t.cli(env, "settle-publications")[0])
            self.assertNotIn("awaiting owner review", env.gh.body)
            self.assertIn("Owner's draft", env.gh.body)
            self.assertEqual(1, sum("handoff above is not current" in h for h in env.gh.headings()))
        self.assertEqual(1, len(env.reviewer.calls))
        if fault == "stop":
            self.assertTrue((env.dir / "STOP").is_file())
            self.assertEqual("finalize", env.controller().state["phase"])
            proof = env.controller().gate_status(head)
            code, out = t.cli(env, "resume", "--reason", "owner acknowledged STOP")
            self.assertEqual(ar.EXIT_OK, code, out)
            self.assertFalse((env.dir / "STOP").exists())
            self.assertEqual(proof, env.controller().gate_status(head))
            self.assertEqual(1, len(env.reviewer.calls))
            self.assertTrue(env.controller().status(remote=True)["handoff_current"])
            pubs = env.controller().state["publications"]
            self.assertEqual(1, sum(k.startswith("final-status-") and ar.VERDICT_KEY_RE.fullmatch(k) is not None
                                    and p["state"] == "posted" for k, p in pubs.items()))
        else:
            self.assertIsNone(env.controller().state.get("ready_review"))
            self.assertEqual("develop", env.controller().state["phase"])

    def test_early_log_lost(self):
        self.exercise("remove")

    def test_full_log_altered(self):
        self.exercise("alter")

    def test_interrupted_correction_after_loss(self):
        self.exercise("remove", interrupt=True)

    def test_stop_after_edit(self):
        self.exercise("stop")

    def test_interrupted_correction_after_stop(self):
        self.exercise("stop", interrupt=True)


class GuardedDirectRetry(HandoffFixture, unittest.TestCase):
    def test_direct_retry_producer_changed_late_receipt(self):
        self.direct_retry(True, producer=True)

    def test_direct_retry_producer_changed_absence(self):
        self.direct_retry(False, producer=True)


class OrdinaryFinalRead(FinalRead):
    staged = False

    def test_first_hosted_read_loses_ordinary_proof(self):
        t, env, head = self.fixture()
        checks = env.gh.commit_checks
        log = env.controller().gate_status(head)["quick"][1][0].with_suffix(".log")

        def first_read(sha):
            env.gh.commit_checks = checks
            log.unlink()
            return checks(sha)

        env.gh.commit_checks = first_read
        code, out = t.cli(env, "finalize")
        self.assertEqual(ar.EXIT_PAUSED, code, out)
        self.assertFalse(log.exists())
        ctl = env.controller()
        archive = ctl.git.head()
        self.assertNotEqual(head, archive)
        self.assertEqual("develop", ctl.state["phase"])
        self.assertEqual(1, ctl.state["rounds_completed"]["final"])
        self.assertFalse(t.handoffs(env))
        self.assertEqual(ar.EXIT_OK, t.cli(env, "resume", "--reason", "verify current candidate")[0])
        for gate in ("quick", "full"):
            t.verify(env, gate)
        env.reviewer.script = [{"decision": "ready_for_owner_review"}]
        self.assertEqual(ar.EXIT_OK, t.review(env)[0])
        self.assertEqual(ar.EXIT_OK, t.cli(env, "finalize")[0])
        self.assertEqual(archive, env.controller().state["handoff"]["H"])
        self.assertEqual(2, len(env.reviewer.calls))
        self.assertTrue(env.controller().status(remote=True)["handoff_current"])
        self.assertFalse(log.exists())
