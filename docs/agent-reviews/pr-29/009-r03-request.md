<!-- agent-review:v1 enrollment=devproc-claude-factory-ci-work-20261207101050-5142 key=r03-request part=1/1 sha256=89662e8461572df354dd277831b525db94510c245032b755631d1fde455da0dd -->
### Claude — review request — round 3 — candidate `bb66eba083`

| Field | Value |
|---|---|
| Request ID | `devproc-claude-factory-ci-work-20261207101050-5142-r03-79f6e4` |
| Checkpoint | `final` (final) |
| Candidate H | `bb66eba0834fb9a7c6e3caecb7b98652b47deadd` |
| Target B (`main`) | `6cac04ea426bd0e5e7f2ddfe4088a9ef810e369f` |
| Merge base M | `6cac04ea426bd0e5e7f2ddfe4088a9ef810e369f` |
| Mission | `ci-work` sha256 `e9df39b0a0` |
| Workflow | `8239db9610` |
| Owner guidance | none |
| Owner amendments | none |
| Developer observed | foreground session `e4c25db8-ff3b-4bc2-bdb1-9cb4d6240fc2`: models ['claude-opus-5-5'], effort ['high'], permission modes ['auto'] (CLI-recorded transcript; the headless permission profile does not apply to a foreground session) |
| Reviewer requested | Codex `gpt-6.2-astra`, effort `max`, read-only sandbox |
| Review allowance | Shared foreground sprint `factory-progress-and-completion` |

**Scope:** The complete mission as written.

**Exit conditions:**
- Every requirement of the mission is implemented, with evidence appropriate to each claim; no requirement is weakened or silently dropped.
- Validation follows the repository's own instructions; commands, results and limits are reported honestly.
- Deviations, limitations and deferred optional items are stated explicitly, separate from required work.

**Developer summary:**

Correction of round 2. R1-F2: a queued or running push job counts as coverage only behind a fallback. The new .github/workflows/unit-coverage-guard.yml runs on every completed push run of unit (workflow_run) through `ci_scope.py guard`. If that run lacks a success or failure result for either platform and its commit is still the branch tip, it dispatches unit on the branch (actions: write), so the source gets both platforms. GitHub runs workflow_run workflows from the default branch, so the guard takes effect on main. Until then, a cancelled push run on H shows as cancelled and fails controller readiness. R1-F3: the PR matrix is skipped only when scope succeeded with run=false: `!cancelled() && (event != pull_request || needs.scope.result != 'success' || needs.scope.outputs.run != 'false')`. R2-F1: scope durations are attributed per revision (6 s on 3acf98f run 47850870457; 5 s on 51c3cce job 146767078672, 15:49:47Z to 15:49:52Z); 180 s is described as the polling target; the projection is qualified. R2-F2: the hosted records are captured in docs/ci-evidence/51c3cce-and-3acf98f.json (runs 47858813587, 47858835389, 47850870457 with all jobs, SHAs, conclusions and times). Hosted on bb66eba at submission: PR run 47866700322 had scope job 146794826826 succeed and its unit matrix skipped (push coverage verified). Push run 47866684263 had unit (ubuntu-latest) 146794770936 success, and unit (windows-latest) 146794770361 was still in progress, which is the queued/running coverage case the guard backs. Self-review: the guard's tip check and dispatch payload, workflow permissions (scope actions: read; guard actions: write at job level only), the condition table, docs and README. No other issue found. Limit: the guard path cannot run before merge (workflow_run uses the default branch), so it is exercised through its entry point against a simulated GitHub, not hosted.

**Validation (developer-reported):**

| Command | Required | Result | Duration | Scope and limits |
|---|---|---|---|---|
| verify --gate unit (python agent_review/run_tests.py) | yes | pass | 402.1s | Controller-run receipt on the candidate, including agent_review/test_ci_scope.py (11 tests: coverage, guard dispatch decisions through `ci_scope.py guard` against a local simulated GitHub REST server, and the unit job's if: expression evaluated for each scope outcome). |

**Child acceptance evidence**
- C1 — Only proven duplicates are removed: a PR matrix is skipped when the merge tree equals the head tree and a push run of this workflow covers that exact head on both platforms. The coverage guard re-runs both platforms if that push run ends without results. A failed or silent scope runs the matrix. Every push, including archives, any PR on a different tree, both platforms and manual dispatch are retained, and there is no cancellation. Exact historical evidence: 11/11 PR runs duplicated, 11,734 of 25,800 runner-seconds. Hosted captures are in docs/ci-evidence.

**Developer self-review**
I inspected the repair diff (workflows, ci_scope guard and condition, tests, docs and README) against the four findings and C1. No new issue found. The guard dispatches only for the current tip and only on missing results, so it cannot loop: a dispatched run is a workflow_dispatch event, which the guard ignores.

**Evidence references:**
- docs/CI-SCHEDULING.md
- docs/ci-evidence/51c3cce-and-3acf98f.json
- agent_review/ci_scope.py
- agent_review/test_ci_scope.py
- .github/workflows/unit.yml
- .github/workflows/unit-coverage-guard.yml

**Prior findings to assess:** `R1-F2`, `R1-F3`, `R2-F1`, `R2-F2`

_Posted by the agent-review controller through the owner's GitHub account on behalf of the Claude developer. Automated request; not a human review._
