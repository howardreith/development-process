# Child mission A: sprint scope, child contracts and the shared work envelope

This is the complete acceptance contract for **chunk A** of the sprint in
[SPRINT-PLAN.md](SPRINT-PLAN.md). Parent mission: [PARENT-MISSION.md](PARENT-MISSION.md)
(mission ID `development-process-complete-chunks-20261128`, sha256
`b0a6086d70c8e7b3f47ddd315c3d95cc56175b6311098a8a2dc7a2006c8e43ca`) and its
matrix [PARENT-ACCEPTANCE.md](PARENT-ACCEPTANCE.md) (sha256
`5a3a0ca18efb53b60d62b447422e13866be041570419235adb890a941e6d7dcd`). The
parent supplies context; this file governs this PR's functional acceptance.
Work the sprint plan assigns to chunks B and C is not a defect here unless
this chunk's criteria or existing behavior require it.

Base: `main` at `e97f3c8`. No dependency on another PR.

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

Give the controller an explicit parent sprint with child PR chunks and one
persistent work envelope, and make review counts diagnostic instead of
authority-withdrawing for enrollments under the new policy, while leaving
every existing (legacy) enrollment's behavior and authority unchanged.

## Acceptance criteria

A1. **Parent sprint record.** A durable sprint record (outside any one
enrollment) holds the parent mission identity and snapshot, the agreed
requirements, the allocation of requirements to chunks (criteria with the
requirement portions they satisfy), the work envelope and its accounting,
plan revisions with reasons, and the enrollments bound to each chunk. A plan
is refused unless every required requirement is satisfied by a required
criterion of some chunk or listed as unresolved, and a requirement split
across chunks states each portion.

A2. **Child contracts.** Enrolling a chunk derives its contract from the
sprint: purpose, complete criteria (with satisfied requirement portions),
target/base and dependency source identity, verification, established
limitations, and the remaining sprint obligations assigned elsewhere. The
contract is frozen (content-addressed) as the enrollment's mission, its
checkpoint is a single final checkpoint whose exit conditions are exactly the
chunk's criteria, its digest is bound into the review request contract, and
the parent mission is supplied to both roles as context. The generic `single`
plan and its standalone behavior are unchanged; a standalone mission can use
the new policy through an implicit one-chunk sprint without building a
hierarchy.

A3. **Stacked and sequential children.** A chunk that depends on another
targets the dependency's enrolled branch, records its head at enrollment, is
reviewed on the diff from that base and the resulting tree, and cannot reach
owner readiness while its dependency has advanced beyond what it contains
(the affected readiness is invalidated, not silently kept). Children proceed
without an owner merge between them.

A4. **No requirement disappears.** Replanning is recorded and refused when it
would drop or weaken a required parent requirement, change the contract of a
chunk whose enrollment is live, or abandon an open finding of a cancelled
(replaced) child without carrying it into a required criterion of the new
plan; re-enrolling a replaced chunk requires those findings to be carried.

A5. **Counts are diagnostic under the new policy.** For policy-2
enrollments, the review-round count, finding age and developer-invocation
count never stop ordinary development or review while the envelope remains;
a high review count is reported as a convergence diagnostic. An owner-chosen
hard limit (sprint or enrollment level, or `resume --max-rounds`) is recorded
as such, enforced, and named in its stop reason. Existing watchdogs and
bounded retries (reviewer attempts per round, publication attempts, developer
deadlines) are unchanged. No new routine count cap is introduced.

A6. **One shared work envelope.** The envelope belongs to the sprint: active
elapsed time (wall-clock spans minus explicitly recorded idle pauses), shared
by every child, never replenished by a new enrollment, session, restart,
resume, cancellation or re-enrollment; only an explicit owner grant extends
it. Every substantive operation (headless developer invocation, reviewer
attempt, gate run) is recorded in the sprint ledger under its lock before
dispatch and closed after, interrupted operations are reconciled
conservatively, an idle pause is refused while an operation is running, a
dispatch while paused reopens active time, and a headless run that stops
records an idle pause only when nothing is running.

A7. **Exhaustion and honesty.** When the envelope is exhausted no new
developer invocation, reviewer attempt or gate run is dispatched and resume of
development or review is refused, with candidate, findings, evidence, usage
and the next step preserved and reported; finalizing an already-approved
chunk stays possible. Unavailable cost or token data is reported as
unavailable, never zero; a time-only envelope proceeds without cost data; an
explicit monetary ceiling is honored and blocks dispatch when the needed cost
data is unavailable.

A8. **Legacy compatibility.** State without the new policy member loads,
runs, stops and resumes exactly as before (review-round cap, no-progress
rules, invocation budget, `--max-rounds`), and nothing in this chunk changes
an existing enrollment's authority.

A9. **Status and documentation.** `status` shows the policy, hard limits,
envelope usage and remaining allowance for a policy-2 enrollment; `sprint
status` shows parent progress (requirement allocation and completion, each
chunk's child state, remaining obligations, carried findings, envelope and
the next permitted action) generated from persisted state, distinguishing a
child ready for owner review from a complete sprint. The README documents the
sprint commands, the time semantics and the policy difference.

A10. **Tests.** Behavior tests in `agent_review/test_agent_review.py` with
real temporary Git repositories, controller state, locks and archives (model
and GitHub boundaries simulated and labeled) cover A1–A9, including the
parent rows T02, T03, T04, T06, T09, T10, T11, the legacy part of T17, T18
and the envelope part of T19. The required `unit` gate passes on the
candidate.

## Verification

The `unit` gate (`python -m unittest discover -s agent_review -p "test_*.py" -v`)
through the pinned supervisor's `verify`. The candidate controller runs only
in disposable test fixtures. Live smoke and the permissions probe are not
required for this chunk: it changes no prompt, report schema, permission
construction or process isolation.

## Established limitations

- The developer report and its admission, repeated-repair diagnosis and the
  role prompts are chunk B; early prerequisites, readiness dimensions,
  combined sprint verification, adoption of existing enrollments, project
  defaults and the rollout procedure are chunk C. Until C, the new policy is
  opt-in at enrollment and a sprint is never reported complete (combined
  verification is pending).
- The identical-candidate no-progress stop remains for policy 2 until chunk B
  replaces it with a pre-dispatch duplicate check.

## Remaining sprint obligations (assigned elsewhere)

See the allocation table in [SPRINT-PLAN.md](SPRINT-PLAN.md): chunk B (M3,
M4 diagnosis and duplicate rejection, M5, report part of T19, T05, T07, T08)
and chunk C (M6, M7 except the sprint status of A9, M8 adoption/defaults/
rollout, T01 end-to-end, T12–T16, T17 adoption, T19 atomic adjustment, T20).
