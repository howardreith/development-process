# Sprint plan: complete PR chunks and autonomous review recovery

Parent mission: [PARENT-MISSION.md](PARENT-MISSION.md) (mission ID
`development-process-complete-chunks-20261128`, sha256
`b0a6086d70c8e7b3f47ddd315c3d95cc56175b6311098a8a2dc7a2006c8e43ca`), with its
behavioral matrix [PARENT-ACCEPTANCE.md](PARENT-ACCEPTANCE.md) (sha256
`5a3a0ca18efb53b60d62b447422e13866be041570419235adb890a941e6d7dcd`) and
[PARENT-SOURCE-NOTES.md](PARENT-SOURCE-NOTES.md) (navigation only), copied
verbatim. This file is the parent's allocation of requirements to child PRs.
It changes only by a recorded revision (below); no requirement leaves it
without being assigned to a chunk or listed as unresolved.

Execution base: `main` at `e97f3c8` (PR #9 merged after the mission was
written; PR #8, GitHub comment transport, is an unrelated open draft and is
neither absorbed nor awaited). Supervisor: the installed, pinned controller
package `85dece1c…` (from `9cbb1e3`), outside every candidate worktree.

## Chunks (stacked)

| Chunk | Branch | Target | Child contract |
|---|---|---|---|
| A | `claude/complete-chunks-a` | `main` | [CHUNK-A-MISSION.md](CHUNK-A-MISSION.md) |
| B | `claude/complete-chunks-b` | `claude/complete-chunks-a` | CHUNK-B-MISSION.md (written when B starts) |
| C | `claude/complete-chunks-c` | `claude/complete-chunks-b` | [CHUNK-C-MISSION.md](CHUNK-C-MISSION.md) |
| D | `claude/complete-chunks-d` | `claude/complete-chunks-c` | CHUNK-D-MISSION.md (written when D starts) |

Each chunk is a complete, independently reviewed PR. B and C are stacked so
each PR shows only its own change; a correction to an upstream chunk is merged
forward and re-verified downstream.

## Allocation of parent requirements

Revision 2 split the original chunk C into C and D; the C column below now
reads "C / D", with D's portion after the slash.

| Requirement | A | B | C / D |
|---|---|---|---|
| M1 sprint and chunk scope | Parent sprint record (requirements, envelope, allocation, revisions); child contracts derived per chunk and frozen into the child's plan and review contract; standalone missions keep `single`; stacked/independent children with recorded base and dependency identity and dependency freshness; replan rules that keep every required requirement assigned and carry unresolved findings of replaced children; parent vs child state in `sprint status` | Reviewer prompt names which child contract governs and treats other chunks' work as context | C: combined verification of the resulting sprint state before the sprint is reported complete; generated parent progress in the owner status / D: the end-to-end two-PR demonstration |
| M2 one work envelope; counts diagnostic | Policy-2 enrollments: review rounds, finding age and developer invocations never stop ordinary work; owner-chosen hard limits stay enforceable and labeled; shared active-elapsed envelope owned by the sprint, persisted before dispatch, reconciled after, locked, surviving restart/resume/cancel/re-enrollment; idle pauses; honest metering; exhaustion stops dispatch and preserves state | — | D: documentation of the supported time semantics in the adoption guide and protocol (A documents its own commands) |
| M3 observable readiness | — | Report v2 coverage map, evidence references, repair records; admission checks 1–6 before any formal review; not-applicable and authorized limitations; consultation submissions | — |
| M4 repeated-repair recovery | Removes the age-of-one-finding stop for policy 2 | Repair-attempt counting per finding (discovery excluded), diagnosis requirement after two unsuccessful corrections, convergence trigger, copied-diagnosis rejection, identical-resubmission rejection before dispatch | — |
| M5 roles | — | Both developer prompts, reviewer prompt and examples | — |
| M6 early prerequisites, readiness dimensions | — | — | C: handoff capability check at enrollment (GitHub check inventory), recheck at finalize, bounded retry; separate implementation/review, verification and finalization readiness; approval preserved across administrative failures |
| M7 authoritative status, verification | Sprint status generated from persisted state | — | C: generated current status, telemetry from existing events, scoped evidence reuse for clerical corrections with exact attribution, long-operation monitoring |
| M8 compatibility and adoption | Legacy state (no policy) keeps its exact behavior and authority; new behavior opt-in | Report v1 still accepted for legacy enrollments | D: idle adoption command with explicit future allowance; atomic idle approach/budget adjustment; built-in project defaults to the revised policy; README/protocol; reviewed rollout and rollback procedure tested in a disposable install |

Acceptance rows ([PARENT-ACCEPTANCE.md](PARENT-ACCEPTANCE.md)): A — T02, T03,
T04, T06, T09, T10, T11, T17 (legacy part), T18, T19 (envelope part);
B — T05, T07, T08, T19 (report part); C — T12, T13, T14, T15, T16, T20;
D — T01 (end-to-end), T17 (adoption part), T19 (atomic adjustment) and the
limited live demonstration of the policy-2 prompts and report. T18 applies
to every chunk's tests.

## Common binding rules for every chunk

Sections 2 and 3 of the parent mission (deliverables and working rules,
execution budget, bootstrap authority and the standing continuation
authority) bind every chunk unchanged, as do its cross-cutting safeguards:
credentials, protected data, single-writer ownership, locks, exact
candidate/evidence identity, restoration, review integrity and honest
reporting. The shared 24-hour allowance is tracked in the mission's bootstrap
ledger outside the supervisor's private state.

## Revisions

1. 2026-11-28 — initial allocation.
2. 2026-11-28 — the original chunk C is split into C (prerequisites,
   readiness dimensions, generated status, telemetry, evidence reuse,
   long-operation monitoring, combined verification) and D (adoption, atomic
   adjustment, defaults, documentation, rollout, end-to-end and live
   demonstrations), so each stays reviewable and D can be developed while C
   is reviewed. No requirement changed owner or left the plan.
