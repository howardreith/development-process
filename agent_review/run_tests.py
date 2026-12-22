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


class ObservedResults(unittest.TextTestResult):
    """Count actual test completions, including unittest skips. Never infer identity from the batch."""
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.completed = []

    def stopTest(self, test):
        super().stopTest(test)
        self.completed.append(test.id())


def git_variant():
    """Report the child's own PATH selection without disclosing installation paths."""
    selected = shutil.which("git")
    if not selected:
        return "missing"
    if os.name != "nt":
        return "system"
    root = Path(os.environ.get("ProgramFiles", "")) / "Git"
    for folder, label in (("mingw64/bin", "direct"), ("bin", "bin-wrapper"), ("cmd", "cmd-wrapper")):
        if Path(selected) == root / folder / "git.exe":
            return label
    return "custom"


def worker(ids_file, result_file, start):
    """Run the listed tests in this process and write the counts as JSON."""
    sys.path.insert(0, str(start))
    names = Path(ids_file).read_text(encoding="utf-8").split()
    suite = unittest.defaultTestLoader.loadTestsFromNames(names)
    selected = git_variant()
    result = unittest.TextTestRunner(stream=sys.stderr, verbosity=2, resultclass=ObservedResults).run(suite)
    Path(result_file).write_text(json.dumps({
        "ids": result.completed, "git": selected, "run": result.testsRun, "failures": len(result.failures), "errors": len(result.errors),
        "skipped": len(result.skipped), "expected_failures": len(result.expectedFailures),
        "unexpected_successes": len(result.unexpectedSuccesses)}), encoding="utf-8")
    return 0 if result.wasSuccessful() and result.completed == names else 1


def worker_selection():
    """Avoid a wrapper process per Git command in disposable Windows unit tests.

    Only the standard Git for Windows installation is eligible. Keep custom Git
    selections, the parent's environment and live-model runs untouched.
    """
    if os.name != "nt":
        return None, "platform default"
    if os.environ.get("AGENT_REVIEW_LIVE"):
        return None, "live run"
    if os.environ.get("GIT_EXEC_PATH"):
        return None, "explicit Git exec path"
    program_files = os.environ.get("ProgramFiles")
    if not program_files:
        return None, "no standard installation root"
    root = Path(program_files) / "Git"
    wrapper = Path(shutil.which("git") or "")
    if wrapper not in (root / "cmd" / "git.exe", root / "bin" / "git.exe"):
        return None, "already direct" if git_variant() == "direct" else "nonstandard selection"
    binary = root / "mingw64" / "bin" / "git.exe"
    if not binary.is_file():
        return None, "direct binary unavailable"
    try:
        for option in ("--version", "--exec-path"):
            if subprocess.check_output([wrapper, option], timeout=5) != subprocess.check_output(
                    [binary, option], timeout=5):
                return None, f"{option} mismatch"
    except (OSError, subprocess.SubprocessError):
        return None, "Git probe failed"
    paths = os.environ["PATH"].split(os.pathsep)
    for index, entry in enumerate(paths):
        if Path(entry.strip('"')) == wrapper.parent:
            paths.insert(index, str(binary.parent))
            return dict(os.environ, PATH=os.pathsep.join(paths)), "verified wrapper replacement"
    return None, "launcher directory not in PATH"


def worker_environment():
    return worker_selection()[0]


def manifest_context(run_id, count):
    head = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=HERE, text=True, timeout=15).strip()
    return {"head": head, "run_id": run_id, "platform": sys.platform, "count": count}


def aggregate(directory, context, ids):
    """Independent discovery on the target platform is the authority, never the uploaded list."""
    expected = {f"unit-win-{i}" for i in range(context["count"])}
    if {item.name for item in directory.iterdir()} != expected:
        raise ValueError("missing or unexpected coverage manifests")
    skipped = 0
    for index in range(context["count"]):
        part = directory / f"unit-win-{index}"
        if {item.name for item in part.iterdir()} != {"coverage.json"}:
            raise ValueError("missing or unexpected shard output")
        record = json.loads((part / "coverage.json").read_text(encoding="utf-8"))
        expected_ids = ids[index::context["count"]]
        n = record.get("skipped") if isinstance(record, dict) else None
        if (type(n) is not int or not 0 <= n <= len(expected_ids)
                or record != {**context, "index": index, "ids": expected_ids, "skipped": n, "result": "success"}):
            raise ValueError(f"shard {index} failed identity, result or exact test coverage checks")
        skipped += n
    print(f"Verified {len(ids)} distinct tests across {context['count']} shards on {context['head']} "
          f"({skipped} skipped)")
    return 0


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--workers", type=int, default=min(os.cpu_count() or 1, 8))
    parser.add_argument("--pattern", default="test_*.py")
    parser.add_argument("-k", dest="keywords", action="append", default=[], help="substring of test ids to run")
    parser.add_argument("--worker", nargs=3, metavar=("IDS", "RESULT", "START"), help=argparse.SUPPRESS)
    parser.add_argument("--start-dir", default=str(HERE), help=argparse.SUPPRESS)  # for the runner's own tests
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--shard", type=int, help="zero-based shard index for a full-suite run")
    mode.add_argument("--aggregate", action="store_true", help="verify every shard against discovery")
    parser.add_argument("--shards", type=int)
    parser.add_argument("--manifests", type=Path)
    parser.add_argument("--run-id", help="workflow run and attempt")
    args = parser.parse_args(argv)
    if args.worker:
        return worker(*args.worker)
    started = time.monotonic()
    start_dir = Path(args.start_dir).resolve()
    ids = discover(start_dir, args.pattern, args.keywords)
    if len(set(ids)) != len(ids):
        parser.error("duplicate test IDs in discovery")
    if args.aggregate or args.shard is not None:
        if (args.keywords or args.pattern != "test_*.py" or not args.manifests or not args.run_id
                or args.shards is None or not 1 <= args.shards <= len(ids)):
            parser.error("shards require full discovery, a run ID, a manifest directory and a valid count")
        ids.sort()
        context = manifest_context(args.run_id, args.shards)
        if args.aggregate:
            try:
                return aggregate(args.manifests, context, ids)
            except (ValueError, OSError) as exc:
                print(f"FAILED coverage verification: {exc}")
                return 1
        if not 0 <= args.shard < args.shards:
            parser.error("invalid shard index")
        print(f"Shard {args.shard + 1}/{args.shards} of {len(ids)} tests on {context['head']}", flush=True)
        ids = ids[args.shard::args.shards]
    elif any(x is not None for x in (args.shards, args.manifests, args.run_id)):
        parser.error("select --shard or --aggregate")
    env, selection = worker_selection() if start_dir == HERE else (None, "isolated runner fixture")
    print(f"Git selection: {git_variant()} ({selection})", flush=True)
    observed = {}
    batches = [ids[i:i + BATCH] for i in range(0, len(ids), BATCH)]
    total = {"run": 0, "failures": 0, "errors": 0, "skipped": 0, "expected_failures": 0, "unexpected_successes": 0}
    failed_logs, pending, running = [], list(enumerate(batches)), []
    print(f"{len(ids)} tests in {len(batches)} batches, {max(1, args.workers)} workers", flush=True)
    with tempfile.TemporaryDirectory(prefix="agent-review-tests-") as tmp:
        def start(index, batch):
            ids_file, result_file, log_file = (Path(tmp) / f"{index}.{suffix}" for suffix in ("ids", "json", "log"))
            ids_file.write_text("\n".join(batch), encoding="utf-8")
            log = open(log_file, "w", encoding="utf-8")
            launch = time.monotonic()
            print(f"batch {index} started at +{launch - started:.3f}s ({len(batch)} tests)", flush=True)
            proc = subprocess.Popen([sys.executable, str(Path(__file__).resolve()), "--worker", str(ids_file),
                                     str(result_file), str(start_dir)], stdout=log, stderr=subprocess.STDOUT,
                                    cwd=str(start_dir.parent), env=env)
            running.append((index, batch, proc, log, result_file, log_file, launch))

        while pending or running:
            while pending and len(running) < max(1, args.workers):
                start(*pending.pop(0))
            time.sleep(0.2)
            for item in [r for r in running if r[2].poll() is not None]:
                running.remove(item)
                index, batch, proc, log, result_file, log_file, launch = item
                log.close()
                try:
                    counts = json.loads(result_file.read_text(encoding="utf-8"))
                except (OSError, ValueError):  # the worker died before reporting: every test in it is an error
                    counts = {"run": len(batch), "errors": len(batch)}
                for key in total:
                    total[key] += counts.get(key, 0)
                observed[index] = counts.get("ids")
                complete = observed[index] == batch and counts.get("run") == len(batch)
                ok = proc.returncode == 0 and complete
                if not ok:
                    failed_logs.append((index, log_file.read_text(encoding="utf-8", errors="replace")
                                        + ("" if complete else "\nWorker did not complete its assigned test IDs.")))
                done = len(batches) - len(pending) - len(running)
                finished = time.monotonic()
                print(f"[{done}/{len(batches)}] batch {index}: {'ok' if ok else 'FAILED'} "
                      f"at +{finished - started:.3f}s duration={finished - launch:.3f}s "
                      f"worker-git={counts.get('git', 'unknown')}", flush=True)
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
    if args.shard is not None and not failed:
        completed = [test for index in range(len(batches)) for test in observed[index]]
        part = args.manifests / f"unit-win-{args.shard}"
        part.mkdir(parents=True, exist_ok=False)
        with (part / "coverage.json").open("x", encoding="utf-8") as handle:
            json.dump({**context, "index": args.shard, "ids": completed, "skipped": total["skipped"],
                       "result": "success"}, handle)
    print(("FAILED" if failed else "OK") + (f" ({extras})" if extras else ""))
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
