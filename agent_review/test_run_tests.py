"""The parallel test runner's own exit-code contract: a gate built on it must never pass a failed run."""
import contextlib
import io
import shutil
import tempfile
import unittest
from pathlib import Path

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

    def test_a_selection_matching_no_tests_is_not_a_pass(self):
        code, out = self.run_main("--start-dir", str(self.suite_dir(PASSING)), "-k", "no-such-test")
        self.assertEqual(5, code, out)
        self.assertIn("NO TESTS RAN", out)


if __name__ == "__main__":
    unittest.main()
