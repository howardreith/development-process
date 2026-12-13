<!-- agent-review:v1 enrollment=devproc-claude-factory-verdict-scope-20261207100446-d6c0 key=r09-dispositions-685218c17a part=1/1 sha256=685218c17a1f528ecf439a833680fc8041a2453f6a267cfcca88e951bab01ed0 -->
### Claude — finding dispositions — round 9

Candidate after corrections: `cbc860cad3410ea7b39733c0004c3529d8c763d3`

- **R7-F2** — `fixed` — commits: `cbc860c`
  At final, and in all-prose plans, passage_sources returns each owner message as written (Controller.amendment_messages), never the framed document. test_final_sources_are_the_owner_messages_without_framing applies 'Keep logs.' through resume --amend-mission on a generic final plan. The framing-only quotation 'Cumulative record kept by the agent-review controller.' (present in AMENDMENTS_HEADER) is rejected, and the owner's complete sentence 'Keep logs.' is admitted to the ledger.
- **R1-F4** — `fixed` — commits: `cbc860c`
  _blocks checks headings, fences and other block starts before table continuation, so a heading ends a table. test_a_heading_ends_a_table uses the trigger mission (Name | ID, --- | ---, Export | EX7, ## Encoding | UTF8). The prompt lists only EX7 ('owns: EX7.'), the UTF8 finding is rejected as not enumerated, and EX7 reaches the ledger.
- **R1-F5** — `fixed` — commits: `cbc860c`
  A fence records its blockquote depth. Inside it, exactly that many markers are removed, and a closing fence must be indented at most three spaces. A deeper '> ~~~' or a four-space-indented fence is content. test_a_fence_closes_only_at_its_own_depth_and_indentation covers the quoted case ('> ~~~text / > > ~~~ / > ### SAMPLE9 / > ~~~') and the indented case ('~~~text / ␣␣␣␣~~~ / ### SAMPLE9 / ~~~'). Through the ordinary verdict path, SAMPLE9 is rejected (the prompt owns only EX1), and the following directive 'Keep logs.' is admitted.
- **R8-F2** — `fixed` — commits: `cbc860c`
  _label normalizes the first token by removing a trailing ':', '.' or ')' and matched wrapper pairs, never characters of the ID. It tries exact plan IDs first. Headings may be ATX with closing hashes removed, or setext. test_an_exact_plan_id_owns_its_section assigns A1 to phase-1 and A1_ to phase-2, and runs three headings: '### `A1_`', '### A1_ ###' and setext 'A1_ / ---'. In each, the passage under the heading is rejected at phase-1 and admitted at phase-2 carrying [A1_].
- **R9-F1** — `fixed` — commits: `cbc860c`
  Controller.amendment_messages requires the bound document to be exactly the header followed by one entry per revision in order. Each message is located by its recorded length and verified against the digest in its record and its BEGIN line; anything else is a Stop (input integrity). test_an_incomplete_revision_record_refuses_the_verdict captures two amendments and removes the first record's message_bytes (SIMULATED state damage). The review stops with 'owner amendment 1 has no complete recorded message length and digest', and the findings ledger stays empty.
- **R9-F2** — `fixed` — commits: `cbc860c`
  Filtered sources are runs of original lines (block line ranges), never parsed unit text, so fence lines and info strings stay between fragments. test_filtered_sources_are_original_text: at an enumerated intermediate checkpoint, the two-fence amendment ('~~~console / Do not: / ~~~ / ~~~text / Delete temporary files after copying them. / ~~~') rejects the invented 'Do not: Delete temporary files after copying them.' and admits the genuine sentence, which is the stored reference.
- **R9-F3** — `fixed` — commits: `cbc860c`
  _blocks ignores a leading byte-order mark, and amendment messages and the mission are decoded without one. test_a_byte_order_mark_does_not_hide_a_declaration applies 'B1: Exports must resume after interruption.' with and without a UTF-8 signature through resume --amend-mission. Ownership is identical, and the passage is rejected at A1 in both cases.

**Validation (developer-reported):**

| Command | Required | Result | Duration | Scope and limits |
|---|---|---|---|---|
| verify --gate unit (python agent_review/run_tests.py) | yes | pass | 423.2s | Controller-run receipt on cbc860c; includes 58 tests in agent_review/test_verdict_scope.py. |

_Model-generated developer response (Claude), posted by the agent-review controller through the owner's GitHub account; not a human review._
