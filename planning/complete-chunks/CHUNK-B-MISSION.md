# Child mission B: observable readiness, repeated-repair recovery and role prompts

This is the complete acceptance contract for **chunk B** of the sprint in
[SPRINT-PLAN.md](SPRINT-PLAN.md). Parent mission: [PARENT-MISSION.md](PARENT-MISSION.md)
(mission ID `development-process-complete-chunks-20261128`, sha256
`b0a6086d70c8e7b3f47ddd315c3d95cc56175b6311098a8a2dc7a2006c8e43ca`) and its
matrix [PARENT-ACCEPTANCE.md](PARENT-ACCEPTANCE.md) (sha256
`5a3a0ca18efb53b60d62b447422e13866be041570419235adb890a941e6d7dcd`). The
parent supplies context; this file governs this PR's functional acceptance.
Work the sprint plan assigns to chunks A and C is not a defect here unless
this chunk's criteria or existing behavior require it.

Base and dependency: stacked on chunk A, branch `claude/complete-chunks-a`
(draft PR #10), at commit `2429cf6` when this chunk started. This PR targets
that branch and is reviewed on its own diff from it and on the resulting
tree. A later change to chunk A is merged forward here and re-verified.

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

Make a policy-2 candidate's readiness observable before formal review,
replace the age-of-one-finding stop with a specific diagnosis requirement and
a pre-dispatch identical-submission check, and align the developer and
reviewer prompts with the builder/reviewer responsibilities.

## Acceptance criteria

B1. **Report v2.** Policy-2 enrollments require a versioned developer report
(`agent-review.developer.v2`) carrying the submission kind (formal or
consultation), the contract digest it answers, per-criterion coverage with
typed implementation/evidence references, repair records on fixed findings,
and the diagnosis and convergence records when due. Legacy enrollments keep
report v1 unchanged. Headless developers receive the v2 schema as their
structured output.

B2. **Admission before formal review (M3 1-6).** Before any reviewer launch a
formal policy-2 report is returned to the developer, with every problem
listed together, when: a criterion of the active checkpoint lacks a
disposition with relevant resolvable references; a required gate is not
passing for the candidate; required behavior marked unmet is submitted as
finished; required execution evidence is missing (and a developer cannot
waive it: only a contract limitation or an owner amendment authorizes a
limitation); a fixed finding lacks its failure, correction and verification;
or the candidate, contract or references are inconsistent or stale. Justified
not-applicable entries (where the contract allows them) and authorized
limitations are accepted. No new low report-retry counter interrupts the
owner.

B3. **Repeated-repair recovery (M4).** Correction attempts are counted per
finding (a fixed disposition rejected by the next review; discovery is not a
repair). After two unsuccessful corrections (configurable), the next
correction of that finding requires a diagnosis (remaining failure, why the
previous correction and its verification were insufficient, the property to
preserve, the approach and neighboring cases, evidence produced by it);
blank, internally copied or previously used diagnoses are refused. A high
review count requires a convergence assessment. Ordinary development stays
authorized; finding identities and histories are preserved.

B4. **Identical resubmission.** An identical failing resubmission (same source
tree, contract and owner instructions, evidence and finding dispositions as a
review that required changes) is refused before another review; the same
source with materially new evidence is reviewed; an empty commit does not
establish a new source. For policy 2 this replaces the post-review
unchanged-candidate stop.

B5. **Consultation.** A labeled consultation can be reviewed with unmet
criteria, is identified as such to the reviewer, may be answered with
non-blocking findings, and can never produce a passing decision.

B6. **Roles (M5).** Both developer prompts and the reviewer prompt state the
responsibilities consistently: Claude owns design, implementation,
self-verification, affected-behavior assessment and coherent repair batches,
and submits formally only when it believes the child is finished; Codex owns
independent assessment (violated requirement, trigger, consequence, evidence,
what would establish a correction), with suggested approaches advisory;
evidence-based rebuttals; thorough first reviews; late concrete defects stay
reportable; the child contract governs and the parent is context. Policy-2
prompts include the report contract and the diagnosis/convergence
requirements.

B7. **Documentation.** The README documents report v2, admission, repair
diagnosis, identical-resubmission refusal, consultation and the roles,
including the limits of mechanical checks.

B8. **Tests.** Behavior tests with real temporary Git repositories,
controller state and the labeled model/GitHub simulations cover B1-B6,
including parent rows T05, T07, T08 and the report part of T19, and keep the
chunk A tests passing under report v2. The required `unit` gate passes on the
candidate.

## Verification

The `unit` gate through the pinned supervisor's `verify`. The live smoke
(real Opus developer and Astra reviewer on a fixture) exercises legacy
enrollments only, so it does not test report v2; its evidence for v2 prompts
is deferred to chunk C's limited live demonstration, which is assigned
there. The permissions probe is not required (no permission construction or
process isolation changes).

## Established limitations

- Early prerequisites, separate readiness dimensions, combined sprint
  verification, adoption, project defaults, rollout and the end-to-end
  demonstration are chunk C. Until C the new policy stays opt-in.
- A cosmetic source change alters the tree and passes the mechanical
  identical-submission check; the reviewer judges its substance.

## Remaining sprint obligations (assigned elsewhere)

Chunk C: M6, M7 (generated status/handoff, telemetry, evidence reuse,
long-operation monitoring), M8 adoption/defaults/rollout, T01 end-to-end,
T12-T16, T17 adoption, T19 atomic adjustment, T20, and a limited live
demonstration of the v2 prompts and report contract.
