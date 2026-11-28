# Child mission D: adoption, defaults, atomic adjustment, rollout and the end-to-end demonstrations

This is the complete acceptance contract for **chunk D** of the sprint in
[SPRINT-PLAN.md](SPRINT-PLAN.md) (revision 2). Parent mission:
[PARENT-MISSION.md](PARENT-MISSION.md) (mission ID
`development-process-complete-chunks-20261128`, sha256
`b0a6086d70c8e7b3f47ddd315c3d95cc56175b6311098a8a2dc7a2006c8e43ca`) and its
matrix [PARENT-ACCEPTANCE.md](PARENT-ACCEPTANCE.md) (sha256
`5a3a0ca18efb53b60d62b447422e13866be041570419235adb890a941e6d7dcd`). The
parent supplies context; this file governs this PR's functional acceptance.
Work the sprint plan assigns to chunks A-C is not a defect here unless this
chunk's criteria or existing behavior require it. D completes the sprint's
functional scope: with it the revised policy becomes the normal default.

Base and dependency: stacked on chunk C, branch `claude/complete-chunks-c`,
at commit `c9cff78` when this chunk started (C is stacked on B and A). This PR
targets that branch and is reviewed on its own diff from it and on the
resulting tree. Later changes to A-C are merged forward and re-verified.

## Binding common rules (from the parent, unchanged)

Parent mission sections 2 (deliverables and working rules) and 3 (execution
budget, bootstrap authority, standing continuation authority) bind this chunk
exactly as written, including: the one shared 24-hour active-elapsed allowance
across all chunks; owner-only merge, release, tags, installation, activation
of pre-existing enrollments and destructive history changes; no outside human
reviewers; the pinned supervisor outside the candidate worktree, with
candidate code tested only in disposable fixtures and installations;
supervising reports and commands conforming to the pinned supervisor's
schema; and the standing authority to resume an age-based no-progress stop
after a recorded diagnosis and to use `resume --max-rounds` to admit the next
completed candidate. All safeguards for credentials, protected data,
single-writer ownership, locks, exact candidate/evidence identity,
restoration, review integrity and honest reporting stay in force. No
acceptance condition may be weakened.

## Purpose

Make the revised policy the normal default for new enrollments while existing
enrollments keep their pinned policy and authority; provide the smallest
supported idle adoption path and an atomic approach/budget adjustment;
document the policy and its adoption; prepare a reviewed rollout and rollback
procedure tested in disposable locations; and demonstrate the whole workflow
end to end with simulated models and, in a limited way, with real ones.

## Acceptance criteria

D1. **Versioned compatibility (M8, T17).** A policy-2 enrollment's state is
explicitly versioned so a controller that does not know policy 2 refuses it
instead of reinterpreting it; legacy records stay readable and pinned to their
policy; installing or activating the new version does not change a legacy
enrollment's authority.

D2. **Idle adoption (M8, T17).** An owner command moves a legacy enrollment
to policy 2 only at an idle boundary, with an explicit future allowance (no
retroactive precision), preserving review history, finding IDs, counts,
evidence identities and recorded constraints, recording known legacy usage,
labeling the unknown earlier active time, and disclosing the readiness that
must be renewed. An invalid or unsafe adoption changes nothing.

D3. **Atomic approach/budget adjustment (M8, T19).** For a policy-2 enrollment
an owner's guidance and allowance grant (and hard-limit change) are validated
together before anything changes and applied together before any dispatch,
so the old approach is never launched between two administrative commands;
a failed validation causes no partial update and no launch. The grant is
applied idempotently. Legacy rules are unchanged. No agent can expand its own
allowance (grants are owner commands).

D4. **Defaults (M8).** Built-in project configs and `init-project` produce
policy-2 enrollments with a reviewed default envelope; the legacy policy and
owner-chosen hard limits remain explicitly expressible.

D5. **Documentation (M8, M2 time semantics).** The README and the protocol
document the revised policy and legacy behavior, foreground and headless
operation, adoption, the atomic adjustment, the defaults and the recovery
table entries.

D6. **Rollout (M8).** A reviewed rollout and rollback procedure identifies the
source/package, installation location, enrollment eligibility, compatibility
checks and rollback, and is exercised in a disposable installation.

D7. **End-to-end demonstration (T01).** A deterministic fixture shows two
finished PR chunks sharing one allowance, a repeated defect triggering
diagnosis, formal approval of each chunk, A's approval permitting work on B,
an administrative interruption preserving approval, and status that
distinguishes child from sprint completion until the combined state is
verified.

D8. **Live demonstration.** The existing live-smoke fixture also runs a
policy-2 sprint child with a real Opus developer and a real Astra reviewer
(GitHub simulated), exercising the child contract, the v2 report contract
and admission, the complete-child review and the envelope ledger; its
observations are reported separately from the simulated evidence.

D9. **Tests.** Behavior tests cover D1-D7 with real temporary Git
repositories, controller state, locks and labeled simulations, and keep the
A-C tests passing. The required `unit` gate passes on the candidate.

## Verification

The `unit` gate through the pinned supervisor's `verify`; the live
demonstration of D8 (real models) run directly from the candidate with a
disposable agent home. The permissions probe is not required (no permission
construction or process-isolation change).

## Established limitations

- No live installation, activation or adoption is performed; they remain
  owner actions.
- A grant recorded with `resume --extend-hours` is applied to the sprint by
  the next dispatching command; a crash between the state save and that
  application leaves the grant pending (never lost or doubled).

## Remaining sprint obligations

None outside this chunk once A-D are each approved; the combined verification
of the four children's resulting state is the sprint's final check.
