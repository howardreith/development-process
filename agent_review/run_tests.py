#!/usr/bin/env python3
"""Run the agent_review unit tests in parallel worker processes.

Every test isolates itself (its own temporary root and AGENT_REVIEW_HOME / AGENT_REVIEW_HOST_DIR, set in the
process environment), so separate processes can run tests side by side. The tests are discovered as
unittest would discover them, split into small batches, and each batch runs in a fresh `python -m unittest`
style worker; a finished worker takes the next batch. The exit code is 0 only if every test passed (skips
allowed). Each worker's verbose output is kept and printed for any batch that did not pass.

The runner owns every process it starts and everything those start. On Windows each worker joins a kill-on-close job
object before its first instruction; on Linux the runner is a child subreaper, so an orphaned descendant (one whose
worker exited, or one in a session of its own) comes back to it. If the run is interrupted (Ctrl-C, or a CI cancellation
that delivers one) or the runner itself fails, it first names the unfinished batches, then ends every process it owns
within a bounded wait and confirms none is left, closes every worker log, and only then preserves each unfinished
batch's log and tail. The temporary folder is removed only when that shutdown is confirmed and the evidence is kept;
otherwise it is left in place and named. The original interruption or failure always propagates.

    python agent_review/run_tests.py                 # all tests, one worker per CPU (at most 8)
    python agent_review/run_tests.py --workers 1     # sequential, like `python -m unittest discover`
    python agent_review/run_tests.py -k cancel       # only tests whose id contains "cancel"

It deliberately does not import the controller it tests: a defect there can never break the runner's own cleanup.
"""
from __future__ import annotations

import argparse
import contextlib
import json
import os
import shutil
import signal
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
BATCH = 6  # tests per worker run: small enough to balance, large enough to amortize the import
STOP_WAIT_S = 30  # the longest an interrupted run waits for everything it owns to be confirmed gone
CREATE_SUSPENDED = 0x00000004


def discover(start, pattern, keywords):
    suite = unittest.defaultTestLoader.discover(str(start), pattern=pattern, top_level_dir=str(start))
    ids = []

    def walk(item):
        if isinstance(item, unittest.TestSuite):
            for child in item:
                walk(child)
        else:
            ids.append(item.id())
    walk(suite)
    problems = [i for i in ids if i.startswith("unittest.loader._FailedTest")]
    if problems:
        raise SystemExit(f"test discovery failed: {problems}")
    return [i for i in ids if not keywords or any(k in i for k in keywords)]


def worker(ids_file, result_file, start):
    """Run the listed tests in this process and write the counts as JSON."""
    sys.path.insert(0, str(start))
    names = Path(ids_file).read_text(encoding="utf-8").split()
    suite = unittest.defaultTestLoader.loadTestsFromNames(names)
    result = unittest.TextTestRunner(stream=sys.stderr, verbosity=2).run(suite)
    Path(result_file).write_text(json.dumps({
        "run": result.testsRun, "failures": len(result.failures), "errors": len(result.errors),
        "skipped": len(result.skipped), "expected_failures": len(result.expectedFailures),
        "unexpected_successes": len(result.unexpectedSuccesses)}), encoding="utf-8")
    return 0 if result.wasSuccessful() else 1


def note(exc, text):
    """Attach a diagnostic to the exception that is propagating; never raises."""
    with contextlib.suppress(Exception):
        exc.add_note(text)


def say(text, exc=None):
    """Print a diagnostic; a failing output stream is noted on the propagating exception instead of replacing it."""
    try:
        print(text, flush=True)
    except Exception as failure:  # noqa: BLE001 - diagnostics must never replace the initiating exception
        if exc is not None:
            note(exc, f"runner diagnostic could not be printed ({failure!r}): {text[:2000]}")


class WindowsJob:
    """A kill-on-close Windows job object holding every process the runner starts (and all they start)."""

    def __init__(self):
        import ctypes
        from ctypes import wintypes
        self._ctypes = ctypes
        k32 = self._k32 = ctypes.WinDLL("kernel32", use_last_error=True)
        k32.CreateJobObjectW.restype = wintypes.HANDLE
        k32.CreateJobObjectW.argtypes = (wintypes.LPVOID, wintypes.LPCWSTR)
        k32.AssignProcessToJobObject.argtypes = (wintypes.HANDLE, wintypes.HANDLE)
        k32.TerminateJobObject.argtypes = (wintypes.HANDLE, wintypes.UINT)
        k32.CloseHandle.argtypes = (wintypes.HANDLE,)
        k32.SetInformationJobObject.argtypes = (wintypes.HANDLE, ctypes.c_int, wintypes.LPVOID, wintypes.DWORD)
        k32.QueryInformationJobObject.argtypes = (wintypes.HANDLE, ctypes.c_int, wintypes.LPVOID, wintypes.DWORD,
                                                  wintypes.LPVOID)
        self.handle = k32.CreateJobObjectW(None, None)
        if not self.handle:
            raise ctypes.WinError(ctypes.get_last_error())
        info = (ctypes.c_uint64 * 18)()  # JOBOBJECT_EXTENDED_LIMIT_INFORMATION (144 bytes); LimitFlags at offset 16
        ctypes.cast(ctypes.addressof(info) + 16, ctypes.POINTER(wintypes.DWORD))[0] = 0x00002000  # KILL_ON_JOB_CLOSE
        if not k32.SetInformationJobObject(self.handle, 9, ctypes.byref(info), ctypes.sizeof(info)):
            error = ctypes.get_last_error()
            self.close()
            raise ctypes.WinError(error)
        ntdll = ctypes.WinDLL("ntdll")
        ntdll.NtResumeProcess.argtypes = (wintypes.HANDLE,)
        ntdll.NtResumeProcess.restype = ctypes.c_long
        self._resume = ntdll.NtResumeProcess

    def adopt(self, proc):
        """Put a process created suspended into the job, then let it run."""
        handle = int(proc._handle)
        if not self._k32.AssignProcessToJobObject(self.handle, handle):
            raise self._ctypes.WinError(self._ctypes.get_last_error())
        status = self._resume(handle)
        if status != 0:
            raise OSError(f"worker could not be resumed (NTSTATUS {status & 0xFFFFFFFF:#010x})")

    def active_processes(self):
        info = (self._ctypes.c_uint32 * 12)()  # JOBOBJECT_BASIC_ACCOUNTING_INFORMATION: ActiveProcesses at 40
        if not self.handle or not self._k32.QueryInformationJobObject(self.handle, 1, self._ctypes.byref(info),
                                                                      self._ctypes.sizeof(info), None):
            return None
        return int(info[10])

    def terminate(self):
        if self.handle and not self._k32.TerminateJobObject(self.handle, 1):
            raise self._ctypes.WinError(self._ctypes.get_last_error())

    def close(self):
        handle, self.handle = self.handle, None
        if handle:
            self._k32.CloseHandle(handle)


def become_subreaper():
    """Linux: orphaned descendants are re-parented to this process (so none can leave the runner's tree)."""
    if not sys.platform.startswith("linux"):
        return False
    try:
        import ctypes
        libc = ctypes.CDLL(None, use_errno=True)
        return libc.prctl(36, 1, 0, 0, 0) == 0  # PR_SET_CHILD_SUBREAPER
    except (OSError, AttributeError):
        return False


def live_descendants(root):
    """PIDs of live (non-zombie) descendants of `root` (POSIX), or None when the process table cannot be read."""
    try:
        lister = subprocess.Popen(["ps", "-A", "-o", "pid=,ppid=,stat="], stdout=subprocess.PIPE,
                                  stderr=subprocess.DEVNULL, text=True)
    except OSError:
        return None
    try:
        output, _ = lister.communicate(timeout=30)
    except subprocess.TimeoutExpired:
        lister.kill()
        lister.communicate()
        return None
    if lister.returncode != 0:
        return None
    children, alive = {}, set()
    for line in output.splitlines():
        parts = line.split()
        if len(parts) >= 3 and parts[0].isdigit() and parts[1].isdigit():
            children.setdefault(int(parts[1]), []).append(int(parts[0]))
            if not parts[2].startswith("Z"):
                alive.add(int(parts[0]))
    found, todo = set(), [root]
    while todo:
        for child in children.get(todo.pop(), []):
            if child not in found:
                found.add(child)
                todo.append(child)
    return sorted((found & alive) - {lister.pid})  # the listing itself is not a leftover


class Owned:
    """Every process the runner starts, and everything those start."""

    def __init__(self):
        self.job = WindowsJob() if os.name == "nt" else None
        self.subreaper = become_subreaper()
        self.procs = []

    def launch(self, entry, argv, **kwargs):
        """Start a batch's worker, recorded on its entry and owned the moment it exists."""
        if self.job is None:  # POSIX: each worker leads its own session
            proc = entry["proc"] = subprocess.Popen(argv, start_new_session=True, **kwargs)
            self.procs.append(proc)
            return proc
        proc = entry["proc"] = subprocess.Popen(argv, creationflags=CREATE_SUSPENDED |
                                                subprocess.CREATE_NEW_PROCESS_GROUP, **kwargs)
        self.procs.append(proc)  # owned before it can run
        try:
            self.job.adopt(proc)
        except BaseException:
            with contextlib.suppress(OSError):
                proc.kill()  # suspended since creation: it never ran
            raise
        return proc

    def stop_all(self, deadline):
        """End everything owned and confirm, by the deadline, that nothing is left; then reap the workers."""
        if self.job is not None:
            with contextlib.suppress(OSError):
                self.job.terminate()
            confirmed = False
            while True:
                if self.job.active_processes() == 0:
                    confirmed = True
                    break
                if time.monotonic() >= deadline:
                    break
                time.sleep(0.05)
        else:
            confirmed = self._stop_posix(deadline)
        for proc in self.procs:
            try:
                proc.wait(timeout=max(0.0, deadline - time.monotonic()))
            except subprocess.TimeoutExpired:
                confirmed = False
        return confirmed

    def _stop_posix(self, deadline):
        me = os.getpid()
        while True:
            for proc in self.procs:  # sessions of unreaped workers only: a reaped worker's ID may be reused
                if proc.returncode is None:
                    with contextlib.suppress(OSError):
                        os.killpg(proc.pid, signal.SIGKILL)
            remaining = live_descendants(me)
            if remaining is not None:
                for pid in remaining:  # nested sessions, and orphans re-parented to this subreaper
                    with contextlib.suppress(OSError):
                        os.kill(pid, signal.SIGKILL)
            with contextlib.suppress(ChildProcessError):  # reap re-parented orphans (the workers are waited below)
                while True:
                    pid, _ = os.waitpid(-1, os.WNOHANG)
                    if pid == 0:
                        break
            if remaining == [] and (self.subreaper or not sys.platform.startswith("linux")):
                return True
            if time.monotonic() >= deadline:
                return False
            time.sleep(0.05)

    def close(self):
        if self.job is not None:
            self.job.close()


def stop_running(owned, entries, started, exc):
    """Interruption or runner failure. Name the unfinished batches first; end everything owned (independently of any
    diagnostic); close every log; then keep each unfinished batch's log. Returns whether the temporary folder may be
    removed: shutdown confirmed and every unfinished log kept."""
    unfinished = [e for e in entries if not e["done"]]
    reason = type(exc).__name__
    say(f"\nINTERRUPTED after {time.monotonic() - started:.1f}s ({reason}): {len(unfinished)} batch(es) unfinished: "
        + "; ".join(f"batch {e['index']} [{', '.join(e['batch'])}]" for e in unfinished), exc)
    try:
        confirmed = owned.stop_all(time.monotonic() + STOP_WAIT_S)
    except BaseException as failure:  # noqa: BLE001 - shutdown problems are noted; the original cause propagates
        confirmed = False
        note(exc, f"runner shutdown failed: {failure!r}")
    for entry in entries:
        if entry["log"] is not None:
            with contextlib.suppress(OSError):
                entry["log"].close()
            entry["log"] = None
    kept_all, kept = True, None
    try:
        kept = Path(tempfile.mkdtemp(prefix="agent-review-tests-unfinished-"))
    except Exception as failure:  # noqa: BLE001
        kept_all = False
        note(exc, f"unfinished-batch evidence folder could not be created ({failure!r})")
    lines = [f"shutdown {'confirmed: nothing the runner started is left' if confirmed else 'NOT confirmed'}"
             + (f"; unfinished logs kept in {kept}" if kept else "")]
    for entry in unfinished:
        proc = entry["proc"]
        state = "never launched" if proc is None else f"worker {proc.pid}"
        source, location = Path(entry["log_file"]), None
        if kept is not None:
            try:
                location = kept / f"batch-{entry['index']}.log"
                shutil.copyfile(source, location)
            except Exception as failure:  # noqa: BLE001 - fall back to the readable original, which is then kept
                kept_all, location = False, None
                note(exc, f"batch {entry['index']} log could not be copied ({failure!r})")
        try:
            text = Path(location or source).read_text(encoding="utf-8", errors="replace")
        except Exception as failure:  # noqa: BLE001
            text = f"(log unreadable: {failure!r})"
        tail = "\n".join(text.splitlines()[-40:])
        lines.append(f"\n===== unfinished batch {entry['index']} ({state}) =====\n"
                     + "\n".join(f"  {test}" for test in entry["batch"])
                     + f"\n--- log tail ({location or source}) ---\n{tail}")
    say("\n".join(lines), exc)
    return confirmed and kept_all


def register(entries, entry):
    """Record a batch the runner now owns (its files, log handle and, once launched, its worker)."""
    entries.append(entry)


def collect(entry):
    """A finished worker: close its log (still owned until closed), then read its counts."""
    entry["log"].close()  # still owned (and closed again harmlessly) if interrupted here
    entry["log"] = None
    try:
        return json.loads(Path(entry["result_file"]).read_text(encoding="utf-8"))
    except (OSError, ValueError):  # the worker died before reporting: every test in it is an error
        return {"run": len(entry["batch"]), "errors": len(entry["batch"])}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--workers", type=int, default=min(os.cpu_count() or 1, 8))
    parser.add_argument("--pattern", default="test_*.py")
    parser.add_argument("-k", dest="keywords", action="append", default=[], help="substring of test ids to run")
    parser.add_argument("--worker", nargs=3, metavar=("IDS", "RESULT", "START"), help=argparse.SUPPRESS)
    parser.add_argument("--start-dir", default=str(HERE), help=argparse.SUPPRESS)  # for the runner's own tests
    args = parser.parse_args(argv)
    if args.worker:
        return worker(*args.worker)
    started = time.monotonic()
    start_dir = Path(args.start_dir).resolve()
    ids = discover(start_dir, args.pattern, args.keywords)
    batches = [ids[i:i + BATCH] for i in range(0, len(ids), BATCH)]
    total = {"run": 0, "failures": 0, "errors": 0, "skipped": 0, "expected_failures": 0, "unexpected_successes": 0}
    failed_logs, pending, entries = [], list(enumerate(batches)), []
    print(f"{len(ids)} tests in {len(batches)} batches, {max(1, args.workers)} workers", flush=True)
    tmp = Path(tempfile.mkdtemp(prefix="agent-review-tests-"))
    owned = Owned()

    def start(index, batch):
        ids_file, result_file, log_file = (tmp / f"{index}.{suffix}" for suffix in ("ids", "json", "log"))
        entry = {"index": index, "batch": batch, "proc": None, "log": None, "log_file": str(log_file),
                 "result_file": str(result_file), "done": False}
        register(entries, entry)  # owned before anything is created for it
        ids_file.write_text("\n".join(batch), encoding="utf-8")
        entry["log"] = open(log_file, "w", encoding="utf-8")
        owned.launch(entry, [sys.executable, str(Path(__file__).resolve()), "--worker", str(ids_file),
                                      str(result_file), str(start_dir)], stdout=entry["log"],
                                     stderr=subprocess.STDOUT, cwd=str(start_dir.parent))

    try:
        while pending or any(not e["done"] for e in entries):
            while pending and sum(not e["done"] for e in entries) < max(1, args.workers):
                start(*pending.pop(0))
            time.sleep(0.2)
            for entry in [e for e in entries if not e["done"] and e["proc"].poll() is not None]:
                counts = collect(entry)
                entry["done"] = True
                for key in total:
                    total[key] += counts.get(key, 0)
                if entry["proc"].returncode != 0:
                    failed_logs.append((entry["index"], Path(entry["log_file"]).read_text(encoding="utf-8",
                                                                                            errors="replace")))
                done = sum(e["done"] for e in entries)
                print(f"[{done}/{len(batches)}] batch {entry['index']}: "
                      f"{'ok' if entry['proc'].returncode == 0 else 'FAILED'}", flush=True)
    except BaseException as exc:  # Ctrl-C, a CI cancellation or a runner failure: the workers first, then cleanup
        safe = stop_running(owned, entries, started, exc)
        owned.close()
        if safe:
            try:
                shutil.rmtree(tmp)
            except OSError as failure:
                note(exc, f"temporary folder {tmp} could not be removed ({failure!r})")
        else:
            say(f"temporary folder kept (shutdown or evidence not confirmed): {tmp}", exc)
        raise
    # every worker has exited; anything a test left running is ended before the logs are removed
    clean = owned.stop_all(time.monotonic() + STOP_WAIT_S)
    owned.close()
    for index, text in sorted(failed_logs):
        print(f"\n===== batch {index} output =====\n{text}", flush=True)
    if clean:
        shutil.rmtree(tmp)
    else:
        print(f"processes left by the tests could not be confirmed ended; temporary folder kept: {tmp}", flush=True)
    elapsed = time.monotonic() - started
    print("-" * 70)
    print(f"Ran {total['run']} tests in {elapsed:.3f}s ({max(1, args.workers)} workers)")
    print()
    if not ids:  # like unittest: selecting nothing is not a pass
        print("NO TESTS RAN")
        return 5
    bad = total["failures"] + total["errors"] + total["unexpected_successes"]
    failed_workers = len(failed_logs)  # a worker that exited non-zero fails the run whatever it reported
    extras = ", ".join(f"{k}={total[k]}" for k in ("failures", "errors", "skipped", "expected_failures",
                                                     "unexpected_successes") if total[k])
    if failed_workers:
        extras = ", ".join(x for x in (extras, f"failed_workers={failed_workers}") if x)
    failed = bool(bad or failed_workers or total["run"] != len(ids))
    print(("FAILED" if failed else "OK") + (f" ({extras})" if extras else ""))
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
