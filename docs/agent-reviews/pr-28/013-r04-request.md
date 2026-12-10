<!-- agent-review:v1 enrollment=devproc-claude-factory-verdict-scope-20261207100446-d6c0 key=r04-request part=1/1 sha256=8d8b473614b964b9def297d1c1b8a8f3f79ef5247ca786546ffa662ea27b7f6a -->
### Claude — review request — round 4 — candidate `30aa56ddd1`

| Field | Value |
|---|---|
| Request ID | `devproc-claude-factory-verdict-scope-20261207100446-d6c0-r04-a7e9aa` |
| Checkpoint | `final` (final) |
| Candidate H | `30aa56ddd1e273b4179439c8b0e9604fe3b191e5` |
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

Correction of round 3, in 30aa56d. It covers the six rejected fixes and the three new findings, each through the ordinary verdict path with real temporary Git and filesystem state, checking the persisted ledger after rejection or acceptance. Self-review: the repair diff, correction_base (shared by review_scope and admission), known_ids from the frozen sprint plan, the token and path boundary rule, logical units, structural criterion labels, the obligation-restatement rule, the reviewer's mission copy and tracked_path normalization. Correction made during self-review: criterion-label matching failed on CRLF task files; sources are normalized to LF. Limits: alphabetic sprint IDs that are also ordinary words (a sibling's 'export') are still recognized as citations wherever they appear, which is conservative toward rejection; the sharing-violation test runs on Windows only.

**Validation (developer-reported):**

| Command | Required | Result | Duration | Scope and limits |
|---|---|---|---|---|
| verify --gate unit (python agent_review/run_tests.py) | yes | pass | 344.4s | Controller-run receipt on 30aa56d; includes 27 tests in agent_review/test_verdict_scope.py. |

**Child acceptance evidence**
- R1 — Blockers and correctness obligations are admitted only on checkable scope, through the ordinary verdict path (27 tests in test_verdict_scope.py). Citations resolve against the frozen contract or structural criterion declarations. Quotations use logical units. Regressions are attributed by complete path on the eligible comparison. Obligations cannot be relabeled away, and every verdict is bound to the authenticated task the reviewer actually received.

**Developer self-review**
I inspected the repair diff and the callers of every changed function. One defect was found and fixed during self-review: CRLF task files defeated the criterion-label anchors. No other issues found.

**Repair diagnosis for R1-F4**
- underlying blocker — Prose criterion recognition matched an ID anywhere it was followed by a colon, so incidental values such as host:port counted as declarations.
- why repairs failed — Both earlier repairs widened or narrowed the ID shape (digit requirement, label regex) instead of using where the ID appears in the document's structure.
- required property — An ID counts as a criterion only where the task structurally declares it: at the start of a line, list item or heading followed by a delimiter and text, as a heading of its own, or as a table cell.
- changed approach — Removed the anywhere-colon alternative and anchored every alternative to a line or cell structure. Added heading-only IDs and CRLF normalization.
- new evidence — test_round_three_quotation_criterion_and_path_cases: node2 from 'node2:8080' rejected; '### EX7' heading ID admitted with its quotation (real verdict path, persisted ledger).

**Repair diagnosis for R1-F5**
- underlying blocker — Directive units were built per physical line and then per soft-wrapped paragraph, but quoted lines each started a new unit.
- why repairs failed — The first repair used physical lines; the second joined plain paragraphs but still treated every '>' line as a unit boundary, so a quoted directive could lose its negation.
- required property — A short directive is complete only as a whole logical unit: a joined paragraph, a joined quoted paragraph, or a heading or table row of its own.
- changed approach — logical_units now strips quote markers and joins consecutive quoted lines; headings and table rows close and form their own units; list items start units.
- new evidence — Same test: '> Never
> skip CI.' admits 'Never skip CI.' and rejects 'skip CI'; a directive directly under '## Rules' is admitted.

**Repair diagnosis for R1-F6**
- underlying blocker — The path boundary allowed a following '.', so a changed path matched as a prefix of a longer dotted filename.
- why repairs failed — The first repair used substring containment, the second only blocked path characters before the name and '/' after it.
- required property — A path is cited only as a complete name: no path character before it, and no path character or '.'-plus-alphanumeric after it.
- changed approach — One boundary rule, shared by path and ID citations, rejects a following '.' plus a letter or digit, while sentence punctuation still ends a citation.
- new evidence — Same test: with only settings.json changed, a regression citing settings.json.example is rejected and one citing settings.json admitted.

**Repair diagnosis for R1-F7**
- underlying blocker — The reviewer received a plain file copy of the mission made at input preparation, which admission never checked against the enrolled digest.
- why repairs failed — Both repairs authenticated what admission read (first only for blocking verdicts, then for all), not what the reviewer was given.
- required property — The reviewer is given exactly the enrolled mission bytes, and admission judges against the same authenticated task.
- changed approach — Input preparation reads the snapshot, verifies its digest, writes those bytes to the reviewer's copy and re-checks the copy's digest, stopping otherwise. The admission check is kept.
- new evidence — test_a_transient_task_change_never_reaches_the_reviewer (stop before launch, 0 reviewer calls, ledger empty) and the real Windows sharing-violation test for admission.

**Evidence references:**
- agent_review/test_verdict_scope.py (RoundTwoScopeTests)
- agent_review/verdict_scope.py
- docs/GITHUB-AGENT-REVIEW-PROTOCOL.md section 6

**Prior findings to assess:** `R1-F4`, `R1-F5`, `R1-F6`, `R1-F7`, `R2-F2`, `R2-F4`, `R3-F1`, `R3-F2`, `R3-F3`

_Posted by the agent-review controller through the owner's GitHub account on behalf of the Claude developer. Automated request; not a human review._
