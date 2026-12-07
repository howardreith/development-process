"""Behavior tests: hosted CI scheduling (acceptance C1, docs/CI-SCHEDULING.md).

Real temporary Git repositories stand in for the workflow's checkout. GitHub's pull-request merge commit is
reproduced locally (a --no-ff merge of the head into the base, as refs/pull/N/merge is built), and the script runs
through its public entry point with the workflow's environment variables. No network or GitHub boundary is used.
"""
import os
import shutil
import stat
import subprocess
import sys
import tempfile
import unittest
import uuid
from pathlib import Path

HERE = Path(__file__).resolve().parent
SCRIPT = HERE / "ci_scope.py"


def _writable(func, path, _exc):
    os.chmod(path, stat.S_IWRITE)  # git marks object files read-only on Windows
    func(path)


def git(cwd, *args):
    return subprocess.run(["git", "-C", str(cwd), *args], check=True, capture_output=True, text=True).stdout.strip()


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

    def decide(self, event="pull_request", head_sha=None, head_repo="owner/repo", head_ref="claude/feature"):
        """Run the script as the workflow step does; returns (output file text, summary text, stdout)."""
        output, summary = self.root.parent / f"{self.root.name}-out", self.root.parent / f"{self.root.name}-sum"
        env = {**os.environ, "GITHUB_EVENT_NAME": event, "GITHUB_WORKSPACE": str(self.root),
               "GITHUB_REPOSITORY": "owner/repo", "GITHUB_OUTPUT": str(output), "GITHUB_STEP_SUMMARY": str(summary),
               "SCOPE_HEAD_SHA": head_sha or "", "SCOPE_HEAD_REPO": head_repo or "", "SCOPE_HEAD_REF": head_ref or ""}
        proc = subprocess.run([sys.executable, str(SCRIPT)], cwd=self.root, env=env, capture_output=True, text=True)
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

    def test_merge_tree_equal_to_the_pushed_head_skips_the_duplicate_matrix(self):
        self.repo.merge_ref(self.base, self.head)
        output, summary, _ = self.repo.decide(head_sha=self.head)
        self.assertEqual("run=false\n", output)
        self.assertIn("skipped", summary)
        self.assertIn(self.head[:12], summary)

    def test_moved_base_is_a_distinct_integration_tree(self):
        git(self.repo.root, "checkout", "--quiet", "main")
        moved = self.repo.commit("agent_review/neighbor.py", "landed on main\n", "main moved")
        self.repo.merge_ref(moved, self.head)
        output, _, stdout = self.repo.decide(head_sha=self.head)
        self.assertEqual("run=true\n", output)
        self.assertIn("differs from the head tree", stdout)

    def test_same_source_on_a_stacked_base_with_unshared_records_runs(self):
        # the predecessor's reviewed source H is the head's parent; its branch tip is the archive commit A after H
        git(self.repo.root, "checkout", "--quiet", "-b", "claude/predecessor", self.base)
        archive = self.repo.commit("docs/agent-reviews/pr-1/001-r01-review.md", "records\n", "archive")
        self.repo.merge_ref(archive, self.head)
        output, _, _ = self.repo.decide(head_sha=self.head, head_ref="claude/feature")
        self.assertEqual("run=true\n", output)  # same source, different base: the merge tree differs
        # the same source against a base it already contains is the push run's tree
        self.repo.merge_ref(self.base, self.head)
        self.assertEqual("run=false\n", self.repo.decide(head_sha=self.head)[0])

    def test_sources_without_a_push_run_and_unreadable_trees_run(self):
        self.repo.merge_ref(self.base, self.head)
        for kwargs, why in (({"head_repo": "someone/fork"}, "no push run of this source"),
                            ({"head_ref": "feature/x"}, "no push run exists"),
                            ({"head_sha": "0" * 40}, "could not be read")):
            output, _, stdout = self.repo.decide(**{"head_sha": self.head, **kwargs})
            self.assertEqual("run=true\n", output, kwargs)
            self.assertIn(why, stdout)

    def test_push_and_manual_runs_always_run(self):
        for event in ("push", "workflow_dispatch"):
            self.assertEqual("run=true\n", self.repo.decide(event=event, head_sha=None)[0])


if __name__ == "__main__":
    unittest.main()
