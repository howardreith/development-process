# Staged validation for one final checkpoint

**Outcome.** A developer can correct a candidate, run focused checks, and obtain independent review before running an expensive mechanical suite. The owner receives a handoff only after that same accepted candidate satisfies every required check. The independent reviewer is called once per substantive submission. Green mechanical results alone require zero additional reviewer calls.

## Scope

Implement one opt-in path for **new ordinary foreground enrollments with a single final checkpoint**. Use this repository's existing controller, project policy, receipts, review, archive and handoff mechanisms. Include the necessary instructions, status output, protocol changes and behavior tests. Keep the default off. Demonstrate it with disposable fixtures only. Keep all shipped projects and the enrollment developing this change on their existing requirements.

### G1 • Preserve coverage

Let **P** be the project's required gate IDs, using the current default of all declared gates if omitted. **C** contains additional checkpoint requirements. **D** is an optional explicit list of project-required, fixed-command, automated gates the approved project policy permits delaying. Pin the policy at enrollment. A developer report, branch content, CLI override or plan cannot grant a deferral.

- The complete requirement is the existing union of P and C. Review requires (P minus D) union C. Qualification requires the entire union. A checkpoint can therefore force a deferred check early. Only the remaining delayed gates are due after provisional acceptance. Count valid current receipts once. If a delayed check already ran on these same inputs and remains valid under policy, no duplicate run is due.
- Reject malformed opt-ins, unknown, duplicate or ineligible IDs, unsupported opt-in modes and an empty review set. Fail safely if the pinned policy cannot be established. With no effective delay, keep normal behavior. Preserve old configurations, old enrollments and their recorded outcomes. Never rewrite them.
- Only defer mechanical pass/fail checks whose outputs need no reviewer judgment. Keep required behavioral witnesses, safety prerequisites, manual decisions and any evidence needed to assess a claim before the decision that depends on them. A reviewer may still require a specific missing observation on that basis. No owner, game, runtime or privileged safety gates are eligible for this pilot.

### G2 • Make provisional acceptance unambiguous

Require valid controller receipts for early gates on the submitted source H. A developer's report alone cannot earn credit. Display exactly what passed, failed, is unproven or is due later. A scheduled check must never be represented as passed, optional or a review-time gap solely because it is scheduled. A known required failure cannot be hidden by scheduling it later.

The independent reviewer must still decide the entire final scope, assess prior findings, and reject unresolved blockers or missing required review evidence. A positive staged decision means **review passed, qualification pending**. Persist it with its reviewed inputs. No PR verdict, report, status, CLI next step, archive, recovery, manual command or handoff may imply owner readiness or authorize delivery while qualification is outstanding. Keep the checkpoint final. Preserve the reviewer's actual decision permanently.

### G3 • Complete without another model turn

Provide a supported guarded path from provisional acceptance to qualification and normal finalization. The foreground developer can drive it without another owner decision. Run only outstanding delayed commands for the exact accepted H. Recheck valid early evidence, full requirements and freshness before final archival, and enforce normal archive integrity, remote checks, branch policy and handoff checks thereafter. Preserve the distinction between reviewed source H and any transcript-only archive A. Report mechanical qualification as the controller's result. Never invent a second reviewer verdict.

### G4 • Make failure safe and restart practical

- A required test failure blocks handoff. Return it for repair. A corrected candidate needs its own checks, focused independent review and qualification. A subsequent green rerun alone cannot erase a known product defect.
- A demonstrably unstarted or interrupted infrastructure operation with no ambiguous live work may resume the outstanding check under the same valid decision and inputs, within existing limits. Preserve earlier valid successes. If the result, ownership or cleanup is unknown, hold and explain what would resolve it. Do not silently classify a test failure as infrastructure.
- Recheck the current contract, source, comparison and evidence using existing freshness and integrity rules. A material change or loss of required review evidence prevents using the old decision. Missing qualification proof prevents handoff. Reject stale or conflicting transitions. Preserve existing locks, stop handling and publication safeguards. Reloading after a recorded success must not repeat completed work.

## Acceptance examples

Use real temporary Git repositories, actual controller persistence, real gate subprocesses and observable counters. Simulate only external model and GitHub responses as the project permits. Drive guarded entry points for the end-to-end case. Assert effects and public state after reloading. These examples define the finite acceptance boundary.

| ID | Exercise | Required observation |
| --- | --- | --- |
| T1 | Unconfigured legacy case, omitted project list, explicit checkpoint additions, opt-in with an early override, and malformed opt-ins | Existing full union remains required by default. The override wins. Invalid staging cannot reduce coverage. |
| T2 | Submit without a quick receipt, with a stale one, and with a report claiming success only. Then submit with valid quick proof and delayed suite due. | Zero reviewer calls on invalid submissions. Valid pending work is clearly disclosed and review can proceed. |
| T3 | Six distinct committed candidates in the same final checkpoint. Five simulated substantive rejections with proper dispositions, then a provisional pass. Run a matched control with staging disabled. | Both have six quick runs and six reviews. Control has six slow runs. Staged has zero slow runs before the sixth decision and one on H6 afterwards. One valid owner handoff on each path. No seventh review. Count actual launches including nested expensive work. |
| T4 | Inspect the provisional stage. Attempt premature completion, manual archive and an unauthorized change. Reload. | No public or local ready state, final archive, unguarded push or bypass. The valid next step remains discoverable. |
| T5 | Fail the delayed suite with a real failing condition. Correct the source and pass. | No handoff or silent retry to green for the failed candidate. A new independent decision and new proof for the repair precede the only handoff. |
| T6 | Two delayed gates. First succeeds, second demonstrably never starts. Separately simulate an unresolved run. Restart again after all successes are durable. | Retry just the missing work when safe. Unknown work holds. No duplicate valid work, review or successful handoff. |
| T7 | After the provisional decision, move the head or materially change the comparison. Separately invalidate early proof or alter qualification evidence. | No stale handoff. Stale review cannot authorize another candidate. Evidence loss is visible and the next step is safe. |
| T8 | Seed an unresolved blocker, an essential missing observation and a pending restoration. Separately withhold a required hosted check. | No bypass. Each stops at its applicable boundary, even if mechanical gates are green. |

Raise the limit only inside the disposable test fixture as needed for six rounds. Keep normal mission limits intact. Target normal supported repositories, routine refusal paths and single interruptions at the tested boundaries. For unresolvable state, a safe, actionable hold that preserves obligations is sufficient. No guarantee of automatic recovery from arbitrary combinations of faults is required. Use the repository's required validation on the implementation itself. Report T1–T8 outcomes with evidence, baseline and staged counts, actual remaining limitations, source and archive identities, and any pending owner work.

## Finish line

Do not add a scheduler, cross-commit reuse, new Git isolation layer, general fault-recovery framework, reviewer ranking system, sprint migration, live project rollout or CI rewrite here. Do not merge unrelated drafts. A new finding blocks this change if it demonstrates a concrete breach of the contract, a material regression, unsafe behavior or invalid required evidence. Record other improvements separately under the governing review protocol. No bypass of an existing obligation or change to owner authority. Stop at the normal owner-review handoff.
