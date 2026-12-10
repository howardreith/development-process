<!-- agent-review:v1 enrollment=devproc-claude-factory-verdict-scope-20261207100446-d6c0 key=r08-dispositions-350b56fd1f part=1/1 sha256=350b56fd1f32d72116b1ca966873a9538850dcb3435633a21ff438c3faa0dc79 -->
### Claude — finding dispositions — round 8

Candidate after corrections: `7fc4fae123cf6639c5298dc59f7f9bc2b469613e`

- **R7-F2** — `fixed` — commits: `7fc4fae`
  Controller.amendment_messages splits the bound document by each recorded revision's message_bytes and message_sha256 after its BEGIN line, never by searching for markers. plan_scope, passage_sources and the prompt read each message separately. test_each_amendment_message_is_read_on_its_own applies three amendments through resume --amend-mission. Amendment 1 is 'B1: Exports must resume after interruption.' (first line); amendment 2 ends with '### B1' and its requirement; amendment 3 is a general instruction. At the A1 checkpoint both B1 requirements are rejected, and amendment 3's 'Keep the receipt after copying it.' is admitted. test_a_first_line_amendment_declaration_is_owned_at_final: a first-line 'EX8: ...' amendment is owned at final (prompt 'owns: EX8.'), and the ledger keeps [EX8].
- **R8-F1** — `fixed` — commits: `7fc4fae`
  passage_sources emits each run of consecutive remaining units as its own source, and a removed section ends the run. test_filtering_never_joins_text_around_a_removed_section: with the amendment 'Do not: / - B1: overwrite the receipt. / Delete temporary files after copying them.' at the A1 checkpoint (B1 later), the invented 'Do not: Delete temporary files after copying them.' is rejected with the ledger empty. The owner's actual sentence is then admitted.
- **R8-F2** — `fixed` — commits: `7fc4fae`
  _label also accepts exactly an ID the plan declares (any spelling the plan validation allows), followed by the same separators, and table cells likewise. test_a_plan_declared_id_owns_its_amendment_section: export-v2 is assigned to phase-2 and the amendment is headed '### export-v2'. A passage from it is rejected at phase-1, which then passes. At phase-2 the prompt states 'owns: export-v2.', and the same passage carrying [export-v2] is admitted.
- **R1-F4** — `fixed` — commits: `7fc4fae`
  _blocks recognizes a GFM table as a header row plus a delimiter row with as many cells (outer pipes optional), and table_cells splits only at unescaped pipes. Each table's header row sets its own ID column, and a blank line ends a table. test_round_eight_table_and_fence_cases runs both orders of an ID table (EX7) and an Encoding table (UTF8), plus a pipe-less table with an escaped pipe before its ID column (EX9). The prompt lists 'owns: EX7, EX9.', the UTF8 blocker is rejected, and the ledger keeps [EX7] and [EX9].
- **R1-F5** — `fixed` — commits: `7fc4fae`
  Inside a fence the closing check and the content use the fence's own container: unquoted fences see the raw line, so '> ~~~' is content. In the same test, the mission '~~~text / > ~~~ / ### SAMPLE9 / ~~~ / ## Rules / Keep logs.' rejects a SAMPLE9 criterion and admits 'Keep logs.' through the ordinary verdict path.

**Validation (developer-reported):**

| Command | Required | Result | Duration | Scope and limits |
|---|---|---|---|---|
| verify --gate unit (python agent_review/run_tests.py) | yes | pass | 386.5s | Controller-run receipt on 7fc4fae; includes 51 tests in agent_review/test_verdict_scope.py. |

_Model-generated developer response (Claude), posted by the agent-review controller through the owner's GitHub account; not a human review._
