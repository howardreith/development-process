# Mission 2 — review convergence and materiality (effective contract)

This is the effective contract for this change. Part A is the owner's approval and clarifications, verbatim. Where it differs from the proposal, Part A governs. Part B is the proposal the owner approved, kept for its design, acceptance examples (A1–A15) and implementation sequence. The original draft is preserved outside the repository.

---

## Part A — Owner approval and governing clarifications (verbatim)

MISSION 2 — REVIEW CONVERGENCE AND MATERIALITY

I approve implementation of the proposed second factory repair
mission, subject to the clarifications below.

Read your existing mission at:

C:\Dev\development-process-worktrees\factory-repair-mission-2-review-convergence.md

Incorporate these instructions into its effective contract
before beginning implementation. Preserve the original draft
for reference.

Proceed autonomously through implementation, independent
Codex review, corrections, validation and owner-review handoff.
Do not stop after producing another proposal or implementation
plan.

REVIEW ARRANGEMENT

Claude is the foreground developer.
Codex is the independent reviewer through the automated
controller workflow.

The external Pro review arrangement used for #43 is concluded.

Do not implement ChatGPT Pro integration, external verdict
ingestion or any workflow that requires me to relay ordinary
review rounds between agents.

The goal is an autonomous, reliable Claude/Codex development
cycle.

BASE AND ENROLLMENT

Check the current repository, installed controller, active
enrollments and applicable resource reservations first.

If #43 has merged, use freshly verified origin/main containing
its approved implementation.

If #43 remains unmerged at its approved head:

4db0351127410a1c3a98408a5df0cc39033f1664

Create a fresh branch from that exact head and explicitly
target claude/staged-validation for the new draft PR and
foreground enrollment. Keep the selected target stable
throughout the enrollment.

Use a separate clean worktree and a new single-final-checkpoint
mission. Use the existing reviewed installed controller,
pinned for the duration of this enrollment.

The candidate must not review itself or activate its own
new rules during development.

Respect the Waking Rune quiet-CPU hold. Continue permitted
lightweight work while waiting for resource availability.

Do not modify #28 or #43, restart the abandoned sprint,
or disturb any existing enrollment.

IMPLEMENTATION OBJECTIVES

Retain the proposed mission's A1–A15 acceptance examples
and implementation sequence, with the following governing
clarifications.

1. MATERIALITY

Every blocking finding must establish:

- The governing requirement or protected guarantee.
- A credible trigger or supported failure path.
- The practical consequence.
- Evidence supporting the finding.
- A concrete observation that would resolve it.

A reviewer is explicitly permitted to return a clean review.

Personal preferences, optional refactoring, hypothetical
unsupported interactions and unrelated pre-existing issues
belong in non-blocking follow-up work.

Preserve blockers for demonstrated correctness failures,
invalid required evidence, safety violations, data loss,
material regressions and breaches of protected guarantees.

Probability and consequence both matter. A rare but credible
failure with serious consequences can still block.

Do not use priority labels alone to determine materiality.

2. FIRST-ROUND REVIEW QUALITY

The first independent review should deliberately examine
the complete relevant implementation, affected callers,
adjacent paths, failure handling and acceptance evidence.

Encourage the reviewer to identify related defects together
and provide a consolidated assessment.

Do not require artificial finding counts, speculative
exhaustiveness or an unlimited audit.

3. CORRECTION-ROUND DISCIPLINE

Subsequent reviews should begin with the repair delta,
previous findings, affected guarantees and new evidence.

A newly introduced blocker must identify its origin:

- A regression introduced by the repair.
- Newly available evidence.
- An authorized scope change.
- A material omission from an earlier review.

For an earlier omission, explain why the issue is material
and why it requires correction now.

A correction review may discover legitimate new defects.
It must not become an unrestricted opportunity to expand
the mission.

Credit verified repairs even when another issue remains.

4. STABLE FINDINGS AND DIAGNOSIS

Preserve finding identity when the same unresolved defect
appears through another example.

Track related findings under their shared behavioral
obligation so changing finding IDs cannot conceal repeated
unsuccessful repairs.

After two rejected repair attempts against the same
obligation, require a diagnosis before another submission.

The diagnosis must establish:

- Why the previous approaches failed.
- The underlying property that must hold.
- What is materially different about the new approach.
- What observation distinguishes success from failure.

For an executable defect, prefer a regression test that
fails before and passes after the correction.

For a legitimate rebuttal, allow decisive source evidence,
an authoritative contract reference or another material
observation. Do not require a pointless code change or
manufactured failing test to rebut an incorrect finding.

5. PREVENT REDUNDANT REVIEWER DISPATCHES

Extend the existing sprint protections to ordinary
enrollments where applicable.

A repeated submission containing only different wording,
a repeated assertion, regenerated identical evidence or
an unchanged rebuttal must not trigger another reviewer
call.

A new timestamp, receipt identifier, commit SHA or line
reference alone does not demonstrate material progress.

Permit genuinely new evidence on the same candidate.

Use deterministic structured comparisons where practical.
When the controller cannot establish novelty, require a
specific evidence delta. Do not build a semantic inference
engine or attempt to prove the truth of arbitrary prose.

Preserve valid existing evidence when correcting report
formatting or reviewer output.

6. SHARE THE VALIDATION RULES

Proceed with the shared validator, read-only check-review
command and direct Codex CLI review template.

Keep decisions consistent across supported review routes.
Never silently convert an invalid verdict into an approval.

Ensure the new code is modular, independently testable and
clearly separated from orchestration and persistence where
practical.

7. REUSE #28 SELECTIVELY

I approve your proposed reuse, simplification and discard
decisions.

Do not import the Markdown scanner, verbatim quotation
matching or an elaborate prose-based requirements parser.

Support ordinary missions that lack structured acceptance
IDs through a stable reference to the authenticated mission.

A regression may affect an unchanged caller through a
changed dependency. Preserve that legitimate finding path.

Reuse appropriate tests and behavior without inheriting
the entire branch.

8. REVIEW BUDGETS AND SAFEGUARDS

Preserve existing authorization boundaries, resource
budgets, recovery protections and safety mechanisms.

Do not remove or increase the existing hard limits in
this mission. Their eventual replacement with progress-
based controls and cumulative resource accounting is a
separate improvement.

Do not expand this mission into a scheduler, game testing
redesign, sprint migration or staged-validation rollout.

VALIDATION

Demonstrate A1–A15 with realistic behavior tests.

Specifically demonstrate:

- A preference produces no additional correction round.
- A real material defect still blocks.
- A rare but consequential protected failure still blocks.
- A repair regression is admissible.
- An unsupported constructed case can be deferred.
- A reworded rebuttal produces zero reviewer calls.
- Regenerated identical evidence produces zero reviewer
  calls.
- Material new evidence on the same SHA is admissible.
- Repeated failed repairs across changing IDs require
  diagnosis.
- A legitimate rebuttal remains possible.
- Invalid reviewer output cannot become approval.
- The staged-validation behavior from #43 remains intact.
- The existing legacy workflow remains supported.

Use real temporary repositories, actual controller state
and behavior-based assertions. Simulate external boundaries
where appropriate.

Keep the proposed 600–900 non-test line estimate as a design
target, not a reason to compromise maintainability or omit
required behavior.

Use focused tests during implementation and consolidate
related changes before paying for full validation and
independent review.

Follow the pinned controller's actual gate requirements
for this PR.

AUTONOMY AND COMPLETION

You are authorized to implement the approved mission,
create its branch and draft PR, enroll it through the
existing workflow, push through approved mechanisms, run
required checks and obtain independent Codex reviews.

Resolve ordinary findings autonomously.

If a behavioral obligation repeatedly fails, diagnose the
underlying decision and simplify the implementation before
spending another review.

Do not purchase additional rounds or allowances without
authorization. Do not silently weaken acceptance criteria.

Stop at verified owner-review handoff or a genuine blocker
requiring an owner decision.

Report:

- PR URL and exact reviewed source and archive commits.
- A1–A15 outcomes.
- Reviewer calls and avoided dispatches.
- Findings resolved, rebutted and deferred.
- Validation results and limitations.
- Remaining rollout considerations.

No merge, installation, activation, release, live project
configuration changes or game launches are authorized.

Begin implementation now.

---

## Part B — Approved proposal (design, acceptance examples and sequence)

**Status:** proposal for Pro's review, prepared 2026-12-13. Nothing in it is implemented. It does not modify PR #28, reopen the abandoned sprint or change any live project.

**Baselines inspected:**
- `main` at `caaf92a`.
- Approved, unmerged PR #43 at `4db0351`.
- PR #28 at `31e4a52`: base `6cac04e`, 17 rounds, owner amendment 1.

### Outcome

An independent reviewer blocks a candidate only for a material, checkable reason. It reports the whole family of related failures in its first review, and reviews corrections against their repair. The controller refuses a paid review that cannot decide anything new, and it requires a diagnosis after repeated failed repairs to the same property. The same validator judges a review result whether it came through the controller or from a direct CLI review.

Correctness, safety and required-evidence obligations keep blocking exactly as they do today. No program judges whether free text is true. The controller checks only structured fields and their relationships to data it already owns.

### What the baseline already provides

| Need | Already on `main` | Missing |
|---|---|---|
| Consistent decision | A changes-required decision needs a blocker. A pass may not list blockers or required gaps. An open blocker cannot be restated as non-blocking. Every pending finding must be assessed. A deferral cannot resolve a defect. A ready decision is blocked by correctness obligations (#43 adds the same rules to its provisional decision). | A basis for each blocker, and the same validator for direct CLI reviews |
| Stable IDs | Rejected or open findings must be restated under the same ID. New IDs use the form `R<n>-F<k>`. | A way to link a new ID to the failed property it continues |
| Focused corrections | `review_scope` sends the repair diff and says that unchanged code may block only for a material defect or explicitly required evidence | A recorded, checkable origin for each late blocker |
| Redundant dispatch | Sprint children only: an unchanged candidate with unchanged evidence is refused | Ordinary enrollments, and rewording-only resubmissions |
| Diagnosis | Sprint children only: after two rejected corrections, `repair_diagnoses` with five fields is required | Ordinary enrollments, and grouping across changed IDs |
| Bounded loop | No-progress stop after three stalled rounds; round cap | Keep as a backstop |

### PR #28 disposition

#28 is an archived ready handoff for R1 ("optional polish cannot block; a supported late regression or required evidence gap can"). It has 2,377 non-record lines: `verdict_scope.py` (433), controller changes (283) and 57 tests (1,560). It took 17 rounds. 35 of its 45 distinct blockers first appeared after round 1, and rounds 5–10 were dominated by passage-parsing edge cases: amendment splitting, GFM tables, fences, block quotes, a UTF-8 BOM, headings and apostrophes. Owner amendment 1 at round 11 restricted acceptance criteria to structured IDs. Rounds 12–16 then dealt with follow-up IDs and CI failures.

| Element of #28 | Decision | Reason |
|---|---|---|
| A `scope_basis` object on each finding (`kind`, `reference`, `evidence`) | **Reuse, simplified** | The core idea is sound and structured. Keep the field. Tighten its kinds and drop the prose matching behind it. |
| `follow_up` kind: never blocks and never becomes an obligation | **Reuse** | This is the materiality outlet the policy needs. |
| An ID that is or was a correctness obligation cannot be relabelled as a follow-up | **Reuse** | It preserves correctness obligations. |
| An invalid result is never rewritten; bounded attempts preserve unresolved findings | **Reuse** (already the baseline rule) | Keep. |
| Ownership of acceptance IDs from structured plan data (sprint child IDs, checkpoint `acceptance_ids`, plan IDs at the final checkpoint) | **Reuse** | It is checkable without parsing prose. |
| Prompt wording: regressions must drive the public entry point and check output or state | **Reuse** | It is cheap and useful. |
| `regression` attribution by extracting paths from free text (`cited_paths`, quote and apostrophe tokenizing) | **Simplify** | Use the structured `location.file`, which must be a file changed in the relevant diff. Never parse prose. |
| `mission_passage` and `repository_rule` verbatim quotation matching (Markdown block scanner, GFM tables, fences, block quotes, `MIN_QUOTED_CHARS`, ellipsis rules, amendment message splitting) | **Discard** | This was the source of most of its rounds. A quotation is published for humans to judge. The controller checks only that a cited instruction file is configured, or that a cited amendment revision exists. |
| Per-checkpoint passage-source scoping for prose missions | **Discard** | It is replaced by structured requirement IDs where the plan declares them. Prose missions use a published citation the controller does not verify. |
| The 57 tests | **Port selectively** | Port only the behaviors kept above (about 12–15). The parsing tests go. |

**Recommendation for #28:** leave it untouched until this mission is reviewed. Then the owner can close it as superseded, a separate decision. Do not rebase it: it predates #32, #35, #39, #29 and #43.

### Design

### Finding basis: requirements 1, 2 and 9

Each finding gets a structured `basis`:

```json
"basis": {
  "kind": "requirement | regression | required_evidence | safety_rule | follow_up",
  "reference": "...",
  "origin": "first_review | earlier_omission | repair_regression | new_evidence | scope_change",
  "related_to": ["R3-F2"]
}
```

**Kinds:**
- `requirement`: `reference` lists acceptance IDs the candidate owns (#28's ownership rule). For a mission with no structured IDs, it is a published citation that is not verified.
- `regression`: `location.file` must be in the diff `M..H`. For a correction, it may also be in the repair diff.
- `required_evidence`: `reference` names the owner-required observation. It may be a requirement ID, the configured gate ID, or the amendment revision.
- `safety_rule`: `reference` must be one of the project's configured instruction files.
- `follow_up`: never blocks, and never applies to an existing correctness obligation.

**Materiality.** A blocking finding, or any non-follow-up `defect`, needs a non-follow-up basis. It also needs non-blank `trigger` (the credible reproduction path), `blocking_rationale` (the practical consequence) and `requested_evidence` (the cheapest observation that would settle it, which serves as the closure test). These fields exist today. The new rule is that the basis kind and those three fields must be consistent.

**Optional work.** `optional_polish`, preferences and unrelated pre-existing defects must use `follow_up` and cannot block.

**Invalid results.** The whole result is invalid, and the reviewer's decision is never rewritten. The existing bounded attempts apply. As a new behavior (today's retries do not include them), each retry prompt includes the controller's validation reasons as data, with the same inputs and no rebuild.

**Low-probability failures.** A rare failure that breaches a protected guarantee (data loss, false readiness, unsafe restoration, untruthful evidence) still blocks under `requirement`, `safety_rule` or `required_evidence`. No probability threshold exists.

### First reviews and late findings: requirements 3 and 4

**First review.**
- The reviewer prompt adopts the 05 brief. Before deciding, it names the few ways the decision could be wrong, checks callers and neighboring paths, and groups examples that share a cause.
- `summary.scope_reviewed` must name the adjacent paths inspected.
- Uninspectable inputs go in `limitations`.

**Correction rounds.** Every new blocking finding (an ID not seen before) needs an `origin` the controller can check:
- `repair_regression`: `location.file` is in the repair diff `previous_H..H`.
- `new_evidence`: `reference` cites a receipt, report field or evidence reference that did not exist at the previous round.
- `scope_change`: the amendment revision is newer than the previous round's.
- `earlier_omission`: allowed only with kind `requirement`, `safety_rule` or `required_evidence` and category `defect`, `evidence_gap` or `required_gap`. That is, a material omission, in line with today's `review_scope` wording.

A correction round with no new evidence that adds a non-material blocker on unchanged code is invalid.

**First round.** The origin is `first_review`, and there are no extra rules.

### Stable identities and diagnosis: requirements 5 and 7

- The ID rules stay. In addition, a new finding that continues a failed property must list the open, or just resolved, finding IDs it continues in `related_to`. The controller checks that each listed ID exists in the ledger.
- The controller groups findings into a property group: the closure of `related_to` links plus identical `basis.reference` values.
- The controller counts rejected repairs per group. A rejected repair is a round whose report disposed of a group member as `fixed` or `rebutted` with a newly cited fix, and whose review rejected it.
- After two rejected repairs in one group, the next report must carry a `repair_diagnoses` entry for that group. It uses the five existing fields plus `discriminating_test`: a test identifier or receipt shown failing before and passing after. Otherwise the report is refused before any dispatch.
- This generalizes today's sprint-only rule to every foreground enrollment, keyed by group instead of a single ID.
- There is no automatic acceptance and no new low review limit. The no-progress stop and the round cap remain as backstops.

### Refusing redundant dispatch: requirement 6

These checks apply at report admission, for every foreground enrollment:
- **Same substantive candidate.** H equals the last accepted round's H, or `previous_H..H` changes only transcript records. Each disposition then needs at least one new structured evidence reference: a gate receipt on H newer than the previous round, a `path:line` source trace that exists at H, an amendment revision newer than the round, or an owned requirement ID not cited before for that finding. Rewording alone is refused, with zero reviewer calls. The refusal states the prior assessment and the observation that is still needed.
- **New source trace or newly authoritative citation on the same SHA.** It is admitted.
- **Changed candidate.** It is admitted. A documentation-only diff is substantive.
- **Already refused unchanged submission.** It is refused again, idempotently, and costs nothing.

### Same verdict on both routes: requirement 8

- Move the semantic validator, today's checks plus the basis, origin and ID rules above, into `agent_review/review_policy.py`. It is pure functions over plain data. The controller calls it unchanged.
- Add a read-only command, `check-review --result FILE --context FILE`, which needs no enrollment. The context JSON holds the checkpoint type, owned requirement IDs, prior ledger, configured instruction files and changed files for `M..H` and `previous_H..H`. A helper builds it from a Git range and a prior ledger file.
- Add `prompts/direct-review.md`: the same brief and schema for a direct CLI reviewer.
- The command never rewrites a decision. Exit 0 means valid, and exit 2 lists the reasons.

### Acceptance examples

Use real temporary Git repositories, real controller state and the existing simulated reviewer and GitHub. Drive everything through `review --report` and `check-review`. Each controller case is also judged by `check-review` on the same result, with the same outcome.

| ID | Case | Expected |
|---|---|---|
| A1 | A personal-preference blocker on an otherwise correct candidate | Invalid (must be `follow_up`). After a valid retry: a pass with advice recorded, and no new correction round. |
| A2 | A source trace of a rare failure that loses saved state | A valid blocker under `requirement` or `safety_rule`, with no probability excuse. |
| A3 | The repair fixes R1-F1 but breaks an unchanged caller | R1-F1 is verified (`fix_verified`). The new blocker has `origin: repair_regression` and its `location.file` is in the repair diff, so it is accepted. The same claim on a file outside both diffs is invalid. |
| A4 | An unsupported interaction covered by an owner-approved fallback | A deferral is accepted only when it cites the amendment revision. A correctness obligation can never be deferred. |
| A5 | The evidence claims an intended scenario ran, but the trigger never fired | A valid `required_evidence` blocker. |
| A6 | A rejected repair resubmitted on the same H with reworded rebuttal text and no new reference | Refused at admission, with zero reviewer calls. The refusal names the prior assessment and the needed observation. |
| A7 | Same H, with a new `path:line` source trace that exists at H | Admitted, with one review. |
| A8 | Two rejected patches for one property under changing IDs (R2-F1 and R3-F2 `related_to` R2-F1) | The third report is refused until a group diagnosis with a discriminating test is supplied. The diagnosed report is admitted. |
| A9 | A sixth review that verifies a material new repair | Admitted with no special transition, and its cost is recorded. |
| A10 | A correction round adds a non-material blocker on unchanged code (`earlier_omission`, `optional_polish`) | Invalid. Advice is recorded only as a follow-up. |
| A11 | `new_evidence` origin citing evidence that already existed | Invalid. |
| A12 | An attempt to relabel an existing correctness obligation as a follow-up | Invalid (#28 rule). |
| A13 | A malformed result, then a valid one on retry | No rebuild and no new gate run. Unresolved findings are preserved, and the valid retry is accepted. |
| A14 | Preserved obligations: an owner-required missing observation, a regression in an unchanged caller, an unresolved restoration, and #43's provisional-decision rules | Each still blocks exactly as on the baseline. Existing tests remain green. |
| A15 | Parity: the same twelve result files fed to the controller and to `check-review` | Identical validity and reasons. |

### Measurable success criteria

- **Calibration.** All 15 examples pass on both routes, and every `check-review` case agrees with the controller.
- **Zero-cost refusals.** Reviewer calls on A6, the A8 refused stage and A10's resubmission equal 0, counted by the simulated reviewer.
- **No coverage loss.** The whole existing suite passes unchanged except for intended schema additions, and every A14 case blocks.
- **No prose judging.** The validator branches only on structured fields, ledger state, diffs, receipts and configured files. A review checks this: there is no regex over finding prose and no similarity scoring.
- **Size budget.** Roughly 600–900 non-test lines, compared with #28's 716 controller lines including the parser. Above 1,200 lines needs a written justification.
- **Pilot metrics (reported later, not acceptance).** For the next comparable consumer missions, count reviewer launches per accepted outcome, late blockers by origin, rejected repairs per property group, refused dispatches and any false refusals. Fewer findings is not a success target.

### Bounded implementation sequence

Each step is one commit. Use focused tests during development and run the full suite and hosted checks on the final candidate. The base is `main` after the owner's separate decision on #43. Otherwise, stack the work on `4db0351`.

1. **Extract** today's semantic checks into `review_policy.py` with behavior unchanged. The existing suite stays green.
2. **Schema and prompt.** Add `basis` (`kind`, `reference`, `origin`, `related_to`) to the review schema, as required fields. Adopt the 05 brief in `reviewer.md`. Older envelopes stay readable as stored data.
3. **Materiality and origin rules,** with port of #28's follow-up and obligation tests. Covers A1–A5 and A10–A14.
4. **Admission dispatch refusal** for all foreground enrollments, with structured new-evidence references. Covers A6, A7 and A9.
5. **Diagnosis generalization** by property group. Covers A8.
6. **`check-review` and `direct-review.md`.** Covers A15.
7. **Protocol section 6 and operating guide; full validation; handoff.**

### Out of scope

- A prose or Markdown requirement parser, semantic similarity or reviewer ranking.
- Budget and metering rework (old B1/B2), scenario evidence (old E1/E2), CI scheduling, multi-checkpoint staging.
- Changes to #28, the old sprint or live projects; installation, activation or merge.

### Risks to watch in review

- **More required fields, more invalid results.** Mitigation: keep the kinds few and include retry reasons in the prompt. Measure the attempts per round in the fixture.
- **Over-strict refusal on the same SHA.** A7 guards the legitimate case. Record any false refusals in the pilot.
- **Gaming `related_to` by omitting links.** The identical-`basis.reference` grouping catches the common case. The rest is left to the reviewer's judgment and pilot measurement, not mechanical inference.
