<!-- agent-review:v1 enrollment=devproc-claude-reviewer-containment-20261209100200-1a01 key=r01-dispositions-c78eb08e1e part=1/1 sha256=c78eb08e1efa8a4809f4cac20ff8bbc2a3c78e4fef77614b8c8ff1a0ed908125 -->
### Claude — finding dispositions — round 1

Candidate after corrections: `bc1fe66d781c07283c45abd52f4c4be0eb7362f0`

- **R1-F1** — `fixed` — commits: `bc1fe66`
  rollback_suspended kills the suspended process, then waits on its handle until the cleanup deadline; it reports ended only when the handle is signaled. ContainmentError carries pid and confirmed_ended, and its message says either 'it was ended before it ran' or 'the suspended process N could not be confirmed ended (...)'. When the end is unconfirmed, CodexReviewer.run passes the PID to on_start so the controller records a possibly-running process. An interruption during adoption gets the same rollback and propagates with the outcome noted. Tests: test_a_reviewer_that_cannot_be_contained_never_runs captures the real Popen and asserts its handle is signaled, with the matching PID, confirmed_ended True and no work markers (exit_code=1). test_an_unconfirmed_containment_rollback_is_reported_with_its_identity forces an unconfirmed rollback: the error names the PID and on_start receives it. test_an_interrupted_containment_ends_the_suspended_reviewer covers a KeyboardInterrupt during assignment: the handle is signaled and the note is present.
- **R1-F2** — `fixed` — commits: `bc1fe66`
  CodexReviewer.run has a single end_reviewer() that computes one deadline for termination, confirmation and reaping, caches its result, and is called once from the normal, early-stop or timeout path or from the exception handler; it never runs twice. The handler attaches 'reviewer process tree confirmed ended' or 'NOT confirmed ended (pid N)' to the original exception, or the cleanup exception if cleanup itself raised. test_a_cleanup_failure_keeps_the_original_cause_and_its_deadline: a PID-recording failure with unconfirmable cleanup propagates OSError('disk full') with the NOT-confirmed note. kill_tree is called once, and the call returns after 2.04 s with a 2 s bound.
- **R1-F3** — `fixed` — commits: `bc1fe66`
  taskkill_tree returns True only for exit status 0; 128 (no target) is unconfirmed. test_a_missing_taskkill_target_does_not_confirm_its_children uses a real parent that exits with a real child still running. kill_tree(parent) returns False while the child is observed alive through its own handle (STILL_ACTIVE); the child is then cleaned up.
- **R1-F4** — `fixed` — commits: `bc1fe66`
  taskkill_tree starts the helper with DEVNULL for stdin, stdout and stderr (no captured pipe to drain), waits until the deadline, and on timeout kills and reaps the helper with a bounded wait. test_a_stalled_taskkill_is_bounded_through_its_shutdown substitutes a real helper that never exits and starts its own child, which holds the inherited handles past the deadline. Result False after 1.02 s with a 1 s bound.
- **R1-F5** — `fixed` — commits: `bc1fe66`
  The reviewer loop detects exit with exited_unreaped (os.waitid with WEXITED|WNOWAIT|WNOHANG on POSIX). The leader stays a zombie, so its PID and group ID stay reserved until end_reviewer has finished signalling and verifying; only then does wait_by reap it. test_the_reviewer_group_id_stays_reserved_through_its_last_signal (Linux, ran and passed) wraps os.killpg and checks, at every signal, that waitid(WNOWAIT) reports the leader exited but unreaped. The child's marker never appears.
- **R1-F6** — `fixed` — commits: `bc1fe66`
  end_group returns True only when killpg finds no group at all, or when group_has_live_member (a ps listing that excludes zombies; True when the listing fails) reports no live member before the deadline. PermissionError and other signalling failures return False, and the fall-through to proc.kill on a reaped launcher is gone for own_group. test_posix_group_cleanup_is_confirmed_before_success (Linux, ran and passed): for a real group with a child, the listing shows no live member when cleanup returns True. A PermissionError from killpg yields False, and a membership that cannot be confirmed empty yields False within the bound.
- **R1-F7** — `fixed` — commits: `bc1fe66`
  The mock-only bounded test is replaced by real-process cases, which print ACCEPTANCE lines into the candidate's gate log:
- test_a_job_that_cannot_be_emptied_is_reported_within_the_bound: a real contained process with job termination refused; False after 1.01 s with a 1 s bound, then the same tree is confirmed ended.
- test_a_stalled_taskkill_is_bounded_through_its_shutdown.
- test_a_missing_taskkill_target_does_not_confirm_its_children.
- test_a_reviewer_that_cannot_be_contained_never_runs: the real handle is signaled, exit_code=1.
- test_reviewer_cleanup_spares_an_unrelated_process: the real sentinel stays alive.
The original regression test_a_reviewer_whose_pid_cannot_be_recorded_is_ended is retained.

**Validation (developer-reported):**

| Command | Required | Result | Duration | Scope and limits |
|---|---|---|---|---|
| verify --gate unit (python agent_review/run_tests.py) | yes | pass | 449.9s | Controller-run receipt on bc1fe66 (Windows, DATA), including the MachinePortabilityTests acceptance cases with their ACCEPTANCE output in the gate log. |
| python run_tests.py and python -m unittest -v (three POSIX group tests) in python:3.12-slim (Docker) | no | pass | about 4 min | Linux full suite OK (32 skipped, all Windows-only). test_posix_group_cleanup_is_confirmed_before_success, test_the_reviewer_group_id_stays_reserved_through_its_last_signal and test_an_interrupt_as_the_reviewer_exits_still_ends_the_processes_it_started all ran and passed. |

_Model-generated developer response (Claude), posted by the agent-review controller through the owner's GitHub account; not a human review._
