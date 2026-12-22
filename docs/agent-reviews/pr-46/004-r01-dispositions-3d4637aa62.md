<!-- agent-review:v1 enrollment=devproc-claude-workflow-efficiency-20261221115341-0394 key=r01-dispositions-3d4637aa62 part=1/1 sha256=3d4637aa62cec7d28c9b835af00f0b6c954de01b6b05a5637cb23d486e78502b -->
### Codex — finding dispositions — round 1

Candidate after corrections: `020db33e096a45eb935dd185b53798e024ca4a03`

- **R1-F1** — `fixed` — commits: `020db33e09`
  Push and gate release read the authoritative state under the same short lock used to persist a restoration warning. The concurrent report tests save a warning during PR preflight, verify no remote advance or gate side effect, then reconcile the exact hold. See agent_review/agent_review.py:7725.
- **R1-F2** — `fixed` — commits: `020db33e09`
  Archive checks restoration before creating intent or changing files. A pre-existing interrupted intent can finish after matching restoration evidence and before resume. The manual archive regression parks the job on a malformed warning, confirms no commit or intent and resumes it through handoff. See agent_review/agent_review.py:8445.
- **R1-F3** — `fixed` — commits: `020db33e09`
  The accepted ledger, queued disposition, launch settlement and transition to review commit together before sending. Outage and interruption fixtures at the last developer call both recover one disposition, one delivery and one subsequent review. See agent_review/agent_review.py:5019.
- **R1-F4** — `fixed` — commits: `020db33e09`
  STOP orders new review requests, the final PR edit and the done transition. The second readiness read and final body preflight tests keep the body unchanged until resume. Archiving a pause can supersede a receipt. The tests verify a public correction for any prior receipt and one current handoff with no additional review. See agent_review/agent_review.py:4735.
- **R1-F5** — `fixed` — commits: `020db33e09`
  Gate release checks the clock and STOP after the launcher PID is recorded and before releasing the token. Push checks the deadline again after preflight. Real launcher and remote tests observe a non-start receipt with safe continuation and a refused late push. See agent_review/agent_review.py:6722.
- **R1-F6** — `fixed` — commits: `020db33e09`
  A grant binds the authorization revision. No revision denotes only the initial decision. The consumed grant is recorded with the history entry. The regression exercises 5 to 7 to 5, refuses the stale grant without a launch and accepts a fresh decision. See agent_review/agent_review.py:4226.
- **R1-F7** — `fixed` — commits: `020db33e09`
  A runtime hold at receipt creation makes an otherwise successful run inconclusive. The same reviewed commit can retry after verified release. The nonzero control remains a known failure even after a later green run. See agent_review/agent_review.py:6762.
- **R1-F8** — `fixed` — commits: `020db33e09`
  Standalone verify converts policy stops into structured usage refusals. Changing and deleting the declared producer each result in no launch marker or receipt. See agent_review/agent_review.py:12184.
- **R1-F9** — `fixed` — commits: `020db33e09`
  Direct admission retains a new finding binding but excludes the reused requirement from fresh verdict origins. A saved third-round context accepts the existing finding and refuses a new blocker claiming this old requirement. See agent_review/agent_review.py:11778.
- **R1-F10** — `fixed` — commits: `020db33e09`
  The tracked evidence record includes test-by-test package results, seven separate Windows comparisons plus a control, authenticated job links, runner counts and the independent Windows aggregate result on 89cc4a1f. The correction has its own pinned unit receipt and fresh hosted checks. See planning/PR46-VALIDATION.md.

**Validation (developer-reported):**

| Command | Required | Result | Duration | Scope and limits |
|---|---|---|---|---|
| python agent_review/run_tests.py | yes | pass | 561.3 s | Pinned Windows unit gate on this commit. 834 tests, 8 skipped, 139 batches. Worktree unchanged and receipt log SHA-256 verified as 1e421cd4eaadd9e7fd6bfac68ee11ed59c2479354e948e10af6720b0f790b0ca. Includes productive R16, invocation 31, hard caps and six reviews with one full gate. |
| python -B ../PR46-R2/original/run_repros.py | yes | pass | 93.990 s | Original unmodified package on Windows. All 13 passed. The tracked validation record also shows results for 5760023b and 89cc4a1f. |
| python -B ../PR46-R2/run_repros.py | yes | pass | 142.681 s | Unmodified R2 package on Windows. 15 passed, one POSIX-only case skipped. The equivalent case ran on hosted Ubuntu. |
| Focused independent regressions and controls | no | pass | 34.384 s | 17 passed in a local checkout. Running just the 15 new tests against the prior implementation gave 13 failures, one error and one passing control in 38.200 s. The control preserved a genuine nonzero failure. |
| Hosted Ubuntu unit | no | pass | 191.991 s | 834 tests with 51 skips, 139 batches. https://github.com/howardreith/development-process/actions/runs/50857456167/job/156970070857 |
| Hosted Windows unit and independent manifest comparison | no | pass | 696.127 s (longest parallel group) | Verified 834 distinct tests across 3 shards on 020db33e096a45eb935dd185b53798e024ca4a03 (7 skipped). https://github.com/howardreith/development-process/actions/runs/50857456167/job/156978061545 . All workers succeeded. 278 tests, 3 skips, 670.174 s at https://github.com/howardreith/development-process/actions/runs/50857456167/job/156970071138 . 278 tests, 1 skips, 696.127 s at https://github.com/howardreith/development-process/actions/runs/50857456167/job/156970070997 . 278 tests, 3 skips, 617.073 s at https://github.com/howardreith/development-process/actions/runs/50857456167/job/156970070692 |
| python agent_review/test_live_smoke.py --gate | no | fail | 7.1 s | Prior supplemental probe on 89cc4a1f only. Supplemental calculator fixture stopped on the Claude weekly rate limit. No fixture tool calls and no reviewer turn. The CLI recorded rate_limit, zero token usage and no permission denials. No further Claude-dependent probes while quota is exhausted. |

_Model-generated developer response (Codex), posted by the agent-review controller through the owner's GitHub account; not a human review._
