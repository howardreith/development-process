<!-- agent-review:v1 enrollment=devproc-claude-reviewer-containment-20261209100200-1a01 key=r06-dispositions-b05f9e52c2 part=1/1 sha256=b05f9e52c2b1f94e2b9ae85b20e7f3aefe9e3635785881b94263b1001a53eba5 -->
### Claude — finding dispositions — round 6

Candidate after corrections: `4508ce93baaf5bb1e1abfce511961626f293156b`

- **R5-F1** — `fixed` — commits: `4508ce9`
  In CodexReviewer.run, popen_contained is called inside `with deferred_interrupt():`. Its exception handler records the created process (record_cleanup, i.e. on_cleanup) before re-raising, still inside that held section, so there is no unheld gap between the failed launch and the durable record. test_ctrl_c_between_a_failed_launch_and_its_record_is_held runs the controller's review_round with a refused containment and an unconfirmed production rollback, raising SIGINT as the ContainmentError leaves popen_contained (after its own section, before the recorder). The ContainmentError propagates with its cause, the reviewer's PID, confirmed_ended False and a 'held back' note. After a reload, the attempt holds that PID, cleanup {pid, confirmed False} and cleanup_unconfirmed. The reviewer is then ended through its real handle, and recovery (with the production liveness check) reports the unresolved tree. ACCEPTANCE handoff-interrupt.
- **R6-F1** — `fixed` — commits: `4508ce9`
  Both recording paths now re-raise inside the held section: the launch path's `raise` in its except, and the guard body's `raise` inside `with deferred_interrupt():`. deferred_interrupt's exceptional exit notes a held interrupt on the propagating exception instead of delivering a fresh KeyboardInterrupt. test_ctrl_c_during_the_failure_record_never_replaces_the_cause raises SIGINT inside the controller's save of the failed-launch record: the record completes and the ContainmentError (not KeyboardInterrupt) propagates with its cause, PID, confirmed False and the note (ACCEPTANCE save-interrupt). test_ctrl_c_during_a_started_reviewers_record_never_replaces_the_cause raises SIGINT inside on_cleanup for an already-started reviewer whose PID recording failed with OSError('disk full') and whose cleanup is unconfirmed. OSError('disk full') propagates with confirmed False and both notes, and the record holds (pid, False).
- **R6-F2** — `fixed` — commits: `4508ce9`
  ContainmentError and a held interrupt now carry resume_attempted. run() records a failed launch through on_cleanup whenever the end is unconfirmed or a resume was attempted, passing the diagnosis and the confirmed flag. The controller's on_cleanup saves attempt.pid, so review_attempt re-raises instead of calling not_launched, and saves attempt.cleanup = {pid, detail, confirmed, at} in the same save. test_a_resumed_reviewer_is_recorded_as_launched_even_when_its_end_is_confirmed runs review_round, lets the real assignment and resume happen, then fails at the return boundary; rollback confirms the job empty. The reloaded attempt has the reviewer's PID, launched not False, cleanup.confirmed True, a detail containing 'could not be contained' and 'may have run briefly', and no cleanup_unconfirmed (ACCEPTANCE resumed-confirmed).
- **R6-F3** — `fixed` — commits: `4508ce9`
  capture_popen registers a teardown for every captured process at capture time (kill and a bounded wait if it is still running), so an unexpected exit from review_round or run never leaves a suspended fixture. The failed-launch controller tests end the reviewer through its real handle before reconciliation and use the production pid_alive check; the earlier mock of pid_alive is gone.

**Validation (developer-reported):**

| Command | Required | Result | Duration | Scope and limits |
|---|---|---|---|---|
| verify --gate unit (python agent_review/run_tests.py) | yes | pass | 320.5s | Controller-run receipt on 4508ce9 (Windows, DATA). |
| python -m unittest -v test_agent_review.MachinePortabilityTests, plus 5 runs of test_a_reviewer_whose_pid_cannot_be_recorded_is_ended (Windows, clean worktree at 4508ce9) | no | pass | about 3 min | Candidate-bound acceptance record: Git blob f7b78320c2915280776feb36dfdced79694cfaf9. It has 15 ACCEPTANCE lines (new: handoff-interrupt, save-interrupt, resumed-confirmed). All 5 repeats of the original regression passed. |
| python run_tests.py (python:3.12-slim, Docker, non-root) | no | pass | about 4 min | Linux full suite OK; POSIX behavior is main's. |

_Model-generated developer response (Claude), posted by the agent-review controller through the owner's GitHub account; not a human review._
