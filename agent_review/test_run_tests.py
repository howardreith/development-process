"""The parallel test runner's own contract: a gate built on it must never pass a failed run, and an interrupted or
failing run must end everything it started, keep its evidence and let the original cause propagate."""
import contextlib
import io
import os
import re
import shutil
import subprocess
import sys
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

# A test still running when the runner stops: it announces itself, then would keep working for 3 s.
SLOW = """import pathlib, time, unittest
HERE = pathlib.Path(__file__).resolve().parent


class Slow(unittest.TestCase):
    def test_slow(self):
        print("slow test started", flush=True)
        (HERE / "started-NAME").write_text("x")
        time.sleep(3)
        (HERE / "late-NAME").write_text("the worker kept running after the runner stopped")
"""

# A test that leaves a child behind (holding the worker's log as its output) and returns: its worker exits at once.
ORPHAN = """import pathlib, subprocess, sys, unittest
HERE = pathlib.Path(__file__).resolve().parent
CHILD = "import pathlib, sys, time; time.sleep(3); pathlib.Path(sys.argv[1]).write_text('child kept running')"


class Orphan(unittest.TestCase):
    def test_leaves_a_child(self):
        subprocess.Popen([sys.executable, "-c", CHILD, str(HERE / "late-NAME")])
        (HERE / "started-NAME").write_text("x")
"""

# A test whose child runs in a session (POSIX) or process group (Windows) of its own, while the test keeps running.
NESTED = """import os, pathlib, subprocess, sys, time, unittest
HERE = pathlib.Path(__file__).resolve().parent
CHILD = "import pathlib, sys, time; time.sleep(3); pathlib.Path(sys.argv[1]).write_text('nested child kept running')"


class Nested(unittest.TestCase):
    def test_starts_a_nested_session(self):
        own = {"creationflags": subprocess.CREATE_NEW_PROCESS_GROUP} if os.name == "nt" else {"start_new_session": True}
        subprocess.Popen([sys.executable, "-c", CHILD, str(HERE / "late-NAME")], **own)
        (HERE / "started-NAME").write_text("x")
        time.sleep(30)
"""


class RunnerExitCodeTests(unittest.TestCase):
    def suite_dir(self, *sources):
        folder = Path(tempfile.mkdtemp(prefix="agent-review-runner-"))
        self.addCleanup(shutil.rmtree, folder, True)
        for n, source in enumerate(sources):
            (folder / f"test_sample_{n}_{folder.name[-8:].replace('-', '_')}.py").write_text(
                source.replace("NAME", str(n)), encoding="utf-8")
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

    # ---- interruption and runner failure, through the runner's own entry point with real workers ----

    def interrupted(self, folder, failure, when, workers=1, stream=None):
        """Run main() and raise `failure` from its scheduling loop once when() holds; returns (output, exception).
        Any folder the runner reports as kept is removed after the test."""
        real_sleep, raised = time.sleep, []

        def sleep(seconds):  # one interruption: shutdown's own waits then run normally
            if not raised and when():
                raised.append(True)
                raise failure
            real_sleep(seconds)
        out = stream or io.StringIO()
        clock = types.SimpleNamespace(monotonic=time.monotonic, sleep=sleep)
        with mock.patch.object(run_tests, "time", clock), contextlib.redirect_stdout(out), \
                self.assertRaises(type(failure)) as caught:
            run_tests.main(["--start-dir", str(folder), "--workers", str(workers)])
        text = getattr(out, "getvalue", lambda: "")()
        for kept in re.findall(r"(?:logs kept in|temporary folder kept[^:]*:) (\S+)", text):
            self.addCleanup(shutil.rmtree, kept, True)
        self.assertIs(failure, caught.exception)  # the original cause, never a cleanup error
        return text, caught.exception

    @staticmethod
    def started(folder, *names):
        return lambda: all((folder / f"started-{n}").exists() for n in names)

    def assert_nothing_continues(self, folder, *names):
        time.sleep(4.5)  # past the moment any of the processes would have written its marker
        for n in names:
            self.assertFalse((folder / f"late-{n}").exists(), f"process {n} kept running")

    def assert_stopped_cleanly(self, failure):
        folder = self.suite_dir(SLOW)
        out, _ = self.interrupted(folder, failure, self.started(folder, 0))
        self.assert_nothing_continues(folder, 0)
        self.assertRegex(out, rf"INTERRUPTED after [\d.]+s \({type(failure).__name__}\): 1 batch\(es\) unfinished: "
                              r"batch 0 \[test_sample_0_\w+\.Slow\.test_slow\]")  # named before anything is stopped
        self.assertIn("shutdown confirmed: nothing the runner started is left", out)
        self.assertRegex(out, r"===== unfinished batch 0 \(worker \d+\) =====")
        self.assertIn("slow test started", out)  # its log tail
        kept = Path(re.search(r"unfinished logs kept in (\S+)", out).group(1)) / "batch-0.log"
        self.assertIn("slow test started", kept.read_text(encoding="utf-8"))  # kept after the temporary folder is gone
        self.assertNotIn("temporary folder kept", out)

    def test_an_interrupted_run_ends_its_workers_and_keeps_their_logs(self):
        self.assert_stopped_cleanly(KeyboardInterrupt())

    def test_a_runner_failure_ends_its_workers_and_keeps_their_logs(self):
        self.assert_stopped_cleanly(RuntimeError("simulated runner failure"))

    def test_a_child_left_by_an_exited_worker_is_ended(self):
        """The worker has already exited, but a child it left (holding the worker's log) is still running when the
        runner is interrupted, before it collects that worker: the child is ended too."""
        folder = self.suite_dir(ORPHAN)
        interrupt = KeyboardInterrupt()

        def exited_then_interrupted(entry):  # the worker has exited; the runner is about to collect it
            self.assertIsNotNone(entry["proc"].poll())
            self.assertTrue((folder / "started-0").exists())
            raise interrupt
        with mock.patch.object(run_tests, "collect", exited_then_interrupted):
            out, _ = self.interrupted(folder, interrupt, lambda: False)
        self.assert_nothing_continues(folder, 0)
        self.assertIn("shutdown confirmed", out)

    def test_a_descendant_in_its_own_session_is_ended(self):
        """A test starts a child in a session (POSIX) or process group (Windows) of its own: interrupting the runner
        ends it as well."""
        folder = self.suite_dir(NESTED)
        out, _ = self.interrupted(folder, KeyboardInterrupt(), self.started(folder, 0))
        self.assert_nothing_continues(folder, 0)
        self.assertIn("shutdown confirmed", out)

    def test_an_interrupt_at_worker_registration_is_contained(self):
        """The interrupt arrives the moment a real worker exists, before the runner continues: the worker is owned
        already, so it is ended, its log released, and the temporary folder removed."""
        folder = self.suite_dir(SLOW)
        real_launch, interrupt = run_tests.Owned.launch, KeyboardInterrupt()

        def launch_then_interrupt(owned, entry, argv, **kwargs):
            real_launch(owned, entry, argv, **kwargs)
            raise interrupt
        with mock.patch.object(run_tests.Owned, "launch", launch_then_interrupt):
            out, _ = self.interrupted(folder, interrupt, lambda: False)
        self.assert_nothing_continues(folder, 0)
        self.assertRegex(out, r"unfinished batch 0 \(worker \d+\)")
        self.assertIn("shutdown confirmed", out)
        self.assertNotIn("temporary folder kept", out)  # the worker's log was released before removal

    def test_an_interrupt_before_a_finished_worker_log_is_closed(self):
        """The interrupt arrives while a finished worker is collected, before its log is closed: the log is still
        owned, so it is closed and the temporary folder removed."""
        folder = self.suite_dir(PASSING)
        interrupt = KeyboardInterrupt()
        with mock.patch.object(run_tests, "collect", side_effect=interrupt):
            out, _ = self.interrupted(folder, interrupt, lambda: False)
        self.assertIn("shutdown confirmed", out)
        self.assertNotIn("temporary folder kept", out)

    def test_a_refused_launch_names_its_batch(self):
        """The operating system refuses a worker launch: the refusal propagates and the affected batch is named with
        its tests and its (empty) log."""
        folder = self.suite_dir(PASSING)
        refused = OSError("simulated: launch refused")
        with mock.patch.object(run_tests.Owned, "launch", side_effect=refused), \
                contextlib.redirect_stdout(io.StringIO()) as stream, self.assertRaises(OSError) as caught:
            run_tests.main(["--start-dir", str(folder), "--workers", "1"])
        out = stream.getvalue()
        for kept in re.findall(r"(?:logs kept in|temporary folder kept[^:]*:) (\S+)", out):
            self.addCleanup(shutil.rmtree, kept, True)
        self.assertIs(refused, caught.exception)
        self.assertRegex(out, r"batch 0 \[test_sample_0_\w+\.Passing\.test_passes\]")
        self.assertIn("===== unfinished batch 0 (never launched) =====", out)

    def test_a_failing_evidence_folder_never_stops_shutdown(self):
        """Two real workers are running and the evidence folder cannot be created: both workers are still ended, the
        original exception propagates (with the problem noted), and the originals are kept in the temporary folder."""
        folder = self.suite_dir(SLOW, SLOW)
        real_mkdtemp = tempfile.mkdtemp

        def mkdtemp(*args, **kwargs):
            if "unfinished" in str(kwargs.get("prefix", "")):
                raise OSError("simulated: evidence folder refused")
            return real_mkdtemp(*args, **kwargs)
        with mock.patch.object(run_tests, "BATCH", 1), mock.patch.object(run_tests.tempfile, "mkdtemp", mkdtemp):
            out, exc = self.interrupted(folder, KeyboardInterrupt(), self.started(folder, 0, 1), workers=2)
        self.assert_nothing_continues(folder, 0, 1)
        self.assertIn("evidence folder could not be created", " ".join(getattr(exc, "__notes__", [])))
        kept = re.search(r"temporary folder kept[^:]*: (\S+)", out)
        self.assertIsNotNone(kept, out)
        self.assertIn("slow test started", (Path(kept.group(1)) / "0.log").read_text(encoding="utf-8"))

    def test_a_failing_output_stream_preserves_the_original_exception(self):
        """The diagnostic output itself fails: the workers are ended and the original exception propagates, with the
        undelivered diagnostics noted on it."""
        folder = self.suite_dir(SLOW)

        class Broken(io.StringIO):
            def write(self, text):
                if "INTERRUPTED" in text or self.getvalue().count("\n") > 1:
                    raise OSError("simulated: output stream closed")
                return super().write(text)
        failure = RuntimeError("simulated runner failure")
        _, exc = self.interrupted(folder, failure, self.started(folder, 0), stream=Broken())
        self.assert_nothing_continues(folder, 0)
        self.assertIn("could not be printed", " ".join(getattr(exc, "__notes__", [])))

    def test_an_unconfirmed_stop_keeps_the_temporary_folder(self):
        """Shutdown cannot be confirmed: the batch says so, and the temporary folder (with the readable original log)
        is kept and named instead of being removed."""
        folder = self.suite_dir(SLOW)
        real_stop = run_tests.Owned.stop_all

        def unconfirmed(owned, deadline):
            real_stop(owned, deadline)  # the workers really end; the confirmation is what fails here
            return False
        with mock.patch.object(run_tests.Owned, "stop_all", unconfirmed):
            out, _ = self.interrupted(folder, KeyboardInterrupt(), self.started(folder, 0))
        self.assertIn("shutdown NOT confirmed", out)
        kept = re.search(r"temporary folder kept[^:]*: (\S+)", out)
        self.assertIsNotNone(kept, out)
        self.assertIn("slow test started", (Path(kept.group(1)) / "0.log").read_text(encoding="utf-8"))

    def test_a_failed_log_copy_falls_back_to_the_readable_original(self):
        """Copying an unfinished log fails: its tail is read from the original, which stays readable at the reported
        location because the temporary folder is then kept."""
        folder = self.suite_dir(SLOW)
        with mock.patch.object(run_tests.shutil, "copyfile", side_effect=OSError("simulated: copy refused")):
            out, exc = self.interrupted(folder, KeyboardInterrupt(), self.started(folder, 0))
        self.assertIn("could not be copied", " ".join(getattr(exc, "__notes__", [])))
        source = re.search(r"--- log tail \((\S+0\.log)\) ---", out)
        self.assertIsNotNone(source, out)
        self.assertIn("slow test started", out)
        self.assertIn("slow test started", Path(source.group(1)).read_text(encoding="utf-8"))
        self.assertIn("temporary folder kept", out)


if __name__ == "__main__":
    unittest.main()
