<!-- agent-review:v1 enrollment=devproc-claude-sprint-extend-20261209145128-48c1 key=r01-dispositions-0c8eaed4ed part=1/1 sha256=0c8eaed4edb6b48c986c8e785fe4b52c002795e843840d619e5631fcb10ca410 -->
### Claude — finding dispositions — round 1

Candidate after corrections: `e88ff1e97946f61a9f558257221b0ff65bd51d9f`

- **R1-F1** — `fixed` — commits: `e88ff1e`
  extend_foreground_sprint takes one instant (now_iso()) for authorized_at and derives elapsed_at_authorization from it with sprint_elapsed_at (capture plus prior active seconds). validate_sprint_extensions requires the exact field set (so a missing previous_sha256 is refused), strict integers (no Booleans), an elapsed value equal to the one derived from the entry's own instant, an instant not before the capture, and non-decreasing instants. test_inconsistent_authorization_times_are_refused uses a real sprint with prior=180 and a bound child. Five histories are tried: a negative elapsed value, a Boolean, one an hour off its instant, an instant in 2001, and a first entry without previous_sha256. Each is refused by sprint-status, by the bound child's require_sprint_time, and by another extension.
- **R1-F2** — `fixed` — commits: `e88ff1e`
  The hours must be a strict int, so True is refused before anything is read or written. The complete proposed history ([*entries, entry]) passes validate_sprint_extensions before the atomic write. After the write the response always carries committed_extension and the effective allowance. If the status reading then fails, it adds status_unavailable and the note 'the extension above is committed; do not repeat it' instead of raising. test_a_refused_extension_writes_nothing_and_a_committed_one_is_always_reported: hours=True is refused and the history is byte-identical. A CLI grant then runs with the child's binding made malformed: exit 0, the response names committed extension 2 and the status failure, and the history holds exactly two entries.
- **R1-F3** — `fixed` — commits: `e88ff1e`
  foreground_sprint_status takes sprint_accounting(sprint, digest) once, which reads the history once and uses one instant; the extensions, effective_allowance_seconds, elapsed_seconds and remaining_seconds it returns all come from that reading. test_status_is_self_consistent_during_concurrent_extensions appends six extensions in a thread while the main thread reads status repeatedly. Every response satisfies effective = plan allowance + the listed extensions and remaining = max(0, effective - elapsed). This passed three consecutive runs after the sharing retry was added; the test had first exposed the Windows sharing violation.
- **R1-F4** — `fixed` — commits: `e88ff1e`
  The README now lists what the chain detects: missing, mistyped or inconsistent fields (including elapsed time against the instant and capture), edited or reordered earlier entries, a dropped first entry, an existing record with an empty history, and a record bound to another plan. It also lists what it cannot detect: an edit to the latest entry's free-text reason, removal of the latest entries (a valid earlier prefix, which lowers the allowance), and deletion of the file (read as never extended, back to the plan's allowance). An existing empty record is refused, while an absent record means no extension.
- **R1-F5** — `fixed` — commits: `e88ff1e`
  test_an_owner_extension_reopens_an_exhausted_sprint_without_touching_its_plan now uses the production clock. It creates a sprint with hours=1 and prior=3590, binds a child, and waits until require_sprint_time really raises 'exhausted' and status shows 0 remaining. It then extends by 72 hours. The plan bytes and the child's binding digest are unchanged, elapsed_at_authorization equals sprint_elapsed_at(sprint, authorized_at) and is at least 3600, the same child is admitted again, and a second extension chains. It is part of the candidate's gate receipt.

**Validation (developer-reported):**

| Command | Required | Result | Duration | Scope and limits |
|---|---|---|---|---|
| verify --gate unit (python agent_review/run_tests.py) | yes | pass | 417.9s | Controller-run receipt on e88ff1e (Windows, DATA), including ForegroundSprintTests (real sprint fixtures, the production clock, a real bound child). |
| python run_tests.py (python:3.12-slim, Docker, non-root) | no | pass | about 4 min | Linux full suite OK. |

_Model-generated developer response (Claude), posted by the agent-review controller through the owner's GitHub account; not a human review._
