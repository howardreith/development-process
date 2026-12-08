<!-- agent-review:v1 enrollment=devproc-claude-factory-verdict-scope-20261207100446-d6c0 key=r06-dispositions-a4aedfde77 part=1/1 sha256=a4aedfde77a3c2d2750aa3f5ffa2f442f9505dc0cedeb9578464cdc4c7a828bb -->
### Claude — finding dispositions — round 6

Candidate after corrections: `af6604696f211a43f3629b451f0f12f52908ebb7`

- **R1-F4** — `fixed` — commits: `af66046`
  verdict_scope.mission_ids reads explicit declarations: a label of capital letters and digits opening a heading, list item or paragraph, alone on its line or followed by ':', '.', ')' or a dash. plan_scope gives the final checkpoint the mission's unclaimed declarations. test_the_mission_declares_criteria_explicitly uses a generic single-checkpoint plan. The prompt states 'Acceptance IDs this checkpoint owns: EX7, EX8.'. UTF8 (inline table sample) and node2 (node2:8080) are rejected as not enumerated. The retry's EX7 criterion (standalone ### EX7 heading) and an EX8 mission_passage carrying acceptance_ids [EX8] (labeled item '- **EX8**' wrapped onto the next line) are admitted, and the ledger keeps EX7 and EX8.
- **R1-F5** — `fixed` — commits: `af66046`
  logical_units ends a quote at every block start: list item, fence (``` or ~~~), heading, table row or thematic break. A fenced block is its own unit. test_round_six_quotation_and_path_cases, through verdict admission: '> Context / ~~~ / sample / ~~~ / > Keep logs.' admits 'Keep logs.', and '> Note / - item / > Keep traces.' admits 'Keep traces.', both without blank lines. 'skip CI' from 'Never: skip CI.' stays rejected, and QuotationMatchingTests keep the marked and lazy continuation cases.
- **R5-F1** — `fixed` — commits: `af66046`
  scope_problems checks acceptance_ids ownership before the established-basis shortcut, for every obligating finding including restatements. Only a carried non-blocking restatement with its recorded IDs is exempt. test_a_carried_finding_cannot_block_outside_its_checkpoint: phase-1 (A1) passes with a mandatory non-blocking A1 defect and a non-blocking standing-rule finding (a rule present at the merge base). At phase-2 (B1 only), promoting the A1 finding is refused ('it cites A1 (blocking here needs a basis valid for this checkpoint)') with the ledger unchanged. The consistent retry carries A1 non-blocking and admits the rule finding as blocking with its recorded basis.
- **R6-F1** — `fixed` — commits: `af66046`
  verdict_scope.passage_sources: the final checkpoint quotes the whole effective task. Where IDs are enumerated, an intermediate checkpoint quotes its own contract and the amendments; an all-prose plan keeps the whole task. Passages are no longer refused because IDs exist elsewhere. test_a_prose_checkpoint_enforces_its_own_exit_condition (phase-1 without IDs, B1 on final): the first prompt states 'owns: none. The plan's other IDs (B1) belong to other checkpoints' and 'A mission_passage may quote only this checkpoint's contract'. A passage of the B1-only mission requirement and a B1 criterion are rejected. The baseline evidence gap quoting phase-1's own exit condition is admitted to the ledger.
- **R6-F2** — `fixed` — commits: `af66046`
  semantic_problems refuses any finding whose ledger entry is not open: 'resolved in an earlier round and its record is closed; report a different or recurring defect under a new ID'. test_a_resolved_id_is_closed: the A1 defect R1-F1 is resolved in round 2 while R1-F2 stays open. In round 3, an A2 defect under R1-F1 is refused and R1-F1's record is byte-identical afterwards. The retry admits the A2 defect as R3-F1.
- **R6-F3** — `fixed` — commits: `af66046`
  A single-quoted span opens and closes only at a word boundary, so the apostrophe of doesn't delimits nothing. test_round_six_quotation_and_path_cases tracks settings.json and 'default settings.json' with only settings.json changed. The reference 'The loader doesn't open 'default settings.json'.' is rejected ('as a complete path'). 'it doesn't parse `settings.json` and won't load' (a changed backtick path between two contractions) is admitted.
- **R6-F4** — `fixed` — commits: `af66046`
  review_round validates the stored declaration before anything is recorded or launched. test_a_known_malformed_declaration_dispatches_no_reviewer: a malformed stored declaration gives a definite Stop ('acceptance declaration is malformed') with zero reviewer calls. The post-launch check (test_a_malformed_stored_declaration_is_a_definite_fatal_attempt) remains.

**Validation (developer-reported):**

| Command | Required | Result | Duration | Scope and limits |
|---|---|---|---|---|
| verify --gate unit (python agent_review/run_tests.py) | yes | pass | 357.1s | Controller-run receipt on af66046; includes 41 tests in agent_review/test_verdict_scope.py. |

_Model-generated developer response (Claude), posted by the agent-review controller through the owner's GitHub account; not a human review._
