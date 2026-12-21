#!/usr/bin/env python3
"""Run the agent_review unit tests in parallel worker processes.

Every test isolates itself (its own temporary root and AGENT_REVIEW_HOME / AGENT_REVIEW_HOST_DIR, set in the
process environment), so separate processes can run tests side by side. The tests are discovered as
unittest would discover them, split into small batches, and each batch runs in a fresh `python -m unittest`
style worker; a finished worker takes the next batch. The exit code is 0 only if every test passed (skips
allowed). Each worker's verbose output is kept and printed for any batch that did not pass.

    python agent_review/run_tests.py                 # all tests, one worker per CPU (at most 8)
    python agent_review/run_tests.py --workers 1     # sequential, like `python -m unittest discover`
    python agent_review/run_tests.py -k cancel       # only tests whose id contains "cancel"
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
BATCH = 6  # tests per worker run: small enough to balance, large enough to amortize the import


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


def worker_environment():
    """Avoid a wrapper process per Git command in disposable Windows unit tests.

    Only the standard Git for Windows installation is eligible. Keep custom Git
    selections, the parent's environment and live-model runs untouched.
    """
    if os.name != "nt" or os.environ.get("AGENT_REVIEW_LIVE") or os.environ.get("GIT_EXEC_PATH"):
        return None
    program_files = os.environ.get("ProgramFiles")
    if not program_files:
        return None
    root = Path(program_files) / "Git"
    wrapper = Path(shutil.which("git") or "")
    if wrapper not in (root / "cmd" / "git.exe", root / "bin" / "git.exe"):
        return None
    binary = root / "mingw64" / "bin" / "git.exe"
    if not binary.is_file():
        return None
    try:
        for option in ("--version", "--exec-path"):
            if subprocess.check_output([wrapper, option], timeout=5) != subprocess.check_output(
                    [binary, option], timeout=5):
                return None
    except (OSError, subprocess.SubprocessError):
        return None
    paths = os.environ["PATH"].split(os.pathsep)
    for index, entry in enumerate(paths):
        if Path(entry.strip('"')) == wrapper.parent:
            paths.insert(index, str(binary.parent))
            return dict(os.environ, PATH=os.pathsep.join(paths))
    return None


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
    env = worker_environment() if start_dir == HERE else None
    if env is not None:
        print("Windows unit workers use the matching Git for Windows binary directly", flush=True)
    batches = [ids[i:i + BATCH] for i in range(0, len(ids), BATCH)]
    total = {"run": 0, "failures": 0, "errors": 0, "skipped": 0, "expected_failures": 0, "unexpected_successes": 0}
    failed_logs, pending, running = [], list(enumerate(batches)), []
    print(f"{len(ids)} tests in {len(batches)} batches, {max(1, args.workers)} workers", flush=True)
    with tempfile.TemporaryDirectory(prefix="agent-review-tests-") as tmp:
        def start(index, batch):
            ids_file, result_file, log_file = (Path(tmp) / f"{index}.{suffix}" for suffix in ("ids", "json", "log"))
            ids_file.write_text("\n".join(batch), encoding="utf-8")
            log = open(log_file, "w", encoding="utf-8")
            proc = subprocess.Popen([sys.executable, str(Path(__file__).resolve()), "--worker", str(ids_file),
                                     str(result_file), str(start_dir)], stdout=log, stderr=subprocess.STDOUT,
                                    cwd=str(start_dir.parent), env=env)
            running.append((index, batch, proc, log, result_file, log_file))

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
