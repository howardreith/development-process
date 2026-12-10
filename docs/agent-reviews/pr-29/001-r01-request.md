<!-- agent-review:v1 enrollment=devproc-claude-factory-ci-work-20261207101050-5142 key=r01-request part=1/1 sha256=5f499035fe522895fb1750b448443c4a3a1ff6f89f62a38dd6b108f6435c6612 -->
### Claude — review request — round 1 — candidate `3acf98f3c4`

| Field | Value |
|---|---|
| Request ID | `devproc-claude-factory-ci-work-20261207101050-5142-r01-eb6c31` |
| Checkpoint | `final` (final) |
| Candidate H | `3acf98f3c479375efd1035db0270cc20341b4cf4` |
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

C1 (CI efficiency). Evidence was recorded from GitHub's workflow-run and job APIs for all 27 runs of the unit workflow (2026-12-05 to 2026-12-07); the reconstruction method and limits are in docs/CI-SCHEDULING.md. 12 of 15 source heads had both a push and a PR run. For 7 of the 11 completed pairs, the PR base tip was contained in the head, so the PR merge tree was the push run's tree: 7,394 of 25,800 runner-seconds (about 29%) were spent re-running identical files on the same two platforms. In the other 4, main had moved, so those PR runs were distinct integration results. No run was superseded while running (0 overlapping pairs), so cancellation is NOT added: it would save nothing measured and could cancel a run on a reviewed source, and the controller's readiness treats a cancelled run on H as failing. Changes: (1) unit.yml gains a 'scope' job (ubuntu, fetch-depth 2) that runs agent_review/ci_scope.py. The two-platform matrix is skipped only when the pull request's merge-commit tree is byte-identical to its head tree and the head is a claude/** branch of this repository, whose push run tests exactly that tree. Forks, other branches, a moved base, a stacked base, an unreadable tree or any script error all run the matrix (fail toward running). The step summary names the head whose push run carries the proof. (2) push gains paths-ignore docs/agent-reviews/**, so the controller's archive-only commit A (a pure addition of records after reviewed source H) starts no push run. The suite reads nothing under docs/: run_tests.py discovers only agent_review/test_*.py in temporary repos, and the one test that uses the repository root imports agent_review/test_live_smoke.py. Kept: push runs at the exact source, PR runs whose merge tree differs (including the same source on a stacked base, whose tip is the predecessor's archive), both platforms and workflow_dispatch. Runner minutes and wait are reported separately from model usage (CI runs no model). Hosted evidence on this PR's own head 3acf98f: push run 47850790448 ran scope, then unit on ubuntu and windows (success); PR run 47850870457 ran scope (success) and skipped unit, because the merge tree equals the head tree. Self-review: I inspected the workflow (expression injection avoided: PR fields enter through env, not inline script), the decision script and the tests. No defect found. Limit: the stacked-base case is exercised by local Git reproduction of the merge ref; the first stacked factory child PR will show it hosted.

**Validation (developer-reported):**

| Command | Required | Result | Duration | Scope and limits |
|---|---|---|---|---|
| verify --gate unit (python agent_review/run_tests.py) | yes | pass | 424.9s | Controller-run receipt on 3acf98f; includes agent_review/test_ci_scope.py (5 tests: same tree skipped; moved base runs; same source on a stacked base with unshared archive records runs, the same source on a contained base skips; fork, non-claude branch and unreadable trees run; push and manual always run). Real temp Git reproduces GitHub's --no-ff merge ref; the script runs through its public entry point with the workflow's env and GITHUB_OUTPUT/GITHUB_STEP_SUMMARY files. |
| gh run list --branch claude/factory-ci-work + jobs API | no | pass | n/a | Hosted: push run 47850790448 scope+unit(ubuntu, windows) success; PR run 47850870457 scope success, unit skipped. Both on 3acf98f. |
| scratch ci_audit.py over the 27 recorded runs | no | pass | 1 min | Reconstructs base tips from base-branch history at run creation; GitHub does not retain refs/pull/N/merge, so this is labeled a reconstruction. |

**Child acceptance evidence**
- C1 — Redundant work removed where proven: a PR matrix whose merge tree equals the pushed head tree (7 of 11 recorded pairs, 7,394 runner-seconds), and push runs of archive-only commits. Retained: exact-source push runs, PR integration results on moved or stacked bases, both platforms, workflow_dispatch. Cancellation is not added because 0 superseded-while-running runs were recorded and a cancelled run on H fails readiness. Proof: test_ci_scope.py (real Git, same-source/different-base case included) and hosted runs 47850790448 / 47850870457 on 3acf98f. Rationale and evidence: docs/CI-SCHEDULING.md.

**Developer self-review**
I inspected the full diff: unit.yml (triggers, job dependency, matrix names unchanged so check names stay unit (os)), ci_scope.py (fail-open on every error path), the tests and the document. I checked the controller's readiness path: a skipped job's conclusion is accepted, cancelled is not, so nothing cancels. No issues found. Limit: production savings are an estimate from history; report later measured effects from new run records.

**Evidence references:**
- docs/CI-SCHEDULING.md
- agent_review/ci_scope.py
- agent_review/test_ci_scope.py
- .github/workflows/unit.yml

_Posted by the agent-review controller through the owner's GitHub account on behalf of the Claude developer. Automated request; not a human review._
