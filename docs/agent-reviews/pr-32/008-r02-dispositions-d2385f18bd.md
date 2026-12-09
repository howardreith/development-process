<!-- agent-review:v1 enrollment=devproc-claude-reviewer-containment-20261209100200-1a01 key=r02-dispositions-d2385f18bd part=1/1 sha256=d2385f18bd46c9fada2c191cd348c045b0cecf3c6720adfc473ba0fde998219e -->
### Claude — finding dispositions — round 2

Candidate after corrections: `b04c72c29f1ab784d4dba3c172bff17df4e98f54`

- **R1-F1** — `fixed` — commits: `10a6e9e`, `b04c72c`
  popen_contained runs creation and adoption inside deferred_interrupt(), which holds SIGINT in the main thread. A held-back interrupt delivered after adoption ends the owned reviewer (job terminated, handle waited) and propagates with exc.pid and exc.confirmed_ended. A section failure stays the cause, with the held interrupt noted. rollback_suspended's wait errors are unconfirmed results. adopt marks _agent_review_resume_attempted before NtResumeProcess, so 'ended before it ran' is said only without a resume attempt. CodexReviewer.run passes any unconfirmed PID from a ContainmentError or an interrupt to on_start. Tests on real Windows processes:
- test_an_interrupt_during_creation_never_loses_the_reviewer: SIGINT raised between native creation and ownership; handle signaled, confirmed.
- test_an_unconfirmed_containment_rollback_is_reported_with_its_identity: production rollback with a kill that does not take effect; the error names the PID, on_start receives it, and the process is truly still suspended.
- test_an_interrupted_containment_ends_the_suspended_reviewer: exc.pid set, handle signaled.
- **R1-F2** — `fixed` — commits: `10a6e9e`, `b04c72c`
  end_reviewer stores its deadline in the cleanup state before the first termination attempt. An interrupted attempt caches nothing, so re-entry continues under the same deadline (Windows: job terminate again; POSIX: no killing signal after the reap). guarded() builds the local status reason with exception_detail(), the text plus its notes. test_an_interrupted_cleanup_continues_under_its_first_deadline: the first attempt is interrupted after 1 s, the second receives the identical deadline, and the run returns in 1.24 s within a 5 s bound with 'confirmed ended' noted. test_a_cleanup_failure_reaches_the_controller_status_with_its_cause runs the reviewer through ar.guarded: the saved status_reason reads 'operational failure during review: disk full; reviewer process tree (pid N) NOT confirmed ended'.
- **R1-F4** — `fixed` — commits: `10a6e9e`, `b04c72c`
  taskkill_tree no longer waits after its deadline: on timeout it sends one kill and returns unconfirmed. test_a_stalled_taskkill_is_bounded_through_its_shutdown uses a real stalled helper whose termination is also delayed (its kill has no effect): result False after 1.01 s with a 1 s bound.
- **R1-F5** — `fixed` — commits: `10a6e9e`, `b04c72c`
  Where os.waitid is unavailable, exited_unreaped reads the zombie state from the process table without reaping (zombie_unreaped); ChildProcessError marks the identity lost. end_owned_group sends SIGKILL only while the leader is unreaped and the identity intact; after the reap only the signal-0 probe follows. Tests on Linux, ran and passed:
- test_without_waitid_the_reviewer_group_id_stays_reserved (HAS_WAITID=False): every killing signal is observed while the leader is a zombie.
- test_an_interrupt_at_the_reviewer_reap_sends_no_further_group_signal: KeyboardInterrupt right after the real reap; no killing signal follows it.
- test_the_reviewer_group_id_stays_reserved_through_its_last_signal: still passes.
- **R1-F6** — `fixed` — commits: `10a6e9e`, `b04c72c`
  end_owned_group confirms only after three steps: an empty live listing, the reaped leader, and group_gone. group_gone takes 'no such group' as confirmation. A group still answering is accepted only when the listing shows no live member and process_view_complete is true (root, or other users' processes visible): a remaining member can then only be a zombie awaiting its reaper. Tests, ran on Linux:
- test_posix_group_cleanup_is_confirmed_before_success: ordinary success; whole-group signalling denial gives False; an unemptiable listing gives False within the bound.
- test_a_partially_visible_group_is_never_confirmed_ended: the member is hidden from the listing and spared by the signal, under an incomplete view; result False.
- **R1-F7** — `fixed` — commits: `10a6e9e`, `b04c72c`
  Git blob 31ac963196f9877153b50a19714cbac2dad1df3d (git cat-file -p) is the separately retained verbose Windows run of MachinePortabilityTests on a clean worktree at b04c72c. It includes the candidate SHA, the command, the named cases, the configured bounds and elapsed times, cleanup results, the observed failed-setup exit (exit_code=1), the live sentinel, exit status 0, and five identifiable repeats of test_a_reviewer_whose_pid_cannot_be_recorded_is_ended (all OK).
- **R2-F1** — `fixed` — commits: `10a6e9e`, `b04c72c`
  On POSIX, kill_tree is restored to its merge-base behavior: killpg for an own or led group, otherwise proc.kill, returning without a listing or a wait. Only the reviewer uses end_owned_group. test_shared_posix_callers_keep_their_base_cleanup (Linux) makes group_has_live_member and wait_by raise if called; kill_tree completes in under 1 s.
- **R2-F2** — `fixed` — commits: `10a6e9e`, `b04c72c`
  group_has_live_member runs the listing with Popen and waits for communicate() only until the deadline. On timeout it sends one kill with no further wait and reports a live member assumed (unconfirmed). test_the_membership_probe_never_outlives_its_deadline substitutes a real stalled lister through PS_ARGV, with 0.3 s left: result True (assumed live) after 0.31 s, on Windows and Linux.

**Validation (developer-reported):**

| Command | Required | Result | Duration | Scope and limits |
|---|---|---|---|---|
| verify --gate unit (python agent_review/run_tests.py) | yes | pass | 384.0s | Controller-run receipt on b04c72c (Windows, DATA). |
| python -m unittest -v test_agent_review.MachinePortabilityTests, plus 5 runs of test_a_reviewer_whose_pid_cannot_be_recorded_is_ended (Windows, clean worktree at 10a6e9e) | no | pass | about 3 min | Candidate-bound acceptance record: Git blob 31ac963196f9877153b50a19714cbac2dad1df3d. It contains the SHA, the named cases and the ACCEPTANCE lines: - failed-setup: exit_code=1, confirmed=True - unconfirmed-rollback: recorded=[pid], confirmed=False - interrupted-creation: exit_code=1, confirmed=True - job-bound: bound 1 s, elapsed 1.02 s, result False, then ended - stalled-taskkill: bound 1 s, elapsed 1.01 s, result False - missing-target: result False, child alive - interrupted-cleanup: bound 5 s, elapsed 1.24 s, 2 attempts - membership-probe: bound 0.3 s, elapsed 0.31 s - cleanup-status: the controller status reason - sentinel: alive All 5 repeats of the original regression passed. |
| python run_tests.py; python -m unittest -v test_agent_review.MachinePortabilityTests (python:3.12-slim, Docker, non-root) | no | pass | about 5 min | Linux full suite OK. The POSIX group tests (confirmed-success, partially-visible, shared callers, without-waitid, reap interrupt, reserved group ID) all ran and passed. |

_Model-generated developer response (Claude), posted by the agent-review controller through the owner's GitHub account; not a human review._
