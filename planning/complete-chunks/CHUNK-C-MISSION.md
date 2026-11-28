# Child mission C: early prerequisites, readiness dimensions, generated status and combined verification

This is the complete acceptance contract for **chunk C** of the sprint in
[SPRINT-PLAN.md](SPRINT-PLAN.md) (revision 2, which splits the original
chunk C into C and D). Parent mission: [PARENT-MISSION.md](PARENT-MISSION.md)
(mission ID `development-process-complete-chunks-20261128`, sha256
`b0a6086d70c8e7b3f47ddd315c3d95cc56175b6311098a8a2dc7a2006c8e43ca`) and its
matrix [PARENT-ACCEPTANCE.md](PARENT-ACCEPTANCE.md) (sha256
`5a3a0ca18efb53b60d62b447422e13866be041570419235adb890a941e6d7dcd`). The
parent supplies context; this file governs this PR's functional acceptance.
Work the sprint plan assigns to chunks A, B and D is not a defect here unless
this chunk's criteria or existing behavior require it.

Base and dependency: stacked on chunk B, branch `claude/complete-chunks-b`,
at commit `7f10ef6` when this chunk started (itself stacked on chunk A). This
PR targets that branch and is reviewed on its own diff from it and on the
resulting tree. Later changes to A or B are merged forward and re-verified.

## Binding common rules (from the parent, unchanged)

Parent mission sections 2 (deliverables and working rules) and 3 (execution
budget, bootstrap authority, standing continuation authority) bind this chunk
exactly as written, including: the one shared 24-hour active-elapsed allowance
across all chunks; owner-only merge, release, tags, installation, activation
of pre-existing enrollments and destructive history changes; no outside human
reviewers; the pinned supervisor outside the candidate worktree, with
candidate code tested only in disposable fixtures; supervising reports and
commands conforming to the pinned supervisor's schema; and the standing
authority to resume an age-based no-progress stop after a recorded diagnosis
and to use `resume --max-rounds` to admit the next completed candidate. All
safeguards for credentials, protected data, single-writer ownership, locks,
exact candidate/evidence identity, restoration, review integrity and honest
reporting stay in force. No acceptance condition may be weakened.

## Purpose

Discover handoff capability problems at enrollment, keep review approval,
verification and finalization as separate persisted readiness facts, generate
current status from controller state, let a clerical correction reuse
unchanged qualification only under a declared scope with exact attribution,
monitor long operations without killing quiet ones, and verify the combined
resulting sprint state before a sprint is reported complete.

## Acceptance criteria

C1. **Early handoff capability (M6, T13).** Enrollment exercises the GitHub
required-check inventory and commit-check operations the handoff depends on,
records the result and reports a missing capability before development; a 403
or unknown answer is never treated as "no required checks", and a verified
empty inventory is recorded as such. Finalization rechecks it fresh.

C2. **Bounded external recovery (T12).** Transient failures of those GitHub
operations are retried within a bound; permanent answers become precise
blockers at once; retries are never counted as reviews.

C3. **Separate readiness (M6, T14).** `status` reports implementation/review
readiness for the identified candidate and contract, required verification
and limitations, and administrative finalization readiness separately. An
administrative failure after an accepted ready review preserves the approval;
once the prerequisite recovers, the unchanged still-valid candidate finalizes
without another review; material changes still invalidate.

C4. **Generated status and telemetry (M7, T15).** Current owner-facing status
(child readiness, findings, verification, finalization, review counts, and
under policy 2 the envelope and parent progress with the next action) is
generated from persisted state (`status --handoff`), agrees with it after
review, correction and finalization transitions, and leaves dated records
intact. Telemetry derived from recorded events covers first-review findings,
rejected repairs, owner interruptions by reason, time to a reviewed chunk and
later-discovered defects.

C5. **Scoped evidence reuse (M7, T16).** A gate may declare a clerical scope;
`verify --reuse-from` carries an ancestor's passing receipt to the candidate
only when every changed path is within it, with exact attribution (the commit
it ran on, the source receipt digest, changed paths, scope and reason) and
re-validation at use. No blanket documentation exemption; a gate without a
scope always runs; old evidence is never presented as having run on the new
commit.

C6. **Long operations (M7, T20).** Gate runs report periodic, actionable
timing (elapsed, silence, abnormal duration against the observed median,
envelope state, time to deadline) without terminating a quiet process for
silence; interrupted runs keep their markers and charged time.

C7. **Combined verification (M1).** A sprint is reported complete only when
every child is ready for owner review, nothing is unresolved and a recorded
combined verification (the head containing every chunk, or a disposable merge
of the approved heads) passed the children's required gates for their current
approved heads; a later head change makes it stale.

C8. **Documentation and tests.** The README documents C1-C7. Behavior tests
with real temporary Git repositories, controller state and labeled
simulations cover C1-C7 (parent rows T12, T13, T14, T15, T16, T20 and the
combined-state part of M1) and keep the A and B tests passing. The required
`unit` gate passes on the candidate.

## Verification

The `unit` gate through the pinned supervisor's `verify`. Live smoke and the
permissions probe are not required for this chunk (no prompt, report schema,
permission or process-isolation change); the limited live demonstration of the
policy-2 prompts and report is assigned to chunk D.

## Established limitations

- Adoption of existing enrollments, the atomic approach/budget adjustment,
  the built-in project defaults, protocol documentation, the rollout and
  rollback procedure, the end-to-end two-PR demonstration and the live
  demonstration are chunk D. Until D the new policy stays opt-in.
- The owner handoff comment itself keeps its existing content; the generated
  current status is available through `status --handoff`.

## Remaining sprint obligations (assigned elsewhere)

Chunk D: M8 (adoption, atomic adjustment, project defaults, documentation,
rollout and rollback tested in a disposable installation), T01 end-to-end,
T17 adoption part, T19 atomic adjustment, and the limited live demonstration.
