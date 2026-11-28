# Behavioral acceptance matrix

This supplements MISSION.md. It specifies observable behavior, not a prescribed class layout or a requirement for one test function per row. Combine related scenarios in the existing integration fixtures. Use real temporary Git repositories, persisted state, locks, and local artifacts; simulated model/GitHub responses must be labeled.

## Primary workflow cases

| ID | Scenario | Required observation |
| --- | --- | --- |
| T01 | One sprint, two finished PRs | Declare parent criteria A and B. Child A fully implements and verifies its assigned scope; Codex can approve A while B is explicitly planned. A remains draft/owner-controlled. Claude proceeds to B without an owner checkpoint. Each review sees its child contract and parent context. Parent completion is reported only after both and required combined checks. |
| T02 | Complete prerequisite or stacked PR | A complete foundation PR can pass without the later user-facing feature. A dependent PR records its exact base and relevant dependency. Its review judges the right diff and resulting tree. Upstream changes trigger affected freshness/reverification rather than silently retaining stale approval. |
| T03 | No requirement disappears during splitting | Splitting, changing allocation, or replacing a child preserves every required parent obligation. A developer cannot hide a failed child criterion by marking it optional or moving it to an untracked later phase. Unresolved findings remain traceable to their obligations. |
| T04 | Existing standalone mission | A normal one-PR mission still has a clear full mission contract and valid final readiness. It does not require the user to construct a multi-PR hierarchy manually. |
| T05 | Incomplete readiness report | Missing criterion coverage, missing evidence, a failed required gate, or a stale candidate/contract reference returns work to the developer before a formal model review is dispatched. A summary saying finished cannot override a missing structural requirement. Valid not-applicable entries and already-authorized limitations work as designed. |
| T06 | Review count beyond the old threshold | A new-policy run crosses the prior normal review cap with remaining allowance and continued useful work. It records telemetry/diagnosis as appropriate and continues authorized implementation and review. No low invocation/build/PR cap secretly recreates the same stop. An explicitly owner-selected hard count remains enforceable. |
| T07 | One persistent defect while other work improves | Other defects are verified fixed while one survives two actual correction attempts. Age alone does not block the owner. The next step requires a specific diagnosis and justified repair/verification approach. Discovery is not counted as a failed repair. A copied empty diagnosis is not accepted as a structurally sufficient recovery record. |
| T08 | Duplicate candidate versus new evidence | Identical failing source, contract, relevant evidence, and findings do not consume another identical formal review. The same source with new valid evidence can be reviewed when that evidence can answer an evidence gap. A meaningless new commit does not establish substantive progress. |
| T09 | One shared allowance | A consumes part of the parent's allowance; B sees the remainder. Restart/resume/new sessions/splitting do not replenish it. Relevant failed calls and waiting for operations are accounted for. Interrupted accounting is reconciled without an uncharged interval or double charge. |
| T10 | Real exhaustion and safe shutdown | At the genuine resource boundary, no new substantive work is dispatched. Candidate, findings, coverage, evidence, actual usage, and next step survive. Necessary bounded restoration/checkpointing follows the documented path. No false success and no unsafe forced interruption of restoration. |
| T11 | Metering and pause honesty | Unavailable monetary/token data is reported as unavailable, not zero. A time-only mission with no dollar cap can proceed. Actual tighter known ceilings are honored. Recorded idle pauses exclude only periods with no running mission operations; a stalled build cannot be called an idle pause. |
| T12 | Bounded external recovery | A transient model/GitHub failure retries within the existing external-error policy and shared allowance. Permanent or repeated identical failures become precise external blockers. Failed transport does not become a completed substantive review. |
| T13 | Early handoff capability check | A required GitHub policy/check-inventory endpoint returning 403 is identified at start, before substantial work. Unknown checks are not interpreted as no checks. A verified empty inventory is handled correctly. Finalization rechecks freshness after a successful early check. |
| T14 | Approved review, blocked finalization | Accept a valid final child review, then fail an administrative operation. The status preserves review approval, shows verification separately, and identifies pending finalization. Restored access permits finalization with no needless new code review when identity/freshness still hold. Relevant material changes invalidate the affected readiness. |
| T15 | Authoritative status | After review, correction, and finalization transitions, CLI/PR handoff output agrees with persisted current state and parent progress. Historical snapshots remain dated and intact. No manual recopying of review counts or pending findings is required to make current output consistent. |
| T16 | Records correction and evidence reuse | A demonstrably clerical correction can retain applicable unchanged product qualification and receive appropriate scoped checking. Changes to acceptance, executable documentation, operational instructions, config, or evidence claims are not exempt because their file is under docs/. Existing gate evidence is never falsely attributed to a new commit. |
| T17 | Legacy compatibility and adoption | Legacy records remain readable and pinned to their policy. Installing/configuring the new version does not change an active enrollment's authority. A supported idle adoption preserves historical counts, findings, actual allowance consumption, and identity; necessary invalidation is explicit. Invalid adoption leaves state unchanged. |
| T18 | Supervisor isolation | Candidate controller tests operate in disposable state/installations while the actual mission uses its recorded pinned supervisor. Tests do not activate the candidate for the supervising or unrelated enrollment, touch live game data, merge PRs, or overwrite machine configuration. |
| T19 | Supported modes and atomic adjustments | Foreground remains interactive Claude's mode. Equivalent chunk/readiness/budget behavior is available through the supported headless path without inventing a new background service. An authorized combined idle approach/budget adjustment validates fully before dispatch; failure causes no partial update or launch under stale guidance. |
| T20 | Long-operation recovery | An unusually slow operation provides actionable timing/status and respects the remaining envelope. A quiet but healthy operation is not treated as dead solely for missing stdout. Interrupted commands retain their charged time and outputs; cleanup and shared locks are handled safely. |

## How to use this matrix

Map each row to the child PR that implements it and to the relevant integration test or recorded observation. The map can be a compact table in the ordinary handoff. Do not create a second manually maintained source of current controller status.

Prioritize the two-PR end-to-end fixture and the real defects exposed by the old behavior: a review threshold forbidding further development, finding age mistaken for overall stagnation, full-sprint acceptance incorrectly applied to a child, late GitHub capability discovery, and record-only follow-up forcing a new owner extension.

Preserve existing regression coverage for candidate freshness, exact evidence bindings, failed publication, stop/resume, locks, permissions, and archive identity. Tests should assert observable transitions, actual dispatch or refusal, retained Git/state/evidence, and correct handoff. Avoid tests that merely search prompts for prescribed wording or mirror private helper implementation.

Use the repository's existing fixtures where they fit:

- FakeGitHub: the external boundary backed by a temporary bare origin.
- FakeReviewer and FakeDeveloper: explicitly simulated model calls, with real candidate commits and controller transitions.
- Env, Base, CrashFixture, OwnerFlowFixture, and ForegroundFixture.
- Relevant existing limit, headless-cycle, stop/resume, amendment, guidance, and foreground regression tests.

Do not run an enormous real-model review sequence to demonstrate every threshold. Deterministic fixtures establish the failure/recovery matrix; the limited live smoke establishes that real role prompts and report schemas work together. Report those kinds of evidence separately.

## Acceptance for the whole mission

All M1-M8 requirements remain allocated and complete; each child PR has independent review against its own finished contract; combined checks pass; compatibility and adoption are documented; the rollout is concrete and reviewable; unresolved limitations are stated accurately. Owner merge/release/install decisions remain separate from successful completion of this implementation mission.
