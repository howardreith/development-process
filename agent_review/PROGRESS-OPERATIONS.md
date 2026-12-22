# Operating guide addendum for progress-based missions

Use this with the [operating guide](README.md) and the
[review protocol](../docs/GITHUB-AGENT-REVIEW-PROTOCOL.md). These instructions
update the sections on recovery, correction admission and guarded qualification.
Check the version pinned to the enrollment before using a new command.

## Resume and STOP

A STOP has its own request ID. Ordinary resume, guidance and amendment
acknowledge only the STOP present when the command began, after saving the
resume decision. Another STOP with the same reason still pauses the job.
Inspect the latest request before resuming. Keep authorized restoration
running and never remove the STOP file manually.

After a STOP before the first review request, use the enrolled foreground
session for resume. The review step checks the current candidate, session,
instructions and remaining allowance before delivery. An obsolete unsent
request is withdrawn. If a POST may already have reached GitHub, reconcile
the exact message with `settle-publications` before deciding it was absent.

Keep amendments and maximum changes separate, even when a maximum equals
a planning estimate. A project refresh must preserve the values and origins
of the review and developer counts. Check `status` for the effective limits.
Explicit owner limits continue to apply after a restart. Bind joint guidance
grants to the latest `authorization_revision` in `status`. A grant that was
already used stays consumed after later changes to the maximum.

## Recover a returned headless invocation

1. Inspect `status`, the private invocation log and the original session. Confirm
   that the worker returned, the capacity or reporting fault was repaired,
   and any publication, helper or restoration transaction finished.
2. Confirm the clean pushed worktree and the matching draft head. Check
   permissions, gate receipts, STOP and remaining limits. Recovery never
   acknowledges a STOP. An owner can use ordinary resume to acknowledge it.
3. Give the number of the last charged invocation and record the owner decision.

```powershell
python $ar recover-developer --enrollment <id> --invocation <number> --reason "<incident and repair>"
```

A known returned failure or exhausted reporting allowance can authorize
one retry in the original session. The retry records the decision alongside
the new charge. A further malformed report parks the job again. After an
interruption between return and settlement, a saved report goes through
normal admission without another developer call. The normal loop continues
after success. A stale invocation, uncertain or live worker, denied permissions,
missing session, failed or unresolved receipts, or pending restoration prevents
recovery. Keep the enrollment and its charges, failures and evidence intact.
Guidance and ordinary resume do not refresh an exhausted reporting allowance.

Settle a saved return before changing guidance or amending the mission.
A valid pause, blocker or owner decision breaks the consecutive failure streak.
It preserves the pause, charges and failure history.

## Reconcile a restoration warning

Even a rejected report can declare an outstanding restoration. The warning
survives a restart, process exit, disappearing lock or replacement report.
Allow the owning operation to finish its protected restoration. As owner,
check its journal and independently capture the restored state using the same
complete deterministic snapshot method used for its trusted pre-operation
baseline. Identify the operation and verification in the reason. Use the
current `restoration_hold.id` from `status`.

```powershell
python $ar confirm-restoration --enrollment <id> --hold <id> --before <baseline> --after <observation> --reason "<operation and independent verification>"
```

This owner decision verifies equality of two distinct nonempty files and
records their digest against that hold. The owner is responsible for provenance
and coverage. Never substitute a copy, an unrelated pair or a developer
assertion. With incomplete evidence keep the job parked. This command does
not consume STOP, accept a report or launch work. Inspect the job again before
resume or recovery. An interrupted pending report requires fresh work.
Manual archive waits for restoration. If an older interrupted archive already
has a recorded intent, verify restoration first. With no STOP, finish that
archive with `archive`. To acknowledge STOP, inspect the request and use
`resume --enrollment <id> --reason "<owner decision>"` without other options.
In this state it only retries the existing archive. A new STOP still
prevents the push. Check for a clean, pushed archive and a paused enrollment
before authorizing development in a separate resume.

An accepted correction can finish publishing without another developer
charge. An unresolved disposition persists its blocker in the same save.
Use `settle-publications` to reconcile a delivery interruption while keeping
development blocked. Explicit pauses, blockers and owner decisions also save
the outcome and publication work together with the returned invocation.
After a reporting repair, a valid pause clears only the consecutive invalid
count. Check the saved reason and resume explicitly after resolving it.

## Submit a correction

Record every finding's disposition. A genuinely optional deferral needs a
rationale. It requires no fresh evidence and cannot earn another review.
Correctness obligations cannot be deferred. Deferring a blocking gap requires
the authorizing owner amendment.

The controller tracks the cited line through the Git diff. A unique replacement
with new code can supply evidence for that fix. An insertion above intact code
does not qualify. Inferred and explicit citations share one history. Supply
fresh `evidence_delta` for ambiguous edits, repairs elsewhere, rebuttals and
material deferrals. For example, an uncited independent caller in `support`
can corroborate a previously reviewed source line on the same commit.

For [direct preflight](prompts/direct-review.md), provide the full ledger and
one `--prior-context` per accepted round in chronological order. Repeat the
current `--amendment-revision` once set. Only a newer revision changes the
task. A prior `--max-rounds` carries forward automatically and may be tightened.
Save the successful context for validation and the next round.

## Guarded offline qualification

Keep all runtime guards. For **every required gate**, including early checks
and checkpoint additions, declare the complete set of external files and
relevant environment keys. For example, a gate definition might include
`"offline_inputs": {"files": ["/absolute/harness"], "environment": ["PATH"]}`.
Each deferred fixed command also needs `"qualification": "deterministic_offline"`.

Enrollment pins each producer. Each receipt identifies its own command,
executable, external file contents and environment through a digest. Missing
files and changed inputs hold qualification through restart and finalization.
The controller checks the pinned inputs and passing receipts again before
sending an unsent request and before each new reviewer attempt. This includes
projects where every gate runs early. A stored request grants no exception.
If a pinned input changed temporarily, restore it and resume the pending
review. If a required log or receipt is lost, the controller retires the
request without charging a review and pauses in development. Check the
reason and any uncertain delivery first. Use the enrolled session to resume,
rerun the affected gate on the same commit and submit a fresh report.

```powershell
python $ar resume --enrollment <id> --reason "verified inputs and authorized a fresh gate run"
python $ar verify --enrollment <id> --gate <affected-gate>
python $ar review --enrollment <id> --report <fresh-report.json>
```

Keep existing evidence files intact, including truncated receipts. After a
helper has exited, unreadable metadata is unknown evidence. Check the status
of any outstanding process or restoration before retrying. A known delayed
gate failure still requires a correction and a new commit. A failed exit
recorded on the run marker remains binding even when the JSON receipt
is missing. A successful foreground resume can return control to `qualify`.
Only completed qualification and finalization establish a handoff. Keep
live observations and evidence requiring reviewer judgment early.

A guarded gate checks the declared runtime locks again before its launcher
can run the command. A withheld launch records that it never started. A lock
that appears during handoff withholds readiness and queues corrections to
any visible receipt and status. An edit can reach GitHub even when the
response is lost. Check the PR description as well as the receipt and run
`settle-publications` to complete any pending correction. Verify restoration
and release before retrying.
A temporary hold preserves an otherwise valid review. An actual gate failure
still requires a correction.

After the last GitHub read, finalization checks the required receipts and
logs on the reviewed source again. Loss during handoff withdraws readiness.
A late STOP keeps the review and valid evidence, but withdraws the public
handoff. Use `settle-publications` after an interrupted correction. Confirm
both the receipt correction and the PR description. Settlement leaves STOP
pending. Explicit owner resume rechecks readiness before any new handoff.

An interrupted handoff edit may have reached GitHub even if its response
never arrived. Both corrections are already queued until the handoff is
saved. Run `settle-publications` and inspect both records. A temporary
hosted-check wait can retry finalization. Irrecoverable proof loss after
archiving returns to development. Preserve the archive and the old review,
then verify and submit a new report on the current candidate.

A timeout can overlap protected restoration. The controller waits for
release and checks for a natural exit before it tries termination. A
nonzero exit observed during the wait requires a corrected commit. A zero
exit after the deadline still needs fresh proof. Missing or contradictory
outcome fields cannot establish either success or a permanent failure.

The handoff comment can reach GitHub before the description changes.
Run `settle-publications` after an interruption at either step. It corrects
a delivered comment once. If delivery is uncertain, check GitHub and use
`--confirm-absent` only for an absent comment. Settlement never posts the
original handoff. Explicit resume rechecks the review and gates.

If a direct retry finds missing proof or a changed gate input before
GitHub lists the comment, the review is withdrawn locally. Keep the
dispatch record. A later visible comment needs one correction after it
appears. A confirmed absent comment needs none. If the description
edit already began, check its correction too, even when delivery of
the earlier comment is known.

After an authorized version change, a withdrawn, never-sent receipt
stays withdrawn and cannot block a fresh review. A dispatched receipt
still awaiting confirmation keeps its correction pending across that
change. If activation reports `committed_settlement_failed`, the new
version is already recorded. Use `settle-publications` to reconcile
delivery. A late receipt still needs its own subsequent correction.

Settlement may retire the handoff receipt while the PR description
still needs correction. If proof disappears during this interval,
finalization saves the withdrawal before retrying GitHub. This also
applies to an owner resume after an edit timeout. Complete the
pending edit with `settle-publications`. Even if the old log reappears,
resume in development and submit fresh verification and review.

If the timeout record lacks a reliable exit observation or a definite
answer about open output streams, check that no descendant is still
running. Only then use `qualify --rerun-unknown`. An intact timeout with
closed output can retry after the gate process exits. An independently
recorded nonzero exit still requires a corrected candidate.
