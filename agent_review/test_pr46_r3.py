"""PR 46 external R3. Real gates, Git, locks and archives. Simulated GitHub and model responses."""
import subprocess
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_pr46_r2 as r2
from test_continuation import ar


class GateHistory(unittest.TestCase):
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


class FinalRead(unittest.TestCase):
    staged = True

    def exercise(self, fault, interrupt=False):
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


class OrdinaryFinalRead(FinalRead):
    staged = False
