# Claude mission: complete PR chunks and autonomous review recovery

Date: November 28, 2026  
Repository: https://github.com/howardreith/development-process  
Owner: Howie Reith  
Mission ID: development-process-complete-chunks-20261128

## 1. What I want

Implement the workflow changes described below in the development-process repository. The goal is to get complete, independently reviewed work with fewer routine interruptions.

**A sprint may contain several PRs. A complete candidate means the complete, coherent scope of the particular PR, including its required verification against its declared base and dependencies. It does not mean the output of the entire sprint.**

Break the sprint into sensible chunks and open separate draft PRs when that makes the work easier to implement and review. Before requesting a formal Codex review, you should believe that the PR is a finished chunk. Codex should independently assess that claim. Do not use Codex as the first check of whether you implemented the chunk's basic requirements.

Once one chunk is ready for owner review, continue to the next authorized chunk without waiting for me to review or merge the first. Keep the overall sprint's remaining obligations explicit. A finished prerequisite, refactor, or infrastructure PR is legitimate; it need not deliver the entire user-facing feature. Its own acceptance conditions and resulting repository state must be complete and sound.

Keep independent review and honest acceptance requirements. Replace routine counter-based permission stops with a meaningful shared work budget and autonomous diagnosis when repairs are not converging.

## 2. Deliverables and working rules

Deliver one or more independently reviewed draft PRs containing the controller changes, schemas, prompts, plans, configuration, behavioral tests, and documentation needed for this workflow. Finish with a concise integration and rollout handoff.

Read AGENTS.md, CLAUDE.md, agent_review/README.md, docs/GITHUB-AGENT-REVIEW-PROTOCOL.md, and any more-specific instructions before changing code. Inspect the actual checkout, remote, open PRs, and installed supervisor before choosing the branch. Work on claude/* branches in an isolated worktree when appropriate.

The source audit used main at a6aa2b1fcfa0f946d94183acca36b2b5ddd04c0b. Refresh the repository at execution time; this is a reference point, not a command to discard newer work. PR #8 addresses GitHub comment transport, and PR #9 addresses machine portability. Inspect their current status and overlap. Preserve concurrent work, keep this mission focused, and use the actual reviewed base. Do not absorb an unrelated unfinished PR or wait on it unless a concrete dependency makes that necessary.

Use the existing Python standard-library implementation and repository conventions. Introduce a dependency only if it replaces substantial code and you can explain its maintenance and benefit. Extend existing state and transitions instead of creating another orchestration framework.

Preserve the model policy: Claude opus / high develops; Codex gpt-6.2-astra / max independently reviews. The normal developer session remains foreground Claude. Improve the supported headless path as well, without silently changing the user's execution mode.

Ordinary implementation, realistic testing, repairs, chunk decomposition, enrolling and starting this mission's next child PR, draft PR creation, guarded pushes, and controller-managed review are authorized. Owner decisions remain necessary for merge, release, tags, production installation, changing the pinned controller/policy of a pre-existing enrollment, destructive history changes, new purchases, or genuinely changed product requirements. Do not request outside human reviewers.

Keep the existing safeguards for credentials, protected data, single-writer ownership, locks, exact candidate/evidence identity, restoration, review integrity, and honest reporting. Do not weaken an acceptance condition to make a candidate pass.

## 3. Execution budget and how to supervise this mission

### One overall allowance

For this mission, use **up to 24 hours of cumulative active elapsed time** across implementation, verification, independent review, corrections, and handoff. Finish sooner when done. This is one allowance across all child PRs, sessions, attempts, and restarts.

Active time includes waiting for model calls, builds, tests, and other running operations. It excludes an explicitly recorded idle pause in which no mission operation is running. Parallel work, if any, counts once toward elapsed wall time; actual metered usage is aggregated separately. A crash or uncertain interval must be recovered conservatively from persisted activity records, not silently treated as free time.

The pinned old supervisor does not yet supply the new parent accounting. For this implementation mission, maintain one concise durable bootstrap record of active intervals, explicit idle pauses, child enrollment IDs, and remaining allowance outside the supervisor's private state. Reconcile it before starting a child or exercising a legacy continuation. An existing mission record is sufficient; do not build a separate accounting framework. Preserve interrupted intervals conservatively.

Honor any actual tighter platform/account boundary or explicit monetary ceiling already in force. Do not invent a dollar allowance or pretend unavailable token/cost data is zero. This mission grants no new purchases. A time-based mission without a dollar ceiling can proceed when exact cost data is unavailable.

Reserve time for final verification, correction, review, and handoff based on observed durations. Avoid starting a large new chunk when the remaining allowance cannot reasonably cover its required finishing sequence. At exhaustion, stop dispatching new substantive work, preserve the exact state, and use the existing bounded shutdown/restoration path. Never interrupt required restoration in a way that leaves protected resources unsafe.

### Bootstrap authority: the old controller supervises the new controller

Use an identified, stable, pinned controller outside the edited candidate worktree to supervise these PRs. Test candidate controller code in disposable fixtures and through the configured gates. Do not replace the live supervisor with the candidate being judged.

Reports, CLI arguments, and review submissions for these supervising enrollments must conform to the pinned supervisor's existing schema and commands. Exercise the candidate's new report and policy formats in disposable tests until an approved adoption changes the supervising contract.

**For this mission's own enrollments, I authorize the following supported administrative continuations within the same overall allowance:**

- Resume an age-based no-progress stop after you have performed and recorded the diagnosis required in section M4.
- Use the installed controller's supported resume --max-rounds operation to admit the next completed candidate when its legacy review counter is exhausted. Increase only what is needed for the next eligible submission; keep the cumulative review count and record the reason.
- Carry out these already-authorized operations without asking me for permission again. They do not extend the 24-hour allowance, change acceptance, close findings, or authorize an unchanged retry with no new evidence.

This is a mission-specific owner instruction replacing the old default prohibition on automatic cap increases for these enrollments only. Use supported CLI operations in the permitted idle state. Mission prose alone does not change an installed controller's counters.

Prefer the normal foreground workflow so this work does not become dependent on the old headless developer-dispatch allowance. If a different legacy restriction cannot be handled by a supported operation under this instruction, preserve the state and report the exact restriction. Do not edit private state, reset counters, cancel and re-enroll to replenish authority, weaken gates, or modify the pinned supervisor to get around it.

Do not install the candidate into C:\Dev\agent-review or activate it for unrelated running work during this mission. An installation in a disposable test location is permitted when needed to test packaging, compatibility, or upgrade behavior.

## 4. Required changes

### M1. Explicit sprint and PR chunk scope

Retain the existing one-PR-per-enrollment structure unless inspection demonstrates a specific reason it cannot support this work. Add the smallest durable representation needed to link child PRs to one parent sprint.

The parent records the agreed requirements, the work envelope, and the allocation of requirements to chunks. Each child contract records:

- Its purpose and complete in-scope acceptance criteria.
- The parent requirements it satisfies, including an explicitly defined portion when a requirement spans multiple chunks.
- Its target/base and any dependency on a prior PR, including the relevant source identity.
- The verification needed for this chunk and any established limitations.
- Work assigned to later chunks, visible as remaining sprint obligations.

Choose the decomposition autonomously within the agreed mission. Freeze and bind the relevant contract into the review request. Scope changes must be recorded and invalidate affected readiness; changing a child contract cannot silently remove a parent requirement or erase an unresolved finding.

Every required parent obligation must remain assigned to completed reviewed work, planned work, or an explicit unresolved item. Decomposition is not permission to classify unfinished required behavior as optional.

Correct the current generic-plan behavior for child enrollments. agent_review/plans/single.json currently asks for the complete mission. Do not attach the entire sprint unchanged to every child and require every later chunk to exist before PR A can pass. A child PR reaches a final verdict against its complete child contract. The parent supplies context and tracks overall completion. Preserve the normal standalone one-PR mission behavior.

Support sequential independent or stacked PRs without requiring owner merge between them. For stacked work, state the base/dependency clearly, review the appropriate diff and resulting tree, and preserve the existing freshness rules. Changes to an upstream dependency require the affected checks and review reconciliation. Check the combined resulting state before declaring the sprint complete.

A child ready for owner review is not a finished parent sprint. Show both states. Foreground Claude may then select and enroll the next planned chunk without an owner checkpoint. No new permanent scheduler or cross-machine service is required.

### M2. One persistent work envelope; review counts become diagnostic

For the new policy, normal review-round counts, finding age, and developer-invocation counts must not independently withdraw authority to finish ordinary work while the agreed work envelope remains available.

Keep useful counts as telemetry and diagnostic triggers. Keep bounded retries and execution watchdogs for failed or hung external operations. Preserve an explicitly requested hard count limit when an owner actually chooses one; distinguish that choice from the new normal default.

The work envelope must belong to the parent sprint and survive separate child enrollments, restart, resume, cancellation/replacement records, and splitting. A standalone PR can use an implicit one-chunk parent. Do not reset available time by opening PR B or creating a new session.

Persist accounting before dispatch and reconcile completion or interruption afterward. In the supported sequential workflow, use the existing locking and durable-state patterns to prevent two invocations from independently spending the same allowance. Avoid a generic distributed accounting system.

Use the active-elapsed semantics above for this mission and clearly document the product's supported time semantics. Account for failed attempts and tool waiting. Only count completed substantive reviews as completed review rounds; failed API calls still consume applicable time/resources.

Do not silently add hard caps on builds, PRs, diagnostic attempts, validation minutes, or invocations that recreate the same routine stops under new names. Any retained genuine hard limit must have an explicit purpose, observable accounting, clear configuration, and an honest stop reason.

At a real boundary, preserve candidate/branch, unresolved findings, acceptance coverage, valid and invalidated evidence, consumed allowance, and next executable step. Never report success solely because the allowance expired.

### M3. Observable readiness before formal review

Strengthen the developer report and its admission checks with concise per-chunk acceptance coverage and repair evidence. Reuse existing records rather than creating a large parallel reporting system.

Before a checkpoint_ready submission can request formal review, require:

1. Every required criterion in this child contract has a disposition and relevant implementation/evidence reference.
2. Required configured gates pass for the applicable candidate.
3. Known unmet required behavior is not presented as complete.
4. Required execution evidence exists, or a specific existing authorization covers a verification limitation. A developer cannot waive it.
5. Each claimed fix identifies the relevant failure, correction, and verification. A repeated unsuccessful fix additionally carries the M4 diagnosis.
6. The candidate, contract, dependencies, and evidence references are internally consistent and current.

Make missing structural coverage or invalid evidence a developer correction before launching a formal review. Do not spend another review merely to discover that a required report field or referenced artifact is absent. Avoid substituting a new low report-retry counter that interrupts the owner while useful work remains possible.

Allow justified not-applicable entries where the contract permits them. A foundation PR may correctly use focused tests instead of a later feature's runtime test. A consultation about an unresolved design question is distinct from a formal ready-candidate submission; it does not manufacture a pass.

The controller can validate completeness of the mapping, identity, and references. It cannot prove that a prose assertion is true. Codex remains responsible for independent substantive review. Do not market a checkbox as proof of correctness.

### M4. Autonomous recovery from repeated unsuccessful repairs

Replace the current age-of-one-finding hard stop with a diagnostic requirement that keeps ordinary development authorized within the parent allowance.

As an initial configurable diagnostic trigger, use two unsuccessful correction attempts on the same underlying blocking issue. Count corrections separately from the round that first discovers it. A high overall review count can also flag a need to inspect convergence.

The next developer step must establish:

- The actual remaining failure through the production path or a faithful relevant fixture.
- Why the previous correction and its verification were insufficient.
- The property the implementation must preserve.
- A materially justified correction approach and the affected neighboring cases.
- Evidence produced by that approach before the next formal submission.

Keep this short and specific. A changed approach can be a corrected fixture, broader root-cause repair, or a simpler design; it need not be an architecture rewrite. A focused fresh-context investigation is allowed when helpful. Do not introduce a permanent third reviewer or an unbounded automatic agent tree.

Preserve stable finding identities and genuine unresolved obligations. Fixing other issues does not erase a persistent issue, and an aging issue does not prove that the whole run made no progress. Use concrete verified fixes, remaining failures, regressions, and failed approaches. Do not reduce progress to commit count, passing-test count, or a universal weighted score.

Reject an identical failing resubmission with no materially new evidence before another expensive review. Distinguish it from the same source accompanied by valid new evidence that can resolve an evidence gap. Commit equality alone is insufficient.

Repeatedly copying a diagnosis or adding meaningless edits must not satisfy recovery. Mechanical checks can require the record; the builder and reviewer still assess its substance. If credible recovery cannot resolve a specific engineering blocker, report that blocker and preserved state rather than asking merely for more rounds.

### M5. Builder and reviewer responsibilities

Update both developer prompts, the reviewer prompt, and associated operating examples consistently.

Claude owns the proposed design, implementation, self-verification, assessment of affected behavior, and coherent repair batch. Before formal submission, Claude should believe the child PR is finished.

Codex owns independent assessment of that complete child: violated requirement, triggering behavior, consequence, supporting evidence, and what would establish a correction. Suggested implementation approaches remain advisory. Replace the current expectation that the reviewer must prescribe the developer's next design.

Preserve a thorough first review and consolidated supported findings. Correction rounds examine earlier findings, changed code, and directly affected consumers. New concrete defects remain reportable, including late discoveries. Optional polish remains optional. Scope control must not become a ban on reporting an actual defect or an excuse to drop required behavior.

Allow evidence-based rebuttals. Claude may not accept its own rebuttal or manufacture reviewer approval. An early design consultation may help a difficult chunk, but it must be labeled and must not count as final acceptance.

Keep the parent context visible while stating precisely which child's acceptance conditions govern this review. Future sprint work is not a defect in an otherwise complete child unless it is necessary to satisfy that child's own contract or preserve existing behavior.

### M6. Early prerequisites and separate readiness dimensions

Check required handoff capabilities at enrollment/start, before substantial development and paid review. Recheck freshness during finalization.

In particular, exercise the actual GitHub policy/check-inventory operations the handoff depends on. A 403 or unknown policy is not verified absence of required checks. Report the missing capability early. Handle genuinely supported alternatives only under an explicit policy; do not weaken required checks to make an endpoint failure disappear.

Check required local executables, model access, and chunk-specific verification facilities using the existing preflight/project-check design. Keep the preflight proportional to the operation that will be needed.

Persist and report separately:

- Implementation/review readiness for the identified candidate and child contract.
- Required verification and any execution limitations.
- Administrative finalization/publication readiness.

An unrelated finalization failure must preserve a valid accepted review. Once the prerequisite recovers, an unchanged, still-valid candidate can finalize without another substantive review. Changed source, relevant dependencies, contract, or evidence must still invalidate the affected readiness.

Perform bounded recovery for transient external failures. Do not loop indefinitely on a known unavailable capability or count transport retries as completed code reviews.

### M7. One authoritative current status and proportionate verification

Generate current handoff/status information from the controller's authoritative persisted state. Distinguish current state from immutable dated review snapshots. Avoid manually maintaining multiple conflicting current review-count and pending-finding tables.

Show parent progress, child readiness, findings, actual remaining allowance, and the next permitted action in a compact form. Keep code-review approval separate from pending finalization.

A clerical record correction should receive appropriate checking without discarding unrelated valid product qualification. Prefer preventing the stale record through generated status. Preserve existing narrow archive rules and exact attribution of evidence.

Do not introduce a blanket docs-only exemption: documentation can contain acceptance criteria, operational instructions, executable fixtures, configuration, or evidence claims. Do not relabel an old gate receipt as having run at a newer commit. If evidence is reused, establish unchanged relevant inputs and record the exact source identity and reason. Keep required candidate gates unless the reviewed policy specifically supports an equivalent valid binding.

Monitor long operations using the existing subprocess and logging facilities. Record useful start/end and available progress information, detect abnormal duration or stalls, and make recovery actionable. An idle timeout must not kill a legitimately quiet operation or required cleanup solely because it prints nothing. Do not build a general performance-observability service.

Track enough existing events to assess first-review missing work, rejected repairs, owner interruptions by reason, time to a reviewed chunk, and later-discovered defects when recorded. Do not make review pass rate the sole success measure or add a dashboard project.

### M8. Compatibility, documentation, and controlled adoption

Version the new policy/state/report behavior explicitly where necessary. Keep legacy records readable and preserve their authority, review history, finding IDs, evidence identities, and recorded constraints.

New enrollments should be able to use the complete revised policy. An installed upgrade must not silently reinterpret unrelated active legacy enrollments as having more authority. Provide the smallest supported idle/between-run adoption path, preserving accounting and disclosing which readiness needs to be renewed. Do not create a migration framework for hypothetical versions.

Preserve known historical usage and label genuinely unknown intervals explicitly. Do not invent retroactive precision. Where the remaining allowance cannot be derived from recorded authority and usage, adoption requires an explicit future allowance; keep the earlier known usage and history visible.

Update all affected built-in project defaults and examples that would otherwise continue producing the old ordinary stops. Keep genuinely owner-chosen hard limits expressible. Document new-policy and legacy behavior clearly, including foreground operation and supported headless operation.

If an owner already authorizes an approach/policy adjustment together with an applicable budget change, provide a supported atomic idle transition where practical: validate the entire change before dispatch so the old approach is not launched between two administrative commands. No partial mutation when validation fails. This does not permit an agent to expand its own allowance.

Provide a reviewed rollout procedure that identifies source/package, installation location, enrollment eligibility, compatibility checks, and rollback. Preparing that procedure and testing it in disposable locations is part of this mission; live rollout remains an owner action.

## 5. Suggested implementation sequence

Choose the exact decomposition after inspecting the current code. A reasonable starting point is:

| Chunk | Complete outcome |
| --- | --- |
| A | Explicit child scope and shared work-envelope mechanics, compatible state/configuration, and behavioral tests. |
| B | Developer admission, role prompts, and autonomous repeated-defect recovery, with realistic tests. |
| C | Early prerequisites, separate readiness/status, adoption documentation, and the combined workflow demonstration. |

Combine or split these when it improves coherence. The table is not a fixed PR count or a requirement to create incomplete intermediate PRs. Each submitted PR needs a finished child contract and tests for what it introduces. Keep experimental/new behavior appropriately opt-in until its dependencies are implemented and verified; the final integrated result must provide the revised normal policy.

For this implementation sprint, derive explicit child mission/plan files from M1-M8 so the legacy reviewer sees the correct child scope. Preserve this parent mission as context and keep all remaining requirements assigned. Do not submit the full parent as every child's final acceptance contract.

Every child mission must carry sections 2-3 and applicable cross-cutting requirements as binding instructions, including the shared allowance, protected-action rules, and standing continuation authority. Keep the parent mission identity and digest in the review packet. Limit functional acceptance to the assigned child scope; do not omit common authority or safeguards while deriving it.

## 6. Validation

Use ACCEPTANCE.md as the behavioral acceptance matrix. Extend existing tests rather than creating a disconnected test framework.

Use real temporary Git repositories, actual controller state, real locks, archive commits, and relevant local file/process behavior. Stub only genuine external model and GitHub boundaries as the repository allows, and label simulation. Do not stub the controller's decision logic or test for source-code strings.

Required suite:

    python -m unittest discover -s agent_review -p "test_*.py" -v

For enrolled candidates, record the required gate through the pinned supervisor:

    python <pinned-controller> verify --enrollment <id> --gate unit

Run focused regressions while iterating, then the required suite at the appropriate final candidate for each chunk. Broaden verification when a concrete changed path requires it.

Use the existing live-smoke fixture for a limited real Claude/Codex demonstration of the changed prompt/report contract and complete-child review behavior. Exercise candidate controller code in an isolated fixture; do not replace the supervisory controller. Use scripted model/GitHub responses for the full deterministic multi-PR and failure-recovery matrix, clearly distinguished from live-model observations. Repeat live smoke only when a subsequent change invalidates the relevant evidence. Run the supplemental permissions probe if changes affect permission construction, process isolation, or enforcement.

A useful final demonstration is: two finished PR chunks share one allowance; a repeated defect triggers diagnosis; formal review eventually approves each eligible chunk; PR A's approval permits work on B; an administrative interruption preserves valid approval; the handoff accurately distinguishes child and sprint completion. No merge, production installation, or real user project needs to be part of this fixture.

## 7. Completion and handoff

Complete the agreed work and independent review for every child, plus the required combined verification. Keep PRs draft and ready for my review. Do not stop merely because the first child is ready while authorized work remains in the sprint.

Report:

- Each PR, its complete scope, base/dependencies, and reviewed source.
- The parent requirement coverage and any genuinely unfinished obligation.
- What behavior changed and how the next ordinary sprint will use it.
- Tests and live/simulated evidence, with limitations.
- The actual work-envelope usage and any diagnostic recoveries.
- Compatibility/adoption behavior for existing enrollments.
- Concrete integration, installation, and rollback steps for owner review.

If the mission reaches a real boundary first, preserve completed chunks and accurately identify the unfinished one, exact blocker, valid evidence, remaining obligations, and next step. Do not claim the entire sprint is complete because one PR passed or because an allowance ran out.

The intended result is simple: I can give Claude a sprint; Claude can divide it into finished PRs, obtain independent Codex reviews, correct legitimate findings, and continue within the agreed allowance without repeatedly asking me to authorize routine development.
