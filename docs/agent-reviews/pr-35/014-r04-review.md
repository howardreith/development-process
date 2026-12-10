<!-- agent-review:v1 enrollment=devproc-claude-combined-continuation-controller-20261209185704-a5d9 key=r04-review part=1/1 sha256=b5751ce728deacfa76652d6649a645142a164213fa7628ece376811de1b91a8d -->
### Codex GPT-6.2 Astra — review — round 4 — candidate `8db2e27f92`

**Decision:** `changes_required` — The combined lineage, Windows containment evidence, sprint-extension evidence, and platform checks pass. The later-workflow command can still authorize against ambiguous child ownership or a detectably rolled-back history. A failed enrollment can also leave the owner without a working recovery command.

## Continuation for Claude

Make grant issuance and enrollment use consistent evidence for the frozen child, its physical owner, and every consumed grant. Cover legacy cancellations whose publication failed, partial claim writes recovered by a fresh controller, and restoration of the sprint directory while child state survives. Resolve the reviewed-source, squash-merge, shared-registry, and surviving-reviewer cases in the findings below.

Keep the work within the combined controller mission. Preserve the frozen contract, elapsed accounting, existing child pins, predecessor source and archive rules, and the reviewed process-containment design. Bind the corrective evidence and required platform checks to the next candidate.

#### Findings

**R1-F2** · P1 · defect · blocks readiness — PR comments still do not establish whether this frozen child enrolled
- Location: `agent_review/agent_review.py:8808`; acceptance: Later-workflow authorization 4, Later-workflow authorization 6, Later-workflow authorization 7
- Trigger: A legacy child in a custom root is cancelled before its first successful publication, or a sprint reuses a branch from an earlier cancelled enrollment.
- Expected: Started status identifies an enrollment of this particular frozen child. A pre-created draft remains eligible, and a completed legacy enrollment remains identifiable through a publication failure.
- Actual: Enrollment writes state and claims without posting an enrollment comment. Cancellation publication is best effort at lines 6294–6301 and both claims can then be released. A cancelled legacy child outside the scanned roots can therefore have an empty PR and be admitted again. In the other direction, every matching marker on the branch is counted, even when a readable local state identifies it as an enrollment from before this sprint.
- Why it blocks / does not: The owner can grant a second enrollment to a previously started child or permanently exclude a genuine first enrollment.
- Requested correction: Reconcile PR evidence with the sprint identity and available legacy state roots, including an explicitly supplied enrollment root. Provide a supported way to resolve an ambiguous legacy draft. Correct the README's guarantee that every enrollment posts a marker.
- Requested evidence: Cancel a pre-ledger enrollment before its first review with the simulated GitHub cancellation post failing. From another home, demonstrate that it cannot enroll again. Also show that markers from a cancelled enrollment predating sprint capture leave a new child on that branch eligible.

**R1-F3** · P1 · defect · blocks readiness — A legacy child's missing claim still bypasses its operation checks
- Location: `agent_review/agent_review.py:9015`; acceptance: Later-workflow authorization 7, Later-workflow authorization 8
- Trigger: An active pre-ledger child is outside the caller's roots and loses its registry claim while its state, worktree marker, and PR review marker survive.
- Expected: An active enrollment has one verified physical owner. Evidence sufficient to mark a child as started must also distinguish a completed cancellation from an active enrollment whose claim was lost.
- Actual: A pre-ledger child found only through a PR marker gets an enrollment ID but no claimed controller. The grant loop consequently skips its helper lock and liveness checks. Even for a ledger entry, line 8755 skips the recorded state directory when the claimed ID matches, so two physical directories carrying that ID can be treated as one owner.
- Why it blocks / does not: A sibling grant can commit while the controller cannot establish which directory owns a participating child's operation or lock.
- Requested correction: Refuse unresolved ownership for legacy marker-only enrollments. Where a ledger location exists, reconcile its physical directory with the claimed directory before selecting the helper lock.
- Requested evidence: Use an active pre-ledger child in another home with a visible review marker, a held helper lock, and a missing host claim. Show refusal with unchanged grant history. Also cover a restored copy of the same enrollment ID in a different physical directory.

**R2-F2** · P2 · defect · blocks readiness — A clean squash onto an advanced target still rejects the reviewed package
- Location: `agent_review/agent_review.py:8943`; acceptance: Later-workflow authorization 1, Later-workflow authorization 6
- Trigger: The target gains an unrelated file between handoff and the owner's squash merge.
- Expected: A squash that preserves the reviewed changes and authenticated archive supports authorization of the package from H.
- Actual: The new squash path compares the complete merge tree with the complete archive tree. An unrelated file already present on the target makes the trees differ, even when the squash carries every reviewed change and archive record intact.
- Why it blocks / does not: An ordinary target advance can make the owner's first authorization of the exact reviewed package impossible after a clean squash merge.
- Requested correction: Verify what the squash incorporated relative to its target parent, retaining the exact PR head, source-package, and archive checks.
- Requested evidence: Advance the target with an unrelated file before the squash. Show authorization for the package from H when the reviewed changes and records survive, and refusal when a reviewed record is missing or altered.

**R3-F2** · P1 · defect · blocks readiness — A retained partial enrollment cannot use the prescribed cancellation path
- Location: `agent_review/agent_review.py:9459`; acceptance: Later-workflow authorization 4, Later-workflow authorization 7, Later-workflow authorization 12
- Trigger: Enrollment stops between the host-claim and worktree-marker writes, or the marker write and subsequent host-claim removal both fail.
- Expected: A fresh controller can identify and reconcile the partial attempt, leaving a valid enrollment or an abandoned attempt that can be retried.
- Actual: If removal of the new host claim fails after the marker write failed, the handler keeps state and directs the owner to cancel. The CLI's guarded cancellation requires both claims at line 10446. Enrollment also refuses the occupied registry slot. A process exit between the two durable writes leaves the same state without running the rollback handler.
- Why it blocks / does not: Even after the transient filesystem problem clears, the documented recovery command refuses and the child remains stranded.
- Requested correction: Provide recovery for partial claim creation under the existing locks. Keep normal ownership checks strict and document a command that actually works from the persisted state.
- Requested evidence: Stop after the host claim is durable and before the worktree marker exists, or make the first rollback unlink fail. Start a fresh controller and complete recovery through the CLI, then verify the ledger and both claims without hand edits.

**R3-F3** · P2 · defect · blocks readiness — Restoring both sprint sidecars bypasses the rollback check at enrollment
- Location: `agent_review/agent_review.py:9255`; acceptance: Later-workflow authorization 6, Later-workflow authorization 7
- Trigger: The sprint directory is restored to an earlier backup while its enrolled children's state directories and registry remain current.
- Expected: A consumed authorization visible in durable child state prevents later-workflow enrollment until its original grant is restored.
- Actual: Enrollment checks sibling consumers only through the children ledger. Restoring the sprint directory from a backup can roll back both sidecar files together while an enrolled sibling's registry claim and state still name the missing grant. In that state sprint-status can identify the missing reference and grant issuance refuses, but a new child can consume the surviving earlier grant.
- Why it blocks / does not: Two controller entry points can give opposite admission decisions on the same demonstrably damaged sprint.
- Requested correction: Reconcile consumed references available from enrolled siblings as well as the ledger before admitting a later-workflow child.
- Requested evidence: Restore both sprint sidecars to a valid backup taken after grant one. Keep a sibling's active claim and state from grant two. Show that another child cannot enroll under grant one until the complete history is restored.

**R3-F5** · P2 · defect · blocks readiness — A dead launcher can hide a surviving reviewer from authorization
- Location: `agent_review/agent_review.py:8826`; acceptance: Later-workflow authorization 7, Later-workflow authorization 8
- Trigger: The controller exits abruptly and the recorded launcher exits while its reviewer child continues using the snapshot.
- Expected: An observable surviving reviewer prevents authorization until its operation ends.
- Actual: For an unended attempt, the snapshot-process lookup runs only when the PID field is absent. If the recorded launcher has exited, a surviving reviewer whose command line still names the snapshot is skipped.
- Why it blocks / does not: The owner command can append a grant while a participating child review is still running after its writer lock was released.
- Requested correction: Use the available snapshot liveness evidence for an unended attempt when the recorded launcher has exited. Keep completed attempts exempt from PID reuse checks.
- Requested evidence: Use a POSIX fixture with an exited launcher and a live reviewer process carrying the recorded snapshot path. Show refusal, then success after the process ends and the attempt is reconciled. This check belongs in authorization admission.

**R4-F1** · P1 · defect · blocks readiness — Grant issuance and enrollment disagree about sibling registry claims
- Location: `agent_review/agent_review.py:8734`; acceptance: Later-workflow authorization 6, Later-workflow authorization 7, Later-workflow authorization 8, Later-workflow authorization 11
- Trigger: A claim names another declared branch, including when a predecessor and dependent share the legacy registry key.
- Expected: Grant issuance, status, and enrollment agree on which exact branch owns a registry slot and preserve a dependent's predecessor handoff.
- Actual: A claim naming any declared sibling is skipped before its physical key or contents are verified. A misplaced claim naming a sibling with a different key can therefore yield a grant. With a genuine shared key, the grant can list the second child, but enrollment at line 9412 unconditionally refuses the predecessor's occupied registry slot. Releasing the predecessor would invalidate the required handoff.
- Why it blocks / does not: An ambiguous claim can pass authorization, and a valid frozen dependency can receive a grant with no usable enrollment path.
- Requested correction: Reconcile claims by physical registry key and exact branch throughout admission. Refuse misplaced claims and handle a legitimate shared key consistently with the existing writer exclusion and dependency rules.
- Requested evidence: Show refusal for a misplaced claim naming a distinct-key sibling. Extend the slash/underscore fixture through a predecessor handoff and dependent enrollment, verifying the predecessor's H and A and exclusion of a concurrent writer.

**R4-F2** · P1 · defect · blocks readiness — Reviewed-source verification still honors local Git replacement objects
- Location: `agent_review/agent_review.py:8904`; acceptance: Later-workflow authorization 3, Later-workflow authorization 7
- Trigger: The checkout used to verify the reviewed enrollment has a local replacement for a workflow object.
- Expected: The reviewed commit and its actual tree and blob objects establish the installed package's contents independently of local object replacements.
- Actual: The tree listing and blob reads use Git's default object view. Local replacement refs can change the contents returned for a reviewed object ID. Comparing installed bytes with that response can authenticate content other than the object stored under H.
- Why it blocks / does not: The command can accept a package that differs from the independently reviewed commit despite the new clean-filter check.
- Requested correction: Disable Git object replacement for verification of the fixed source objects and their tree, or independently verify their object identities.
- Requested evidence: Use a benign local replacement object in the review fixture. Show that the package matching the original reviewed object qualifies and a package matching only the replacement is refused.

#### Prior finding assessments

- **R1-F1** — `fix_verified` — The clean-filter fixture passed. Installed bytes are now compared with blob contents using an explicit CRLF conversion. R4-F2 concerns a separate Git object-resolution mechanism.
- **R1-F2** — `fix_rejected` — The visible empty draft, reused PR with a cancellation marker, and restored custom-root option are covered. Failed cancellation publication and markers belonging to an earlier sprint still produce incorrect eligibility decisions.
- **R1-F3** — `fix_rejected` — The ledger-backed cross-home case and partial JSON fixture now refuse. A pre-ledger marker carries no verified cancellation or physical owner, and equal enrollment IDs can suppress a recorded-directory mismatch.
- **R2-F2** — `fix_rejected` — The tested squash with exactly A's tree now succeeds. A clean squash that also carries an unrelated target addition still fails the whole-tree equality check.
- **R3-F1** — `fix_verified` — The owner command checks the existing entry's package digest before reporting a retry. The focused run covers same-package success and same-fingerprint, different-package refusal.
- **R3-F2** — `fix_rejected` — The marker-write failure fixture proves a successful rollback and retry. If rollback cannot release the sole claim, the retained state fails the documented CLI cancellation guard.
- **R3-F3** — `fix_rejected` — The two-grant fixture now refuses rollback of the authorization file alone. Restoring its adjacent children ledger to the same backup still lets enrollment disregard a surviving sibling's consumed reference.
- **R3-F4** — `fix_verified` — The ledger reader rejects a latest event after its clock observation, and an append uses the same instant for validation and recording. The focused test covers status, authorization, and later-package enrollment.
- **R3-F5** — `fix_rejected` — The live recorded PID and completed-attempt cases pass. A populated PID for an exited launcher still suppresses the lookup that could identify its surviving reviewer.
- **R3-F6** — `fix_verified` — Each physical branch lock is now acquired once. The focused fixture verifies authorization with idle colliding branches and refusal with the shared lock held. R4-F1 concerns the registry claim used after locking.

#### Evidence assessment

- **Inspected:** The mission and its digest, repository instructions, operating guide, protocol, developer report, transcript pointer, and all ten pending findings.; The repair from eee8639988d95e746de5773e5aeba13bede44f34 to the candidate across the controller, tests, and README.; Merge f9a7983251c41223b58394663f5c8d3496755748 has the exact reviewed #32 and #34 source commits as parents. Comparing each side with its original change produced matching added and removed lines.
- **Executed verification:** The controller's unit receipt names the exact candidate, records exit 0 and an unchanged worktree, and matches the supplied log's SHA-256. The Windows run completed 562 tests in 360.8 seconds with 7 skips.; Windows acceptance blob 9c4fd8302332eaa2becd5186e91faaa23721b8c8 names the candidate and records a clean worktree before and after. It reports 73 portability tests with 2 skips, five successful repetitions of the reviewer PID-recording race, and 29 passing sprint tests. The output includes persisted interruption outcomes, bounded cleanup, and an unrelated process surviving.; Hosted record 7045db67d012e7b15f499200ce23b5a07df44276 records successful Windows and Ubuntu jobs for push run 48462464216 and PR run 48462469919 at the candidate SHA. The workflow invokes the full suite on both platforms.
- **Source inspection only:** Traced the additional failure cases below through the production paths for PR publication, claim lookup, guarded cancellation, grant consumption, reviewer liveness, and Git object verification. These cases are source findings.
- **Required gaps:** The outstanding cases need observations showing that ambiguous ownership and detectable rollback prevent admission, and that a fresh controller can recover a partial enrollment.; The reviewed-source and merge cases need observations distinguishing the exact reviewed package from locally substituted contents while accepting an unrelated target-branch advance.
- **Limitations:** This read-only review used the recorded executions. The hosted results were inspected from the supplied Git object.; The separate Docker run and the inventory of the real existing sprint are developer-reported. The hosted Ubuntu push job independently covers the Linux full suite.

#### Summary

- **Delivered behavior:** The branch combines the two reviewed sources. The tested paths preserve Windows reviewer identity through interruption, reopen an exhausted sprint through an extension, bind a grant to its installed package, and enroll a dependent from its predecessor's reviewed source. The optional #34 assertion now checks that the concurrent writer completed every grant.
- **Scope reviewed:** Final correction review of the round 3 repair and its affected callers. Inspection followed the new checks through cancellation publication, guarded CLI recovery, sprint status, dependency enrollment, and Git source verification because those paths determine whether a grant is valid and usable.
- **Pending later-phase work:** none
- **Unresolved questions:** none
- **Remaining owner review:** Review the corrected combined controller for installation. Installation and authorization for the existing sprint are owner decisions.

#### Provenance (controller-recorded)

| | Requested | Observed |
|---|---|---|
| Model | `gpt-6.2-astra` | `gpt-6.2-astra` (turns ['gpt-6.2-astra']) |
| Reasoning effort | `max` | `max` (turns ['max']) |
| Sandbox / approvals | read-only / never | `read-only` / `never` |

Owner guidance bound to this review: none.

Owner amendments bound to this review: none.

Codex CLI `0.174.0`, thread `01a25e00-a895-7cd0-ade5-1a3cdaf5d90f`, duration 909.9s, response sha256 `df557275e5d689fd4cac26ed9c673110c395dbe92aedaea53059c5fb9dc6dc27`, request `devproc-claude-combined-continuation-controller-20261209185704-a5d9-r04-a64898`. Observed values come from the Codex session rollout's recorded thread settings, not from the model's own statements; the serving backend's model identity is not separately exposed.

<details><summary>Complete structured review (agent-review.review.v1)</summary>

```json
{
  "candidate_commit": "8db2e27f925e4ab498dd3b14f7937a4e8a4a1280",
  "checkpoint_id": "final",
  "checkpoint_type": "final",
  "decision": "changes_required",
  "decision_rationale": "The combined lineage, Windows containment evidence, sprint-extension evidence, and platform checks pass. The later-workflow command can still authorize against ambiguous child ownership or a detectably rolled-back history. A failed enrollment can also leave the owner without a working recovery command.\n\n## Continuation for Claude\n\nMake grant issuance and enrollment use consistent evidence for the frozen child, its physical owner, and every consumed grant. Cover legacy cancellations whose publication failed, partial claim writes recovered by a fresh controller, and restoration of the sprint directory while child state survives. Resolve the reviewed-source, squash-merge, shared-registry, and surviving-reviewer cases in the findings below.\n\nKeep the work within the combined controller mission. Preserve the frozen contract, elapsed accounting, existing child pins, predecessor source and archive rules, and the reviewed process-containment design. Bind the corrective evidence and required platform checks to the next candidate.",
  "evidence_assessment": {
    "executed_verification": [
      "The controller's unit receipt names the exact candidate, records exit 0 and an unchanged worktree, and matches the supplied log's SHA-256. The Windows run completed 562 tests in 360.8 seconds with 7 skips.",
      "Windows acceptance blob 9c4fd8302332eaa2becd5186e91faaa23721b8c8 names the candidate and records a clean worktree before and after. It reports 73 portability tests with 2 skips, five successful repetitions of the reviewer PID-recording race, and 29 passing sprint tests. The output includes persisted interruption outcomes, bounded cleanup, and an unrelated process surviving.",
      "Hosted record 7045db67d012e7b15f499200ce23b5a07df44276 records successful Windows and Ubuntu jobs for push run 48462464216 and PR run 48462469919 at the candidate SHA. The workflow invokes the full suite on both platforms."
    ],
    "inspected": [
      "The mission and its digest, repository instructions, operating guide, protocol, developer report, transcript pointer, and all ten pending findings.",
      "The repair from eee8639988d95e746de5773e5aeba13bede44f34 to the candidate across the controller, tests, and README.",
      "Merge f9a7983251c41223b58394663f5c8d3496755748 has the exact reviewed #32 and #34 source commits as parents. Comparing each side with its original change produced matching added and removed lines."
    ],
    "limitations": [
      "This read-only review used the recorded executions. The hosted results were inspected from the supplied Git object.",
      "The separate Docker run and the inventory of the real existing sprint are developer-reported. The hosted Ubuntu push job independently covers the Linux full suite."
    ],
    "required_gaps": [
      "The outstanding cases need observations showing that ambiguous ownership and detectable rollback prevent admission, and that a fresh controller can recover a partial enrollment.",
      "The reviewed-source and merge cases need observations distinguishing the exact reviewed package from locally substituted contents while accepting an unrelated target-branch advance."
    ],
    "source_inspection_only": [
      "Traced the additional failure cases below through the production paths for PR publication, claim lookup, guarded cancellation, grant consumption, reviewer liveness, and Git object verification. These cases are source findings."
    ]
  },
  "findings": [
    {
      "acceptance_ids": [
        "Later-workflow authorization 4",
        "Later-workflow authorization 6",
        "Later-workflow authorization 7"
      ],
      "actual": "Enrollment writes state and claims without posting an enrollment comment. Cancellation publication is best effort at lines 6294\u20136301 and both claims can then be released. A cancelled legacy child outside the scanned roots can therefore have an empty PR and be admitted again. In the other direction, every matching marker on the branch is counted, even when a readable local state identifies it as an enrollment from before this sprint.",
      "blocking_rationale": "The owner can grant a second enrollment to a previously started child or permanently exclude a genuine first enrollment.",
      "blocks_readiness": true,
      "category": "defect",
      "expected": "Started status identifies an enrollment of this particular frozen child. A pre-created draft remains eligible, and a completed legacy enrollment remains identifiable through a publication failure.",
      "id": "R1-F2",
      "location": {
        "file": "agent_review/agent_review.py",
        "line": 8808
      },
      "priority": "P1",
      "requested_correction": "Reconcile PR evidence with the sprint identity and available legacy state roots, including an explicitly supplied enrollment root. Provide a supported way to resolve an ambiguous legacy draft. Correct the README's guarantee that every enrollment posts a marker.",
      "requested_evidence": "Cancel a pre-ledger enrollment before its first review with the simulated GitHub cancellation post failing. From another home, demonstrate that it cannot enroll again. Also show that markers from a cancelled enrollment predating sprint capture leave a new child on that branch eligible.",
      "title": "PR comments still do not establish whether this frozen child enrolled",
      "trigger": "A legacy child in a custom root is cancelled before its first successful publication, or a sprint reuses a branch from an earlier cancelled enrollment."
    },
    {
      "acceptance_ids": [
        "Later-workflow authorization 7",
        "Later-workflow authorization 8"
      ],
      "actual": "A pre-ledger child found only through a PR marker gets an enrollment ID but no claimed controller. The grant loop consequently skips its helper lock and liveness checks. Even for a ledger entry, line 8755 skips the recorded state directory when the claimed ID matches, so two physical directories carrying that ID can be treated as one owner.",
      "blocking_rationale": "A sibling grant can commit while the controller cannot establish which directory owns a participating child's operation or lock.",
      "blocks_readiness": true,
      "category": "defect",
      "expected": "An active enrollment has one verified physical owner. Evidence sufficient to mark a child as started must also distinguish a completed cancellation from an active enrollment whose claim was lost.",
      "id": "R1-F3",
      "location": {
        "file": "agent_review/agent_review.py",
        "line": 9015
      },
      "priority": "P1",
      "requested_correction": "Refuse unresolved ownership for legacy marker-only enrollments. Where a ledger location exists, reconcile its physical directory with the claimed directory before selecting the helper lock.",
      "requested_evidence": "Use an active pre-ledger child in another home with a visible review marker, a held helper lock, and a missing host claim. Show refusal with unchanged grant history. Also cover a restored copy of the same enrollment ID in a different physical directory.",
      "title": "A legacy child's missing claim still bypasses its operation checks",
      "trigger": "An active pre-ledger child is outside the caller's roots and loses its registry claim while its state, worktree marker, and PR review marker survive."
    },
    {
      "acceptance_ids": [
        "Later-workflow authorization 1",
        "Later-workflow authorization 6"
      ],
      "actual": "The new squash path compares the complete merge tree with the complete archive tree. An unrelated file already present on the target makes the trees differ, even when the squash carries every reviewed change and archive record intact.",
      "blocking_rationale": "An ordinary target advance can make the owner's first authorization of the exact reviewed package impossible after a clean squash merge.",
      "blocks_readiness": true,
      "category": "defect",
      "expected": "A squash that preserves the reviewed changes and authenticated archive supports authorization of the package from H.",
      "id": "R2-F2",
      "location": {
        "file": "agent_review/agent_review.py",
        "line": 8943
      },
      "priority": "P2",
      "requested_correction": "Verify what the squash incorporated relative to its target parent, retaining the exact PR head, source-package, and archive checks.",
      "requested_evidence": "Advance the target with an unrelated file before the squash. Show authorization for the package from H when the reviewed changes and records survive, and refusal when a reviewed record is missing or altered.",
      "title": "A clean squash onto an advanced target still rejects the reviewed package",
      "trigger": "The target gains an unrelated file between handoff and the owner's squash merge."
    },
    {
      "acceptance_ids": [
        "Later-workflow authorization 4",
        "Later-workflow authorization 7",
        "Later-workflow authorization 12"
      ],
      "actual": "If removal of the new host claim fails after the marker write failed, the handler keeps state and directs the owner to cancel. The CLI's guarded cancellation requires both claims at line 10446. Enrollment also refuses the occupied registry slot. A process exit between the two durable writes leaves the same state without running the rollback handler.",
      "blocking_rationale": "Even after the transient filesystem problem clears, the documented recovery command refuses and the child remains stranded.",
      "blocks_readiness": true,
      "category": "defect",
      "expected": "A fresh controller can identify and reconcile the partial attempt, leaving a valid enrollment or an abandoned attempt that can be retried.",
      "id": "R3-F2",
      "location": {
        "file": "agent_review/agent_review.py",
        "line": 9459
      },
      "priority": "P1",
      "requested_correction": "Provide recovery for partial claim creation under the existing locks. Keep normal ownership checks strict and document a command that actually works from the persisted state.",
      "requested_evidence": "Stop after the host claim is durable and before the worktree marker exists, or make the first rollback unlink fail. Start a fresh controller and complete recovery through the CLI, then verify the ledger and both claims without hand edits.",
      "title": "A retained partial enrollment cannot use the prescribed cancellation path",
      "trigger": "Enrollment stops between the host-claim and worktree-marker writes, or the marker write and subsequent host-claim removal both fail."
    },
    {
      "acceptance_ids": [
        "Later-workflow authorization 6",
        "Later-workflow authorization 7"
      ],
      "actual": "Enrollment checks sibling consumers only through the children ledger. Restoring the sprint directory from a backup can roll back both sidecar files together while an enrolled sibling's registry claim and state still name the missing grant. In that state sprint-status can identify the missing reference and grant issuance refuses, but a new child can consume the surviving earlier grant.",
      "blocking_rationale": "Two controller entry points can give opposite admission decisions on the same demonstrably damaged sprint.",
      "blocks_readiness": true,
      "category": "defect",
      "expected": "A consumed authorization visible in durable child state prevents later-workflow enrollment until its original grant is restored.",
      "id": "R3-F3",
      "location": {
        "file": "agent_review/agent_review.py",
        "line": 9255
      },
      "priority": "P2",
      "requested_correction": "Reconcile consumed references available from enrolled siblings as well as the ledger before admitting a later-workflow child.",
      "requested_evidence": "Restore both sprint sidecars to a valid backup taken after grant one. Keep a sibling's active claim and state from grant two. Show that another child cannot enroll under grant one until the complete history is restored.",
      "title": "Restoring both sprint sidecars bypasses the rollback check at enrollment",
      "trigger": "The sprint directory is restored to an earlier backup while its enrolled children's state directories and registry remain current."
    },
    {
      "acceptance_ids": [
        "Later-workflow authorization 7",
        "Later-workflow authorization 8"
      ],
      "actual": "For an unended attempt, the snapshot-process lookup runs only when the PID field is absent. If the recorded launcher has exited, a surviving reviewer whose command line still names the snapshot is skipped.",
      "blocking_rationale": "The owner command can append a grant while a participating child review is still running after its writer lock was released.",
      "blocks_readiness": true,
      "category": "defect",
      "expected": "An observable surviving reviewer prevents authorization until its operation ends.",
      "id": "R3-F5",
      "location": {
        "file": "agent_review/agent_review.py",
        "line": 8826
      },
      "priority": "P2",
      "requested_correction": "Use the available snapshot liveness evidence for an unended attempt when the recorded launcher has exited. Keep completed attempts exempt from PID reuse checks.",
      "requested_evidence": "Use a POSIX fixture with an exited launcher and a live reviewer process carrying the recorded snapshot path. Show refusal, then success after the process ends and the attempt is reconciled. This check belongs in authorization admission.",
      "title": "A dead launcher can hide a surviving reviewer from authorization",
      "trigger": "The controller exits abruptly and the recorded launcher exits while its reviewer child continues using the snapshot."
    },
    {
      "acceptance_ids": [
        "Later-workflow authorization 6",
        "Later-workflow authorization 7",
        "Later-workflow authorization 8",
        "Later-workflow authorization 11"
      ],
      "actual": "A claim naming any declared sibling is skipped before its physical key or contents are verified. A misplaced claim naming a sibling with a different key can therefore yield a grant. With a genuine shared key, the grant can list the second child, but enrollment at line 9412 unconditionally refuses the predecessor's occupied registry slot. Releasing the predecessor would invalidate the required handoff.",
      "blocking_rationale": "An ambiguous claim can pass authorization, and a valid frozen dependency can receive a grant with no usable enrollment path.",
      "blocks_readiness": true,
      "category": "defect",
      "expected": "Grant issuance, status, and enrollment agree on which exact branch owns a registry slot and preserve a dependent's predecessor handoff.",
      "id": "R4-F1",
      "location": {
        "file": "agent_review/agent_review.py",
        "line": 8734
      },
      "priority": "P1",
      "requested_correction": "Reconcile claims by physical registry key and exact branch throughout admission. Refuse misplaced claims and handle a legitimate shared key consistently with the existing writer exclusion and dependency rules.",
      "requested_evidence": "Show refusal for a misplaced claim naming a distinct-key sibling. Extend the slash/underscore fixture through a predecessor handoff and dependent enrollment, verifying the predecessor's H and A and exclusion of a concurrent writer.",
      "title": "Grant issuance and enrollment disagree about sibling registry claims",
      "trigger": "A claim names another declared branch, including when a predecessor and dependent share the legacy registry key."
    },
    {
      "acceptance_ids": [
        "Later-workflow authorization 3",
        "Later-workflow authorization 7"
      ],
      "actual": "The tree listing and blob reads use Git's default object view. Local replacement refs can change the contents returned for a reviewed object ID. Comparing installed bytes with that response can authenticate content other than the object stored under H.",
      "blocking_rationale": "The command can accept a package that differs from the independently reviewed commit despite the new clean-filter check.",
      "blocks_readiness": true,
      "category": "defect",
      "expected": "The reviewed commit and its actual tree and blob objects establish the installed package's contents independently of local object replacements.",
      "id": "R4-F2",
      "location": {
        "file": "agent_review/agent_review.py",
        "line": 8904
      },
      "priority": "P1",
      "requested_correction": "Disable Git object replacement for verification of the fixed source objects and their tree, or independently verify their object identities.",
      "requested_evidence": "Use a benign local replacement object in the review fixture. Show that the package matching the original reviewed object qualifies and a package matching only the replacement is refused.",
      "title": "Reviewed-source verification still honors local Git replacement objects",
      "trigger": "The checkout used to verify the reviewed enrollment has a local replacement for a workflow object."
    }
  ],
  "prior_finding_assessments": [
    {
      "assessment": "fix_verified",
      "finding_id": "R1-F1",
      "rationale": "The clean-filter fixture passed. Installed bytes are now compared with blob contents using an explicit CRLF conversion. R4-F2 concerns a separate Git object-resolution mechanism."
    },
    {
      "assessment": "fix_rejected",
      "finding_id": "R1-F2",
      "rationale": "The visible empty draft, reused PR with a cancellation marker, and restored custom-root option are covered. Failed cancellation publication and markers belonging to an earlier sprint still produce incorrect eligibility decisions."
    },
    {
      "assessment": "fix_rejected",
      "finding_id": "R1-F3",
      "rationale": "The ledger-backed cross-home case and partial JSON fixture now refuse. A pre-ledger marker carries no verified cancellation or physical owner, and equal enrollment IDs can suppress a recorded-directory mismatch."
    },
    {
      "assessment": "fix_rejected",
      "finding_id": "R2-F2",
      "rationale": "The tested squash with exactly A's tree now succeeds. A clean squash that also carries an unrelated target addition still fails the whole-tree equality check."
    },
    {
      "assessment": "fix_verified",
      "finding_id": "R3-F1",
      "rationale": "The owner command checks the existing entry's package digest before reporting a retry. The focused run covers same-package success and same-fingerprint, different-package refusal."
    },
    {
      "assessment": "fix_rejected",
      "finding_id": "R3-F2",
      "rationale": "The marker-write failure fixture proves a successful rollback and retry. If rollback cannot release the sole claim, the retained state fails the documented CLI cancellation guard."
    },
    {
      "assessment": "fix_rejected",
      "finding_id": "R3-F3",
      "rationale": "The two-grant fixture now refuses rollback of the authorization file alone. Restoring its adjacent children ledger to the same backup still lets enrollment disregard a surviving sibling's consumed reference."
    },
    {
      "assessment": "fix_verified",
      "finding_id": "R3-F4",
      "rationale": "The ledger reader rejects a latest event after its clock observation, and an append uses the same instant for validation and recording. The focused test covers status, authorization, and later-package enrollment."
    },
    {
      "assessment": "fix_rejected",
      "finding_id": "R3-F5",
      "rationale": "The live recorded PID and completed-attempt cases pass. A populated PID for an exited launcher still suppresses the lookup that could identify its surviving reviewer."
    },
    {
      "assessment": "fix_verified",
      "finding_id": "R3-F6",
      "rationale": "Each physical branch lock is now acquired once. The focused fixture verifies authorization with idle colliding branches and refusal with the shared lock held. R4-F1 concerns the registry claim used after locking."
    }
  ],
  "request_id": "devproc-claude-combined-continuation-controller-20261209185704-a5d9-r04-a64898",
  "round": 4,
  "schema_version": "agent-review.review.v1",
  "summary": {
    "delivered_behavior": "The branch combines the two reviewed sources. The tested paths preserve Windows reviewer identity through interruption, reopen an exhausted sprint through an extension, bind a grant to its installed package, and enroll a dependent from its predecessor's reviewed source. The optional #34 assertion now checks that the concurrent writer completed every grant.",
    "pending_later_phase_work": [],
    "remaining_owner_review": [
      "Review the corrected combined controller for installation. Installation and authorization for the existing sprint are owner decisions."
    ],
    "scope_reviewed": "Final correction review of the round 3 repair and its affected callers. Inspection followed the new checks through cancellation publication, guarded CLI recovery, sprint status, dependency enrollment, and Git source verification because those paths determine whether a grant is valid and usable.",
    "unresolved_questions": []
  }
}
```
</details>

_Model-generated review by Codex using the requested model, posted by the agent-review controller through the owner's GitHub account. Not a human review or approval._
