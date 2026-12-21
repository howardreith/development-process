"""The parallel test runner's own exit-code contract: a gate built on it must never pass a failed run."""
import contextlib
import io
import json
import os
import shutil
import subprocess
import sys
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

    @unittest.skipUnless(os.name == "nt", "Git for Windows launcher")
    def test_windows_worker_keeps_the_selected_git_and_real_push(self):
        original = os.environ["PATH"]
        # CI and developer machines can select different launchers in the same installation.
        # Exercise each installed launcher in its own child with a real PATH lookup.
        root = Path(os.environ.get("ProgramFiles", "")) / "Git"
        binary = root / "mingw64/bin/git.exe"
        if not os.environ.get("AGENT_REVIEW_LIVE") and not os.environ.get("GIT_EXEC_PATH") and binary.is_file():
            for path in (root / "bin", root / "cmd"):
                if (path / "git.exe").is_file():
                    with self.subTest(launcher=path.name):
                        selected = subprocess.check_output(
                            [sys.executable, "-c", "import run_tests,shutil; "
                             "print(shutil.which('git', path=run_tests.worker_environment()['PATH']))"],
                            cwd=Path(__file__).parent, env=dict(os.environ, PATH=str(path) + os.pathsep + original),
                            text=True).strip()
                        self.assertEqual(binary, Path(selected))
        env = run_tests.worker_environment()
        self.assertEqual(original, os.environ["PATH"])
        if env is None and Path(shutil.which("git") or "") != binary:
            self.skipTest("no standard Git for Windows launcher or live run")
        with tempfile.TemporaryDirectory() as tmp:
            def git(*args):
                return subprocess.check_output(["git", *args], env=env, cwd=tmp, text=True).strip()

            # Check the actual interpreter selection in a child, including Windows PATH handling.
            selected = subprocess.check_output(
                [sys.executable, "-c", "import shutil; print(shutil.which('git'))"],
                env=env, cwd=tmp, text=True).strip()
            self.assertEqual(binary, Path(selected))
            self.assertEqual(subprocess.check_output(["git", "--exec-path"], text=True).strip(), git("--exec-path"))
            git("init", "-q", "--bare", "origin.git")
            git("init", "-q", "-b", "main", "work")
            git("-C", "work", "-c", "user.name=Test", "-c", "user.email=test@example.invalid",
                "commit", "--allow-empty", "-qm", "worker fixture")
            git("-C", "work", "push", "-q", "../origin.git", "main")
            self.assertEqual(git("-C", "work", "rev-parse", "HEAD"),
                             git("-C", "origin.git", "rev-parse", "refs/heads/main"))

    def test_shards_prove_disjoint_coverage_from_real_worker_results(self):
        source = PASSING + """
    def test_another(self):
        pass

    @unittest.skip("platform fixture")
    def test_skipped(self):
        pass

    def test_fourth(self):
        pass
"""
        suite = self.suite_dir(source)
        folder = suite / "observations"
        common = ["--start-dir", str(suite), "--shards", "3", "--run-id", "17-1",
                  "--manifests", str(folder)]

        def check():
            return self.run_main(*common, "--aggregate")

        for index in range(3):
            code, out = self.run_main(*common, "--shard", str(index))
            self.assertEqual(0, code, out)
            self.assertIn("worker-git=", out)
            self.assertIn("duration=", out)
            if index < 2:
                self.assertEqual(1, check()[0])
        code, out = check()
        self.assertEqual(0, code, out)
        self.assertIn("4 distinct tests", out)
        self.assertIn("1 skipped", out)
        path = folder / "unit-win-0" / "coverage.json"
        saved = json.loads(path.read_text(encoding="utf-8"))
        first, last = saved["ids"]
        neighbor = json.loads((folder / "unit-win-1" / "coverage.json").read_text(encoding="utf-8"))["ids"][0]
        for change in ({"ids": [first, first]}, {"ids": [first, neighbor]}, {"ids": [last]},
                       {"ids": [first, last, "extra"]}, {"index": 1}, {"run_id": "17-0"},
                       {"head": "0" * 40}, {"platform": "other"}, {"result": "failed"}):
            with self.subTest(change=change):
                path.write_text(json.dumps({**saved, **change}), encoding="utf-8")
                self.assertEqual(1, check()[0])
        path.write_text(json.dumps(saved), encoding="utf-8")
        self.assertEqual(0, check()[0])
        (folder / "part-3.json").write_text(json.dumps(saved), encoding="utf-8")
        self.assertEqual(1, check()[0])

    def test_failed_worker_never_certifies_a_shard(self):
        suite = self.suite_dir(DIES_AT_EXIT)
        folder = suite / "coverage"
        code, out = self.run_main("--start-dir", str(suite), "--shards", "1", "--shard", "0",
                                  "--run-id", "17-1", "--manifests", str(folder))
        self.assertEqual(1, code, out)
        self.assertFalse(folder.exists())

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
