# Hosted CI scheduling (`unit` workflow)

This covers acceptance C1 of the factory sprint `factory-progress-and-completion`. It records what the
`.github/workflows/unit.yml` runs prove, which runs were redundant, what changed and what stays. CI runs no model, so
everything here is runner time and wait, accounted separately from model usage.

## What the controller relies on

- **Reviewed source H.** Readiness (`readiness`) reads the check runs on H (`commit_checks(H)`) in two ways:
  - Every *required* status check of the target (from branch protection or rulesets) must be present on H and
    completed as success, neutral or skipped. A missing, pending or failing required context blocks readiness.
  - Any check run on H that concluded `failure`, `error`, `timed_out` or `cancelled` blocks readiness, required
    or not. A *pending* check that is not required does not block it.

  With no required checks on `main` (below), a pending optional Windows check on H does not hold readiness back,
  but a cancelled or failed one does. That is why a cancellation must never hit a run on H, and why the PR matrix
  for H is skipped only once H's own push results exist. Any commit at the branch head can become H, including an
  archive commit A after a resume or an amendment, so every pushed commit keeps its own Linux and Windows push
  run.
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

## Windows coverage

The Windows platform check retains the name used by the scope decision.
Three Windows jobs sort the complete discovery list and take every third
ID starting at indices 0, 1 and 2. The aggregate job independently discovers
the suite on Windows. It requires all three jobs to succeed and verifies
each manifest against its exact slice, checkout, platform, run and attempt.
A missing artifact, substituted ID, incomplete worker or failed exit fails
the platform check. Rerun the whole workflow together when retrying a failed
shard. A partial retry cannot borrow a manifest from an older attempt.

Each job keeps the 30-minute timeout. The unit runner reports the launch
selection reason, actual worker Git variant and batch timings without PATH
or private directories. Successful manifests include test IDs observed by
unittest and skip counts. Only the small JSON manifests are uploaded. The
full local gate and Ubuntu job still run the complete suite in one invocation.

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
- **Added cost.** The `scope` job runs only for pull requests, on ubuntu. Measured durations for the earlier
  revisions, which decided without waiting for results:
  - 6 s on `3acf98f` (PR run 47850870457, job started 15:11:00Z and completed 15:11:06Z);
  - 5 s on `51c3cce` (PR run 47858835389, job 146767078672, 15:49:47Z to 15:49:52Z).

  The final revision waits until the push run's two platform jobs have results. On the recorded history that
  would have been 8,880 ubuntu runner-seconds over the 11 duplicates: the time from each PR event until its push
  jobs finished, mostly the Windows job. Captured records: `docs/ci-evidence/51c3cce-and-3acf98f.json`.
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
2. **Completed source results.** `agent_review/ci_scope.py` asks GitHub, using the job's read-only token
   (`actions: read`), for a `push` run of this same workflow file for exactly the head SHA. Both
   `unit (ubuntu-latest)` and `unit (windows-latest)` must have completed with `success` or `failure`. A failure
   counts, because it is visible on that source.
   - Queued or running jobs are not results. The scope job waits for them, polling every 30 s for up to 45 minutes
     (job timeout 50 minutes).
   - A cancelled or skipped job, a push run that ended without both results, or no result in time means no
     coverage, and the PR matrix runs.
   - Coverage belongs to the head SHA's own push run. A later commit on the branch, such as an archive commit A
     after H, cannot stand in for it or take it away.

   The step summary names the run and both job IDs with their results. An earlier draft accepted pending jobs
   behind a recovery workflow. It was withdrawn because an archive push could leave H without results and a retry
   could dispatch twice.

Everything else runs both platforms. That includes:
- different trees (a moved base, or the same source on a stacked base whose tip it lacks);
- forks;
- no push run, a push run without both results within the wait, or a cancelled or skipped platform job;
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

On the recorded history, the 11 duplicate PR matrices would have been skipped:
- 10,794 s of Windows runner time and 940 s of ubuntu runner time (11,734 s gross);
- against about 8,880 s of ubuntu time spent by `scope` waiting for the push results;
- about 2,850 runner-seconds net.

The repository is public, so GitHub does not bill standard runners and the effect is runner capacity. A Windows
runner, the long pole of every run, is freed for about 18 minutes per duplicate. The time until a head has its
complete set of checks becomes the push run's own duration, a median of 863 s against 1,096 s with duplicates,
because the PR's check completes when the push results exist.

This is a projection under the final policy. Report production effects as measured from new run records after
adoption, not from this estimate.
