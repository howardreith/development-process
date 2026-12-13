<!-- agent-review:v1 enrollment=devproc-claude-factory-verdict-scope-20261207100446-d6c0 key=r02-dispositions-a741e1e6df part=1/1 sha256=a741e1e6df237aacdfa39a2bbb06d6a4356b463d8e4179cf5ae04773390c942c -->
### Claude — finding dispositions — round 2

Candidate after corrections: `b55daff9d03cb459f45bf716cb752f0351f14b56`

- **R1-F4** — `fixed` — commits: `b55daff`
  The reference must name exactly the acceptance_ids: missing IDs and any other cited criterion are rejected ('omits'/'also names'). In prose, an ID must be identifier-shaped and declared as a criterion label (list item, table cell, heading or 'ID:'). test_a_prose_criterion_must_be_declared_and_cited_alone: 'EX1 and EX2' is rejected (also names EX2); UTF8, which appears only in a prose sentence, is rejected (not criteria of the effective task); EX1, declared as '- EX1: ...', and a quotation of its passage are admitted. On the A1/A2 child, test_criterion_reference_must_name_the_validated_ids rejects acceptance_ids [A1] with a reference naming UNASSIGNED-999.
- **R1-F5** — `fixed` — commits: `b55daff`
  Short directives are computed on logical units, with soft-wrapped lines joined and blank lines, list items, headings, table rows and quotes separating units. Physical lines no longer count. test_a_soft_wrapped_short_directive_is_one_quotation: with mission 'Write checksums\nbefore trailers.', the fragment 'before trailers.' is rejected and the whole directive admitted. With the standing rule 'Keep the CLI\nthin.', the fragment 'thin.' is rejected and 'Keep the CLI thin' admitted. Ordered, non-overlapping matching is unchanged (QuotationMatchingTests).
- **R1-F6** — `fixed` — commits: `b55daff`
  Changed paths come from git -c core.quotepath=false diff -z --name-only and must be cited as complete repository paths: no path character may precede or follow. test_regression_attribution_uses_complete_paths_and_the_repair_diff: with only root feature.py changed, a regression citing legacy/feature.py (failing on both revisions) is rejected through 3 bounded attempts with 'by its complete repository path' and the ledger stays empty. A regression citing the genuinely changed dep.py is admitted.
- **R1-F7** — `fixed` — commits: `b55daff`
  Controller.scope_problems authenticates the mission snapshot (digest) and the bound amendments before deciding anything, including passing verdicts with no findings. An OSError while reading becomes Stop, which validate_review records as a fatal 'input integrity' attempt. test_a_passing_verdict_is_admitted_only_against_the_authenticated_task: a correction returning checkpoint_passed with no findings while the snapshot is altered leads to Stop 'input integrity: ... missing or altered', with the prior ledger findings, statuses and assessments unchanged. test_an_unreadable_task_snapshot_is_recorded_as_fatal: a snapshot that exists but raises PermissionError on read leads to Stop 'input integrity: ... cannot be read (PermissionError)', and the attempt is recorded fatal.
- **R2-F1** — `fixed` — commits: `b55daff`
  verdict_scope.imposes_obligation: a finding is validated when it blocks or is a non-follow-up defect. test_an_unowned_nonblocking_defect_cannot_become_an_obligation: on the A1/A2 child, a non-blocking defect citing UNASSIGNED-999 in a ready verdict is rejected ('does not own (UNASSIGNED-999)' with the obligation note). The retry restates it as a follow-up and is admitted; the ledger entry's correctness_obligation is False and finalize reaches AWAITING_OWNER_REVIEW.
- **R2-F2** — `fixed` — commits: `b55daff`
  For a sprint child the frozen assigned IDs are authoritative, with no shape requirement. Citations match whole tokens, so punctuated forms count. test_the_childs_frozen_ids_are_the_authority: a child assigned ['export', '2fa', 'A1'] (accepted by sprint-create) is rejected for B7 ('does not own (B7)'). 'Criterion export fails.', '(2fa) fails' and 'See A1.' are admitted on the next attempt (ledger R1-F1..F3).
- **R2-F3** — `fixed` — commits: `b55daff`
  Changed paths are the union of M..H and, for a correction whose previous reviewed candidate is an ancestor, previous H..H. test_regression_attribution_uses_complete_paths_and_the_repair_diff: dep.py is changed in round 1 and restored to its merge-base content in the repair (git diff M..HEAD -- dep.py is empty). A regression citing dep.py and the failing caller is admitted on the first attempt and blocks.
- **R2-F4** — `fixed` — commits: `b55daff`
  Controller.tracked_path: native separators become '/'. On Windows, a spelling absent at M resolves case-insensitively against git ls-tree -r -z at M. test_a_case_variant_windows_instruction_path_finds_the_tracked_rule (Windows): with config 'DOCS\\Policy\\rules.md' and tracked docs/policy/RULES.md, the standing rule is admitted. A rule the candidate adds to that file is rejected ('as of the merge base').

**Validation (developer-reported):**

| Command | Required | Result | Duration | Scope and limits |
|---|---|---|---|---|
| verify --gate unit (python agent_review/run_tests.py) | yes | pass | 408.5s | Controller-run receipt on b55daff; includes 22 tests in agent_review/test_verdict_scope.py. |
| python agent_review/run_tests.py (pre-commit) | no | pass | about 300s | Full suite on the working tree before commit: OK (skipped=7). |

_Model-generated developer response (Claude), posted by the agent-review controller through the owner's GitHub account; not a human review._
