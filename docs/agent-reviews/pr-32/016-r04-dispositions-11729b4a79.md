<!-- agent-review:v1 enrollment=devproc-claude-reviewer-containment-20261209100200-1a01 key=r04-dispositions-11729b4a79 part=1/1 sha256=11729b4a79e2edce6a8c095323da1f420876de9b9349b181e0c32354baf71e23 -->
### Claude — finding dispositions — round 4

Candidate after corrections: `335c3895f416a57106c2b23816e907050e423e2c`

- **R1-F2** — `fixed` — commits: `335c389`
  test_an_unconfirmed_cleanup_under_ctrl_c_persists_in_the_saved_enrollment (Windows, real processes). The controller's own review_round runs the real CodexReviewer on the Codex shim; Ctrl-C arrives on the second poll with a cleanup that really ends the tree but reports it unconfirmed. After KeyboardInterrupt propagates, env.controller() reloads the state file: the round's last attempt has the reviewer 'pid' and 'cleanup_unconfirmed' with the same PID and 'reviewer process tree (pid N) NOT confirmed ended (KeyboardInterrupt)', and no end record. reconcile_reviewer_attempt runs on a freshly loaded controller, and a further reload shows the interrupted record with the 'not confirmed ended when the controller stopped (pid N ...)' reason. ACCEPTANCE ctrl-c-persisted is in blob c504739448b2d49bc7673efcbb3607fd2b80b4a8.
- **R1-F5** — `fixed` — commits: `335c389`
  Under owner amendment 1, the code this finding concerned is removed: leader_state, leader_retained, exited_unreaped, wait_exited, HAS_WAITID and end_owned_group no longer exist. POSIX reviewer cleanup is main's again: kill_tree(proc, own_group=True), whose POSIX body equals main's, then main's waits. No POSIX code path of this PR observes or signals a reviewer leader beyond what main does.
- **R1-F6** — `fixed` — commits: `335c389`
  Under owner amendment 1, the visibility decision this finding concerned is removed: process_view_complete, proc_mount_options, group_gone and group_has_live_member no longer exist, and POSIX cleanup claims nothing beyond main's behavior (kill_tree returns nothing on POSIX, and the reviewer's POSIX path ignores any result, as on main).
- **R3-F1** — `fixed` — commits: `335c389`
  The posix_group fixture and every test that used it (including the partial-visibility test that spared a child) are removed with the POSIX code they exercised, so no fixture leaves a spared child or signals a released group number.
- **R4-F1** — `fixed` — commits: `335c389`
  leader_state and its mapping of a failed ps invocation to 'gone' are removed with the rest of the no-waitid exit observation. POSIX exit detection is main's proc.wait(timeout) loop.
- **R4-F2** — `fixed` — commits: `335c389`
  proc_mount_options and process_view_complete are removed, so no mount-table read remains on any cleanup path.
- **R4-F3** — `fixed` — commits: `335c389`
  README (reviewer process handling) now ends the POSIX sentence with 'POSIX reviewer launch and cleanup are otherwise unchanged by the Windows containment below' and describes the Windows behavior as it now is. It covers suspended creation, membership before resume, Ctrl-C held until the guard owns the reviewer, the confirmed rollback with its PID, one 30-second deadline kept through retries, the bounded success-only taskkill fallback, and the run failing when a tree cannot be confirmed ended. It also says where outcomes go: the local status reason for ordinary operational failures, and after Ctrl-C the attempt's cleanup_unconfirmed record, reported in its interrupted record on recovery. The visibility explanation is gone with the code.

**Validation (developer-reported):**

| Command | Required | Result | Duration | Scope and limits |
|---|---|---|---|---|
| verify --gate unit (python agent_review/run_tests.py) | yes | pass | 604.1s | Controller-run receipt on 335c389 (Windows, DATA). |
| python -m unittest -v test_agent_review.MachinePortabilityTests, plus 5 runs of test_a_reviewer_whose_pid_cannot_be_recorded_is_ended (Windows, clean worktree at 335c389) | no | pass | about 3 min | Candidate-bound acceptance record: Git blob c504739448b2d49bc7673efcbb3607fd2b80b4a8. It has 11 ACCEPTANCE lines: failed-setup, unconfirmed-rollback, interrupted-creation, second-interrupt, job-bound, stalled-taskkill, missing-target, interrupted-cleanup, cleanup-status, ctrl-c-persisted and sentinel. All 5 repeats of the original regression passed. The 2 skips are main's POSIX-only tests. |
| python run_tests.py (python:3.12-slim, Docker, non-root) | no | pass | about 4 min | Linux full suite OK. The skipped tests are the Windows-only containment cases; main's POSIX reviewer tests ran and passed. |

_Model-generated developer response (Claude), posted by the agent-review controller through the owner's GitHub account; not a human review._
