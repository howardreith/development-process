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


def push_run(head, run_id=11, jobs=("unit (ubuntu-latest)", "unit (windows-latest)"), conclusion=None,
             job_conclusion=None, path=ci_scope.WORKFLOW_PATH):
    """SIMULATED GitHub documents for one push run of a workflow and its jobs."""
    return ({"id": run_id, "path": path, "head_sha": head, "event": "push", "conclusion": conclusion},
            [{"id": run_id * 100 + i, "name": name, "conclusion": job_conclusion} for i, name in enumerate(jobs)])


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

    def decide(self, event="pull_request", head_sha=None, head_repo="owner/repo", api=None, token="simulated-token"):
        """Run the script as the workflow step does; returns (output file text, summary text, stdout)."""
        output, summary = self.root.parent / f"{self.root.name}-out", self.root.parent / f"{self.root.name}-sum"
        env = {**os.environ, "GITHUB_EVENT_NAME": event, "GITHUB_WORKSPACE": str(self.root),
               "GITHUB_REPOSITORY": "owner/repo", "GITHUB_OUTPUT": str(output), "GITHUB_STEP_SUMMARY": str(summary),
               "SCOPE_HEAD_SHA": head_sha or "", "SCOPE_HEAD_REPO": head_repo or ""}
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
        self.assertIn(f"push run 11 of .github/workflows/unit.yml covers {self.head[:12]}", summary)
        self.assertIn("unit (ubuntu-latest) job 1100, unit (windows-latest) job 1101", summary)
        self.assertEqual("Bearer simulated-token", api.calls[0][1])
        self.assertIn(f"head_sha={self.head}&event=push", api.calls[0][0])

    def test_equal_tree_without_matching_coverage_runs(self):
        self.repo.merge_ref(self.base, self.head)
        failing = push_run(self.head, job_conclusion="failure")  # a visible failure on the source is coverage
        cases = (([], "no push run of this workflow"),
                 ([push_run(self.head, jobs=("unit (ubuntu-latest)",))], "has no unit (windows-latest) job"),
                 ([push_run(self.head, conclusion="cancelled")], "was cancelled"),
                 ([push_run(self.head, job_conclusion="skipped")], "was skipped or cancelled"),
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
        api = SimulatedGitHub(self, [push_run(self.head, conclusion="cancelled")])
        output, _, stdout = self.repo.decide(head_sha=self.head, api=api)
        self.assertEqual("run=true\n", output)  # through the entry point: coverage not verified, so it runs
        self.assertIn("source coverage is not verified", stdout)

    def test_coverage_that_appears_while_waiting_is_found(self):
        runs = []
        clock = Clock()

        def sleep(_s):
            clock.now += 10
            if clock.now >= 30:
                runs[:] = [push_run(self.head)]  # the push run is created a little after the pull request event
        covered, detail = ci_scope.source_coverage(SimulatedGet(runs), "owner/repo", self.head, wait_s=180,
                                                   poll_s=10, sleep=sleep, clock=clock)
        self.assertTrue(covered, detail)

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


class CoverageGuardTests(unittest.TestCase):
    """The fallback behind a skipped PR matrix, through `ci_scope.py guard` (SIMULATED GitHub)."""

    HEAD = "a" * 40

    def guard(self, api):
        env = {**os.environ, "GITHUB_REPOSITORY": "owner/repo", "GITHUB_TOKEN": "simulated-token",
               "GITHUB_API_URL": api.url, "GUARD_RUN_ID": "11", "GUARD_HEAD_SHA": self.HEAD,
               "GUARD_BRANCH": "claude/feature"}
        proc = subprocess.run([sys.executable, str(SCRIPT), "guard"], env=env, capture_output=True, text=True,
                              timeout=120)
        self.assertEqual(0, proc.returncode, proc.stderr)
        return proc.stdout

    def test_both_platform_results_need_nothing(self):
        for conclusion in ("success", "failure"):
            api = SimulatedGitHub(self, [push_run(self.HEAD, job_conclusion=conclusion)],
                                  tips={"claude/feature": self.HEAD})
            self.assertIn("has results for both platforms", self.guard(api))
            self.assertEqual([], api.posts)

    def test_a_push_without_both_results_dispatches_both_platforms_on_the_tip(self):
        cancelled = (push_run(self.HEAD)[0], [{"id": 1, "name": "unit (ubuntu-latest)", "conclusion": "success"},
                                              {"id": 2, "name": "unit (windows-latest)", "conclusion": "cancelled"}])
        never = push_run(self.HEAD, jobs=())  # the matrix was never scheduled
        for run in (cancelled, never):
            api = SimulatedGitHub(self, [run], tips={"claude/feature": self.HEAD})
            out = self.guard(api)
            self.assertIn("dispatched", out)
            self.assertEqual([("/repos/owner/repo/actions/workflows/unit.yml/dispatches",
                               {"ref": "claude/feature"})], api.posts)

    def test_a_superseded_commit_is_left_to_its_successor(self):
        api = SimulatedGitHub(self, [push_run(self.HEAD, conclusion="cancelled", job_conclusion="cancelled")],
                              tips={"claude/feature": "b" * 40})
        self.assertIn("moved to bbbbbbbbbbbb", self.guard(api))
        self.assertEqual([], api.posts)


class WorkflowConditionTests(unittest.TestCase):
    """The unit job's `if:` in .github/workflows/unit.yml, evaluated with GitHub's semantics for the operators it
    uses (string comparison, &&, ||, !, cancelled()), for each scope outcome."""

    @staticmethod
    def condition():
        text = (HERE.parent / ".github" / "workflows" / "unit.yml").read_text(encoding="utf-8")
        block = text[text.index("\n  unit:"):]
        line = next(line for line in block.splitlines() if line.strip().startswith("if:"))
        return line.split("${{", 1)[1].rsplit("}}", 1)[0].strip()

    @staticmethod
    def evaluate(expression, context):
        python = expression.replace("!cancelled()", "(not cancelled)").replace("&&", " and ").replace("||", " or ")
        python = python.replace("!=", " NE ").replace("==", " EQ ")
        python = python.replace(" NE ", " != ").replace(" EQ ", " == ")
        names = {"cancelled": context["cancelled"],
                 "github": type("G", (), {"event_name": context["event"]}),
                 "needs": type("N", (), {"scope": type("S", (), {
                     "result": context["scope_result"],
                     "outputs": type("O", (), {"run": context["scope_output"]})})})}
        return bool(eval(python, {"__builtins__": {}}, names))  # noqa: S307 - the repository's own expression

    def test_only_a_successful_false_decision_skips_the_pull_request_matrix(self):
        expression = self.condition()
        cases = {("pull_request", "success", "false"): False, ("pull_request", "success", "true"): True,
                 ("pull_request", "failure", "false"): True, ("pull_request", "failure", ""): True,
                 ("pull_request", "cancelled", "false"): True, ("pull_request", "success", ""): True,
                 ("push", "skipped", ""): True, ("workflow_dispatch", "skipped", ""): True}
        for (event, result, output), runs in cases.items():
            context = {"cancelled": False, "event": event, "scope_result": result, "scope_output": output}
            self.assertEqual(runs, self.evaluate(expression, context), (event, result, output))
        self.assertFalse(self.evaluate(expression, {"cancelled": True, "event": "push", "scope_result": "skipped",
                                                    "scope_output": ""}))  # a cancelled workflow stays cancelled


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
