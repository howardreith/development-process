"""The parallel test runner's own exit-code contract: a gate built on it must never pass a failed run."""
import contextlib
import io
import re
import shutil
import tempfile
import time
import types
import unittest
from pathlib import Path

from unittest import mock

import run_tests

PASSING = """import unittest


class Passing(unittest.TestCase):
    def test_passes(self):
        self.assertTrue(True)
"""

# A worker that records its passing test and then dies while shutting down (exit status 7). Only the worker started
# for this sample folder registers the failing exit: discovery also imports the module in the calling process.
DIES_AT_EXIT = PASSING.replace(
    "import unittest\n",
    "import atexit, os, sys, unittest\n"
    "if os.path.dirname(os.path.abspath(__file__)) in sys.argv:\n"
    "    atexit.register(os._exit, 7)\n", 1)

# A test that is still running when the runner is interrupted: it announces itself, then would keep working for 3 s.
SLOW = """import pathlib, time, unittest
HERE = pathlib.Path(__file__).resolve().parent


class Slow(unittest.TestCase):
    def test_slow(self):
        print("slow test started", flush=True)
        (HERE / "started").write_text("x")
        time.sleep(3)
        (HERE / "late").write_text("the worker kept running after the runner stopped")
"""


class RunnerExitCodeTests(unittest.TestCase):
    def suite_dir(self, source):
        folder = Path(tempfile.mkdtemp(prefix="agent-review-runner-"))
        self.addCleanup(shutil.rmtree, folder, True)
        (folder / f"test_sample_{folder.name[-8:].replace('-', '_')}.py").write_text(source, encoding="utf-8")
        return folder

    def run_main(self, *argv):
        with contextlib.redirect_stdout(io.StringIO()) as out:
            code = run_tests.main(list(argv))
        return code, out.getvalue()

    def test_a_passing_suite_exits_zero(self):
        code, out = self.run_main("--start-dir", str(self.suite_dir(PASSING)), "--workers", "1")
        self.assertEqual(0, code, out)
        self.assertEqual("OK", out.rstrip().splitlines()[-1])

    def test_a_worker_that_fails_after_reporting_its_tests_fails_the_run(self):
        code, out = self.run_main("--start-dir", str(self.suite_dir(DIES_AT_EXIT)), "--workers", "1")
        self.assertEqual(1, code, out)
        self.assertEqual("FAILED (failed_workers=1)", out.rstrip().splitlines()[-1])

    def interrupted_run(self, failure):
        """Run the runner through its entry point and raise `failure` from its scheduling loop once the slow test is
        running; returns the runner's output and the sample folder."""
        folder = self.suite_dir(SLOW)
        real_sleep = time.sleep

        def sleep(seconds):
            if (folder / "started").exists():
                raise failure
            real_sleep(seconds)
        out = io.StringIO()
        clock = types.SimpleNamespace(monotonic=time.monotonic, sleep=sleep)
        with mock.patch.object(run_tests, "time", clock), contextlib.redirect_stdout(out), \
                self.assertRaises(type(failure)):
            run_tests.main(["--start-dir", str(folder), "--workers", "1"])
        kept = re.search(r"their logs are kept in (.+)$", out.getvalue(), re.M)
        if kept:
            self.addCleanup(shutil.rmtree, kept.group(1).strip(), True)
        return out.getvalue(), folder, kept

    def assert_stopped_cleanly(self, failure):
        out, folder, kept = self.interrupted_run(failure)
        # the original exception propagated: temporary-file removal did not fail on an open or busy worker log
        time.sleep(4.5)  # past the moment the worker's test would have written its marker
        self.assertFalse((folder / "late").exists(), out)
        self.assertIn(f"INTERRUPTED after", out)
        self.assertIn(f"({type(failure).__name__}): 1 batch(es) unfinished", out)
        self.assertIn("===== unfinished batch 0 (worker", out)
        self.assertRegex(out, r"\(worker \d+ ended\) =====")  # confirmed ended, not merely signalled
        self.assertIn(".Slow.test_slow", out)  # the test that was still running
        self.assertIn("slow test started", out)  # its log tail
        self.assertIsNotNone(kept, out)
        log = Path(kept.group(1).strip()) / "batch-0.log"
        self.assertIn("slow test started", log.read_text(encoding="utf-8"))  # kept after the temporary folder is gone

    def test_an_interrupted_run_ends_its_workers_and_keeps_their_logs(self):
        self.assert_stopped_cleanly(KeyboardInterrupt())

    def test_a_runner_failure_ends_its_workers_and_keeps_their_logs(self):
        self.assert_stopped_cleanly(RuntimeError("simulated runner failure"))

    def test_a_selection_matching_no_tests_is_not_a_pass(self):
        code, out = self.run_main("--start-dir", str(self.suite_dir(PASSING)), "-k", "no-such-test")
        self.assertEqual(5, code, out)
        self.assertIn("NO TESTS RAN", out)


if __name__ == "__main__":
    unittest.main()
