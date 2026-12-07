# Hosted CI scheduling (`unit` workflow)

This covers acceptance C1 of the factory sprint `factory-progress-and-completion`. It records what the
`.github/workflows/unit.yml` runs prove, which runs were redundant, what changed and what stays. CI runs no model, so
everything here is runner time and wait, accounted separately from model usage.

## What the controller relies on

- **Reviewed source H.** Readiness reads every check run on H (`readiness` → `commit_checks(H)`). Each run must
  have completed as success, neutral or skipped. A `failure`, `error`, `timed_out` or `cancelled` run blocks
  readiness. Any commit at the branch head can become H, including an archive commit A after a resume or an
  amendment. So every pushed commit keeps its own Linux and Windows push run.
- **Branch protection.** `main` has none and there are no rulesets (`gh api …/branches/main/protection` returns
  404 "Branch not protected"; the rulesets list is `[]`, as of 2026-12-07). No check context is required by name.

## What each event tests

| Event | Tree tested | Checks attached to |
|---|---|---|
| `push` to `claude/**` | The pushed head exactly | The head SHA |
| `pull_request` | GitHub's merge commit of the head into the base (`refs/pull/N/merge`) | The head SHA |
| `workflow_dispatch` | The selected ref | That ref's SHA |

When the base is already contained in the head, the merge commit's tree is the head's tree. The PR jobs then run
the same suite on the same files and platforms as the push jobs, and attach to the same SHA. When the base holds
commits the head lacks (a moved `main`, or a stacked base whose tip is its predecessor's archive commit), the trees
differ and the PR run is an integration result.

## Recorded evidence (all 27 `unit` runs, 2026-12-05 to 2026-12-07)

Every value below comes from GitHub records. The base each PR run actually tested comes from its checkout log, whose
merge commit is titled `Merge <head> into <base>` (`gh run view <id> --log`). Earlier drafts of this document
reconstructed bases from branch history; that method could pick a feature commit before it landed and was
replaced. Runner time is the sum of job durations from the jobs API, both platforms included.

- 25 completed runs used **25,800 runner-seconds**. 11 source heads had a completed push run and a completed PR run.
- In **all 11 PR runs** the tested base was contained in the head, so the merge tree was the head tree. Each PR
  run's two platform jobs repeated the push run's jobs on the same SHA with the same results: **11,734
  runner-seconds (45.5%)**, gross.
- **Stacked drafts are among them.** `claude/stale-enrollments` was stacked on `claude/cancel-refusals`. Its PR runs
  tested `f9bf11f` into `6814045`, `80c7117` into `8858bec` and `c3741c3` into `554e631`, each the stacked base's head
  at that time. The others are normal drafts against `main`.
- No recorded PR run tested a base the head lacked, so no hosted record shows a distinct integration tree. The
  scheduler runs such a PR (`test_ci_scope.py` reproduces the merge ref with real Git for a moved base and for a
  stacked base whose tip is an archive commit).
- **Wait.** Push and PR runs of a head started together. The time until all of a head's checks finished had a median
  of 1,096 s (max 1,930 s). The push run alone had a median of 863 s (max 1,107 s). Removing the duplicate shortens
  the wait for a complete set of checks; the push result itself is not faster.
- **Added cost.** The `scope` job runs only for pull requests, on ubuntu. Measured durations:
  - 6 s for the first revision (`3acf98f`, PR run 47850870457, job started 15:11:00Z and completed 15:11:06Z);
  - 5 s for the coverage-checking revision (`51c3cce`, PR run 47858835389, job 146767078672, 15:49:47Z to
    15:49:52Z).

  180 s is the polling target used while waiting for a push run to become visible. It is not a measured bound. The
  guard adds one short ubuntu job per completed push run. Captured records:
  `docs/ci-evidence/51c3cce-and-3acf98f.json`.
- No push or PR run was superseded by a newer run of the same branch while still running (0 overlapping pairs).

| Head (source) | PR run: tested merge = head into base | PR jobs (ubuntu / windows) | Push run | Push jobs (ubuntu / windows) | PR runner-s |
|---|---|---|---|---|---|
| `f9bf11f0b2` claude/stale-enrollments | 47680998713: `a37bab4` = `f9bf11f` into `6814045` (contained) | 146181767673 success @f9bf11f / 146181767182 success @f9bf11f | 47680991520 | 146181746240 success @f9bf11f / 146181746589 success @f9bf11f | 988 |
| `6814045c0d` claude/cancel-refusals | 47680359092: `7a79c8d` = `6814045` into `0e0bf62` (contained) | 146179735323 success @6814045 / 146179735081 success @6814045 | 47680354181 | 146179719435 success @6814045 / 146179719287 success @6814045 | 1183 |
| `80c71174a0` claude/stale-enrollments | 47671211640: `8673fef` = `80c7117` into `8858bec` (contained) | 146150520695 success @80c7117 / 146150520487 success @80c7117 | 47671205237 | 146150500979 success @80c7117 / 146150500781 success @80c7117 | 1148 |
| `864ddaacde` claude/reviewer-early-abort | 47670584090: `009e6a0` = `864ddaa` into `0e0bf62` (contained) | 146148506726 success @864ddaa / 146148507058 success @864ddaa | 47670578522 | 146148489821 success @864ddaa / 146148489605 success @864ddaa | 1253 |
| `8858bec22b` claude/cancel-refusals | 47670554703: `3c8ae2a` = `8858bec` into `0e0bf62` (contained) | 146148414628 success @8858bec / 146148414426 success @8858bec | 47670549276 | 146148397746 success @8858bec / 146148397499 success @8858bec | 1209 |
| `e783fe91dd` claude/reviewer-early-abort | 47571184141: `8461faa` = `e783fe9` into `e85c2ee` (contained) | 145834135023 success @e783fe9 / 145834135268 success @e783fe9 | 47571180039 | 145834122019 success @e783fe9 / 145834121763 success @e783fe9 | 1090 |
| `c3741c3742` claude/stale-enrollments | 47571182831: `4c2c428` = `c3741c3` into `554e631` (contained) | 145834130763 success @c3741c3 / 145834130419 success @c3741c3 | 47571177008 | 145834112289 success @c3741c3 / 145834112044 success @c3741c3 | 858 |
| `554e631e60` claude/cancel-refusals | 47571179075: `22dc499` = `554e631` into `e85c2ee` (contained) | 145834118905 success @554e631 / 145834118698 success @554e631 | 47571174099 | 145834102832 success @554e631 / 145834103155 success @554e631 | 1244 |
| `4930f9dc2c` claude/review-loop-progress | 47571176736: `ff413cd` = `4930f9d` into `e85c2ee` (contained) | 145834111206 success @4930f9d / 145834111383 success @4930f9d | 47571171895 | 145834095503 success @4930f9d / 145834095870 success @4930f9d | 785 |
| `5afd513c49` claude/test-infra | 47560055638: `94af4e0` = `5afd513` into `5c12356` (contained) | 145799011503 success @5afd513 / 145799011330 success @5afd513 | 47560049697 | 145798992919 success @5afd513 / 145798992661 success @5afd513 | 781 |
| `cb12008949` claude/test-infra | 47555926122: `c2ae31b` = `cb12008` into `5c12356` (contained) | 145786016176 success @cb12008 / 145786015988 success @cb12008 | 47554619139 | 145781882510 success @cb12008 / 145781882259 success @cb12008 | 1195 |

## Changes

The only change: a pull request's two-platform matrix is skipped when, and only when, both of these hold:

1. **Same tree.** The merge commit's tree equals the head's tree. The `scope` job checks out the merge commit and
   its head parent.
2. **Source coverage, backed by a guard.** `agent_review/ci_scope.py` asks GitHub, using the job's read-only token
   (`actions: read`), for a `push` run of this same workflow file for exactly the head SHA. That run must have
   scheduled both `unit (ubuntu-latest)` and `unit (windows-latest)`, and neither may be skipped or cancelled. A
   failed job counts as coverage, because the failure is visible on that source. The step summary names the run and
   job IDs.

   Jobs that are still queued or running count only because of the fallback.
   `.github/workflows/unit-coverage-guard.yml` runs when each push run of `unit` completes (`workflow_run`). If that
   run ended without a success or failure result for both platforms, and its commit is still the branch tip, it
   dispatches `unit` on the branch (`ci_scope.py guard`, `actions: write`). That dispatched run tests the same head
   tree on both platforms. So a skipped PR matrix never leaves a reviewable source without Linux and Windows
   results. GitHub runs `workflow_run` workflows from the default branch's definition, so the guard takes effect
   once this change is on `main`. Until then, a cancelled push run on H still shows as `cancelled` and fails the
   controller's readiness check; it is never silently passed.

Everything else runs both platforms. That includes:
- different trees (a moved base, or the same source on a stacked base whose tip it lacks);
- forks;
- no push run, an incomplete push run, or a cancelled push run;
- an unreadable tree or an unavailable API;
- a failed, cancelled or silent `scope` job, whatever output it left. The matrix condition is
  `!cancelled() && (event != pull_request || needs.scope.result != 'success' || needs.scope.outputs.run != 'false')`.

Push and manual runs never wait for `scope`, which is skipped for them.

## Kept, and why

- **Every push run, archive commits included.** Any pushed commit can become the reviewed source. An earlier draft
  skipped archive-only pushes and was withdrawn for that reason.
- **PR runs whose merge tree differs from the head.** They are the integration results for moved and stacked bases.
- **Both platforms** in every matrix that runs.
- **`workflow_dispatch`**, unchanged.
- **No cancellation.** `cancel-in-progress` was not added. The record shows no superseded run still in progress, so
  cancellation would save nothing measured. It would also add a way to cancel a run on a commit that is, or later
  becomes, a reviewed source, and a cancelled run on H blocks readiness.

## Expected effect

On the recorded history, the 11 duplicate PR matrices (11,734 of 25,800 runner-seconds, gross) would have been
skipped, against about 5 to 6 s of `scope` per pull-request event and one short guard job per push run. A guard
dispatch re-runs both platforms (about the same cost as the matrix it replaces) only when a push run ends without
both results, which no recorded run did. This is a projection under the final policy: coverage is established by
the push run plus the guard on `main`. Report production effects as measured from new run records after adoption,
not from this estimate.
