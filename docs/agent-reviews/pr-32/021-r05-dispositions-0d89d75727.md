<!-- agent-review:v1 enrollment=devproc-claude-reviewer-containment-20261209100200-1a01 key=r05-dispositions-0d89d75727 part=1/1 sha256=0d89d75727893ceb4cd92f2d5951f4c9644d801615290d5406e40d58fc0bff2f -->
### Claude — finding dispositions — round 5

Candidate after corrections: `119d3551c3185ec2d6998251079673ecfbf5ebeb`

- **R5-F1** — `fixed` — commits: `119d355`
  In the failed-launch path, run() now calls on_unconfirmed (the controller saves attempt.pid via setdefault together with cleanup_unconfirmed, in one save) before on_start, both inside deferred_interrupt(). The in-run unconfirmed record is likewise under deferred_interrupt(). test_ctrl_c_during_pid_recording_never_loses_an_unconfirmed_rollback runs the controller's own review_round with the real CodexReviewer under a refused containment whose rollback cannot confirm the end. Ctrl-C is raised while the controller's PID-recording callback writes its progress line. After reloading the enrollment, the attempt carries the reviewer's PID and cleanup_unconfirmed for that same PID, and recovery on a fresh load reports it. ACCEPTANCE pid-record-interrupt.
- **R5-F2** — `fixed` — commits: `119d355`
  popen_contained's deferred-interrupt cleanup catches any secondary exception from kill_tree or wait_by and notes it on the original KeyboardInterrupt. That interrupt keeps exc.pid and confirmed_ended False, and job.close() still runs in finally. run()'s guard sets exc.pid and exc.confirmed_ended on whatever it propagates. test_a_cleanup_failure_never_replaces_the_deferred_launch_interrupt calls popen_contained directly on a real process, with SIGINT during creation and kill_tree raising OSError('simulated cleanup failure'). KeyboardInterrupt propagates with the PID, confirmed False and the noted OSError, and the closed job ends the process. test_a_cleanup_failure_after_a_held_launch_interrupt_keeps_the_interrupt_and_the_pid covers the same through CodexReviewer.run, where the PID reaches on_unconfirmed.
- **R5-F3** — `fixed` — commits: `119d355`
  When adopt fails after _agent_review_resume_attempted was set, _create_and_adopt terminates the whole job through kill_tree, which confirms that the job has no active process. It then waits for the launcher's handle and reports ended only if both hold; otherwise 'its job could not be confirmed empty'. The 'before it ran' wording is reserved for no resume attempt. test_rollback_after_a_resume_attempt_confirms_the_whole_job lets the real assignment and resume run for a contained launcher with a child, then fails at the return boundary. The result is confirmed (with 'it may have run briefly') when the job empties. With active_processes unavailable the result is unconfirmed, naming the PID, even though the launcher exited. ACCEPTANCE resume-boundary.

**Validation (developer-reported):**

| Command | Required | Result | Duration | Scope and limits |
|---|---|---|---|---|
| verify --gate unit (python agent_review/run_tests.py) | yes | pass | 375.9s | Controller-run receipt on 119d355 (Windows, DATA). |
| python -m unittest -v test_agent_review.MachinePortabilityTests, plus 5 runs of test_a_reviewer_whose_pid_cannot_be_recorded_is_ended (Windows, clean worktree at 119d355) | no | pass | about 3 min | Candidate-bound acceptance record: Git blob 02b6ab230d70e4bc82fab3b8956c7881b0933db2. It has 13 ACCEPTANCE lines (new: pid-record-interrupt, resume-boundary). All 5 repeats of the original regression passed. |
| python run_tests.py (python:3.12-slim, Docker, non-root) | no | pass | about 4 min | Linux full suite OK; POSIX behavior is main's. |

_Model-generated developer response (Claude), posted by the agent-review controller through the owner's GitHub account; not a human review._
