<!-- agent-review:v1 enrollment=devproc-claude-factory-verdict-scope-20261207100446-d6c0 key=r04-dispositions-27df7725b2 part=1/1 sha256=27df7725b21ee097ec069b1163f2ed9248b821f269f056b2a9b389c1cc089c8d -->
### Claude — finding dispositions — round 4

Candidate after corrections: `93d2ab20a2ee11d01a0e3ce97c390878d32cecdc`

- **R1-F4** — `fixed` — commits: `93d2ab2`
  Prose declarations are no longer inferred, so an inline pipe sample or host:port can never become a criterion. test_a_prose_criterion_must_be_declared_and_cited_alone: with a plan declaring acceptance_ids [EX1] and a mission containing '| UTF8 | sample |' and node2:8080, 'EX1, EX2' is rejected ('it lists EX1, EX2'), UTF8 is rejected ('the contract does not enumerate: UTF8'), and EX1 plus a quotation of its requirement are admitted. test_round_three_quotation_criterion_and_path_cases: with no declared IDs, node2 is rejected ('this contract enumerates no acceptance IDs').
- **R1-F5** — `fixed` — commits: `93d2ab2`
  logical_units keeps a quoted paragraph open through marked and unmarked (lazy) continuation lines until a blank line or a block, as Markdown does. Through verdict admission, '> Never\nskip CI.' rejects 'skip CI' and admits 'Never skip CI.', and 'Keep logs.' under '## Rules' is admitted (test_round_three_quotation_criterion_and_path_cases). QuotationMatchingTests check both the marked and the lazy variants.
- **R1-F6** — `fixed` — commits: `93d2ab2`
  cited_paths takes each quoted span whole and each remaining whitespace token without surrounding punctuation; a changed path must equal one of them. Only settings.json changed, while default settings.json and settings.json.example are tracked: a sole finding citing `default settings.json` is rejected through 3 attempts ('as a complete path') with an empty ledger; settings.json.example is rejected; `settings.json` is admitted.
- **R2-F2** — `fixed` — commits: `93d2ab2`
  Criterion references are structured lists checked against the frozen contract. test_sprint_citations_resolve_against_the_frozen_contract (A1 and A1.1 owned, export assigned to the sibling): 'A1, export' is rejected ('does not own (export)'), 'A1, A9' is rejected ('the contract does not enumerate: A9'), A1.1 is admitted, and A1 with the description "A1's export command omits the UTF8 header" in evidence is admitted. The ledger holds R1-F1 [A1.1] and R1-F2 [A1]. test_the_childs_frozen_ids_are_the_authority covers alphabetic and digit-led IDs, an invented ID and a sibling ID.
- **R3-F2** — `fixed` — commits: `93d2ab2`
  verdict_scope.entry_obligation is the one rule (blocks, obligation flag, or a defect recorded without a follow-up basis), aliased as obligation_of for persistence and deferral. Any ledger ID that is or was an obligation, open or resolved, cannot be restated or reused as a follow-up. test_obligations_follow_the_persisted_rule_for_legacy_and_resolved_ids: an older open defect (no flag, no basis) restated as a follow-up is rejected; a resolved A2 defect ID reused as a follow-up is rejected; a genuine follow-up under fresh ID R2-F1 is admitted; the original records keep [A1] and [A2].
- **R4-F1** — `fixed` — commits: `93d2ab2`
  Admission takes enumerated IDs from Controller.sprint_record(), which verifies the plan digest against the enrollment binding and the child, contract and parent. A failure raises Stop, recorded as a fatal input-integrity attempt. test_a_sprint_plan_changed_or_lost_during_review_is_a_fatal_input_failure: a sibling assignment changed during the review, and separately the plan file removed, each give 'input integrity: the enrolled sprint plan cannot be authenticated', a fatal last attempt and an empty ledger.
- **R4-F2** — `fixed` — commits: `93d2ab2`
  review_body groups findings into 'Findings that block readiness', 'Must be resolved (does not block readiness; cannot be deferred)' (a non-blocking defect that is not a follow-up) and 'Follow-up (does not block readiness)'. test_the_published_review_shows_what_must_be_resolved checks the order in the simulated PR comment, and that deferring the mandatory R1-F2 is refused ('cannot be deferred'), matching the dispositions the controller accepts.
- **R4-F3** — `fixed` — commits: `93d2ab2`
  The hosted check conclusions for the submitted source 93d2ab2 are recorded in this report's summary (GitHub REST run and job records).

**Validation (developer-reported):**

| Command | Required | Result | Duration | Scope and limits |
|---|---|---|---|---|
| verify --gate unit (python agent_review/run_tests.py) | yes | pass | 375.1s | Controller-run receipt on 93d2ab2; includes 30 tests in agent_review/test_verdict_scope.py. |

_Model-generated developer response (Claude), posted by the agent-review controller through the owner's GitHub account; not a human review._
