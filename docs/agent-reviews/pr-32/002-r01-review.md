<!-- agent-review:v1 enrollment=devproc-claude-reviewer-containment-20261209100200-1a01 key=r01-review part=1/1 sha256=eacce7771f59aeccdfc91015124995ccae4b7476ca9e7674ca0da30a224950e8 -->
### Codex GPT-6.2 Astra — review — round 1 — candidate `77938c4e09`

**Decision:** `changes_required` — The Windows job addresses the original child-creation race. Failed setup and cleanup can still leave a process unaccounted for, and the Windows fallback can outlast its timeout.

### Continuation for Claude

Verify the suspended process exits when setup fails. Carry the cleanup result through PID-recording failures, interrupts and normal exits using the documented time bound. Correct the Windows fallback's timeout and success reporting, and preserve the identity of the POSIX reviewer group through its last signal. Supply real-process Windows observations for failed setup and stalled cleanup, and retain repeated coverage of the original regression. Keep the repair within reviewer handling, the shared fallback, tests and the README.

#### Findings

**R1-F1** · P1 · defect · blocks readiness — Confirm the suspended reviewer exits when job assignment fails
- Location: `agent_review/agent_review.py:621`; acceptance: Required behavior 1, Required behavior 2
- Trigger: Windows refuses assignment before the process joins the job, then termination fails or the bounded process wait expires.
- Expected: The controller retains ownership of the suspended process until it observes exit or records a distinct, unresolved containment failure.
- Actual: The rollback suppresses both kill and wait failures, closes a job that never owned the rejected process, then says the process was ended. The controller can record the attempt as never launched because on_start has yet to receive a PID.
- Why it blocks / does not: A suspended reviewer can survive outside the job while the attempt record indicates that cleanup is complete.
- Requested correction: Verify rollback using the process handle. Preserve the process identity and the cleanup error if termination cannot be confirmed. Cover the interval from native creation through assignment, including interruption.
- Requested evidence: On Windows, observe a real suspended reviewer's signaled process handle after refused setup and show that an unconfirmed rollback is reported accurately.

**R1-F2** · P1 · defect · blocks readiness — Preserve the cleanup result and deadline on exceptional exits
- Location: `agent_review/agent_review.py:1745`; acceptance: Required behavior 2, Required behavior 3
- Trigger: PID recording fails or the controller is interrupted while job termination or accounting also fails.
- Expected: Every exit path reports whether cleanup was confirmed, preserves the originating failure and respects the documented elapsed-time bound.
- Actual: The exception handler discards a false kill_tree result and suppresses wait errors. Only the original exception propagates. A failed cleanup in the normal or early-stop path also enters this handler and can spend a second 30 seconds polling the job before another process wait.
- Why it blocks / does not: The PID-recording and interrupt paths can conceal an unconfirmed tree. Repeated waits also exceed the README's stated 30-second cleanup bound.
- Requested correction: Use one cleanup deadline across termination, verification and any retry. Surface an unconfirmed outcome alongside the original exception and avoid repeating cleanup after the tree is already confirmed empty.
- Requested evidence: Exercise a PID-recording failure or interrupt with cleanup that cannot be confirmed. Show the original cause, the cleanup outcome and elapsed time through return from the reviewer call.

**R1-F3** · P2 · defect · blocks readiness — A missing taskkill target does not confirm its children exited
- Location: `agent_review/agent_review.py:667`; acceptance: Required behavior 2, Required behavior 5
- Trigger: An uncontained parent exits after starting a child and before taskkill examines its PID.
- Expected: A missing root yields an unconfirmed result unless there is independent evidence that its tree ended.
- Actual: kill_tree returns True for taskkill exit code 128. Even when that code means the parent is already gone, taskkill has not established what happened to its children.
- Why it blocks / does not: The shared fallback can report a verified end while an ordinary child is still running.
- Requested correction: Treat a missing taskkill target as unconfirmed when the fallback has no evidence about descendants. Keep this change in the shared cleanup function.
- Requested evidence: Use a real Windows parent that exits with a disposable child still alive. Compare the fallback result with the child's observed process state.

**R1-F4** · P1 · defect · blocks readiness — Bound the Windows fallback through helper shutdown
- Location: `agent_review/agent_review.py:663`; acceptance: Required behavior 2, Required behavior 5
- Trigger: The fallback times out while another process still holds a writer for the helper's captured output.
- Expected: The fallback returns an unconfirmed result within its cleanup budget, including the time spent ending the helper.
- Actual: The fallback captures both output pipes. On Windows, CPython's subprocess.run timeout path kills the helper and calls communicate again without a timeout to collect captured output. An open writer can keep that call blocked before kill_tree reaches its TimeoutExpired handler.
- Why it blocks / does not: The fallback retains an unbounded wait in the operation the mission specifically requires to be bounded.
- Requested correction: Avoid draining unused captured pipes and bound the helper's shutdown and wait using the remaining deadline.
- Requested evidence: Show elapsed time and the returned result on Windows with an actual stalled helper and an output handle held open past the deadline.

**R1-F5** · P2 · defect · blocks readiness — Keep the POSIX group identity valid through leftover cleanup
- Location: `agent_review/agent_review.py:1740`; acceptance: Required behavior 3, Required behavior 4
- Trigger: The launcher and its group exit, and the controller is delayed after reaping long enough for the group number to be reused.
- Expected: The controller retains the identity of the reviewer's own group through the last signal sent to it.
- Actual: proc.wait reaps the launcher before normal leftover cleanup calls killpg with its numeric PID. Once the original group disappears that number can identify an unrelated group. The early-stop path also signals again after reaping.
- Why it blocks / does not: Cleanup can send SIGKILL to an unrelated process group.
- Requested correction: Preserve the original group identity across exit detection and cleanup. Finish signaling before that identity can be reused.
- Requested evidence: Provide a POSIX lifecycle check showing that the original group ID stays reserved through the last signal, or that a replacement group is spared.

**R1-F6** · P2 · defect · blocks readiness — Verify POSIX group termination before reporting success
- Location: `agent_review/agent_review.py:671`; acceptance: Required behavior 2, Required behavior 3
- Trigger: A member remains active after signal delivery, or the launcher has exited and signaling the remaining group is denied.
- Expected: Success means the owned group has no live members. Failure to signal or confirm the group yields an unconfirmed result within the bound.
- Actual: kill_tree returns True as soon as killpg accepts SIGKILL. It also catches permission failures and can fall through to proc.kill on an already-reaped launcher, then return True with the surviving group untouched.
- Why it blocks / does not: A POSIX review can return successfully with a live group member after reporting verified cleanup.
- Requested correction: Check completion for the reviewer's own group within the cleanup deadline and distinguish a missing group from a permission failure.
- Requested evidence: Observe live group membership when cleanup returns and show that a signaling or verification failure cannot produce True.

**R1-F7** · P2 · evidence_gap · blocks readiness — Exercise the cleanup deadline and failed-setup exit with real Windows processes
- Location: `agent_review/test_agent_review.py:1580`; acceptance: Required behavior 1, Required behavior 2, Windows real-process acceptance cases
- Trigger: The passing unit gate is used to establish the mission's native bounded-cleanup and setup-failure cases.
- Expected: Windows evidence measures a real stalled cleanup and distinguishes an exited process from one that never executed.
- Actual: The bounded-cleanup test uses mock jobs and processes. Its hanging taskkill raises TimeoutExpired immediately. The setup-refusal test creates a real suspended process but checks only for absent work markers, which a suspended survivor also satisfies. The unrelated sentinel is real and covers ordinary cleanup.
- Why it blocks / does not: The required Windows acceptance observations for a stalled cleanup and a terminated setup failure are missing.
- Requested correction: Exercise these acceptance cases through actual Windows process handles and waits, retaining the sentinel and original regression.
- Requested evidence: Supply candidate-bound output recording the configured bound, elapsed time, cleanup result, failed-setup process exit and sentinel liveness.

#### Evidence assessment

- **Inspected:** The enrolled mission, repository instructions, operating guide, protocol, checkpoint report, transcript and empty prior-findings ledger.; The full three-file feature diff, Windows job setup and accounting, every shared kill_tree caller, reviewer attempt recording, process tests and README.; The candidate-bound gate receipt and log, test discovery and runner, hosted workflow and developer-referenced hosted-checks record.
- **Executed verification:** Read-only Git checks confirmed H, its parent and the stated merge base. The mission and gate log matched their recorded SHA-256 digests.; The controller's unit receipt for H records exit 0 in 333.5 seconds with the worktree unchanged. Its log reports 515 tests and 7 skips.; Git blob 8c9c7707b7c5ee30811d85fe03c860d3fcb5ec4a records successful Windows and Ubuntu unit jobs for H in push run 48331119214 and PR run 48331181162. Both Windows jobs run the full suite containing the original PID-recording regression.
- **Source inspection only:** The Win32 calls establish the intended create-suspended, assign, confirm and resume order. Contained cleanup uses job accounting and does not invoke taskkill.; The rollback, exception propagation, fallback pipe handling and POSIX group identity findings follow from the implementation. The supplied logs do not exercise those specific failures.
- **Required gaps:** R1-F7. A Windows observation of elapsed time and outcome when actual cleanup stalls, plus confirmation by process handle that a reviewer whose setup failed has exited.
- **Limitations:** Runtime evidence came from the supplied records. The read-only review did not rerun processes or query GitHub.; The separate DATA stress counts of 20/20 on H and 7/10 on the baseline appear only in the developer report. The recorded Windows suite runs provide independent repeated coverage of the named regression.

#### Summary

- **Delivered behavior:** Windows reviewers are created suspended, assigned to a kill-on-close job, confirmed as members and resumed. Ordinary cleanup terminates the job and polls its active-process count. The real-process tests cover normal exit with a child, interruption, PID-recording failure and survival of an unrelated sentinel.
- **Scope reviewed:** The complete final mission, all three changed files, shared cleanup callers and evidence for the fixed candidate. The feature diff contains no runtime-lock changes.
- **Pending later-phase work:** none
- **Unresolved questions:** none
- **Remaining owner review:** Final acceptance and the decision whether to merge the corrected prerequisite.

#### Provenance (controller-recorded)

| | Requested | Observed |
|---|---|---|
| Model | `gpt-6.2-astra` | `gpt-6.2-astra` (turns ['gpt-6.2-astra']) |
| Reasoning effort | `max` | `max` (turns ['max']) |
| Sandbox / approvals | read-only / never | `read-only` / `never` |

Owner guidance bound to this review: none.

Owner amendments bound to this review: none.

Codex CLI `0.174.0`, thread `01a25b66-9d49-79c0-a95c-697ec0252e74`, duration 748.3s, response sha256 `bbf8545210969b74a3eeb8ceea466eee68fdb24acdd50f0d334dc366fe3b59b1`, request `devproc-claude-reviewer-containment-20261209100200-1a01-r01-e8becb`. Observed values come from the Codex session rollout's recorded thread settings, not from the model's own statements; the serving backend's model identity is not separately exposed.

<details><summary>Complete structured review (agent-review.review.v1)</summary>

```json
{
  "candidate_commit": "77938c4e09929f1d557ed3d633fd52aa039ecf19",
  "checkpoint_id": "final",
  "checkpoint_type": "final",
  "decision": "changes_required",
  "decision_rationale": "The Windows job addresses the original child-creation race. Failed setup and cleanup can still leave a process unaccounted for, and the Windows fallback can outlast its timeout.\n\n### Continuation for Claude\n\nVerify the suspended process exits when setup fails. Carry the cleanup result through PID-recording failures, interrupts and normal exits using the documented time bound. Correct the Windows fallback's timeout and success reporting, and preserve the identity of the POSIX reviewer group through its last signal. Supply real-process Windows observations for failed setup and stalled cleanup, and retain repeated coverage of the original regression. Keep the repair within reviewer handling, the shared fallback, tests and the README.",
  "evidence_assessment": {
    "executed_verification": [
      "Read-only Git checks confirmed H, its parent and the stated merge base. The mission and gate log matched their recorded SHA-256 digests.",
      "The controller's unit receipt for H records exit 0 in 333.5 seconds with the worktree unchanged. Its log reports 515 tests and 7 skips.",
      "Git blob 8c9c7707b7c5ee30811d85fe03c860d3fcb5ec4a records successful Windows and Ubuntu unit jobs for H in push run 48331119214 and PR run 48331181162. Both Windows jobs run the full suite containing the original PID-recording regression."
    ],
    "inspected": [
      "The enrolled mission, repository instructions, operating guide, protocol, checkpoint report, transcript and empty prior-findings ledger.",
      "The full three-file feature diff, Windows job setup and accounting, every shared kill_tree caller, reviewer attempt recording, process tests and README.",
      "The candidate-bound gate receipt and log, test discovery and runner, hosted workflow and developer-referenced hosted-checks record."
    ],
    "limitations": [
      "Runtime evidence came from the supplied records. The read-only review did not rerun processes or query GitHub.",
      "The separate DATA stress counts of 20/20 on H and 7/10 on the baseline appear only in the developer report. The recorded Windows suite runs provide independent repeated coverage of the named regression."
    ],
    "required_gaps": [
      "R1-F7. A Windows observation of elapsed time and outcome when actual cleanup stalls, plus confirmation by process handle that a reviewer whose setup failed has exited."
    ],
    "source_inspection_only": [
      "The Win32 calls establish the intended create-suspended, assign, confirm and resume order. Contained cleanup uses job accounting and does not invoke taskkill.",
      "The rollback, exception propagation, fallback pipe handling and POSIX group identity findings follow from the implementation. The supplied logs do not exercise those specific failures."
    ]
  },
  "findings": [
    {
      "acceptance_ids": [
        "Required behavior 1",
        "Required behavior 2"
      ],
      "actual": "The rollback suppresses both kill and wait failures, closes a job that never owned the rejected process, then says the process was ended. The controller can record the attempt as never launched because on_start has yet to receive a PID.",
      "blocking_rationale": "A suspended reviewer can survive outside the job while the attempt record indicates that cleanup is complete.",
      "blocks_readiness": true,
      "category": "defect",
      "expected": "The controller retains ownership of the suspended process until it observes exit or records a distinct, unresolved containment failure.",
      "id": "R1-F1",
      "location": {
        "file": "agent_review/agent_review.py",
        "line": 621
      },
      "priority": "P1",
      "requested_correction": "Verify rollback using the process handle. Preserve the process identity and the cleanup error if termination cannot be confirmed. Cover the interval from native creation through assignment, including interruption.",
      "requested_evidence": "On Windows, observe a real suspended reviewer's signaled process handle after refused setup and show that an unconfirmed rollback is reported accurately.",
      "title": "Confirm the suspended reviewer exits when job assignment fails",
      "trigger": "Windows refuses assignment before the process joins the job, then termination fails or the bounded process wait expires."
    },
    {
      "acceptance_ids": [
        "Required behavior 2",
        "Required behavior 3"
      ],
      "actual": "The exception handler discards a false kill_tree result and suppresses wait errors. Only the original exception propagates. A failed cleanup in the normal or early-stop path also enters this handler and can spend a second 30 seconds polling the job before another process wait.",
      "blocking_rationale": "The PID-recording and interrupt paths can conceal an unconfirmed tree. Repeated waits also exceed the README's stated 30-second cleanup bound.",
      "blocks_readiness": true,
      "category": "defect",
      "expected": "Every exit path reports whether cleanup was confirmed, preserves the originating failure and respects the documented elapsed-time bound.",
      "id": "R1-F2",
      "location": {
        "file": "agent_review/agent_review.py",
        "line": 1745
      },
      "priority": "P1",
      "requested_correction": "Use one cleanup deadline across termination, verification and any retry. Surface an unconfirmed outcome alongside the original exception and avoid repeating cleanup after the tree is already confirmed empty.",
      "requested_evidence": "Exercise a PID-recording failure or interrupt with cleanup that cannot be confirmed. Show the original cause, the cleanup outcome and elapsed time through return from the reviewer call.",
      "title": "Preserve the cleanup result and deadline on exceptional exits",
      "trigger": "PID recording fails or the controller is interrupted while job termination or accounting also fails."
    },
    {
      "acceptance_ids": [
        "Required behavior 2",
        "Required behavior 5"
      ],
      "actual": "kill_tree returns True for taskkill exit code 128. Even when that code means the parent is already gone, taskkill has not established what happened to its children.",
      "blocking_rationale": "The shared fallback can report a verified end while an ordinary child is still running.",
      "blocks_readiness": true,
      "category": "defect",
      "expected": "A missing root yields an unconfirmed result unless there is independent evidence that its tree ended.",
      "id": "R1-F3",
      "location": {
        "file": "agent_review/agent_review.py",
        "line": 667
      },
      "priority": "P2",
      "requested_correction": "Treat a missing taskkill target as unconfirmed when the fallback has no evidence about descendants. Keep this change in the shared cleanup function.",
      "requested_evidence": "Use a real Windows parent that exits with a disposable child still alive. Compare the fallback result with the child's observed process state.",
      "title": "A missing taskkill target does not confirm its children exited",
      "trigger": "An uncontained parent exits after starting a child and before taskkill examines its PID."
    },
    {
      "acceptance_ids": [
        "Required behavior 2",
        "Required behavior 5"
      ],
      "actual": "The fallback captures both output pipes. On Windows, CPython's subprocess.run timeout path kills the helper and calls communicate again without a timeout to collect captured output. An open writer can keep that call blocked before kill_tree reaches its TimeoutExpired handler.",
      "blocking_rationale": "The fallback retains an unbounded wait in the operation the mission specifically requires to be bounded.",
      "blocks_readiness": true,
      "category": "defect",
      "expected": "The fallback returns an unconfirmed result within its cleanup budget, including the time spent ending the helper.",
      "id": "R1-F4",
      "location": {
        "file": "agent_review/agent_review.py",
        "line": 663
      },
      "priority": "P1",
      "requested_correction": "Avoid draining unused captured pipes and bound the helper's shutdown and wait using the remaining deadline.",
      "requested_evidence": "Show elapsed time and the returned result on Windows with an actual stalled helper and an output handle held open past the deadline.",
      "title": "Bound the Windows fallback through helper shutdown",
      "trigger": "The fallback times out while another process still holds a writer for the helper's captured output."
    },
    {
      "acceptance_ids": [
        "Required behavior 3",
        "Required behavior 4"
      ],
      "actual": "proc.wait reaps the launcher before normal leftover cleanup calls killpg with its numeric PID. Once the original group disappears that number can identify an unrelated group. The early-stop path also signals again after reaping.",
      "blocking_rationale": "Cleanup can send SIGKILL to an unrelated process group.",
      "blocks_readiness": true,
      "category": "defect",
      "expected": "The controller retains the identity of the reviewer's own group through the last signal sent to it.",
      "id": "R1-F5",
      "location": {
        "file": "agent_review/agent_review.py",
        "line": 1740
      },
      "priority": "P2",
      "requested_correction": "Preserve the original group identity across exit detection and cleanup. Finish signaling before that identity can be reused.",
      "requested_evidence": "Provide a POSIX lifecycle check showing that the original group ID stays reserved through the last signal, or that a replacement group is spared.",
      "title": "Keep the POSIX group identity valid through leftover cleanup",
      "trigger": "The launcher and its group exit, and the controller is delayed after reaping long enough for the group number to be reused."
    },
    {
      "acceptance_ids": [
        "Required behavior 2",
        "Required behavior 3"
      ],
      "actual": "kill_tree returns True as soon as killpg accepts SIGKILL. It also catches permission failures and can fall through to proc.kill on an already-reaped launcher, then return True with the surviving group untouched.",
      "blocking_rationale": "A POSIX review can return successfully with a live group member after reporting verified cleanup.",
      "blocks_readiness": true,
      "category": "defect",
      "expected": "Success means the owned group has no live members. Failure to signal or confirm the group yields an unconfirmed result within the bound.",
      "id": "R1-F6",
      "location": {
        "file": "agent_review/agent_review.py",
        "line": 671
      },
      "priority": "P2",
      "requested_correction": "Check completion for the reviewer's own group within the cleanup deadline and distinguish a missing group from a permission failure.",
      "requested_evidence": "Observe live group membership when cleanup returns and show that a signaling or verification failure cannot produce True.",
      "title": "Verify POSIX group termination before reporting success",
      "trigger": "A member remains active after signal delivery, or the launcher has exited and signaling the remaining group is denied."
    },
    {
      "acceptance_ids": [
        "Required behavior 1",
        "Required behavior 2",
        "Windows real-process acceptance cases"
      ],
      "actual": "The bounded-cleanup test uses mock jobs and processes. Its hanging taskkill raises TimeoutExpired immediately. The setup-refusal test creates a real suspended process but checks only for absent work markers, which a suspended survivor also satisfies. The unrelated sentinel is real and covers ordinary cleanup.",
      "blocking_rationale": "The required Windows acceptance observations for a stalled cleanup and a terminated setup failure are missing.",
      "blocks_readiness": true,
      "category": "evidence_gap",
      "expected": "Windows evidence measures a real stalled cleanup and distinguishes an exited process from one that never executed.",
      "id": "R1-F7",
      "location": {
        "file": "agent_review/test_agent_review.py",
        "line": 1580
      },
      "priority": "P2",
      "requested_correction": "Exercise these acceptance cases through actual Windows process handles and waits, retaining the sentinel and original regression.",
      "requested_evidence": "Supply candidate-bound output recording the configured bound, elapsed time, cleanup result, failed-setup process exit and sentinel liveness.",
      "title": "Exercise the cleanup deadline and failed-setup exit with real Windows processes",
      "trigger": "The passing unit gate is used to establish the mission's native bounded-cleanup and setup-failure cases."
    }
  ],
  "prior_finding_assessments": [],
  "request_id": "devproc-claude-reviewer-containment-20261209100200-1a01-r01-e8becb",
  "round": 1,
  "schema_version": "agent-review.review.v1",
  "summary": {
    "delivered_behavior": "Windows reviewers are created suspended, assigned to a kill-on-close job, confirmed as members and resumed. Ordinary cleanup terminates the job and polls its active-process count. The real-process tests cover normal exit with a child, interruption, PID-recording failure and survival of an unrelated sentinel.",
    "pending_later_phase_work": [],
    "remaining_owner_review": [
      "Final acceptance and the decision whether to merge the corrected prerequisite."
    ],
    "scope_reviewed": "The complete final mission, all three changed files, shared cleanup callers and evidence for the fixed candidate. The feature diff contains no runtime-lock changes.",
    "unresolved_questions": []
  }
}
```
</details>

_Model-generated review by Codex using the requested model, posted by the agent-review controller through the owner's GitHub account. Not a human review or approval._
