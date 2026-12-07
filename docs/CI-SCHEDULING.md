# Hosted CI scheduling (`unit` workflow)

This covers acceptance C1 of the factory sprint `factory-progress-and-completion`. It records what the
`.github/workflows/unit.yml` runs prove, which runs were redundant, what was removed and what stays.

## What the controller relies on

- **Reviewed source H.** Readiness reads every check run on H (`readiness` → `commit_checks(H)`). Each run must
  have completed as success, neutral or skipped. A `failure`, `error`, `timed_out` or `cancelled` run on H blocks
  readiness. So a run on H must never be cancelled while it is still needed.
- **Archive commit A.** After review the controller pushes A, a pure addition of `docs/agent-reviews/pr-<N>/`
  records. Readiness verifies that H..A holds only those additions. It does not read checks on A.
- **Branch protection.** `main` has none, and there are no rulesets (`gh api …/branches/main/protection` returns
  404 "Branch not protected"; the rulesets list is `[]`, both as of 2026-12-07). No check context is required by
  name.

## What each event tests

| Event | Tree tested | Distinct obligation |
|---|---|---|
| `push` to `claude/**` | The pushed head exactly | Yes. This is the exact-source proof for H. |
| `pull_request` | GitHub's merge of the head into the base (`refs/pull/N/merge`) | Only when that tree differs from the head tree. |
| `workflow_dispatch` | The selected ref | Yes, by explicit request. |

When the base tip is already contained in the head, the merge commit's tree is the head's tree. The PR run then
executes the same suite on the same files as the push run of that head, on the same two platforms. When the base
has moved, or a stacked base holds commits the head lacks, the trees differ. The PR run is then an integration
result and must run.

## Recorded evidence (2026-12-05 to 2026-12-07, all 27 `unit` runs)

Sources:
- GitHub workflow-run and job APIs. Runner time is the sum of job durations, both platforms included.
- PR base branches from `gh pr list`.
- Base tips at run time, reconstructed as the last base-branch commit before the run's creation (`git log -1
  --before`). This is a labeled reconstruction: GitHub does not retain the merge ref.

- 15 source heads. 12 had both a push and a PR run (11 completed, 1 was running at capture).
- Of the 11 completed pairs, the base was contained in the head for **7**: their PR runs tested the push run's
  tree. These are `f9bf11f`, `6814045`, `864ddaa`, `8858bec`, `4930f9d`, `5afd513` and `cb12008`. Those PR runs
  used **7,394 runner-seconds** of 25,800 in total (about 29%).
- For the other **4** (`80c7117`, `e783fe9`, `c3741c3`, `554e631`), `main` had moved. Their PR runs tested a
  merged tree and stay.
- Wall-clock: median 1,022 s per run, maximum 1,172 s. Push and PR runs of a head started together, so removing
  the duplicate saves runner minutes and queue capacity, not the developer's wait for the push result.
- Model usage is not involved: CI runs no model.
- No push or PR run was superseded by a newer run of the same branch while still running (0 overlapping pairs).
- No run has yet been triggered by an archive-only commit: no enrollment finalized while the workflow existed.

## Changes

1. **Skip a PR matrix that repeats the push run.** A small `scope` job runs on ubuntu and checks out the merge
   commit plus its head parent. It then runs `agent_review/ci_scope.py`, which compares the merge tree with the
   head tree. The `unit` matrix is skipped only when all of these hold:
   - the trees are identical;
   - the head is a `claude/**` branch of this repository, so a push run of it exists.

   In every other case the matrix runs, including forks, other branches, a moved base, a stacked base, an
   unreadable tree, or any script error. A skipped job reports `skipped`, which readiness accepts. The step
   summary names the head commit whose push run carries the proof.
2. **No push run for archive-only pushes** (`paths-ignore: docs/agent-reviews/**`). Such a push adds only
   controller records after H. The suite reads nothing under `docs/`:
   - `run_tests.py` discovers only `agent_review/test_*.py`;
   - the tests build their own temporary repositories;
   - the only test that uses the repository root imports `agent_review/test_live_smoke.py`.

   The result for A is therefore the result for H, and H's own runs are unaffected. Without this, every finalize
   would start a full two-platform push run on A.

## Kept, and why

- Push runs of every non-archive `claude/**` push. They are the exact-source proof at H.
- PR runs whose merge tree differs from the head. These cover a moved `main` and stacked bases, such as a child
  PR based on its predecessor's branch, whose tip is the predecessor's archive commit.
- Both platforms in every matrix that runs.
- `workflow_dispatch`, unchanged.
- **No cancellation.** `cancel-in-progress` was not added. The record shows no superseded run still in progress,
  so cancellation would save nothing measured. It would also add a way to cancel a run on a commit that becomes,
  or still is, a reviewed source: a cancelled run on H blocks readiness.

## Expected effect

On the recorded history, about 7,400 of 25,800 runner-seconds (about 29%) would not have run. During a sprint,
each finalize also avoids one two-platform push run of about 2,000 runner-seconds. Report later production effects
as measured from new run records, not from this estimate.
