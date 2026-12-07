#!/usr/bin/env python3
"""Hosted CI scheduling for this repository's `unit` workflow (acceptance C1). See docs/CI-SCHEDULING.md.

A `pull_request` run tests GitHub's merge of the head into the base; a `push` run of a `claude/**` branch in this
repository tests the head itself. When the merge commit's tree is exactly the head's tree (the base is already
contained in the head), both runs execute the same tests on the same files, so the pull-request matrix is
redundant and is skipped. Whenever the trees differ (the base moved, a stacked base holds commits the head lacks),
the head comes from another repository, its branch has no push run, or anything cannot be determined, the matrix
runs. Push and manual runs always run.

    python agent_review/ci_scope.py    # in the workflow: reads GITHUB_* and SCOPE_* variables, writes run=true|false

Standard library only. Any error decides `run=true`: the scheduler can only remove proven duplicates.
"""
from __future__ import annotations

import os
import subprocess
import sys

PUSH_BRANCH_PREFIX = "claude/"  # unit.yml's push filter: claude/**


def tree(git_dir, rev):
    proc = subprocess.run(["git", "-C", git_dir, "rev-parse", "--verify", "--quiet", f"{rev}^{{tree}}"],
                          capture_output=True, text=True)
    return proc.stdout.strip() if proc.returncode == 0 else None


def decide(event, git_dir=".", tested="HEAD", head_sha=None, head_repo=None, base_repo=None, head_ref=None):
    """(run, reason) for one workflow run. `tested` is the commit the run checked out (for a pull request, GitHub's
    merge commit); head_sha is the pull request's head commit."""
    if event != "pull_request":
        return True, f"{event} run: always runs"
    if not head_repo or head_repo != base_repo:
        return True, f"head repository {head_repo} is not {base_repo}: no push run of this source exists here"
    if not (head_ref or "").startswith(PUSH_BRANCH_PREFIX):
        return True, f"branch {head_ref} is not pushed under {PUSH_BRANCH_PREFIX}**: no push run exists for it"
    merged, head = tree(git_dir, tested), tree(git_dir, head_sha or "")
    if not merged or not head:
        return True, "the merge or head tree could not be read: running"
    if merged != head:
        return True, f"the merge tree {merged[:12]} differs from the head tree {head[:12]}: an integration result"
    return False, (f"the merge tree is the head tree {head[:12]}; the push run of {head_sha[:12]} tests the same files "
                   "on both platforms")


def main(env=os.environ):
    try:
        run, reason = decide(env.get("GITHUB_EVENT_NAME", ""), env.get("GITHUB_WORKSPACE", "."), "HEAD",
                             env.get("SCOPE_HEAD_SHA"), env.get("SCOPE_HEAD_REPO"), env.get("GITHUB_REPOSITORY"),
                             env.get("SCOPE_HEAD_REF"))
    except Exception as exc:  # noqa: BLE001 - fail toward running the tests
        run, reason = True, f"scope decision failed ({type(exc).__name__}): running"
    line = f"run={'true' if run else 'false'}"
    print(f"{line} ({reason})")
    for name, text in (("GITHUB_OUTPUT", line + "\n"),
                       ("GITHUB_STEP_SUMMARY", f"unit matrix: {'runs' if run else 'skipped'}: {reason}\n")):
        if env.get(name):
            with open(env[name], "a", encoding="utf-8") as handle:
                handle.write(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
