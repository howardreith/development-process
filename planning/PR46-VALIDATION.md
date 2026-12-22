# PR 46 second review evidence

These observations apply to [89cc4a1f](https://github.com/howardreith/development-process/commit/89cc4a1fbba7faf1091ef90aaf748239d83dc627).
The next candidate needs its own gate receipt. All results here are controller
or fixture results. No game, installation or campaign was involved.

## Supplied reproductions

The supplied R2 zip has SHA-256
`c0dd638b27b3b37ceea5fae6fbacfe43b8805de0ff06f38dbbe69b017d9959e7`.
Both suites were run unmodified from clean working trees. The local copy of
[5760023b](https://github.com/howardreith/development-process/commit/5760023b7788df0491d4aa7c78cbed5e5d83f32a)
had the identical Git tree `26b49f7e26657887cc0d7fcbf6e5afa1f088a79b`.
The corrected checkout used the actual GitHub commit and tree
`e70e079a32c12d5db7896adf00f2312394053f82`.

| Command from checkout with the supplied archive in ../PR46-R2 | 5760023b on Windows | 89cc4a1f on Windows |
| --- | --- | --- |
| `python -B ../PR46-R2/original/run_repros.py` | 13 passed, 46.445 s | 13 passed, 57.347 s |
| `python -B ../PR46-R2/run_repros.py` | 12 failed, 3 passed, 1 skipped, 65.025 s | 15 passed, 1 skipped, 81.798 s |

| Supplied test | 5760023b | 89cc4a1f |
| --- | --- | --- |
| `test_an_optional_follow_up_does_not_block_a_valid_fix` | ok | ok |
| `test_citing_the_same_rejected_line_on_the_same_commit_adds_no_evidence` | ok | ok |
| `test_unrelated_insertion_above_the_cited_line_is_not_a_repair` | ok | ok |
| `test_changing_a_declared_early_gate_input_invalidates_qualification` | ok | ok |
| `test_unchanged_declared_inputs_allow_one_handoff` | ok | ok |
| `test_amendment_cannot_silently_drop_maximum_equal_to_landmark` | ok | ok |
| `test_direct_history_preserves_a_tightened_limit_without_repeating_it` | ok | ok |
| `test_omitting_the_prior_amendment_is_not_a_new_reason_to_review` | ok | ok |
| `test_refreshed_project_cannot_claim_a_hard_limit_and_run_unbounded` | ok | ok |
| `test_characterize_quota_recovery` | ok | ok |
| `test_characterize_report_recovery` | ok | ok |
| `test_clean_pause_can_resume_to_one_handoff` | ok | ok |
| `test_stop_during_resume_validation_survives` | ok | ok |
| `test_replacement_at_restated_line_earns_review` | FAIL | ok |
| `test_unrelated_edit_below_restated_finding_cannot_earn_review` | FAIL | ok |
| `test_all_early_producers_stay_bound` | FAIL | ok |
| `test_control_all_early_unchanged_inputs_allow_one_handoff` | ok | ok |
| `test_gate_executable_is_checked_in_its_launch_directory` | skipped | skipped |
| `test_input_drift_during_status_update_retires_handoff` | FAIL | ok |
| `test_amendment_does_not_strand_a_returned_report` | FAIL | ok |
| `test_control_valid_pending_restoration_stays_parked` | ok | ok |
| `test_guidance_does_not_strand_a_returned_report` | FAIL | ok |
| `test_pending_restoration_survives_malformed_report` | FAIL | ok |
| `test_pending_restoration_survives_wrong_checkpoint` | FAIL | ok |
| `test_valid_pause_after_repair_does_not_strand_the_job` | FAIL | ok |
| `test_finalization_honors_stop_before_first_handoff` | FAIL | ok |
| `test_maximum_on_an_unchanged_handoff_is_not_silently_lost` | FAIL | ok |
| `test_control_clean_push_advances_the_disposable_origin` | ok | ok |
| `test_stop_after_git_preflight_begins_blocks_pending_push` | FAIL | ok |

## Host comparison

The seven failures previously reported on the base appeared in a restricted
Windows environment. A separate checkout on the same Windows host with
working process inspection passed all eight selected tests. The extra test
is a headless continuation control. Run `python agent_review/run_tests.py`
with one `-k <test name>` argument per row in a single invocation.

| Test | 41fc7b7 sandbox | 41fc7b7 host | 89cc4a1f host |
| --- | --- | --- | --- |
| `test_a_dead_developers_pid_is_not_the_next_invocations_start` | failure or error | passed | passed |
| `test_a_gate_timeout_never_interrupts_a_protected_restoration` | failure or error | passed | passed |
| `test_a_timeout_holds_and_is_retried_once_its_process_has_ended` | failure or error | passed | passed |
| `test_activation_waits_for_a_reviewer_launched_through_the_enrollment_alias` | failure or error | passed | passed |
| `test_headless_invocation_identity_and_budget` | failure or error | passed | passed |
| `test_post_commit_snapshot_cleanup_never_touches_a_restored_directory` | failure or error | passed | passed |
| `test_unrecorded_launch_is_found_by_session_id` | failure or error | passed | passed |
| `test_headless_continuation_after_two_rejected_repairs` | passed | passed | passed |
| 8 selected | 79.014 s | 42.787 s | 36.940 s |

The pinned `verify --gate unit` executed `python agent_review/run_tests.py`
on Windows. It returned 0 after 439.1 s with the worktree unchanged.
The runner reported 819 tests in 438.942 s with 8 skips across 137 batches.
All workers selected the verified direct Git binary. Gate log SHA-256
`a7d57edd19bc65796fcc285a2472a84ebc388ccebb01b6f9e0bd62a423fd8125`.
The supplemental smoke failed before any fixture command when Claude
reported a weekly limit. No smoke success is claimed.

## Hosted results

[Push run 50851347224](https://github.com/howardreith/development-process/actions/runs/50851347224)
checked out 89cc4a1fbba7faf1091ef90aaf748239d83dc627. The pull request
[scope decision](https://github.com/howardreith/development-process/actions/runs/50851356049/job/156948957333)
confirmed that its merge tree was identical and reused both platform results.

| Job and invocation | Runner summary | Skips |
| --- | --- | --- |
| [Ubuntu](https://github.com/howardreith/development-process/actions/runs/50851347224/job/156948929671) full suite | 819 tests, 160.538 s, OK | 51 |
| [Windows 0](https://github.com/howardreith/development-process/actions/runs/50851347224/job/156948929699) | 273 tests, 698.305 s, OK | 3 |
| [Windows 1](https://github.com/howardreith/development-process/actions/runs/50851347224/job/156948929149) | 273 tests, 515.131 s, OK | 1 |
| [Windows 2](https://github.com/howardreith/development-process/actions/runs/50851347224/job/156948929794) | 273 tests, 607.547 s, OK | 3 |

Ubuntu runs the relative executable test in `test_pr46_r2.GateProof`.
Its only skip condition is Windows. Each Windows job used 4 workers and
46 batches. Every batch reported `worker-git=bin-wrapper`. The selection
reason was `direct binary unavailable`. The jobs retained the 30-minute
timeout. Each used `python agent_review/run_tests.py --shards 3 --shard N
--manifests results --run-id 50851347224-1` with its own zero-based N.

The [Windows platform job](https://github.com/howardreith/development-process/actions/runs/50851347224/job/156957122200)
verified worker success and all three uploaded manifests against independent
discovery using `--aggregate` in place of `--shard N`. Its result follows.

```text
Verified 819 distinct tests across 3 shards on 89cc4a1fbba7faf1091ef90aaf748239d83dc627 (7 skipped)
```

## First independent correction

The same unmodified commands on
[020db33e](https://github.com/howardreith/development-process/commit/020db33e096a45eb935dd185b53798e024ca4a03)
returned 13 original passes in 93.990 s and 15 R2 passes with the same
Windows skip in 142.681 s. The outcomes for each case match the 89cc4a1f
column above. The new 15-test independent regression selection on the
prior implementation produced 13 failures, one error and one passing
nonzero-exit control. All 15 plus two additional controls passed on the
correction. The pinned Windows unit gate passed with the worktree unchanged
in 561.3 s. Its 139 batches reported 834 tests, 8 skipped, in 560.950 s
with direct Git. The verified log SHA-256 was
`1e421cd4eaadd9e7fd6bfac68ee11ed59c2479354e948e10af6720b0f790b0ca`.

| Hosted job | Runner summary | Skips |
| --- | --- | --- |
| [Ubuntu](https://github.com/howardreith/development-process/actions/runs/50857456167/job/156970070857) | 834 tests, 191.991 s, OK | 51 |
| [Windows 0](https://github.com/howardreith/development-process/actions/runs/50857456167/job/156970071138) | 278 tests, 670.174 s, OK | 3 |
| [Windows 1](https://github.com/howardreith/development-process/actions/runs/50857456167/job/156970070997) | 278 tests, 696.127 s, OK | 1 |
| [Windows 2](https://github.com/howardreith/development-process/actions/runs/50857456167/job/156970070692) | 278 tests, 617.073 s, OK | 3 |

Each Windows worker reported the bin wrapper. The direct binary was
unavailable. The [scope job](https://github.com/howardreith/development-process/actions/runs/50857473847/job/156970129775)
passed. The [independent manifest check](https://github.com/howardreith/development-process/actions/runs/50857456167/job/156978061545)
reported the following result.

```text
Verified 834 distinct tests across 3 shards on 020db33e096a45eb935dd185b53798e024ca4a03 (7 skipped)
```

## Third external review

The R3 reproduction archive has SHA-256
`feca2db6ca03e2cdd0ee78f98c8ce0d5f68bbd0258c6c98d6573cf291c06bfbc`.
The tests used temporary Git repositories, real gate helpers and simulated
GitHub and model responses. On Windows, the original suite passed all 13
cases on `4065386b`. R2 passed 15 with its POSIX-only case skipped.

| R3 implementation | Passed | Failed assertions | Errors |
| --- | ---: | ---: | ---: |
| Published `4065386b` | 5 | 8 | 3 |
| Receipt repair, tree of `b37f3322` | 8 | 8 | 0 |
| Combined changes in the development checkout | 16 | 0 | 0 |

Run `python -B ../PR46-R3/run_repros.py` with the unmodified external
package beside the checkout. The new repository cases can also be run
with `python -B agent_review/run_tests.py -k test_pr46_r3.`. Before the
combined repair, 14 of those 15 failed and the lost-success control passed.
All 15 passed after repair. They include deletion and truncation of a
failure's own receipt, the corrected-commit control and interruptions
during public corrections for both ordinary and staged handoffs.

In a separate 67-test selection the sandbox could not release the Windows
timeout fixture's working directory. All 67 passed on the host, including
that timeout case. These development runs do not replace the required
gate on the published commit.
