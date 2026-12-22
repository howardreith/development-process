# Workflow efficiency review guide

This candidate targets new personal work after independent review and adoption.
Read the [operating guide](../agent_review/README.md#work-authority-for-new-missions)
with the [updated recovery and review procedures](../agent_review/PROGRESS-OPERATIONS.md).
The [protocol](../docs/GITHUB-AGENT-REVIEW-PROTOCOL.md) remains the decision contract.
An old enrollment's controller, limits and project configuration stay pinned.

## Decisions to inspect

| Decision | At 41fc7b7 | Candidate | Cheapest distinguishing test |
|---|---|---|---|
| Enrollment and `init-project` | Ordinary 5/30 values acted as maxima. | Personal profiles classify estimates. Explicit maxima, unclassified profiles and organization defaults stay hard. | `Progress.test_productive_sixteen_and_strict_five` and the invocation tests in `test_continuation.py` |
| Foreground sprint | Creation required an elapsed allowance. | Optional expiry, shared accounting, recorded activity transitions and unclassified time. An explicit clock still includes waits. | `ForegroundSprintTests.test_open_sprint_activity_shared_by_siblings_without_expiry` and bounded extension tests |
| Headless execution | A soft deadline shared the stop signal. | Per-invocation yield, durable launch and settlement, STOP precedence, bounded invalid reports. Uncertain workers stay stopped. | `Progress.test_call_31_returns_and_yields_without_consuming_a_racing_stop` and quota and malformed-report regressions |
| Guidance and extension | Two commands could dispatch under stale guidance. | An explicit joint grant binds both updates to a stopped enrollment and the document bytes. | `Progress.test_joint_grant_bound_to_enrollment_and_digest` |
| Correction review | A changed commit could earn a review without new evidence. Diagnosis was foreground-only. | Shared controller and direct preflight, prior observations, obligation groups, rejected approaches and a discriminating check. | `Progress` tests for unrelated commits, cycles, direct history and repeated headless rejection |
| Delayed gate | The pilot excluded all runtime-guarded projects. | Separate declaration for fixed deterministic offline checks with explicit external inputs. No bundled profile opts in. | `GuardedOffline` and `test_staged_validation.py` |
| Migration | Existing limits have uncertain origins. | A preview binds the exact inactive state. The migration retains every old maximum and refuses a stale decision. | `Progress.test_legacy_migration_checks_exact_inactive_record_and_keeps_caps` |

## Review corrections

The PR 46 regressions in `agent_review/test_pr46.py` exercise the following boundaries.

| Finding | Check |
| --- | --- |
| F1 | A second STOP survives resume, guidance, amendment and restart, even with the same reason. |
| F2 | Refuse combined amendment and cap decisions and incompatible count origins on refresh. |
| F3 | Changing or losing the early producer holds qualification. Unchanged inputs allow one handoff. |
| F4 | A recorded failure can recover once. Interrupted admission reuses the report. Unknown and live workers stay parked. |
| F5 | Follow the reported line through the diff. Remember inferred citations and admit independent supporting evidence. |
| F6 | Retain optional dispositions without requiring them to supply new proof or allowing them to earn review. |
| F7 | Fold direct ceilings in chronological order and require the current amendment revision. |

The second review fixtures in `agent_review/test_pr46_r2.py` extend those cases.

- `RecoveryCases` holds a malformed or misdirected warning through restart,
  compares trusted snapshots and preserves interrupted reports across rejected
  instruction changes. A recovered valid pause can resume.
- `StopAndPush` and `StopAndLimits` inject STOP during remote reads and check
  both outcomes of the last authorized review after a handoff amendment.
- `GateProof` changes the worktree-relative executable, moves every check
  early and interrupts a PR status correction. The relative executable
  fixture uses a POSIX shell.
- `RestatedLocation` traces the most recently cited row from its own
  reviewed commit. The neighboring edit and a previously rejected value
  require explicit evidence. A unique new repair at that row can proceed.

## Reproduction

From the repository root use the standard Python interpreter.

```powershell
python agent_review/run_tests.py -k test_pr46. -k test_pr46_r2. -k test_pr46_crash. -k test_run_tests.
python agent_review/run_tests.py -k test_continuation. -k test_open_sprint_activity -k test_headless_continuation_after_two_rejected_repairs
python agent_review/run_tests.py -k SixCandidateComparisonTests -k GuardedOffline
python agent_review/run_tests.py
```

The crash tests exit a child interpreter before or after recording a return.
They reopen the original enrollment and check calls, session continuity and
duplicate refusal. On standard Windows installations, the unit runner checks
Git version and execution directory before selecting the same installation's
binary directly for test workers. This saves one launcher process per Git
command. The normal selection stays in place for custom Git installations
and live smoke runs. Hosted Windows uses [three disjoint jobs and an
independent coverage check](../docs/CI-SCHEDULING.md#windows-coverage).
Discovery, coverage and timeouts stay the same.

The fixtures use temporary repositories, controller locks and receipts, a local
Git remote and real archive commits. The model and GitHub responses are simulated.
The six-candidate comparison holds the five requested corrections and the last
passing review fixed. It counts six focused checks, six full checks in the
control and one full check with staging. Qualification creates one handoff after
six reviews. No gameplay, human approval or real-model savings follow from it.

## Operational boundaries

Direct admission relies on a complete operator-supplied ledger. Independent
review judges whether source evidence changes a decision. Matching an example
by file, trigger and expected behavior supplements explicit obligation links.
Do not treat textual novelty as proof. Record related IDs for equivalent
failures expressed differently. Give a reviewer the failing input, changed
behavior and focused evidence first, with the full comparison available.

Keep spending ceilings and execution windows in force through their existing
enforcement mechanisms. A usage estimate cannot enforce a billing limit.
A single UTC deadline controls admission. External controls are still required
for scheduled windows and monetary limits. An unattended job must stay parked
when those controls are unavailable. A waiting supervisor should work on
independent tasks, then recheck authority and resource state after a handoff.

The separate offline pilot covers an ordinary foreground enrollment with one
final checkpoint. Leave sprints, headless jobs and multi-checkpoint projects
on their full early gates. A trusted project maintainer must identify **all**
external inputs. An incomplete declaration, a live dependency or a required
review observation makes a gate ineligible. Never remove runtime guards.

Over the next three comparable missions, retain aggregate counts of substantive
reviews, setup failures, repeated attempts per obligation, unnecessary extension
requests, repeat controls and corrections after acceptance. Measure active,
queue, build, game, restoration, publication and review intervals separately.
Report failures per ten launched scenarios and elapsed time per distinct
accepted scenario with denominators. Keep raw model events and native inputs
private. Include unknowns and do not credit avoided time without a paired run.
