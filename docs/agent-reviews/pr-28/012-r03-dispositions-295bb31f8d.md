<!-- agent-review:v1 enrollment=devproc-claude-factory-verdict-scope-20261207100446-d6c0 key=r03-dispositions-295bb31f8d part=1/1 sha256=295bb31f8da0c313ea7a9107ba256576a551d09cf7fb48594b5c4ccc500cd26c -->
### Claude — finding dispositions — round 3

Candidate after corrections: `30aa56ddd1e273b4179439c8b0e9604fe3b191e5`

- **R1-F4** — `fixed` — commits: `30aa56d`
  is_criterion_label recognizes a declaration only by structural position: at the start of a line, list item or heading followed by a delimiter and text; a heading consisting of the ID; or a table cell. The anywhere-'ID:' alternative is gone. test_round_three_quotation_criterion_and_path_cases: 'node2' from 'Connect to node2:8080 before exporting.' is rejected ('not criteria of the effective task'), and the heading ID '### EX7' and quotations of its requirement are admitted.
- **R1-F5** — `fixed` — commits: `30aa56d`
  logical_units joins consecutive '>' lines into one quoted paragraph and makes a heading or table row a unit of its own. Same test: for '> Never\n> skip CI.', 'skip CI' is rejected and 'Never skip CI.' admitted, and 'Keep logs.' directly below '## Rules' is admitted. Shared by mission passages and standing rules.
- **R1-F6** — `fixed` — commits: `30aa56d`
  A path or ID is not cited inside a longer dotted name: the boundary also rejects a following '.' plus a letter or digit. Same test: only settings.json changed; a regression citing settings.json.example (failing on both revisions) is rejected, and one citing settings.json is admitted (ledger R1-F4).
- **R1-F7** — `fixed` — commits: `30aa56d`
  write_review_inputs gives the reviewer the verified enrolled bytes (digest checked before writing and re-checked on the written copy), instead of a copy of the file as it happens to be. test_a_transient_task_change_never_reaches_the_reviewer: the snapshot is changed before input preparation and restored afterwards; the attempt stops with 'the reviewer is not given an unverified task', 0 reviewer calls, and an empty ledger. Admission-time authentication remains (test_a_passing_verdict_is_admitted_only_against_the_authenticated_task).
- **R2-F2** — `fixed` — commits: `30aa56d`
  Enumerated citations resolve against the frozen sprint contract (known_ids: every child's acceptance IDs) with dotted-name boundaries, not ID-shaped words. test_sprint_citations_resolve_against_the_frozen_contract: child a owns A1 and A1.1, sibling b owns 'export'. 'A1, and export is affected too' is rejected ('also names export'); 'A1.1 fails' next to an assigned A1 is admitted, and 'A1: the UTF8 header is missing' is admitted.
- **R2-F4** — `fixed` — commits: `30aa56d`
  tracked_path applies posixpath.normpath and strips a leading './' before the Windows case lookup. test_a_case_variant_windows_instruction_path_finds_the_tracked_rule now configures './DOCS/Policy/rules.md' for tracked docs/policy/RULES.md: the standing rule is admitted and a candidate-only addition rejected.
- **R3-F1** — `fixed` — commits: `30aa56d`
  Controller.correction_base(rnd) is the single eligibility rule (same checkpoint, M, B, contract and instructions, ancestor candidate), used by review_scope and by admission. The repair diff counts only when it applies. test_a_target_change_moves_the_basis_for_attribution: the target gains target_only.py and the branch merges it, so M changes. A regression citing target_only.py is rejected through 3 attempts ('by its complete repository path'). The restored-dependency admission on the same basis still passes (test_regression_attribution_uses_complete_paths_and_the_repair_diff).
- **R3-F2** — `fixed` — commits: `30aa56d`
  scope_problems rejects restating an open blocker or correctness obligation as a follow-up or non-obligating finding (released legacy polish excepted). The controller now always runs the check (no early return), so it applies when every incoming finding is a follow-up. test_a_mandatory_defect_cannot_be_restated_as_a_follow_up: a non-blocking A1 defect (obligation) sits beside an A2 blocker; after a rejected repair it is restated as an unowned follow-up, which is rejected ('cannot be restated as a follow-up'). The ledger keeps acceptance_ids [A1] and correctness_obligation True, and the correctly scoped restatement is admitted.
- **R3-F3** — `fixed` — commits: `30aa56d`
  test_an_unreadable_task_snapshot_is_recorded_as_fatal (Windows) uses a real sharing violation: during the review, after input preparation, the task file is opened with CreateFileW and share mode 0. The ordinary verdict path stops with 'input integrity: the enrolled mission snapshot cannot be read (PermissionError)', the last attempt is persisted fatal, and the prior ledger findings, statuses and assessments are unchanged. The filesystem stub is gone.

**Validation (developer-reported):**

| Command | Required | Result | Duration | Scope and limits |
|---|---|---|---|---|
| verify --gate unit (python agent_review/run_tests.py) | yes | pass | 344.4s | Controller-run receipt on 30aa56d; includes 27 tests in agent_review/test_verdict_scope.py. |

_Model-generated developer response (Claude), posted by the agent-review controller through the owner's GitHub account; not a human review._
