<!-- agent-review:v1 enrollment=devproc-claude-factory-verdict-scope-20261207100446-d6c0 key=r01-request part=1/1 sha256=17fbedd5ebafd8622823c7c7b8c7804450d1016522bce81da4eb5a57f014cdd7 -->
### Claude — review request — round 1 — candidate `f1ef6b2a2d`

| Field | Value |
|---|---|
| Request ID | `devproc-claude-factory-verdict-scope-20261207100446-d6c0-r01-7ebdaf` |
| Checkpoint | `final` (final) |
| Candidate H | `f1ef6b2a2d047438ea154e1ebfc59cf4625b7153` |
| Target B (`main`) | `6cac04ea426bd0e5e7f2ddfe4088a9ef810e369f` |
| Merge base M | `6cac04ea426bd0e5e7f2ddfe4088a9ef810e369f` |
| Mission | `verdict-scope` sha256 `91c402d935` |
| Workflow | `8239db9610` |
| Owner guidance | none |
| Owner amendments | none |
| Developer observed | foreground session `e4c25db8-ff3b-4bc2-bdb1-9cb4d6240fc2`: models ['claude-opus-5-5'], effort ['high'], permission modes ['auto'] (CLI-recorded transcript; the headless permission profile does not apply to a foreground session) |
| Reviewer requested | Codex `gpt-6.2-astra`, effort `max`, read-only sandbox |
| Review allowance | Shared foreground sprint `factory-progress-and-completion` |

**Scope:** The complete mission as written.

**Exit conditions:**
- Every requirement of the mission is implemented, with evidence appropriate to each claim; no requirement is weakened or silently dropped.
- Validation follows the repository's own instructions; commands, results and limits are reported honestly.
- Deviations, limitations and deferred optional items are stated explicitly, separate from required work.

**Developer summary:**

R1 (review scope). Every reviewer finding now carries a required scope_basis {kind, reference, evidence} (review-result.v1.schema.json). The new module agent_review/verdict_scope.py decides which findings may block. It is called from Controller.semantic_problems on the ordinary verdict path, so it applies to foreground, headless and sprint enrollments alike. A new blocker must rest on one of: an acceptance ID the candidate owns (a sprint child's assigned IDs; for a prose mission, an ID found in the effective task); a verbatim governing passage of the effective task (prose missions only: mission, amendments, checkpoint contract, plan notes; Markdown, case and wrapping are ignored; at least 20 characters); a verbatim standing repository rule read from the configured instruction files at the merge base M, so a rule added by the candidate cannot be cited; or a regression with a named location, including an unchanged caller. optional_polish and the follow_up kind never block. A violating result is invalid. It goes through the existing bounded attempt handling: up to max_review_attempts_per_round, and the ledger and pending findings are untouched. The controller never rewrites the reviewer's judgment. Each retry prompt now states why the previous attempt was rejected. An established open blocker restated under its stable ID keeps its history. A legacy open entry recorded as blocking optional_polish by an earlier version can only be released as a non-blocking follow-up, and relabeling a real blocker stays refused. The published review lists 'Findings that block readiness' and 'Follow-up (does not block readiness)' separately and shows each scope basis; review output to the developer includes scope_basis. Minimal changes to the reviewer prompt (step 3), protocol section 6 (rules table) and the README round lifecycle. Self-review: I inspected the full diff and the callers of semantic_problems, finish_round's ledger update and review_body. Correction made during self-review: legacy blocking polish would otherwise deadlock, since it could neither stay blocking nor be restated non-blocking (commit f1ef6b2). Limits: quotation matching is textual after normalization; the reviewer still judges relevance. The prior failure was reproduced on base 6cac04e with the same simulated scenario: a blocking optional_polish finding citing UNASSIGNED-999 was accepted as changes_required, the ledger entry was open and blocking, and develop_context was 'findings' (routed to the developer).

**Validation (developer-reported):**

| Command | Required | Result | Duration | Scope and limits |
|---|---|---|---|---|
| verify --gate unit (python agent_review/run_tests.py) | yes | pass | 371.5s | Controller-run receipt on f1ef6b2: full suite with 8 workers, including the 8 new tests in agent_review/test_verdict_scope.py (real temp Git, state, locks, receipts, simulated Codex/GitHub). |
| python -m unittest agent_review/test_verdict_scope.py | no | pass | about 2 min | Focused: sprint child A1/A2 blocking polish UNASSIGNED-999 -> invalid via the public review CLI (exit 2, 3 bounded attempts, no ledger entry, no developer repair, no readiness); retry converges to a follow-up; regression in unchanged caller.py and missing A2 observation both block; prose mission passages and rules at M; legacy polish release; quotation matching. |
| baseline reproduction on 6cac04e (scratch script r1_baseline.py) | no | pass | 20s | Shows the prior failure: decision changes_required, R1-F1 optional_polish blocking and open, develop_context findings. |

**Child acceptance evidence**
- R1 — test_verdict_scope.SprintChildScopeTests.test_blocking_polish_on_an_unassigned_id_is_an_invalid_verdict: the review CLI exits BLOCKED after 3 bounded attempts with 'optional polish cannot block readiness' and UNASSIGNED-999 named, no ledger entry, no develop_context findings, readiness substantive_review None. test_regression_in_unchanged_caller_and_missing_required_observation_block: R2-F1 regression at the unchanged caller.py and R2-F2 evidence_gap on assigned A2 are both accepted as blocking. ProseMissionScopeTests: verbatim passages and standing rules are admitted; invented passages, rules added by the candidate and unknown IDs are refused; stable IDs are preserved; legacy polish is released only as a follow-up.

**Developer self-review**
I inspected the full diff against R1 and its affected callers: semantic_problems, finish_round's ledger update (was_blocking), review_body, the review output to the developer, review_attempt's retry prompt, the schema strict copy and the existing finding() fixture. One defect was found and corrected (legacy blocking polish deadlock, f1ef6b2). No other issues were found. Validation limit: no live Codex review of the new schema was run in this child (live-smoke is a paid supplemental gate); the first real review of this PR exercises it.

**Evidence references:**
- agent_review/test_verdict_scope.py
- agent_review/verdict_scope.py
- docs/GITHUB-AGENT-REVIEW-PROTOCOL.md section 6

_Posted by the agent-review controller through the owner's GitHub account on behalf of the Claude developer. Automated request; not a human review._
