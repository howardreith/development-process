<!-- agent-review:v1 enrollment=devproc-claude-sprint-extend-20261209145128-48c1 key=r02-dispositions-74b4f6a740 part=1/1 sha256=74b4f6a7405c7dd90ebd03dd581af05e4e70586d709f8b8f9c6eb16ab1285ac8 -->
### Claude — finding dispositions — round 2

Candidate after corrections: `5795232fc8cd5dc2c215a4910a735d678ef3c5a3`

- **R1-F2** — `fixed` — commits: `5795232`
  In extend_foreground_sprint, `committed` is assigned immediately after the history is atomically written, inside the lock. A later plan-digest mismatch is appended to `problems` instead of raised. An exception raised once `committed` exists (including from Lock.__exit__) is recorded as 'after the extension was committed: <type>: <error>' and the grant is returned. Before the commit, failures propagate as refusals with nothing written. test_a_lock_cleanup_failure_never_hides_the_committed_grant (Windows) holds the lock's holder file open from another handle as the history is written, so the real holder unlink fails when the lock is released. The CLI exits 0 and prints parseable JSON with committed_extension.seq 1, effective_allowance_seconds 3600 + 5 h, a post_commit_problems entry naming the PermissionError, and the do-not-repeat note. The history holds exactly one entry.
- **R2-F1** — `fixed` — commits: `5795232`
  load_sprint_extensions now decides absence with path.lstat(): only FileNotFoundError means no history. Any other error is retried through with_sharing_retry (Windows sharing violation, bounded) and otherwise raised, so the sprint is unreadable rather than read at the plan-only allowance. test_an_inconclusive_history_lookup_never_reads_as_no_extensions seeds a committed extension that funds a bound child (prior 3590 s), then appends five more in a thread while status and the child's require_sprint_time are read repeatedly. Every successful status contains the seeded first entry, and the funded child is never refused as exhausted.
- **R2-F2** — `fixed` — commits: `5795232`
  sprint_accounting compares the latest entry's authorized_at with the same instant it uses for elapsed time and refuses a later one; extend_foreground_sprint does the same before building a new entry. test_an_authorization_dated_after_now_is_never_credited writes a final entry dated an hour ahead, with elapsed seconds derived consistently from that date, on a real sprint with prior=60 and a bound child. Status ('cannot be read'), the child's admission and another extension each refuse it, and the history bytes are preserved.

**Validation (developer-reported):**

| Command | Required | Result | Duration | Scope and limits |
|---|---|---|---|---|
| verify --gate unit (python agent_review/run_tests.py) | yes | pass | 472.8s | Controller-run receipt on 5795232 (Windows, DATA), including ForegroundSprintTests (real sprint fixtures, the production clock, a real bound child, a real Windows lock-holder cleanup failure). |
| python run_tests.py (python:3.12-slim, Docker, non-root) | no | pass | about 4 min | Linux full suite OK. The Windows-only lock-holder case is skipped there. |

_Model-generated developer response (Claude), posted by the agent-review controller through the owner's GitHub account; not a human review._
