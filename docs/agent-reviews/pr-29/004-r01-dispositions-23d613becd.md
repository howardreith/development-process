<!-- agent-review:v1 enrollment=devproc-claude-factory-ci-work-20261207101050-5142 key=r01-dispositions-23d613becd part=1/1 sha256=23d613becdf8ae05dd1d34e8aa7f11dadfe301493124a548cb44eb83479ac0c1 -->
### Claude — finding dispositions — round 1

Candidate after corrections: `51c3cce5a8f7c6d809127391cfd610d4bdf65ca2`

- **R1-F1** — `fixed` — commits: `51c3cce`
  paths-ignore removed: every push to claude/** runs the two-platform matrix, archive commits included, because any pushed commit can become the reviewed source. Hosted: push run 47858813587 ran unit (ubuntu-latest) 146767005094 and unit (windows-latest) 146767004382 on 51c3cce. docs/CI-SCHEDULING.md 'Kept' records the withdrawal and why.
- **R1-F2** — `fixed` — commits: `51c3cce`
  ci_scope.source_coverage asks GitHub, with the job's read-only token (actions: read), for a push run of .github/workflows/unit.yml at exactly the head SHA whose jobs include both unit (ubuntu-latest) and unit (windows-latest), neither skipped nor cancelled. It polls up to 180 s for the run to appear. The branch-name heuristic is gone. test_ci_scope: test_equal_tree_with_verified_push_coverage_skips_the_duplicate_matrix (run=false, the summary names run 11 and its job IDs, the API was called with head_sha and event=push). test_equal_tree_without_matching_coverage_runs covers no run, a missing windows job, a cancelled run, skipped jobs, another workflow's run and another SHA's run, all leading to run=true through the entry point; a failed job still counts as coverage. test_coverage_that_appears_while_waiting_is_found. Hosted: PR run 47858835389 logged the covering run and job IDs.
- **R1-F3** — `fixed` — commits: `51c3cce`
  scope has `if: github.event_name == 'pull_request'`. The unit condition is `!cancelled() && (github.event_name != 'pull_request' || needs.scope.outputs.run != 'false')`, so a failed, cancelled or output-less scope yields an output other than 'false' and the matrix runs. Push and dispatch skip scope and always run. Hosted: push run 47858813587 has scope skipped and both platforms scheduled and passing (the needs-skipped path). Script level: test_forks_unreadable_trees_missing_token_and_errors_run, where an unreachable API ('scope decision failed') leads to run=true. A hosted failure of the scope job was not induced; GitHub's documented semantics for !cancelled() and an empty needs output give the run.
- **R1-F4** — `fixed` — commits: `51c3cce`
  docs/CI-SCHEDULING.md now has a table of hosted records for all 11 pairs: PR run ID, merge SHA, tested head into base, PR job IDs with conclusion and attached SHA for both platforms, the push run ID with the same, and PR runner-seconds. Stacked drafts are among them (claude/stale-enrollments on claude/cancel-refusals: f9bf11f into 6814045, 80c7117 into 8858bec, c3741c3 into 554e631, each the base branch's head). The normal drafts are against main. No hosted record has a base the head lacks; the same-source/different-base case (archive tip on a stacked base) is exercised by test_same_source_on_a_stacked_base_with_unshared_records_runs. The README Tests section is aligned with the policy.
- **R1-F5** — `fixed` — commits: `51c3cce`
  The reconstruction is replaced with the exact bases from each run's checkout log (Merge <head> into <base>). The corrected classification is 11/11 duplicates and 11,734 of 25,800 runner-seconds (45.5%), gross, from job durations. Wait is reported separately: the median until all of a head's checks finished was 1,096 s (max 1,930), against 863 s (max 1,107) for the push run alone. Added cost: scope took 6 s on ubuntu, with at most 180 s of polling. Model usage is excluded.

**Validation (developer-reported):**

| Command | Required | Result | Duration | Scope and limits |
|---|---|---|---|---|
| verify --gate unit (python agent_review/run_tests.py) | yes | pass | 347.3s | Controller-run receipt on 51c3cce, including agent_review/test_ci_scope.py (7 tests). |
| hosted runs on 51c3cce (gh run view, jobs API) | no | pass | n/a | Push run 47858813587: scope skipped, unit ubuntu 146767005094 / windows 146767004382 success @51c3cce. PR run 47858835389: scope 146767078672 success with run=false, unit skipped. |
| scratch merge_bases.py over gh run view --log for the 11 recorded PR runs | no | pass | 1 min | Exact tested bases from 'HEAD is now at <merge> Merge <head> into <base>'; all contained in their heads. |

_Model-generated developer response (Claude), posted by the agent-review controller through the owner's GitHub account; not a human review._
