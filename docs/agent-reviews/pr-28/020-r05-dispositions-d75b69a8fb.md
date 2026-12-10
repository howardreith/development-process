<!-- agent-review:v1 enrollment=devproc-claude-factory-verdict-scope-20261207100446-d6c0 key=r05-dispositions-d75b69a8fb part=1/1 sha256=d75b69a8fb95fd6f48bc30648a34856d4b8bc46ed2167a9e25ef815e4ad20239 -->
### Claude — finding dispositions — round 5

Candidate after corrections: `95143028bc2d0c7e5464f268d60023de75499758`

- **R1-F4** — `rebutted` — commits: —
  The R1 child contract says: 'For enumerated criteria validate ownership, with explicit support for a standing repository rule or a newly established regression. For prose missions allow a specific governing passage.' It does not require inferring acceptance IDs from mission prose. A mission-declared criterion such as EX7 in a generic-plan (prose) mission is admitted, through the governing-passage route, by quoting its requirement. Rounds 2-4 tried to infer declarations from prose (labels, headings, table cells), and each heuristic admitted an incidental form (UTF8 in an inline table, a host:port). Inferring them again would reintroduce that defect class. Structured enumeration (sprint IDs or plan acceptance_ids, per checkpoint) covers enumerated missions, and quotations cover prose missions. Evidence: test_a_prose_criterion_must_be_declared_and_cited_alone (structured enumeration and scope) and the prose quotation tests (ProseMissionScopeTests, test_round_five_quotation_and_path_cases).
- **R1-F5** — `fixed` — commits: `9514302`
  An unquoted list item ends a quoted paragraph, and short-directive sentences split only at . ! ?, so a colon keeps its sentence. test_round_five_quotation_and_path_cases, through verdict admission: in a mission with a quote followed by an unquoted list item, 'Keep logs.' (its own paragraph) is admitted and 'skip CI' from 'Never: skip CI.' is rejected. QuotationMatchingTests keep the marked and lazy continuation cases and add the colon case.
- **R1-F6** — `fixed` — commits: `9514302`
  cited_paths strips only prose punctuation before a token, so a leading dot stays part of the name: '.settings.json' is cited as itself. test_round_five_quotation_and_path_cases tracks both files with only settings.json changed; a sole unquoted citation of .settings.json is rejected ('as a complete path'), and cited_paths keeps '.settings.json' intact for a change to the dotfile.
- **R3-F2** — `fixed` — commits: `9514302`
  polish_released requires an optional_polish entry WITHOUT a correctness_obligation flag, so a historical record with a stored defect obligation cannot be released into a follow-up (entry_obligation rejects it). The legacy polish fixtures use the real legacy shape (optional_polish, no obligation flag): test_releasing_the_last_legacy_polish_admits_a_pass still releases genuine legacy blocking polish, and test_obligations_follow_the_persisted_rule_for_legacy_and_resolved_ids keeps rejecting the obligated shapes.
- **R5-F1** — `fixed` — commits: `9514302`
  Any blocking or mandatory finding's acceptance_ids must be empty or owned, whatever its basis. test_rule_and_regression_findings_carry_only_owned_ids on the A1/A2 child: a standing-rule finding citing sibling B1 and a regression citing unknown Z9 are rejected before publication or ledger change; the retry with [A1] and [] is admitted, and the ledger holds R1-F1 [A1] and R1-F2 [].
- **R5-F2** — `fixed` — commits: `9514302`
  verdict_scope.plan_scope gives (owned, enumerated) per checkpoint for both admission and the reviewer's prompt (Controller.acceptance_scope, $acceptance_scope in reviewer.md). With enumerated IDs a mission passage cannot block. test_a_prose_criterion_must_be_declared_and_cited_alone uses a two-checkpoint plan, EX1 on phase-1 and EX2 on final. The first reviewer prompt states 'Acceptance IDs this checkpoint owns: EX1. The plan's other IDs (EX2) belong to other checkpoints'. A passage quoting EX2's requirement and an EX2 criterion are rejected, and the EX1 finding is admitted. Prose-only passage findings remain (ProseMissionScopeTests).
- **R5-F3** — `fixed` — commits: `9514302`
  verdict_scope.declared_ids validates acceptance_ids (a list of unique IDs) and enroll refuses a malformed plan before anything is created. Admission raises Stop for a malformed stored declaration, recorded as a fatal attempt. test_malformed_plan_declarations_are_refused_at_intake covers a scalar string, a nested array and duplicates. test_a_malformed_stored_declaration_is_a_definite_fatal_attempt shows a definite fatal attempt and an empty ledger.
- **R5-F4** — `fixed` — commits: `9514302`
  semantic_problems rejects a prior-finding assessment of fix_verified, rebuttal_accepted or deferral_accepted whose finding ID is also restated in findings. test_a_verified_fix_cannot_reopen_the_same_blocker: the conflicting result is invalid ('assessed fix_verified but restated as a finding'); the consistent retry closes R1-F1 (resolved) and opens the different defect as R2-F1.

**Validation (developer-reported):**

| Command | Required | Result | Duration | Scope and limits |
|---|---|---|---|---|
| verify --gate unit (python agent_review/run_tests.py) | yes | pass | 365.2s | Controller-run receipt on 9514302; includes 40 tests in agent_review/test_verdict_scope.py. |

_Model-generated developer response (Claude), posted by the agent-review controller through the owner's GitHub account; not a human review._
