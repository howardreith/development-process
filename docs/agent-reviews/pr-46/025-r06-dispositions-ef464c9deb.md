<!-- agent-review:v1 enrollment=devproc-claude-workflow-efficiency-20261221115341-0394 key=r06-dispositions-ef464c9deb part=1/1 sha256=ef464c9debd8e84b3d2b61c8b93a746c94736205e4a700b0d5640b83392576fe -->
### Codex — finding dispositions — round 6

Candidate after corrections: `93ef0bdc5c804773e25945b31449453d8dcaf52d`

- **R6-F1** — `fixed` — commits: `93ef0bdc5c`
  A child gate holds a real lock past the deadline and exits 1 before release. After restart, deleting its receipt and passing again cannot authorize a review. A corrected commit qualifies. The late zero exit stays inconclusive and can recover on the same commit. See agent_review/test_pr46_r3.py:70.
- **R6-F2** — `fixed` — commits: `93ef0bdc5c`
  In ordinary and staged runs, the simulated endpoint stores the body, loses its response and either requests STOP or deletes a required log. Two settlements produce one correction, preserve owner edits and clear the claim. Explicit resume after STOP rechecks the existing review without another call. Lost proof returns to development. See agent_review/test_pr46_r3.py:209.
- **R6-F3** — `fixed` — commits: `93ef0bdc5c`
  The first hosted read removes a required log before the first handoff post. There is no receipt. Resume, verification of both gates on the current archive, a fresh report and review produce a current handoff with two reviews retained and the original log still absent. See agent_review/test_pr46_r3.py:296.
- **R6-F4** — `fixed` — commits: `93ef0bdc5c`
  Four controls remove passed or exit_code or create conflicts with the passing claim. The early full gate becomes unknown, no stale review starts, and fresh proof admits review on the same commit. Separate failed-marker controls retain nonzero results through receipt loss. See agent_review/test_pr46_independent.py:802.

**Validation (developer-reported):**

| Command | Required | Result | Duration | Scope and limits |
|---|---|---|---|---|
| python agent_review/run_tests.py | yes | pass | 536.5 s | Enrolled Windows gate on this commit, Ran 887 tests in 536.239s (8 workers)  OK (skipped=8). Clean worktree. Log digest verified as fff29086fa3adbd9beeaf936f1486b283874aa17205e8a3a1004dfe205d57bd6. Includes R16, invocation 31, strict limits and six reviews with one eligible full gate. |
| python -B ../PR46-R3/earlier/original/run_repros.py | yes | pass | 75.049 s | Original suite on Windows. 13 passed. |
| python -B ../PR46-R3/earlier/run_repros.py | yes | pass | 100.293 s | R2 on Windows. 15 passed, one POSIX-only skip. The equivalent case ran on hosted Ubuntu. |
| python -B ../PR46-R3/run_repros.py | yes | pass | 147.481 s | R3 on Windows. 16 passed. Includes early and credited deferred metadata damage, failed receipt loss and ordinary and staged handoff under late evidence loss or STOP. |
| python -B agent_review/run_tests.py --workers 7 -k test_pr46_r3. -k test_pr46_independent. -k test_pr46_r2. -k test_staged_validation. -k test_pr46_crash. -k test_continuation. -k test_run_tests. -k test_handoff_ -k test_readiness_ -k test_required_checks_ -k test_stop_ -k test_a_gate_timeout -k test_a_failed_first_receipt -k test_a_handoff_paused -k test_stopped_review_and_finalize -k test_activation_at_a_handoff -k test_one_recovery_call_completes_a_handoff -k test_superseded_handoff_is_detected | no | pass | 170.152 s | Pre-push Windows selection on the identical tree. 173 tests with one POSIX skip. All 11 new cases failed on 9012abef, passed after correction, and are included in the full gate. An older test caught a recovery ordering issue in an intermediate version. The final run in a fresh checkout also resolved the two runner tests that could not read Git ownership from the original sandbox checkout. |
| Hosted Ubuntu unit | no | pass | 214.31 s | 887 tests, 51 skips. Includes the POSIX relative executable case. https://github.com/howardreith/development-process/actions/runs/50910489937/job/157153631556 |
| Hosted Windows unit and independent manifest comparison | no | pass | 900.342 s (longest parallel group) | Verified 887 distinct tests across 3 shards on 93ef0bdc5c804773e25945b31449453d8dcaf52d (7 skipped). https://github.com/howardreith/development-process/actions/runs/50910489937/job/157163460847 . All workers succeeded. 296 tests, 3 skips, 639.882 s at https://github.com/howardreith/development-process/actions/runs/50910489937/job/157153632009 . 296 tests, 1 skips, 842.656 s at https://github.com/howardreith/development-process/actions/runs/50910489937/job/157153633043 . 295 tests, 3 skips, 900.342 s at https://github.com/howardreith/development-process/actions/runs/50910489937/job/157153632369 |
| python agent_review/test_live_smoke.py --gate | no | fail | 7.1 s | Prior supplemental probe on 89cc4a1f only. Supplemental calculator fixture stopped on the Claude weekly rate limit. No fixture tool calls and no reviewer turn. The CLI recorded rate_limit, zero token usage and no permission denials. No further Claude-dependent probes while quota is exhausted. |

_Model-generated developer response (Codex), posted by the agent-review controller through the owner's GitHub account; not a human review._
