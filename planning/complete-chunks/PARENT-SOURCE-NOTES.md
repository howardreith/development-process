# Source notes and implementation map

Prepared November 28, 2026. These are navigation aids and observed facts, not additional acceptance requirements. Refresh the actual repository before implementation.

## Audited baseline

Repository: https://github.com/howardreith/development-process  
Verified main: a6aa2b1fcfa0f946d94183acca36b2b5ddd04c0b

The default branch source is distinct from the immutable controller version pinned in any running enrollment. Record both when starting.

## Read first

- [Repository instructions](https://github.com/howardreith/development-process/blob/a6aa2b1fcfa0f946d94183acca36b2b5ddd04c0b/AGENTS.md)
- [Operating guide](https://github.com/howardreith/development-process/blob/a6aa2b1fcfa0f946d94183acca36b2b5ddd04c0b/agent_review/README.md)
- [Behavioral protocol](https://github.com/howardreith/development-process/blob/a6aa2b1fcfa0f946d94183acca36b2b5ddd04c0b/docs/GITHUB-AGENT-REVIEW-PROTOCOL.md)
- [Generic single plan](https://github.com/howardreith/development-process/blob/a6aa2b1fcfa0f946d94183acca36b2b5ddd04c0b/agent_review/plans/single.json)
- [Developer report schema](https://github.com/howardreith/development-process/blob/a6aa2b1fcfa0f946d94183acca36b2b5ddd04c0b/agent_review/developer-report.v1.schema.json)
- [Reviewer result schema](https://github.com/howardreith/development-process/blob/a6aa2b1fcfa0f946d94183acca36b2b5ddd04c0b/agent_review/review-result.v1.schema.json)

Project/plan validation currently lives in the controller. Do not assume standalone project.v1.schema.json or plan.v1.schema.json files exist.

## Existing behavior relevant to this mission

| Area | Observed behavior | Where to start |
| --- | --- | --- |
| Child scope | Generic final checkpoint requires the complete mission; plan_for_mission changes the mission label/title rather than deriving a PR subset. | agent_review/plans/single.json; plan_for_mission; _enroll_into |
| Admission | Checks candidate HEAD, configured passing gates, required validation, and finding dispositions; no explicit per-criterion coverage map. | accept_report; developer-report.v1.schema.json |
| Stagnation | Each open finding ages every accepted review; any sufficiently old blocking finding causes a hard stop. | Accepted-review ledger update around baseline lines 3467-3503 |
| Review cap | Stops further developer dispatch as well as additional formal reviews. | develop_step; budget_exhausted; review dispatch; resume |
| Approved last review | A ready_for_owner_review result can transition to finalize even on the last permitted round. | Accepted-review transition around baseline lines 3507-3518 |
| GitHub policy inventory | Required checks and commit checks are queried during final readiness. | readiness; GitHub.required_checks; check_project; preflight |
| Scope and roles | Root-cause fixes, complete checkpoints, consolidated findings, and optional polish are already described; reviewer also prescribes a continuation approach. | prompts/developer-start.md; developer-continue.md; reviewer.md |
| State/adoption | Enrollments snapshot their mission, plan, project, workflow, and limits. Installed versions are immutable and enrollments stay pinned. | Controller.reload / _migrate; _enroll_into; install; activate |
| Status and archives | Current readiness/status, published comments, and append-only transcript archives already have integrity rules. | status; readiness; finalize; archive/publishing helpers |
| Owner adjustments | Legacy resume can increase review allowance; headless guidance cannot accompany an exhausted-budget change and ordinary resume dispatches immediately. | resume; guidance_refusal; README owner-guidance playbook |

All controller locations are in [agent_review/agent_review.py](https://github.com/howardreith/development-process/blob/a6aa2b1fcfa0f946d94183acca36b2b5ddd04c0b/agent_review/agent_review.py). Search symbols with rg rather than relying on old line positions.

Shipped baseline project defaults include five completed review rounds per checkpoint, three reviewer attempts per round, thirty developer invocations, a three-review open-finding threshold, and four publication attempts. Actual enrollment settings may differ. See [development-process project configuration](https://github.com/howardreith/development-process/blob/a6aa2b1fcfa0f946d94183acca36b2b5ddd04c0b/agent_review/projects/development-process.json).

## Concrete regression examples

- [Waking review 5](https://github.com/howardreith/KingmakerWakingRune/pull/12#issuecomment-7138671777): tests did not exercise the actual concurrent publishers or redirected output, and snapshot identity and bytes still came from separate opens. This motivates production-representative repair evidence; it is not a request to modify Waking.
- [Waking approved review 15](https://github.com/howardreith/KingmakerWakingRune/pull/12#issuecomment-7225120683) and [later finalization 403](https://github.com/howardreith/KingmakerWakingRune/pull/12#issuecomment-7225132143): review approval and administrative capability failure were separate facts. Waking #12 was subsequently merged.
- [C3 review 7](https://github.com/howardreith/KingmakerGunslingerAndOtherTabletopRules/pull/223#issuecomment-7222457893): verified native candidate and passing focused gates, with a remaining contradictory current-status manifest and exhausted review allowance.
- [C3 review 8](https://github.com/howardreith/KingmakerGunslingerAndOtherTabletopRules/pull/223#issuecomment-7225651818): records-only correction approved; existing candidate mechanics qualification retained. C3 #223 subsequently reached awaiting owner review.
- [C3 timing assessment](https://github.com/howardreith/KingmakerGunslingerAndOtherTabletopRules/pull/223#issuecomment-7221229660): candidate-6 build charged at 215 minutes 44.9 seconds, with a long unresolved interval. This motivates proportionate operation monitoring and accurate shared accounting, not assuming all builds take this long.

## Concurrent repository work

- [PR #8: GitHub literal-escape transport repair](https://github.com/howardreith/development-process/pull/8)
- [PR #9: machine portability](https://github.com/howardreith/development-process/pull/9)

Both were open during preparation. Inspect current status, bases, and touched paths. Avoid silently duplicating or absorbing them. No production rollout or unrelated project modification is authorized by these source notes.
