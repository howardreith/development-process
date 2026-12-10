"""The parallel test runner's own contract: a gate built on it must never pass a failed run, and an interrupted or
failing run must end everything it started, keep its evidence and let the original cause propagate."""
import contextlib
import io
import os
import re
import shutil
import signal
import subprocess
import sys
import tempfile
import threading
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

    def runner_root(self):
        """An owned temporary root, with a space in its path, for everything the runner creates; removed as a whole
        after the test (never from paths parsed out of the runner's output)."""
        parent = Path(tempfile.mkdtemp(prefix="agent-review-runner-root-"))
        self.addCleanup(shutil.rmtree, parent, True)
        root = parent / "review data"
        root.mkdir()
        return root

    @staticmethod
    def reported(pattern, out):
        """A path the runner reported, read to the end of its line (paths may contain spaces)."""
        match = re.search(pattern + r"(.+)$", out, re.M)
        return Path(match.group(1).strip()) if match else None

    def interrupted(self, folder, failure, when, workers=1, stream=None, root=None):
        """Run main() under an owned temporary root and raise `failure` from its scheduling loop once when() holds;
        returns (output, exception)."""
        root = root or self.runner_root()
        real_sleep, raised = time.sleep, []

        def sleep(seconds):  # one interruption: shutdown's own waits then run normally
            if not raised and when():
                raised.append(True)
                raise failure
            real_sleep(seconds)
        out = stream or io.StringIO()
        clock = types.SimpleNamespace(monotonic=time.monotonic, sleep=sleep)
        with mock.patch.object(run_tests, "time", clock), mock.patch.object(tempfile, "tempdir", str(root)), \
                contextlib.redirect_stdout(out), self.assertRaises(type(failure)) as caught:
            run_tests.main(["--start-dir", str(folder), "--workers", str(workers)])
        text = getattr(out, "getvalue", lambda: "")()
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
        self.assertRegex(out, r"===== unfinished batch 0 \(worker \d+ ended\) =====")
        self.assertIn("slow test started", out)  # its log tail
        kept = self.reported(r"unfinished logs kept in ", out) / "batch-0.log"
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
        self.assertRegex(out, r"unfinished batch 0 \(worker \d+ ended\)")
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
                mock.patch.object(tempfile, "tempdir", str(self.runner_root())), \
                contextlib.redirect_stdout(io.StringIO()) as stream, self.assertRaises(OSError) as caught:
            run_tests.main(["--start-dir", str(folder), "--workers", "1"])
        out = stream.getvalue()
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
        kept = self.reported(r"temporary folder kept[^:]*: ", out)
        self.assertIsNotNone(kept, out)
        self.assertIn("slow test started", (kept / "0.log").read_text(encoding="utf-8"))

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
            _, outcomes = real_stop(owned, deadline)  # the workers really end; the confirmation is what fails here
            return False, outcomes
        with mock.patch.object(run_tests.Owned, "stop_all", unconfirmed):
            out, _ = self.interrupted(folder, KeyboardInterrupt(), self.started(folder, 0))
        self.assertIn("shutdown NOT confirmed", out)
        kept = self.reported(r"temporary folder kept[^:]*: ", out)
        self.assertIsNotNone(kept, out)
        self.assertIn("slow test started", (kept / "0.log").read_text(encoding="utf-8"))

    def test_a_failed_log_copy_falls_back_to_the_readable_original(self):
        """Copying an unfinished log fails: its tail is read from the original, which stays readable at the reported
        location because the temporary folder is then kept."""
        folder = self.suite_dir(SLOW)
        with mock.patch.object(run_tests.shutil, "copyfile", side_effect=OSError("simulated: copy refused")):
            out, exc = self.interrupted(folder, KeyboardInterrupt(), self.started(folder, 0))
        self.assertIn("could not be copied", " ".join(getattr(exc, "__notes__", [])))
        source = re.search(r"--- log tail \((.+0\.log)\) ---$", out, re.M)
        self.assertIsNotNone(source, out)
        self.assertIn("slow test started", out)
        self.assertIn("slow test started", Path(source.group(1)).read_text(encoding="utf-8"))
        self.assertIn("temporary folder kept", out)


    # ---- round 2 findings ----

    def test_paths_with_spaces_never_redirect_cleanup(self):
        """The runner's folders live under a root whose path contains a space, beside a sentinel at its prefix: the
        reported logs are found from the full paths and the sentinel survives the cleanup of those paths."""
        parent = Path(tempfile.mkdtemp(prefix="agent-review-runner-space-"))
        self.addCleanup(shutil.rmtree, parent, True)
        sentinel, root = parent / "review", parent / "review data"
        sentinel.mkdir()
        root.mkdir()
        folder = self.suite_dir(SLOW)
        with mock.patch.object(run_tests.shutil, "copyfile", side_effect=OSError("simulated: copy refused")):
            out, _ = self.interrupted(folder, KeyboardInterrupt(), self.started(folder, 0), root=root)
        kept = self.reported(r"temporary folder kept[^:]*: ", out)
        self.assertIn(" ", str(kept))
        self.assertIn("slow test started", (kept / "0.log").read_text(encoding="utf-8"))
        shutil.rmtree(kept)  # what a cleanup of the reported path removes
        self.assertTrue(sentinel.is_dir())

    def test_the_callers_other_children_are_untouched(self):
        """main() runs in a process that has its own live child and an exited child whose status it has not
        collected: the live child keeps running, the exited child's status stays the caller's, and the runner's own
        processes stop. The caller's child-subreaper setting is restored."""
        live = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(60)"])
        self.addCleanup(lambda: (live.kill(), live.wait()))
        exited = subprocess.Popen([sys.executable, "-c", "import sys; sys.exit(7)"])
        if hasattr(os, "waitid") and os.name != "nt":  # exited, and its status not yet collected
            os.waitid(os.P_PID, exited.pid, os.WEXITED | os.WNOWAIT)
        else:
            time.sleep(2)
        before = run_tests.subreaper()
        folder = self.suite_dir(ORPHAN)
        interrupt = KeyboardInterrupt()

        def exited_then_interrupted(entry):
            raise interrupt
        with mock.patch.object(run_tests, "collect", exited_then_interrupted):
            self.interrupted(folder, interrupt, lambda: False)
        self.assert_nothing_continues(folder, 0)
        self.assertIsNone(live.poll())
        self.assertEqual(7, exited.wait(timeout=10))
        self.assertEqual(before, run_tests.subreaper())

    @unittest.skipIf(os.name == "nt", "POSIX ownership")
    def test_without_trustworthy_ownership_shutdown_is_never_confirmed(self):
        """Without a child subreaper, an orphan of an exited worker may have left the runner's view; with process
        enumeration unavailable, nothing can be confirmed: both report NOT confirmed and keep the evidence."""
        for patch in (mock.patch.object(run_tests, "subreaper", return_value=None),
                      mock.patch.object(run_tests, "PS_ARGV", [sys.executable, "-c", "import sys; sys.exit(3)"])):
            folder = self.suite_dir(ORPHAN)
            interrupt = KeyboardInterrupt()

            def exited_then_interrupted(entry):
                raise interrupt
            with patch, mock.patch.object(run_tests, "collect", exited_then_interrupted):
                out, _ = self.interrupted(folder, interrupt, lambda: False)
            self.assertIn("shutdown NOT confirmed", out)
            kept = self.reported(r"temporary folder kept[^:]*: ", out)
            self.assertIsNotNone(kept, out)
            self.assertTrue((kept / "0.log").exists())
            time.sleep(4.5)  # a detached child may finish its work: what matters is that it is never called ended

    @unittest.skipUnless(os.name == "nt", "Windows job objects")
    def test_an_interrupt_between_creation_and_job_assignment_is_held(self):
        """Ctrl-C arrives after a real worker is created suspended and before it joins the job: it is held back
        until the worker is owned, then shutdown ends it (its handle exits), its log can be removed, and the
        interrupt propagates."""
        folder = self.suite_dir(SLOW)
        created, real = [], subprocess.Popen

        def creating(*args, **kwargs):
            proc = real(*args, **kwargs)
            created.append(proc)
            signal.raise_signal(signal.SIGINT)  # between creation and job assignment
            return proc
        out = io.StringIO()
        with mock.patch.object(run_tests.subprocess, "Popen", creating), \
                mock.patch.object(tempfile, "tempdir", str(self.runner_root())), contextlib.redirect_stdout(out), \
                self.assertRaises(KeyboardInterrupt):
            run_tests.main(["--start-dir", str(folder), "--workers", "1"])
        self.assertIsNotNone(created[0].poll())
        self.assertIn("shutdown confirmed", out.getvalue())
        self.assertNotIn("temporary folder kept", out.getvalue())  # the log was removable
        self.assert_nothing_continues(folder, 0)

    def test_a_stalled_first_diagnostic_never_delays_termination(self):
        """The output stream stalls on the first diagnostic while a real slow worker runs: the worker is still ended,
        and the original exception propagates."""
        folder = self.suite_dir(SLOW)
        release = threading.Event()
        self.addCleanup(release.set)

        class Stalling(io.StringIO):
            def write(self, text):
                if "INTERRUPTED" in text:
                    release.wait(30)
                return super().write(text)
        began = time.monotonic()
        with mock.patch.object(run_tests, "SAY_WAIT_S", 1):
            _, exc = self.interrupted(folder, KeyboardInterrupt(), self.started(folder, 0), stream=Stalling())
        self.assertLess(time.monotonic() - began, 20)
        self.assert_nothing_continues(folder, 0)

    def test_a_tail_rendering_failure_keeps_the_cause_and_the_log(self):
        """Rendering an unfinished log's tail fails: the original exception propagates with the failure noted, and
        the log stays kept at its reported location."""
        folder = self.suite_dir(SLOW)
        with mock.patch.object(run_tests, "render_tail", side_effect=MemoryError("simulated")):
            out, exc = self.interrupted(folder, KeyboardInterrupt(), self.started(folder, 0))
        self.assertIn("could not be rendered", " ".join(getattr(exc, "__notes__", [])))
        kept = self.reported(r"unfinished logs kept in ", out)
        self.assertIn("slow test started", (kept / "batch-0.log").read_text(encoding="utf-8"))

    def test_an_interrupted_final_shutdown_still_ends_left_processes(self):
        """The suite completes, but a test left a child running; the first final shutdown attempt is interrupted
        before it signals anything: the second attempt ends the child and the same interrupt propagates."""
        folder = self.suite_dir(ORPHAN)
        real_stop, interrupt, calls = run_tests.Owned.stop_all, KeyboardInterrupt(), []

        def interrupted_once(owned, deadline):
            calls.append(deadline)
            if len(calls) == 1:
                raise interrupt
            return real_stop(owned, deadline)
        out = io.StringIO()
        with mock.patch.object(run_tests.Owned, "stop_all", interrupted_once), \
                mock.patch.object(tempfile, "tempdir", str(self.runner_root())), contextlib.redirect_stdout(out), \
                self.assertRaises(KeyboardInterrupt) as caught:
            run_tests.main(["--start-dir", str(folder), "--workers", "1"])
        self.assertIs(interrupt, caught.exception)
        self.assertEqual(2, len(calls))
        self.assertEqual(calls[0], calls[1])  # one deadline for both attempts
        self.assert_nothing_continues(folder, 0)

    @unittest.skipIf(os.name == "nt", "POSIX process enumeration")
    def test_process_enumeration_honours_the_shutdown_deadline(self):
        """The process listing stalls with an abbreviated deadline: shutdown returns within the bound, reports NOT
        confirmed, and the original exception propagates."""
        folder = self.suite_dir(SLOW)
        stalled = [sys.executable, "-c", "import time; time.sleep(30)"]
        began = time.monotonic()
        with mock.patch.object(run_tests, "PS_ARGV", stalled), mock.patch.object(run_tests, "STOP_WAIT_S", 1):
            out, _ = self.interrupted(folder, KeyboardInterrupt(), self.started(folder, 0))
        self.assertLess(time.monotonic() - began, 1 + 1 + 10)  # start-up listing, shutdown, launch
        self.assertIn("shutdown NOT confirmed", out)

    def test_each_batch_reports_its_own_worker_outcome(self):
        """Two batches, one worker confirmed ended and one not: each outcome is printed with its own PID, tests and
        log, and the run-wide result is NOT confirmed."""
        folder = self.suite_dir(SLOW, SLOW)
        real_wait, seen = run_tests.Owned.wait_worker, []

        def mixed(owned, proc, deadline):
            ended = real_wait(owned, proc, deadline)
            seen.append(proc.pid)
            return ended and len(seen) == 1
        with mock.patch.object(run_tests, "BATCH", 1), mock.patch.object(run_tests.Owned, "wait_worker", mixed):
            out, _ = self.interrupted(folder, KeyboardInterrupt(), self.started(folder, 0, 1), workers=2)
        self.assertIn("shutdown NOT confirmed", out)
        self.assertEqual(2, len(seen))
        blocks = {int(m.group(1)): m.group(0) for m in re.finditer(
            r"===== unfinished batch (\d) \(worker (\d+) (ended|NOT confirmed ended)\) =====\n  (\S+)", out)}
        self.assertEqual({0, 1}, set(blocks))
        for index, block in blocks.items():
            pid = int(re.search(r"worker (\d+)", block).group(1))
            self.assertEqual("ended" if pid == seen[0] else "NOT confirmed ended",
                             re.search(r"worker \d+ (ended|NOT confirmed ended)", block).group(1))
            self.assertIn(f"test_sample_{index}_", block)


if __name__ == "__main__":
    unittest.main()
