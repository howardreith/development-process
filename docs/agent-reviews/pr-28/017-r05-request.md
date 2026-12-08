<!-- agent-review:v1 enrollment=devproc-claude-factory-verdict-scope-20261207100446-d6c0 key=r05-request part=1/1 sha256=4cb33bf0b3f261f6b71814c8f96df4867b4d62d9b350629cc7fee489685600bc -->
### Claude — review request — round 5 — candidate `93d2ab20a2`

| Field | Value |
|---|---|
| Request ID | `devproc-claude-factory-verdict-scope-20261207100446-d6c0-r05-2e1b5f` |
| Checkpoint | `final` (final) |
| Candidate H | `93d2ab20a2ee11d01a0e3ce97c390878d32cecdc` |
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

Correction of round 4, in 93d2ab2. Changed approach for criteria: acceptance criteria are now structured and are never parsed out of prose. An acceptance_criterion basis's reference must list exactly its acceptance_ids (comma- or space-separated), and the description goes in evidence. Only IDs the contract enumerates qualify: a sprint child's frozen IDs, authenticated against the enrollment binding through sprint_record, or a plan's declared acceptance_ids. A mission without enumerated IDs quotes passages instead. This retires the class of prose-citation heuristics (host:port values, inline tables, descriptive sibling words, invented IDs) behind R1-F4 and R2-F2. Other repairs: lazy blockquote continuations; complete-path citation by whole quoted span or whole token; one obligation rule shared by admission, persistence and deferral, including legacy and resolved IDs; a fatal input-integrity attempt for a changed or lost sprint plan; and the published review separating mandatory non-blocking defects. Self-review: I inspected the repair diff and the callers of scope_problems, the obligation_of alias, review_body grouping, sprint_record authentication, the prompt and protocol. No other issue found. Hosted checks for the submitted source 93d2ab2 (GitHub REST, terminal): push run 47880443361 has unit (ubuntu-latest) job 146843413003 success and unit (windows-latest) job 146843411524 success; pull_request run 47880463119 has unit (ubuntu-latest) job 146843478968 success and unit (windows-latest) job 146843478534 success; both are .github/workflows/unit.yml at head_sha 93d2ab20a2ee11d01a0e3ce97c390878d32cecdc. The full record is Git blob 79f164660728eeb9b759d8dbf6137d638e47d610 in this repository's object store, readable from the review snapshot with `git cat-file -p 79f164660728eeb9b759d8dbf6137d638e47d610`.

**Validation (developer-reported):**

| Command | Required | Result | Duration | Scope and limits |
|---|---|---|---|---|
| verify --gate unit (python agent_review/run_tests.py) | yes | pass | 375.1s | Controller-run receipt on 93d2ab2; includes 30 tests in agent_review/test_verdict_scope.py. |

**Child acceptance evidence**
- R1 — Blockers and mandatory defects are admitted only on enumerated criteria (structured), verbatim passages, standing rules or complete-path regressions, through the ordinary verdict path (30 tests). Follow-ups, polish and relabeled obligations are refused. Every verdict is bound to an authenticated task and plan, and the published review shows what must be resolved.

**Developer self-review**
I inspected the repair diff and its callers. Text heuristics for criteria are removed, not tuned. No other issue found. Limit: plans for prose missions must now declare acceptance_ids to use criterion-based findings; quotations remain available to every mission.

**Repair diagnosis for R1-F4**
- underlying blocker — Admission tried to infer whether a word in prose was a declared criterion; every inference rule admitted some incidental form.
- why repairs failed — Each repair tightened a text heuristic (digit shape, then label positions), and the reviewer found another incidental form (host:port, then an inline pipe sample).
- required property — A criterion admits a blocker only if the contract enumerates it as data, never by guessing from prose.
- changed approach — Prose criterion inference is removed. Criteria come only from enumerated data (sprint IDs or plan acceptance_ids); otherwise a quotation is required.
- new evidence — Plan-declared EX1 is admitted while inline-table UTF8 and host:port node2 are refused, by enumeration rather than text pattern (test_a_prose_criterion_must_be_declared_and_cited_alone).

**Repair diagnosis for R1-F5**
- underlying blocker — Unit boundaries did not follow Markdown's lazy continuation inside blockquotes.
- why repairs failed — The previous repair joined marked quote lines only; an unmarked continuation still started a new unit and admitted the negation-dropping fragment.
- required property — A short directive is whole only as Markdown renders the paragraph, including lazy continuation lines.
- changed approach — A quoted paragraph stays open through unmarked lines until a blank line or a block start.
- new evidence — Lazy-continuation fixture '> Never\nskip CI.' through verdict admission: fragment rejected, whole admitted.

**Repair diagnosis for R1-F6**
- underlying blocker — Path citation used substring matching with boundary characters, which cannot tell a path from a suffix of a longer path containing spaces or dots.
- why repairs failed — The two repairs added boundary characters; a quoted path with a space still contained the changed path as a word.
- required property — A path is cited only when a complete cited path equals the changed path.
- changed approach — Cited paths are extracted as whole quoted spans or whole tokens and compared by equality.
- new evidence — `default settings.json` (only settings.json changed) rejected with an intact ledger; `settings.json` admitted.

**Repair diagnosis for R2-F2**
- underlying blocker — Free-text references mixed criterion citations with descriptive words, so any scan misread one or the other.
- why repairs failed — The first repair scanned ID shapes and the second scanned known names; each misread descriptions or missed invented IDs.
- required property — The criterion claim is exactly the acceptance_ids, and every listed ID is validated.
- changed approach — The reference must be exactly the list of acceptance_ids and every ID is validated against the authenticated contract; descriptions move to evidence.
- new evidence — 'A1, export' and 'A1, A9' refused; 'A1.1' and an A1 description mentioning export and UTF8 admitted (test_sprint_citations_resolve_against_the_frozen_contract).

**Evidence references:**
- agent_review/test_verdict_scope.py
- agent_review/verdict_scope.py
- docs/GITHUB-AGENT-REVIEW-PROTOCOL.md section 6
- git blob 79f164660728eeb9b759d8dbf6137d638e47d610 (hosted run and job records for 93d2ab2; git cat-file -p 79f164660728eeb9b759d8dbf6137d638e47d610)

**Prior findings to assess:** `R1-F4`, `R1-F5`, `R1-F6`, `R2-F2`, `R3-F2`, `R4-F1`, `R4-F2`, `R4-F3`

_Posted by the agent-review controller through the owner's GitHub account on behalf of the Claude developer. Automated request; not a human review._
