#!/usr/bin/env python3
"""Hosted CI scheduling for this repository's `unit` workflow (acceptance C1). See docs/CI-SCHEDULING.md.

A `pull_request` run tests GitHub's merge of the head into the base; a `push` run tests the head itself. The PR's
two-platform matrix is skipped only when both hold:
- the merge commit's tree is exactly the head's tree (the base is already contained in the head), so the two runs
  would execute the same tests on the same files; and
- the head already HAS both platform results: a `push` run of this same workflow file for exactly the head SHA whose
  `unit (ubuntu-latest)` and `unit (windows-latest)` jobs completed with `success` or `failure` (a failure counts: it
  is visible on that source). Queued or running jobs are not results; the scope job waits for them (up to
  SCOPE_COVERAGE_WAIT_S, default 45 minutes). A cancelled or skipped job, or no result in time, is no coverage.
Otherwise the matrix runs: the trees differ (the base moved, a stacked base holds commits the head lacks), the head
is in another repository, the coverage is absent or cannot be read, or anything fails. This job runs only for pull
requests; push and manual runs always run the matrix, and the workflow runs it unless this job succeeded with a
`false` decision.

    python agent_review/ci_scope.py    # in the workflow: reads GITHUB_* and SCOPE_* variables, writes run=true|false

Standard library only. Any decision error decides `run=true`: the scheduler can only remove proven duplicates.
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import time
import urllib.request

PLATFORM_JOBS = ("unit (ubuntu-latest)", "unit (windows-latest)")
WORKFLOW_PATH = ".github/workflows/unit.yml"
RESULTS = ("success", "failure")
UNUSABLE = ("cancelled", "skipped", "timed_out", "action_required", "stale", "neutral", "startup_failure")
PUSH_BRANCH_PREFIX = "claude/"  # unit.yml's push filter: claude/**
DEFAULT_WAIT_S = 45 * 60


def tree(git_dir, rev):
    proc = subprocess.run(["git", "-C", git_dir, "rev-parse", "--verify", "--quiet", f"{rev}^{{tree}}"],
                          capture_output=True, text=True)
    return proc.stdout.strip() if proc.returncode == 0 else None


def github_get(token, api="https://api.github.com"):
    """A minimal authenticated GET for the GitHub REST API (the workflow's GITHUB_TOKEN, read-only)."""
    def get(path):
        request = urllib.request.Request(f"{api}/{path.lstrip('/')}", headers={
            "Authorization": f"Bearer {token}", "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2022-11-28", "User-Agent": "agent-review-ci-scope"})
        with urllib.request.urlopen(request, timeout=30) as response:
            return json.loads(response.read().decode("utf-8"))
    return get


def source_coverage(get, repo, head_sha, wait_s=DEFAULT_WAIT_S, poll_s=30, sleep=time.sleep, clock=time.monotonic,
                    head_ref=None):
    """(covered, detail): whether a push run of this workflow for exactly head_sha has COMPLETED both platform jobs
    with a result (success or failure). Waits only while a viable push run can still supply them: a branch outside
    the push filter gets no push run, and a run with a platform job that ended unusable (cancelled, skipped, timed
    out, ...) cannot supply both results, so the answer is immediate."""
    outside = head_ref is not None and not head_ref.startswith(PUSH_BRANCH_PREFIX)
    if outside:  # no push run will come for this branch: use existing results for the commit, never wait
        wait_s = 0
    deadline = clock() + wait_s
    while True:
        seen, pending, matched = "no push run of this workflow for the head", False, False
        runs = get(f"repos/{repo}/actions/runs?head_sha={head_sha}&event=push&per_page=30").get("workflow_runs", [])
        for run in runs:
            if run.get("path") != WORKFLOW_PATH or run.get("head_sha") != head_sha or run.get("event") != "push":
                continue
            matched = True
            jobs = {job.get("name"): job for job in get(f"repos/{repo}/actions/runs/{run['id']}/jobs?per_page=100")
                    .get("jobs", [])}
            results = {name: (jobs.get(name) or {}).get("conclusion") for name in PLATFORM_JOBS}
            if all(results[name] in RESULTS for name in PLATFORM_JOBS):
                return True, (f"push run {run['id']} of {WORKFLOW_PATH} has both platform results on {head_sha[:12]}: "
                              + ", ".join(f"{name} job {jobs[name].get('id')} {results[name]}"
                                          for name in PLATFORM_JOBS))
            unusable = [name for name in PLATFORM_JOBS if results[name] in UNUSABLE]
            unfinished = [name for name in PLATFORM_JOBS
                          if results[name] is None and (run.get("status") != "completed")]
            if unusable:
                seen = (f"push run {run['id']} cannot supply both results ("
                        + ", ".join(f"{name}: {results[name]}" for name in unusable) + ")")
            elif unfinished:
                pending = True
                seen = f"push run {run['id']} has no result yet for {', '.join(unfinished)}"
            else:
                seen = (f"push run {run['id']} ended without both results ("
                        + ", ".join(f"{name}: {results[name] or 'none'}" for name in PLATFORM_JOBS) + ")")
        if matched and not pending:
            return False, seen  # every push run of this head finished without both results: nothing to wait for
        if clock() >= deadline:
            if outside:
                return False, (f"branch {head_ref} is outside the push filter ({PUSH_BRANCH_PREFIX}**) and the "
                               f"commit has no completed push results ({seen})")
            return False, seen + f" after {int(wait_s)} s"
        sleep(poll_s)


def decide(event, git_dir=".", tested="HEAD", head_sha=None, head_repo=None, base_repo=None, coverage=None):
    """(run, reason) for one workflow run. `tested` is the commit the run checked out (for a pull request, GitHub's
    merge commit); head_sha is the pull request's head commit; coverage(head_sha) -> (covered, detail)."""
    if event != "pull_request":
        return True, f"{event} run: always runs"
    if not head_repo or head_repo != base_repo:
        return True, f"head repository {head_repo} is not {base_repo}: no push run of this source exists here"
    merged, head = tree(git_dir, tested), tree(git_dir, head_sha or "")
    if not merged or not head:
        return True, "the merge or head tree could not be read: running"
    if merged != head:
        return True, f"the merge tree {merged[:12]} differs from the head tree {head[:12]}: an integration result"
    covered, detail = coverage(head_sha) if coverage else (False, "no coverage check available")
    if not covered:
        return True, f"the merge tree is the head tree {head[:12]}, but its push results are missing ({detail})"
    return False, f"the merge tree is the head tree {head[:12]}; {detail}"


def main(env=os.environ):
    """Decide, then write the decision. A decision error decides run=true. A failure to write the output or summary
    exits nonzero: the job then fails, and the workflow runs the matrix whatever output was written."""
    try:
        token, repo = env.get("GITHUB_TOKEN"), env.get("GITHUB_REPOSITORY")
        wait_s = float(env.get("SCOPE_COVERAGE_WAIT_S") or DEFAULT_WAIT_S)
        coverage = (lambda sha: source_coverage(github_get(token, env.get("GITHUB_API_URL") or "https://api.github.com"),
                                                repo, sha, wait_s=wait_s, poll_s=float(env.get("SCOPE_POLL_S") or 30),
                                                head_ref=env.get("SCOPE_HEAD_REF"))) if token else None
        run, reason = decide(env.get("GITHUB_EVENT_NAME", ""), env.get("GITHUB_WORKSPACE", "."), "HEAD",
                             env.get("SCOPE_HEAD_SHA"), env.get("SCOPE_HEAD_REPO"), repo, coverage)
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
