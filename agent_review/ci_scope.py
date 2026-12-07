#!/usr/bin/env python3
"""Hosted CI scheduling for this repository's `unit` workflow (acceptance C1). See docs/CI-SCHEDULING.md.

A `pull_request` run tests GitHub's merge of the head into the base; a `push` run tests the head itself. The PR's
two-platform matrix is skipped only when both hold:
- the merge commit's tree is exactly the head's tree (the base is already contained in the head), so the two runs
  would execute the same tests on the same files; and
- matching source coverage is established on GitHub: a `push` run of this same workflow file for exactly the head
  SHA has scheduled both `unit (ubuntu-latest)` and `unit (windows-latest)`, neither skipped nor cancelled (a failure
  counts: it is visible on the reviewed source). The check waits briefly for that run to appear. A job that is still
  queued or running counts only because the coverage guard backs it: when that push run completes, the
  `unit-coverage-guard` workflow (`guard` below) re-runs both platforms on the branch tip if the run ended without
  both platform results, so a skipped PR matrix never leaves the source untested.
Otherwise the matrix runs: the trees differ (the base moved, a stacked base holds commits the head lacks), the head
is in another repository, the coverage cannot be found or read, or anything fails. This job runs only for pull
requests; push and manual runs always run the matrix, and the workflow runs it unless this job succeeded with a
`false` decision.

    python agent_review/ci_scope.py          # PR scope: reads GITHUB_* and SCOPE_* variables, writes run=true|false
    python agent_review/ci_scope.py guard    # coverage guard: reads GITHUB_* and GUARD_* variables

Standard library only. Any error decides `run=true`: the scheduler can only remove proven duplicates.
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


def source_coverage(get, repo, head_sha, wait_s=180, poll_s=10, sleep=time.sleep, clock=time.monotonic):
    """(covered, detail): whether a push run of this workflow for exactly head_sha scheduled both platform jobs
    (neither skipped nor cancelled). Polls until wait_s for the push run and its jobs to appear."""
    deadline = clock() + wait_s
    seen = "no push run of this workflow for the head yet"
    while True:
        runs = get(f"repos/{repo}/actions/runs?head_sha={head_sha}&event=push&per_page=30").get("workflow_runs", [])
        for run in runs:
            if run.get("path") != WORKFLOW_PATH or run.get("head_sha") != head_sha or run.get("event") != "push":
                continue
            if run.get("conclusion") in ("cancelled", "skipped"):
                seen = f"push run {run.get('id')} was {run.get('conclusion')}"
                continue
            jobs = {job.get("name"): job for job in get(f"repos/{repo}/actions/runs/{run['id']}/jobs?per_page=100")
                    .get("jobs", [])}
            missing = [name for name in PLATFORM_JOBS if name not in jobs]
            dropped = [name for name in PLATFORM_JOBS if name in jobs
                       and jobs[name].get("conclusion") in ("skipped", "cancelled")]
            if not missing and not dropped:
                return True, (f"push run {run['id']} of {WORKFLOW_PATH} covers {head_sha[:12]}: "
                              + ", ".join(f"{name} job {jobs[name].get('id')}" for name in PLATFORM_JOBS))
            seen = (f"push run {run['id']} " + (f"has no {', '.join(missing)} job yet" if missing
                                               else f"{', '.join(dropped)} was skipped or cancelled"))
        if clock() >= deadline:
            return False, seen
        sleep(poll_s)


def platform_results(get, repo, run_id):
    """{job name: conclusion} for the platform jobs of one workflow run."""
    jobs = get(f"repos/{repo}/actions/runs/{run_id}/jobs?per_page=100").get("jobs", [])
    return {job.get("name"): job.get("conclusion") for job in jobs if job.get("name") in PLATFORM_JOBS}


def guard(get, post, repo, run_id, head_sha, branch, workflow="unit.yml"):
    """(dispatched, reason) after a push run of the unit workflow completed: dispatch both platforms on the branch
    when that run ended without a success or failure result for each platform and its commit is still the tip."""
    results = platform_results(get, repo, run_id)
    missing = [name for name in PLATFORM_JOBS if results.get(name) not in ("success", "failure")]
    if not missing:
        return False, f"push run {run_id} has results for both platforms on {head_sha[:12]}"
    tip = (get(f"repos/{repo}/branches/{branch}").get("commit") or {}).get("sha")
    if tip != head_sha:
        return False, (f"push run {run_id} lacks {', '.join(missing)}, but {branch} moved to {str(tip)[:12]}: the "
                       "newer commit has its own runs")
    post(f"repos/{repo}/actions/workflows/{workflow}/dispatches", {"ref": branch})
    return True, (f"push run {run_id} ended without {', '.join(missing)} results on {head_sha[:12]}; dispatched "
                  f"{workflow} on {branch} so the source gets both platforms")


def github_post(token, api="https://api.github.com"):
    def post(path, body):
        request = urllib.request.Request(f"{api}/{path.lstrip('/')}", data=json.dumps(body).encode("utf-8"),
                                         method="POST", headers={
                                             "Authorization": f"Bearer {token}", "Accept": "application/vnd.github+json",
                                             "X-GitHub-Api-Version": "2022-11-28", "User-Agent": "agent-review-ci-scope",
                                             "Content-Type": "application/json"})
        with urllib.request.urlopen(request, timeout=30) as response:
            return response.status
    return post


def guard_main(env=os.environ):
    api = env.get("GITHUB_API_URL") or "https://api.github.com"
    token = env["GITHUB_TOKEN"]
    dispatched, reason = guard(github_get(token, api), github_post(token, api), env["GITHUB_REPOSITORY"],
                               env["GUARD_RUN_ID"], env["GUARD_HEAD_SHA"], env["GUARD_BRANCH"])
    print(("dispatched: " if dispatched else "no action: ") + reason)
    if env.get("GITHUB_STEP_SUMMARY"):
        with open(env["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8") as handle:
            handle.write(reason + "\n")
    return 0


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
        return True, f"the merge tree is the head tree {head[:12]}, but source coverage is not verified ({detail})"
    return False, f"the merge tree is the head tree {head[:12]}; {detail}"


def main(env=os.environ):
    try:
        token, repo = env.get("GITHUB_TOKEN"), env.get("GITHUB_REPOSITORY")
        wait_s = float(env.get("SCOPE_COVERAGE_WAIT_S") or 180)  # how long to wait for the push run to appear
        coverage = (lambda sha: source_coverage(github_get(token, env.get("GITHUB_API_URL") or "https://api.github.com"),
                                                repo, sha, wait_s=wait_s)) if token else None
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
    sys.exit(guard_main() if sys.argv[1:] == ["guard"] else main())
