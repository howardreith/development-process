<!-- agent-review:v1 enrollment=devproc-claude-factory-ci-work-20261207101050-5142 key=r04-request part=1/1 sha256=bbe7d5aa0d706a487f78804bb4105795938efb2a74f39d99cdb993643ea5322a -->
### Claude — review request — round 4 — candidate `abf2f58d22`

| Field | Value |
|---|---|
| Request ID | `devproc-claude-factory-ci-work-20261207101050-5142-r04-5580b2` |
| Checkpoint | `final` (final) |
| Candidate H | `abf2f58d22d9dbd2d2737304def14c87000a6a4f` |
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

Correction of round 3, in abf2f58. The coverage-guard workflow is withdrawn. A PR matrix is now skipped only when the head SHA's own push run of unit has COMPLETED results (success or failure) on both platforms; the scope job waits for them, up to 45 minutes. Otherwise the matrix runs: pending, cancelled or skipped jobs, a run that ended without both results, or no result in time. Nothing is ever dispatched, so there is no repeated recovery, and an archive commit after H can neither stand in for nor remove H's results. The workflow-text evaluation test is replaced by behavior evidence at the entry point. Costs are restated honestly for the waiting policy. Terminal hosted records for the exact candidate abf2f58 (GitHub REST, captured after both runs completed): pull_request run 47874509939 (.github/workflows/unit.yml) head_sha abf2f58d22d9dbd2d2737304def14c87000a6a4f completed/success: scope job 146822469248 completed/success @abf2f58d22d9 2026-12-07T17:05:42Z..2026-12-07T17:25:16Z; unit job 146836649907 completed/skipped @abf2f58d22d9 2026-12-07T17:25:17Z..2026-12-07T17:25:16Z | push run 47874492228 (.github/workflows/unit.yml) head_sha abf2f58d22d9dbd2d2737304def14c87000a6a4f completed/success: unit (ubuntu-latest) job 146822410002 completed/success @abf2f58d22d9 2026-12-07T17:05:38Z..2026-12-07T17:07:00Z; unit (windows-latest) job 146822410820 completed/success @abf2f58d22d9 2026-12-07T17:05:38Z..2026-12-07T17:25:09Z; scope job 146822412424 completed/skipped @abf2f58d22d9 2026-12-07T17:05:36Z..2026-12-07T17:05:36Z The PR scope log: 'run=false (the merge tree is the head tree 1a49ab5e810c; push run 47874492228 of .github/workflows/unit.yml has both platform results on abf2f58d22d9: unit (ubuntu-latest) job 146822410002 success, unit (windows-latest) job 146822410820 success)'. The scope job waited 17:05:42Z to 17:25:16Z (19.6 min) for the Windows push job, which finished at 17:25:09Z, then skipped the duplicate matrix. Self-review: the coverage loop's pending versus finished logic and its timeout, the workflow (no guard, 50-minute scope timeout), tests, the CI guide and README. No further defect found. Limit: the matrix-runs-after-a-failed-scope rule is enforced by unit.yml's job condition; it is evidenced by source inspection and by the entry point's nonzero exit, not by a hosted failed-scope run.

**Validation (developer-reported):**

| Command | Required | Result | Duration | Scope and limits |
|---|---|---|---|---|
| verify --gate unit (python agent_review/run_tests.py) | yes | pass | 460.2s | Controller-run receipt on abf2f58, including agent_review/test_ci_scope.py (9 tests). |

**Child acceptance evidence**
- C1 — Only proven duplicates are removed: a PR matrix whose merge tree equals the head tree is skipped only once the head's own push run has completed Linux and Windows results. Every push, including archives, PRs on different trees, both platforms and manual dispatch are retained, with no cancellation and no dispatch. Evidence: exact historical records (11/11 duplicates) and terminal hosted records for abf2f58 in this report; costs and capacity effects in docs/CI-SCHEDULING.md.

**Developer self-review**
I inspected the repair diff against the four findings and C1. The scope job's worst-case cost is bounded by the 45-minute wait and the 50-minute timeout. Its expected cost on the recorded history (about 8,880 ubuntu-seconds of waiting for 11 duplicates) is reported next to the avoided 10,794 Windows and 940 ubuntu seconds.

**Repair diagnosis for R1-F2**
- underlying blocker — The skip decision trusted that a push run would produce both platform results, instead of observing them.
- why repairs failed — The first repair accepted scheduled jobs as coverage. The second backed pending jobs with a post-hoc dispatch guard, which lost H when an archive push moved the branch tip and could dispatch twice on a retry.
- required property — The PR matrix for H is skipped only when H's own push run already has completed success or failure results for both platforms; otherwise it runs.
- changed approach — The scope job waits (bounded, 45 min) for the push results of exactly H and decides only on completed results. The guard workflow and every automatic dispatch are removed, so there is nothing to bind across branch movement or to repeat.
- new evidence — Unit tests for pending, then cancelled, then completed results, and an archive-successor run that cannot stand in for H. Hosted on abf2f58: scope job 146822469248 waited until the windows push job 146822410820 completed (success) and only then skipped (run=false naming both job IDs).

**Evidence references:**
- docs/CI-SCHEDULING.md
- docs/ci-evidence/51c3cce-and-3acf98f.json
- agent_review/ci_scope.py
- agent_review/test_ci_scope.py
- .github/workflows/unit.yml

**Prior findings to assess:** `R1-F2`, `R2-F2`, `R3-F1`, `R3-F2`

_Posted by the agent-review controller through the owner's GitHub account on behalf of the Claude developer. Automated request; not a human review._
