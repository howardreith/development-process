#!/usr/bin/env python3
"""Run the agent_review unit tests in parallel worker processes.

Every test isolates itself (its own temporary root and AGENT_REVIEW_HOME / AGENT_REVIEW_HOST_DIR, set in the
process environment), so separate processes can run tests side by side. The tests are discovered as
unittest would discover them, split into small batches, and each batch runs in a fresh `python -m unittest`
style worker; a finished worker takes the next batch. The exit code is 0 only if every test passed (skips
allowed). Each worker's verbose output is kept and printed for any batch that did not pass.

If the run is interrupted (Ctrl-C, or a CI cancellation that delivers one) or the runner itself fails, every running
worker is ended first (its own session or process tree, within a bounded wait) and its log is closed. Each unfinished
batch's test IDs and log are then printed, and the logs are copied to a separate folder, before the temporary files are
removed. The output names the batches that were still running, so a suite that ran past a deadline is told apart from
one that stopped.

    python agent_review/run_tests.py                 # all tests, one worker per CPU (at most 8)
    python agent_review/run_tests.py --workers 1     # sequential, like `python -m unittest discover`
    python agent_review/run_tests.py -k cancel       # only tests whose id contains "cancel"
"""
from __future__ import annotations

import argparse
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
STOP_WAIT_S = 30  # the longest the runner waits on any one step of ending an interrupted worker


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


def end_worker(proc, wait_s=STOP_WAIT_S):
    """End a worker and the processes it started, never waiting longer than wait_s on any step; returns whether the
    worker is confirmed ended. POSIX: the session the worker leads. Windows: `taskkill /T` with a timeout, then the
    worker itself."""
    if proc.poll() is None:
        if os.name == "nt":
            try:
                subprocess.run(["taskkill", "/PID", str(proc.pid), "/T", "/F"], capture_output=True, timeout=wait_s)
            except (OSError, subprocess.TimeoutExpired):
                pass
        else:
            try:
                os.killpg(proc.pid, signal.SIGKILL)
            except OSError:
                pass
        if proc.poll() is None:
            try:
                proc.kill()
            except OSError:
                pass
    try:
        proc.wait(timeout=wait_s)
    except subprocess.TimeoutExpired:
        return False
    return True


def stop_running(running, started, reason):
    """Interruption or runner failure: end every running worker and close its log, then report each unfinished batch
    (its tests and its log, copied outside the temporary folder that is about to be removed)."""
    kept = Path(tempfile.mkdtemp(prefix="agent-review-tests-unfinished-"))
    lines = [f"\nINTERRUPTED after {time.monotonic() - started:.1f}s ({reason}): {len(running)} batch(es) "
             f"unfinished; their logs are kept in {kept}"]
    for index, batch, proc, log, _result_file, log_file in sorted(running, key=lambda item: item[0]):
        ended = end_worker(proc)
        try:
            log.close()
        except OSError:
            pass
        copy = kept / f"batch-{index}.log"
        try:
            shutil.copyfile(log_file, copy)
            text = copy.read_text(encoding="utf-8", errors="replace")
        except OSError as exc:
            text = f"(log unavailable: {exc})"
        tail = "\n".join(text.splitlines()[-40:])
        lines.append(f"\n===== unfinished batch {index} (worker {proc.pid} "
                     f"{'ended' if ended else 'NOT confirmed ended'}) =====\n"
                     + "\n".join(f"  {test}" for test in batch) + f"\n--- log tail ({copy}) ---\n{tail}")
    running.clear()
    print("\n".join(lines), flush=True)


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
    failed_logs, pending, running = [], list(enumerate(batches)), []
    print(f"{len(ids)} tests in {len(batches)} batches, {max(1, args.workers)} workers", flush=True)
    with tempfile.TemporaryDirectory(prefix="agent-review-tests-") as tmp:
        def start(index, batch):
            ids_file, result_file, log_file = (Path(tmp) / f"{index}.{suffix}" for suffix in ("ids", "json", "log"))
            ids_file.write_text("\n".join(batch), encoding="utf-8")
            log = open(log_file, "w", encoding="utf-8")
            try:  # each worker leads its own session / process group, so it can be ended as a whole
                proc = subprocess.Popen([sys.executable, str(Path(__file__).resolve()), "--worker", str(ids_file),
                                         str(result_file), str(start_dir)], stdout=log, stderr=subprocess.STDOUT,
                                        cwd=str(start_dir.parent), start_new_session=os.name != "nt",
                                        creationflags=subprocess.CREATE_NEW_PROCESS_GROUP if os.name == "nt" else 0)
            except BaseException:
                log.close()
                raise
            running.append((index, batch, proc, log, result_file, log_file))

        try:
            while pending or running:
                while pending and len(running) < max(1, args.workers):
                    start(*pending.pop(0))
                time.sleep(0.2)
                for item in [r for r in running if r[2].poll() is not None]:
                    running.remove(item)
                    index, batch, proc, log, result_file, log_file = item
                    log.close()
                    try:
                        counts = json.loads(result_file.read_text(encoding="utf-8"))
                    except (OSError, ValueError):  # the worker died before reporting: every test in it is an error
                        counts = {"run": len(batch), "errors": len(batch)}
                    for key in total:
                        total[key] += counts.get(key, 0)
                    if proc.returncode != 0:
                        failed_logs.append((index, log_file.read_text(encoding="utf-8", errors="replace")))
                    done = len(batches) - len(pending) - len(running)
                    print(f"[{done}/{len(batches)}] batch {index}: {'ok' if proc.returncode == 0 else 'FAILED'}",
                          flush=True)
        except BaseException as exc:  # Ctrl-C, a CI cancellation or a runner failure: the workers first, then cleanup
            stop_running(running, started, type(exc).__name__)
            raise
        for index, text in sorted(failed_logs):
            print(f"\n===== batch {index} output =====\n{text}", flush=True)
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
