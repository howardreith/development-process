<!-- agent-review:v1 enrollment=devproc-claude-factory-verdict-scope-20261207100446-d6c0 key=r10-dispositions-cb86a6cf5d part=1/1 sha256=cb86a6cf5d69748a56b4339eacfa423c88809afaa115bd681db7e123c82add01 -->
### Claude — finding dispositions — round 10

Candidate after corrections: `85f6e36a63dd80832a6d33ad2b78a508abb16b32`

- **R1-F4** — `rebutted` — commits: `85f6e36`
  Owner amendment revision 1 withdraws this requirement. Its text says 'Mission and amendment prose does not declare acceptance IDs in any Markdown form (heading, list item, paragraph label or table)' and 'This withdraws the requirements behind findings R1-F4, R1-F5, R8-F2, R10-F1 and R10-F2 as stated: prose declarations, ID columns, label normalization and Markdown section ownership.' Under the amended task, no table column declares an ID, so the reported pipe-bearing list item cannot inherit one. The remaining behavior is sound: test_prose_declares_no_acceptance_ids shows a heading (EX7), a table ID column (EX9) and a labeled amendment line (EX8) declaring nothing. Criteria citing them are rejected ('this contract enumerates no acceptance IDs'), and their requirements are admitted as quotations with empty acceptance_ids.
- **R1-F5** — `rebutted` — commits: `85f6e36`
  Owner amendment revision 1 withdraws this requirement: 'A gap in how it recognizes Markdown units, such as fences inside list items or one-line code spans, is a follow-up, not a blocker for R1', and it names R1-F5. The finding's consequences were an example ID becoming owned and a heading consumed into a fence. The first no longer exists because prose declares no IDs. The second (fence recognition inside list containers) is the follow-up the amendment names. The quoted-depth and indented fences remain covered (test_a_fence_closes_only_at_its_own_depth_and_indentation): 'Keep logs.' is admitted, and SAMPLE9 is rejected because nothing is enumerated.
- **R8-F2** — `rebutted` — commits: `85f6e36`
  Owner amendment revision 1 names R8-F2 and withdraws label normalization and Markdown section ownership. No prose label is matched against plan IDs any more, so a plan ID ending in a period cannot be misread. Plan IDs are matched only as structured data (plan_scope, the criterion basis).
- **R9-F1** — `fixed` — commits: `85f6e36`
  Controller.amendment_messages(document, revision) receives the revision bound to the review (binding_of(rnd, 'amendments')) and refuses unless the parsed entries are exactly revisions 1 through that revision. test_the_parsed_amendments_must_be_the_selected_revision applies two amendments, then restores the selected revision-2 record with revision 1's valid cumulative digest (SIMULATED state damage). After a fresh report cites the selected revision and digest, the review stops with 'it holds 1 owner message(s) but owner amendment revision 2 is selected', and the findings ledger is empty. test_an_incomplete_revision_record_refuses_the_verdict still covers a missing record field.
- **R10-F1** — `rebutted` — commits: `85f6e36`
  Owner amendment revision 1 names R10-F1: 'The controller does not interpret Markdown structure to assign prose to checkpoints. At an intermediate checkpoint of a plan that has acceptance IDs, a blocking passage must come from that checkpoint's own contract (its scope and exit conditions).' No section exists that a setext underline or indented heading could end. test_an_intermediate_checkpoint_answers_for_its_own_contract_only shows that at phase-1 (A1, with B1 later) no amendment passage, labeled or general, signed UTF-8 or not, and no mission passage can block, while phase-1's own exit condition can. At final, the same amendment passages are admitted.
- **R10-F2** — `rebutted` — commits: `85f6e36`
  Owner amendment revision 1 names R10-F2 and classifies Markdown-unit recognition gaps, including one-line code spans, as follow-ups. The finding's blocking consequence, EX7 dropping out of the prompt and its structured finding being rejected, no longer arises: a prose heading never declares EX7 under the amended task. A requirement under it is quoted as a passage, and quotation matching runs on the source text as a whole.

**Validation (developer-reported):**

| Command | Required | Result | Duration | Scope and limits |
|---|---|---|---|---|
| verify --gate unit (python agent_review/run_tests.py) | yes | pass | 407.9s | Controller-run receipt on 85f6e36; includes 50 tests in agent_review/test_verdict_scope.py. |

_Model-generated developer response (Claude), posted by the agent-review controller through the owner's GitHub account; not a human review._
