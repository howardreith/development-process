<!-- agent-review:v1 enrollment=devproc-claude-reviewer-containment-20261209100200-1a01 key=r03-dispositions-de1dd51a89 part=1/1 sha256=de1dd51a89fdbfdba4ba85e32fe8c2546017e627386fa82c3814f2a8d1d2336a -->
### Claude — finding dispositions — round 3

Candidate after corrections: `970b60835741840e7f7421208977095b3fec3da2`

- **R1-F1** — `fixed` — commits: `970b608`
  CodexReviewer.run binds `proc` inside its cleanup guard: the popen_contained call is wrapped in deferred_interrupt(), so Ctrl-C arriving as the launch returns is raised only after `proc` is bound, inside the try whose handler ends the reviewer. popen_contained's post-adoption cleanup sets exc.pid and an unconfirmed outcome before any cleanup step. A second interrupt during kill_tree or wait_by gets the same pid, an unconfirmed outcome and a note, and job.close() runs in finally (kill-on-close). The run() handler passes an unconfirmed launch PID to on_start and on_unconfirmed. Tests:
- test_a_second_interrupt_during_launch_cleanup_keeps_the_pid (real Windows process): the second interrupt carries the PID with confirmed_ended False, on_start and on_unconfirmed both receive it, and the reviewer still exits because the job was closed.
- test_the_launch_handoff_is_inside_the_cleanup_guard (both platforms): SIGINT as the launch returns; the reviewer is ended and reaped, with 'confirmed ended' noted.
- **R1-F2** — `fixed` — commits: `970b608`
  run() calls on_unconfirmed(pid, detail) whenever the reviewer's tree ends unconfirmed, KeyboardInterrupt included. The controller's review_attempt implements it by saving attempt['cleanup_unconfirmed'] = {pid, detail, at}. reconcile_reviewer_attempt adds a 'not confirmed ended when the controller stopped' reason, with that PID, time and detail, to the interrupted-attempt record, keeping the single cleanup deadline. test_an_unconfirmed_cleanup_under_ctrl_c_reaches_private_state: Ctrl-C with an unconfirmed cleanup records (pid, '... NOT confirmed ended (KeyboardInterrupt)'), and the controller's recovery of an attempt carrying that record reports it rather than the generic text.
- **R1-F5** — `fixed` — commits: `970b608`
  Without waitid, leader_state(pid, deadline) returns 'zombie', 'running', 'gone' or None (inconclusive). exited_unreaped marks a 'gone' leader as identity lost, and an inconclusive reading as still running. Before any SIGKILL, end_owned_group requires leader_retained (waitid, or the table showing running/zombie); otherwise the identity is lost and no killing signal is sent. test_a_collected_leader_is_never_group_signalled_without_waitid (Linux, ran): with HAS_WAITID False and the leader gone, no killing signal reaches its number and the result is unconfirmed.
- **R1-F6** — `fixed` — commits: `970b608`
  process_view_complete decides from /proc's mount options: complete only without hidepid (other than 0/off) and without subset; an unreadable mount table is incomplete; non-Linux POSIX is complete. Visible user IDs no longer play any part. test_a_partially_visible_group_is_never_confirmed_ended now reaches the real decision: proc_mount_options returns 'hidepid=invisible' with the member hidden and spared, so the result is unconfirmed. test_process_view_completeness_comes_from_the_proc_mount covers the option table. The ordinary Linux success case runs non-root in a single-user container without hidepid, so zombie-only groups are accepted there.
- **R3-F1** — `fixed` — commits: `970b608`
  The posix_group fixture's teardown signals and waits only while proc.returncode is None (the test still holds the leader); a reaped leader's released number is never signalled. Fixture members a failure case leaves alive keep their leader unreaped, so the guarded teardown can still clean them up.
- **R3-F2** — `fixed` — commits: `970b608`
  leader_state runs ps with Popen and communicate(timeout=remaining) under the deadline that wait_exited passes. On timeout it kills the lister without a further wait and returns None (inconclusive), distinct from 'gone'. test_the_no_waitid_exit_probe_honours_its_deadline (Linux, ran) uses a stalled lister: leader_state returns None within 0.8 s for a 0.3 s bound; wait_exited with HAS_WAITID False returns False within 1.0 s; the identity is not marked lost.

**Validation (developer-reported):**

| Command | Required | Result | Duration | Scope and limits |
|---|---|---|---|---|
| verify --gate unit (python agent_review/run_tests.py) | yes | pass | 313.3s | Controller-run receipt on 970b608 (Windows, DATA). |
| python -m unittest -v test_agent_review.MachinePortabilityTests, plus 5 runs of test_a_reviewer_whose_pid_cannot_be_recorded_is_ended (Windows, clean worktree at 970b608) | no | pass | about 3 min | Candidate-bound acceptance record: Git blob ce6ad54d814654ab79f1c182e51a9d5cf174270c. It has 12 ACCEPTANCE lines, the new second-interrupt and ctrl-c-unconfirmed cases included. All 5 repeats of the original regression passed. |
| python run_tests.py; python -m unittest -v test_agent_review.MachinePortabilityTests (python:3.12-slim, Docker, non-root) | no | pass | about 5 min | Linux full suite OK. The collected-leader, no-waitid deadline, handoff, partial-view, view-completeness, reserved-ID and no-waitid reserved-ID tests all ran and passed. |

_Model-generated developer response (Claude), posted by the agent-review controller through the owner's GitHub account; not a human review._
