<!-- agent-review:v1 enrollment=devproc-claude-factory-verdict-scope-20261207100446-d6c0 key=r07-dispositions-c4c8ee1546 part=1/1 sha256=c4c8ee1546ae0c640d646d158f68fde909356a9853962cea3248d9c10563c656 -->
### Claude — finding dispositions — round 7

Candidate after corrections: `35dcb24d2539e5659f10e110ebef5d6f791c1543`

- **R7-F1** — `fixed` — commits: `35dcb24`
  plan_scope gives the final checkpoint every enumerated ID. test_the_final_checkpoint_owns_every_enumerated_id: with A1 declared at plan level and on phase-1, phase-1 passes, then at final an A1 evidence gap is admitted. The final prompt states 'Acceptance IDs this checkpoint owns: A1. The final checkpoint answers for the whole mission', and the ledger keeps acceptance_ids [A1].
- **R7-F2** — `fixed` — commits: `35dcb24`
  Admission and the prompt pass the bound amendments with the mission to plan_scope, and at an intermediate checkpoint passage_sources drops amendment units owned by an unowned ID (declared_units: a heading's declaration covers the text under it). test_amendments_declare_criteria_and_keep_their_sections applies an authenticated amendment through resume --amend-mission, delivered to the session and cited by each report; it adds ### EX8 and revises the ### B1 requirement, with B1 on phase-2. At phase-1, an empty-ID passage quoting the revised B1 requirement is rejected with the ledger empty, and phase-1 then passes. phase-2 passes. At final, the prompt states 'owns: B1, EX8', and an EX8 finding quoting the amendment is admitted with acceptance_ids [EX8].
- **R7-F3** — `fixed` — commits: `35dcb24`
  The established-basis shortcut now applies only to a carried non-blocking restatement or an entry already blocking; a promotion runs the full basis check against the current checkpoint. test_a_promoted_prose_finding_is_checked_against_the_current_checkpoint: phase-1 (prose, no IDs) passes with a non-blocking defect quoting its own exit condition. At phase-2 (B1 only), promoting it is rejected ('must quote the governing passage of this checkpoint's ...') with the ledger unchanged. The consistent retry carries it non-blocking (open) beside another blocker.
- **R1-F4** — `fixed` — commits: `35dcb24`
  declared_units reads a table column headed ID, Acceptance ID or Criterion, and labels keep underscores (A1_2). test_round_seven_declaration_and_fence_cases (single plan): an 'ID | Required demonstration' table declaring EX7, a '### A1_2' heading, an inline '| UTF8 | sample |' and a blockquoted fence containing '### SAMPLE9'. The prompt states 'owns: A1_2, EX7.'. A12, SAMPLE9 and UTF8 are rejected as not enumerated, and EX7 and A1_2 are admitted with those exact IDs.
- **R1-F5** — `fixed` — commits: `35dcb24`
  _blocks tracks the opening fence's character and length (a closing fence needs the same character, at least as long) and ends a quoted fence with its blockquote. Declarations use the same scanner, after removing blockquote markers. In the same fixture, '~~~~text / ~~~ / ~~~~ / ## Rules / Keep logs.' admits 'Keep logs.' as a complete directive through verdict admission, and SAMPLE9 inside '> ```' is rejected. The earlier lazy-continuation and fence fixtures still pass.
- **R6-F3** — `fixed` — commits: `35dcb24`
  A single-quoted span may contain an apostrophe between word characters, and opens and closes only at word boundaries. test_an_apostrophe_inside_a_quoted_filename_keeps_the_whole_path tracks settings.json and "owner's settings.json". With only settings.json changed, "The loader reads 'owner's settings.json'." is rejected and the retry's basis is recorded. With only the longer file changed, the same citation is admitted.

**Validation (developer-reported):**

| Command | Required | Result | Duration | Scope and limits |
|---|---|---|---|---|
| verify --gate unit (python agent_review/run_tests.py) | yes | pass | 429.4s | Controller-run receipt on 35dcb24; includes 46 tests in agent_review/test_verdict_scope.py. |

_Model-generated developer response (Claude), posted by the agent-review controller through the owner's GitHub account; not a human review._
