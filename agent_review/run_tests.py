#!/usr/bin/env python3
"""Run the agent_review unit tests in parallel worker processes.

Every test isolates itself (its own temporary root and AGENT_REVIEW_HOME / AGENT_REVIEW_HOST_DIR, set in the
process environment), so separate processes can run tests side by side. The tests are discovered as
unittest would discover them, split into small batches, and each batch runs in a fresh `python -m unittest`
style worker; a finished worker takes the next batch. The exit code is 0 only if every test passed (skips
allowed). Each worker's verbose output is kept and printed for any batch that did not pass.

The runner owns every process it starts and everything those start, and nothing else of its caller's. On Windows each
worker joins a kill-on-close job object before its first instruction (creation through job assignment holds Ctrl-C
back). On POSIX each worker leads its own session; on Linux the runner is also a child subreaper while it runs, so a
descendant whose worker exited, or one in a session of its own, comes back to it, and the caller's own children are
told apart because they existed before the run. If the run is interrupted (Ctrl-C, or a CI cancellation that delivers
one) or the runner itself fails, it ends everything it owns within one 30-second deadline and records each worker's
outcome; diagnostics (the unfinished batches' test IDs first, then each batch's outcome, log copy and tail) never hold
up termination and never replace the original exception. The temporary folder is removed only when shutdown is
confirmed by a trustworthy owner (the job, or the Linux subreaper with a readable process table) and the evidence is
kept; otherwise it is left in place and named.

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
import threading
import time
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
BATCH = 6  # tests per worker run: small enough to balance, large enough to amortize the import
STOP_WAIT_S = 30  # the longest an interrupted run waits for everything it owns to be confirmed gone
SAY_WAIT_S = 5  # the longest the runner waits for one diagnostic write (a stalled stream never holds it)
TAIL_BYTES = 64 * 1024  # a log tail is read from at most this many final bytes
CREATE_SUSPENDED = 0x00000004
PS_ARGV = ["ps", "-A", "-o", "pid=,ppid=,sid=,stat="]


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


def say(text, exc=None, wait_s=None):
    """Print a diagnostic from a helper thread, waiting at most wait_s (SAY_WAIT_S): a stalled or failing output
    stream never holds up the caller, and is noted on the propagating exception instead of replacing it."""
    out, failure = sys.stdout, []

    def write():
        try:
            print(text, file=out, flush=True)
        except BaseException as problem:  # noqa: BLE001 - reported below, never raised
            failure.append(problem)
    writer = threading.Thread(target=write, daemon=True)
    writer.start()
    writer.join(SAY_WAIT_S if wait_s is None else wait_s)
    if exc is not None and (writer.is_alive() or failure):
        why = "output stalled" if writer.is_alive() else repr(failure[0])
        note(exc, f"runner diagnostic could not be printed ({why}): {text[:2000]}")


@contextlib.contextmanager
def held_interrupt():
    """Hold back Ctrl-C (SIGINT) for a short critical section in the main thread, then deliver it; a failure of the
    section itself stays the cause (the held interrupt is noted on it). Elsewhere it does nothing."""
    if threading.current_thread() is not threading.main_thread():
        yield
        return
    pending = []
    previous = signal.signal(signal.SIGINT, lambda signum, frame: pending.append(signum))
    try:
        yield
    except BaseException as exc:
        signal.signal(signal.SIGINT, previous)
        if pending:
            note(exc, "an interrupt (Ctrl-C) arrived during this step and was held back")
        raise
    signal.signal(signal.SIGINT, previous)
    if pending:
        raise KeyboardInterrupt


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


def subreaper(enable=None):
    """Linux: read (enable=None) or set this process's child-subreaper flag; None when unavailable."""
    if not sys.platform.startswith("linux"):
        return None
    try:
        import ctypes
        libc = ctypes.CDLL(None, use_errno=True)
        if enable is None:
            flag = ctypes.c_int(0)
            return bool(flag.value) if libc.prctl(37, ctypes.byref(flag), 0, 0, 0) == 0 else None  # PR_GET
        return libc.prctl(36, 1 if enable else 0, 0, 0, 0) == 0  # PR_SET_CHILD_SUBREAPER
    except (OSError, AttributeError):
        return None


def process_table(deadline):
    """[(pid, ppid, sid, zombie)] read by the deadline (the listing and its shutdown included), or None."""
    try:
        lister = subprocess.Popen(PS_ARGV, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True)
    except OSError:
        return None
    try:
        output, _ = lister.communicate(timeout=max(0.0, deadline - time.monotonic()))
    except subprocess.TimeoutExpired:
        with contextlib.suppress(OSError):
            lister.kill()
        return None
    if lister.returncode != 0:
        return None
    rows = []
    for line in output.splitlines():
        parts = line.split()
        if len(parts) >= 4 and parts[0].isdigit() and parts[1].isdigit() and parts[2].isdigit():
            if int(parts[0]) != lister.pid:  # the listing itself is never an owned process
                rows.append((int(parts[0]), int(parts[1]), int(parts[2]), parts[3].startswith("Z")))
    return rows


class Owned:
    """Every process the runner starts, and everything those start, and nothing else of the caller's."""

    def __init__(self):
        self.job = WindowsJob() if os.name == "nt" else None
        self.procs = []
        self.prior_subreaper = subreaper()  # None where unavailable
        self.subreaper = self.prior_subreaper is not None and subreaper(True) is True
        # the caller's own children, which the runner never touches (Linux: told apart from re-parented orphans)
        table = process_table(time.monotonic() + STOP_WAIT_S) if os.name != "nt" else []
        self.prior_children = {pid for pid, ppid, _, _ in (table or []) if ppid == os.getpid()}

    def launch(self, entry, argv, **kwargs):
        """Start a batch's worker, recorded on its entry and owned the moment it exists."""
        if self.job is None:  # POSIX: each worker leads its own session
            proc = entry["proc"] = subprocess.Popen(argv, start_new_session=True, **kwargs)
            self.procs.append(proc)
            return proc
        with held_interrupt():  # creation through job assignment: never an unowned worker
            proc = entry["proc"] = subprocess.Popen(argv, creationflags=CREATE_SUSPENDED |
                                                    subprocess.CREATE_NEW_PROCESS_GROUP, **kwargs)
            self.procs.append(proc)
            try:
                self.job.adopt(proc)
            except BaseException:
                with contextlib.suppress(OSError):
                    proc.kill()  # suspended since creation: it never ran
                raise
        return proc

    def wait_worker(self, proc, deadline):
        """Reap one worker by the deadline (through its Popen, so its exit status stays consistent)."""
        try:
            proc.wait(timeout=max(0.0, deadline - time.monotonic()))
            return True
        except (subprocess.TimeoutExpired, OSError):
            return False

    def stop_all(self, deadline):
        """End everything owned by the deadline. Returns (confirmed, {worker pid: ended}): confirmed only from a
        trustworthy owner (the job, or the Linux subreaper with a readable process table)."""
        if self.job is not None:
            with contextlib.suppress(OSError):
                self.job.terminate()
            for proc in self.procs:
                if proc.returncode is None and proc.poll() is None:  # a worker outside the job (never adopted)
                    with contextlib.suppress(OSError):
                        proc.kill()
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
        outcomes = {proc.pid: self.wait_worker(proc, deadline) for proc in self.procs}
        return confirmed and all(outcomes.values()), outcomes

    def owned_now(self, table):
        """Processes the runner owns now, {pid: zombie}: unreaped workers and their descendants (nested sessions
        included, by parentage), and (Linux subreaper) orphans re-parented to the runner during the run, never the
        caller's own children. A reaped worker's ID is never used: it may already belong to another process."""
        me = os.getpid()
        children = {}
        for pid, ppid, _, zombie in table:
            children.setdefault(ppid, []).append(pid)
        zombie_of = {pid: zombie for pid, _, _, zombie in table}
        todo = [proc.pid for proc in self.procs if proc.returncode is None]
        if self.subreaper:
            todo += [pid for pid in children.get(me, []) if pid not in self.prior_children]
        owned = {}
        while todo:
            pid = todo.pop()
            if pid in owned or pid == me or pid not in zombie_of:
                continue
            owned[pid] = zombie_of[pid]
            todo.extend(children.get(pid, []))
        return owned

    def _stop_posix(self, deadline):
        me, workers = os.getpid(), {proc.pid for proc in self.procs}
        while True:
            for proc in self.procs:  # sessions of unreaped workers only: a reaped worker's ID may be reused
                if proc.returncode is None:
                    with contextlib.suppress(OSError):
                        os.killpg(proc.pid, signal.SIGKILL)
            table = process_table(deadline)
            owned = self.owned_now(table) if table is not None else None
            for pid, zombie in (owned or {}).items():
                if not zombie:
                    with contextlib.suppress(OSError):
                        os.kill(pid, signal.SIGKILL)
            for pid, zombie in (owned or {}).items():  # reap only owned orphans re-parented here (never -1)
                if zombie and pid not in workers and table is not None and \
                        any(row[0] == pid and row[1] == me for row in table):
                    with contextlib.suppress(ChildProcessError, OSError):
                        os.waitpid(pid, os.WNOHANG)
            if owned is not None and not any(not zombie for zombie in owned.values()):
                return self.subreaper  # without a subreaper an orphan may have left the view: never confirmed
            if time.monotonic() >= deadline:
                return False
            time.sleep(0.05)

    def close(self):
        if self.job is not None:
            self.job.close()
        if self.subreaper and self.prior_subreaper is False:
            subreaper(False)  # the caller's own setting, restored


def read_tail(path, lines=40):
    """The last lines of a log, read from at most its final TAIL_BYTES."""
    with open(path, "rb") as handle:
        handle.seek(0, os.SEEK_END)
        size = handle.tell()
        handle.seek(max(0, size - TAIL_BYTES))
        data = handle.read()
    return "\n".join(data.decode("utf-8", errors="replace").splitlines()[-lines:])


def stop_running(owned, entries, started, exc):
    """Interruption or runner failure. The unfinished batches are recorded at once and announced without holding up
    termination; everything owned is ended under one deadline (independently of any diagnostic); every log is closed;
    then each unfinished batch's outcome, log copy and tail are reported. Returns whether the temporary folder may be
    removed: shutdown confirmed and every unfinished log kept."""
    unfinished = [e for e in entries if not e["done"]]
    reason = type(exc).__name__
    announce = threading.Thread(target=say, daemon=True, args=(
        f"\nINTERRUPTED after {time.monotonic() - started:.1f}s ({reason}): {len(unfinished)} batch(es) unfinished: "
        + "; ".join(f"batch {e['index']} [{', '.join(e['batch'])}]" for e in unfinished), exc))
    announce.start()  # never waited for here: termination comes first
    deadline = time.monotonic() + STOP_WAIT_S
    confirmed, outcomes = False, {}
    for _ in range(2):  # an interrupted first attempt continues under the same deadline
        try:
            confirmed, outcomes = owned.stop_all(deadline)
            break
        except BaseException as failure:  # noqa: BLE001 - noted; the original cause propagates
            note(exc, f"runner shutdown attempt failed: {failure!r}")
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
        if proc is None:
            state = "never launched"
        else:
            state = f"worker {proc.pid} {'ended' if outcomes.get(proc.pid) else 'NOT confirmed ended'}"
        source, location = Path(entry["log_file"]), None
        if kept is not None:
            try:
                location = kept / f"batch-{entry['index']}.log"
                shutil.copyfile(source, location)
            except Exception as failure:  # noqa: BLE001 - fall back to the readable original, which is then kept
                kept_all, location = False, None
                note(exc, f"batch {entry['index']} log could not be copied ({failure!r})")
        try:
            tail = render_tail(location or source)
        except Exception as failure:  # noqa: BLE001 - the log stays where it is reported
            tail = f"(log tail unavailable: {failure!r})"
            kept_all = kept_all and location is not None
            note(exc, f"batch {entry['index']} log tail could not be rendered ({failure!r})")
        lines.append(f"\n===== unfinished batch {entry['index']} ({state}) =====\n"
                     + "\n".join(f"  {test}" for test in entry["batch"])
                     + f"\n--- log tail ({location or source}) ---\n{tail}")
    say("\n".join(lines), exc)
    return confirmed and kept_all


def render_tail(path):
    return read_tail(path)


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


def finish(owned, tmp):
    """Normal completion: end anything the tests left running (an interrupted first attempt continues under the same
    deadline), release the owner, and remove the temporary folder only when that is confirmed."""
    deadline = time.monotonic() + STOP_WAIT_S
    clean = False
    try:
        clean = owned.stop_all(deadline)[0]
    except BaseException as failure:
        with contextlib.suppress(BaseException):
            owned.stop_all(deadline)
        owned.close()
        note(failure, f"final shutdown was interrupted; temporary folder kept: {tmp}")
        raise
    owned.close()
    return clean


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
    clean = finish(owned, tmp)  # every worker has exited; anything a test left running is ended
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
