"""Behavior tests: hosted CI scheduling (acceptance C1, docs/CI-SCHEDULING.md).

Real temporary Git repositories stand in for the workflow's checkout. GitHub's pull-request merge commit is
reproduced locally (a --no-ff merge of the head into the base, as refs/pull/N/merge is built). The GitHub REST API is
SIMULATED by a local HTTP server serving recorded-shape workflow-run and job documents, and the script runs through
its public entry point with the workflow's environment variables.
"""
import http.server
import json
import os
import shutil
import stat
import subprocess
import sys
import tempfile
import threading
import unittest
import uuid
from pathlib import Path

HERE = Path(__file__).resolve().parent
SCRIPT = HERE / "ci_scope.py"
sys.path.insert(0, str(HERE))
import ci_scope  # noqa: E402


def _writable(func, path, _exc):
    os.chmod(path, stat.S_IWRITE)  # git marks object files read-only on Windows
    func(path)


def git(cwd, *args):
    return subprocess.run(["git", "-C", str(cwd), *args], check=True, capture_output=True, text=True).stdout.strip()


def push_run(head, run_id=11, jobs=("unit (ubuntu-latest)", "unit (windows-latest)"), conclusion="success",
             job_conclusion="success", path=ci_scope.WORKFLOW_PATH, status="completed", per_job=None):
    """SIMULATED GitHub documents for one push run of a workflow and its jobs (per_job: {name: conclusion})."""
    return ({"id": run_id, "path": path, "head_sha": head, "event": "push", "status": status,
             "conclusion": conclusion},
            [{"id": run_id * 100 + i, "name": name, "conclusion": (per_job or {}).get(name, job_conclusion)}
             for i, name in enumerate(jobs)])


class SimulatedGitHub:
    """A local HTTP server answering the two REST calls the scope job makes (SIMULATED GitHub)."""

    def __init__(self, test, runs=(), tips=None):
        self.runs, self.calls, self.tips, self.posts = list(runs), [], dict(tips or {}), []
        sim = self

        class Handler(http.server.BaseHTTPRequestHandler):
            def reply(self, body, status=200):
                data = json.dumps(body).encode("utf-8")
                self.send_response(status)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)

            def do_GET(self):  # noqa: N802
                sim.calls.append((self.path, self.headers.get("Authorization")))
                if "/jobs" in self.path:
                    run_id = int(self.path.split("/runs/")[1].split("/")[0])
                    body = {"jobs": next(jobs for run, jobs in sim.runs if run["id"] == run_id)}
                elif "/branches/" in self.path:
                    body = {"commit": {"sha": sim.tips[self.path.split("/branches/")[1]]}}
                else:
                    body = {"workflow_runs": [run for run, _ in sim.runs]}
                self.reply(body)

            def do_POST(self):  # noqa: N802
                length = int(self.headers.get("Content-Length") or 0)
                sim.posts.append((self.path, json.loads(self.rfile.read(length) or b"{}")))
                self.send_response(204)
                self.end_headers()

            def log_message(self, *_args):
                pass
        self.server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        test.addCleanup(self.server.shutdown)
        self.url = f"http://127.0.0.1:{self.server.server_address[1]}"


class Checkout:
    """A repository with a base branch and a claude/* head, like the workflow's actions/checkout working copy."""

    def __init__(self, test):
        root = Path(tempfile.gettempdir()) / f"ci-scope-{uuid.uuid4().hex[:10]}"
        root.mkdir()
        test.addCleanup(shutil.rmtree, root, onexc=_writable)
        self.root = root
        git(root, "init", "--quiet", "-b", "main")
        for key, value in (("user.name", "Test"), ("user.email", "test@example.invalid"), ("core.autocrlf", "false")):
            git(root, "config", key, value)
        self.commit("agent_review/code.py", "v1\n", "base")

    def commit(self, name, text, message):
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
        git(self.root, "add", name)
        git(self.root, "commit", "--quiet", "-m", message)
        return git(self.root, "rev-parse", "HEAD")

    def merge_ref(self, base, head):
        """GitHub's test merge commit for a pull request of head into base, checked out (detached) as the run's HEAD."""
        git(self.root, "checkout", "--quiet", "--detach", base)
        git(self.root, "merge", "--quiet", "--no-ff", "--no-edit", head)
        return git(self.root, "rev-parse", "HEAD")

    def decide(self, event="pull_request", head_sha=None, head_repo="owner/repo", api=None, token="simulated-token",
               head_ref="claude/feature"):
        """Run the script as the workflow step does; returns (output file text, summary text, stdout)."""
        output, summary = self.root.parent / f"{self.root.name}-out", self.root.parent / f"{self.root.name}-sum"
        env = {**os.environ, "GITHUB_EVENT_NAME": event, "GITHUB_WORKSPACE": str(self.root),
               "GITHUB_REPOSITORY": "owner/repo", "GITHUB_OUTPUT": str(output), "GITHUB_STEP_SUMMARY": str(summary),
               "SCOPE_HEAD_SHA": head_sha or "", "SCOPE_HEAD_REPO": head_repo or "", "SCOPE_HEAD_REF": head_ref}
        env.pop("GITHUB_TOKEN", None)
        env["SCOPE_COVERAGE_WAIT_S"] = "0"  # the simulated API answers at once; no waiting for a push run
        if token:
            env["GITHUB_TOKEN"] = token
        if api:
            env["GITHUB_API_URL"] = api.url
        proc = subprocess.run([sys.executable, str(SCRIPT)], cwd=self.root, env=env, capture_output=True, text=True,
                              timeout=600)
        assert proc.returncode == 0, proc.stderr
        texts = [p.read_text(encoding="utf-8") if p.exists() else "" for p in (output, summary)]
        for p in (output, summary):
            p.unlink(missing_ok=True)
        return texts[0], texts[1], proc.stdout


class PullRequestScopeTests(unittest.TestCase):
    def setUp(self):
        self.repo = Checkout(self)
        self.base = git(self.repo.root, "rev-parse", "main")
        git(self.repo.root, "checkout", "--quiet", "-b", "claude/feature")
        self.head = self.repo.commit("agent_review/code.py", "v2\n", "feature")

    def test_equal_tree_with_verified_push_coverage_skips_the_duplicate_matrix(self):
        self.repo.merge_ref(self.base, self.head)
        api = SimulatedGitHub(self, [push_run(self.head)])
        output, summary, _ = self.repo.decide(head_sha=self.head, api=api)
        self.assertEqual("run=false\n", output)
        self.assertIn(f"push run 11 of .github/workflows/unit.yml has both platform results on {self.head[:12]}",
                      summary)
        self.assertIn("unit (ubuntu-latest) job 1100 success, unit (windows-latest) job 1101 success", summary)
        self.assertEqual("Bearer simulated-token", api.calls[0][1])
        self.assertIn(f"head_sha={self.head}&event=push", api.calls[0][0])

    def test_equal_tree_without_matching_coverage_runs(self):
        self.repo.merge_ref(self.base, self.head)
        failing = push_run(self.head, job_conclusion="failure")  # a visible failure on the source is coverage
        cases = (([], "no push run of this workflow"),
                 ([push_run(self.head, jobs=("unit (ubuntu-latest)",), conclusion="success")],
                  "unit (windows-latest): none"),
                 ([push_run(self.head, conclusion="cancelled", per_job={"unit (windows-latest)": "cancelled"})],
                  "cannot supply both results"),
                 ([push_run(self.head, job_conclusion="skipped")], "cannot supply both results"),
                 ([push_run(self.head, status="in_progress", conclusion=None, per_job={"unit (windows-latest)": None})],
                  "has no result yet for unit (windows-latest) after 20 s"),  # a queued job is not a result
                 ([push_run(self.head, path=".github/workflows/other.yml")], "no push run of this workflow"),
                 ([push_run("0" * 40)], "no push run of this workflow"))
        for runs, why in cases:
            clock = Clock()
            covered, detail = ci_scope.source_coverage(
                SimulatedGet(runs), "owner/repo", self.head, wait_s=20, poll_s=10, sleep=clock.advance, clock=clock)
            self.assertFalse(covered, why)
            self.assertIn(why, detail)
        self.assertTrue(ci_scope.source_coverage(SimulatedGet([failing]), "owner/repo", self.head, wait_s=0,
                                                 sleep=lambda s: None)[0])
        api = SimulatedGitHub(self, [push_run(self.head, conclusion="cancelled",
                                              per_job={"unit (windows-latest)": "cancelled"})])
        output, _, stdout = self.repo.decide(head_sha=self.head, api=api)
        self.assertEqual("run=true\n", output)  # through the entry point: coverage not verified, so it runs
        self.assertIn("its push results are missing", stdout)

    def test_results_that_complete_while_waiting_are_found(self):
        pending = push_run(self.head, status="in_progress", conclusion=None, per_job={"unit (windows-latest)": None})
        runs = [pending]
        clock = Clock()

        def sleep(_s):
            clock.now += 30
            if clock.now >= 600:  # windows finishes ten minutes after the pull request event
                runs[:] = [push_run(self.head)]
        covered, detail = ci_scope.source_coverage(SimulatedGet(runs), "owner/repo", self.head, wait_s=2700,
                                                   poll_s=30, sleep=sleep, clock=clock)
        self.assertTrue(covered, detail)
        self.assertEqual(600, clock.now)

    def test_no_viable_push_answers_at_once(self):
        """No waiting when the push cannot supply both results: a branch outside the push filter, or a push run with
        a platform job that already ended unusable while the other is still queued. A viable queued job is waited
        for (test_results_that_complete_while_waiting_are_found)."""
        clock = Clock()
        covered, detail = ci_scope.source_coverage(SimulatedGet([]), "owner/repo", self.head, wait_s=2700,
                                                   sleep=clock.advance, clock=clock, head_ref="feature/x")
        self.assertEqual((False, 0), (covered, clock.now))
        self.assertIn("outside the push filter", detail)
        broken = push_run(self.head, status="in_progress", conclusion=None,
                          per_job={"unit (ubuntu-latest)": "timed_out", "unit (windows-latest)": None})
        covered, detail = ci_scope.source_coverage(SimulatedGet([broken]), "owner/repo", self.head, wait_s=2700,
                                                   sleep=clock.advance, clock=clock, head_ref="claude/feature")
        self.assertEqual((False, 0), (covered, clock.now))
        self.assertIn("cannot supply both results (unit (ubuntu-latest): timed_out)", detail)

    def test_an_out_of_filter_branch_uses_existing_results_for_the_commit(self):
        """A PR from a branch the push filter excludes, for a commit a claude/** branch already pushed: the scope
        entry point finds that push run's completed results (run=false); with no run it falls back at once."""
        self.repo.merge_ref(self.base, self.head)
        api = SimulatedGitHub(self, [push_run(self.head)])
        output, summary, _ = self.repo.decide(head_sha=self.head, api=api, head_ref="feature/review")
        self.assertEqual("run=false\n", output)
        self.assertIn("unit (ubuntu-latest) job 1100 success, unit (windows-latest) job 1101 success", summary)
        empty = SimulatedGitHub(self, [])
        output, _, stdout = self.repo.decide(head_sha=self.head, api=empty, head_ref="feature/review")
        self.assertEqual("run=true\n", output)
        self.assertIn("outside the push filter", stdout)
        self.assertEqual(1, len(empty.calls))  # one lookup, no polling

    def test_the_branch_moving_on_to_an_archive_commit_does_not_matter(self):
        """Coverage is a property of the head SHA's own push run, so an archive commit pushed after H changes
        nothing: a cancelled windows job on H is no coverage, and the PR matrix for H runs."""
        archive = "c" * 40
        runs = [push_run(self.head, conclusion="cancelled", per_job={"unit (windows-latest)": "cancelled"}),
                push_run(archive, run_id=12)]
        covered, detail = ci_scope.source_coverage(SimulatedGet(runs), "owner/repo", self.head, wait_s=2700,
                                                   sleep=lambda s: None)
        self.assertFalse(covered)
        self.assertIn("unit (windows-latest): cancelled", detail)

    def test_a_scope_that_fails_after_writing_its_output_exits_nonzero(self):
        """The step fails (nonzero exit) when it cannot record its summary after writing run=false: GitHub then
        reports the scope job as failed, and unit.yml runs the matrix unless scope SUCCEEDED (that job condition is
        attributed to source inspection of unit.yml and to the hosted runs cited in docs/CI-SCHEDULING.md)."""
        self.repo.merge_ref(self.base, self.head)
        api = SimulatedGitHub(self, [push_run(self.head)])
        output = self.repo.root.parent / f"{self.repo.root.name}-o"
        summary = self.repo.root.parent / f"{self.repo.root.name}-summary-is-a-directory"  # private to this test
        summary.mkdir()
        self.addCleanup(summary.rmdir)
        env = {**os.environ, "GITHUB_EVENT_NAME": "pull_request", "GITHUB_WORKSPACE": str(self.repo.root),
               "GITHUB_REPOSITORY": "owner/repo", "GITHUB_OUTPUT": str(output), "GITHUB_STEP_SUMMARY": str(summary),
               "SCOPE_HEAD_SHA": self.head, "SCOPE_HEAD_REPO": "owner/repo", "GITHUB_TOKEN": "simulated-token",
               "GITHUB_API_URL": api.url, "SCOPE_COVERAGE_WAIT_S": "0"}
        proc = subprocess.run([sys.executable, str(SCRIPT)], cwd=self.repo.root, env=env, capture_output=True,
                              text=True, timeout=120)
        self.addCleanup(lambda: output.unlink(missing_ok=True))
        self.assertNotEqual(0, proc.returncode)
        self.assertEqual("run=false\n", output.read_text(encoding="utf-8"))  # the retained output

    def test_moved_base_is_a_distinct_integration_tree(self):
        git(self.repo.root, "checkout", "--quiet", "main")
        moved = self.repo.commit("agent_review/neighbor.py", "landed on main\n", "main moved")
        self.repo.merge_ref(moved, self.head)
        api = SimulatedGitHub(self, [push_run(self.head)])
        output, _, stdout = self.repo.decide(head_sha=self.head, api=api)
        self.assertEqual("run=true\n", output)
        self.assertIn("differs from the head tree", stdout)
        self.assertEqual([], api.calls)  # distinct trees need no coverage lookup

    def test_same_source_on_a_stacked_base_with_unshared_records_runs(self):
        # the predecessor's reviewed source H is the head's parent; its branch tip is the archive commit A after H
        git(self.repo.root, "checkout", "--quiet", "-b", "claude/predecessor", self.base)
        archive = self.repo.commit("docs/agent-reviews/pr-1/001-r01-review.md", "records\n", "archive")
        self.repo.merge_ref(archive, self.head)
        api = SimulatedGitHub(self, [push_run(self.head)])
        self.assertEqual("run=true\n", self.repo.decide(head_sha=self.head, api=api)[0])  # different base: runs
        self.repo.merge_ref(self.base, self.head)  # the same source on a base it contains is the push run's tree
        self.assertEqual("run=false\n", self.repo.decide(head_sha=self.head, api=api)[0])

    def test_forks_unreadable_trees_missing_token_and_errors_run(self):
        self.repo.merge_ref(self.base, self.head)
        api = SimulatedGitHub(self, [push_run(self.head)])
        for kwargs, why in (({"head_repo": "someone/fork"}, "no push run of this source"),
                            ({"head_sha": "0" * 40}, "could not be read"),
                            ({"token": None}, "no coverage check available")):
            output, _, stdout = self.repo.decide(**{"head_sha": self.head, "api": api, **kwargs})
            self.assertEqual("run=true\n", output, kwargs)
            self.assertIn(why, stdout)
        broken = SimulatedGitHub(self, [])
        broken.server.shutdown()
        broken.server.server_close()  # the API is unreachable: the decision fails toward running
        output, _, stdout = self.repo.decide(head_sha=self.head, api=broken)
        self.assertEqual("run=true\n", output)
        self.assertIn("scope decision failed", stdout)

    def test_push_and_manual_runs_always_run(self):
        for event in ("push", "workflow_dispatch"):
            self.assertEqual("run=true\n", self.repo.decide(event=event, head_sha=None)[0])


class SimulatedGet:
    """SIMULATED GitHub REST reads for source_coverage (the documents its two calls return)."""

    def __init__(self, runs):
        self.runs = runs

    def __call__(self, path):
        if "/jobs" in path:
            run_id = int(path.split("/runs/")[1].split("/")[0])
            return {"jobs": next(jobs for run, jobs in self.runs if run["id"] == run_id)}
        return {"workflow_runs": [run for run, _ in self.runs]}


class Clock:
    def __init__(self):
        self.now = 0

    def __call__(self):
        return self.now

    def advance(self, seconds):
        self.now += seconds


if __name__ == "__main__":
    unittest.main()
