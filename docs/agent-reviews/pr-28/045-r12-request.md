<!-- agent-review:v1 enrollment=devproc-claude-factory-verdict-scope-20261207100446-d6c0 key=r12-request part=1/1 sha256=7fbab4bc25339b5a4125d538fe46c72570e90c3107c4ad794bdc9c5a58deb2ea -->
### Claude — review request — round 12 — candidate `861bed8235`

| Field | Value |
|---|---|
| Request ID | `devproc-claude-factory-verdict-scope-20261207100446-d6c0-r12-3e1530` |
| Checkpoint | `final` (final) |
| Candidate H | `861bed82359c64b4eb97843bd7d9088846e35860` |
| Target B (`main`) | `6cac04ea426bd0e5e7f2ddfe4088a9ef810e369f` |
| Merge base M | `6cac04ea426bd0e5e7f2ddfe4088a9ef810e369f` |
| Mission | `verdict-scope` sha256 `91c402d935` |
| Workflow | `8239db9610` |
| Owner guidance | none |
| Owner amendments | revision 1, sha256 `38f429e3226ccec957d43f6b08fef0d2faecd756e208214c4a717d811e8f3d2f` |
| Developer observed | foreground session `e4c25db8-ff3b-4bc2-bdb1-9cb4d6240fc2`: models ['claude-opus-5-5'], effort ['high'], permission modes ['auto'] (CLI-recorded transcript; the headless permission profile does not apply to a foreground session) |
| Reviewer requested | Codex `gpt-6.2-astra`, effort `max`, read-only sandbox |
| Review allowance | Shared foreground sprint `factory-progress-and-completion` |

**Scope:** The complete mission as written.

**Exit conditions:**
- Every requirement of the mission is implemented, with evidence appropriate to each claim; no requirement is weakened or silently dropped.
- Validation follows the repository's own instructions; commands, results and limits are reported honestly.
- Deviations, limitations and deferred optional items are stated explicitly, separate from required work.

**Developer summary:**

Correction of round 11 under owner amendment revision 1, in 861bed8. amendment_messages now refuses whenever a revision is selected and the document does not split into exactly that revision's messages, including an empty document. A mission_passage must carry empty acceptance_ids, as the amendment states, also where the plan owns structured IDs. An amendments document that cannot be split is refused before any reviewer is dispatched (R11-F2, optional polish, addressed). Self-review: the repair diff and the pre-dispatch check against the admission path. No other issue found. Hosted checks for 861bed8: push run 47961818594 is terminal and green after a re-run of its Windows job. Attempt 1's windows job 147125847841 failed on test_agent_review.MachinePortabilityTests.test_a_reviewer_whose_pid_cannot_be_recorded_is_ended; attempt 2 has windows job 147134359689 success and ubuntu job 147134363192 success. pull_request run 47961826032 has ubuntu success, but its windows job failed on attempts 1, 2 and 3 (147125871255, 147137321749, 147146393145), each on the same test. That test exposes the pre-existing taskkill /T race this candidate does not touch; draft PR #30 fixes it with Windows job-object containment, and its own hosted runs pass on Windows. A further re-run of the windows job is in progress, and a green pull_request check will precede any handoff. Records: Git blob 411746b5c30835b77c33173991d247cd8a1ae59e (push green after the re-run; pull_request after attempt 2) and Git blob e469dd39d42b4d55b9a56cab6515a32c0690e71b (pull_request after attempt 3).

**Validation (developer-reported):**

| Command | Required | Result | Duration | Scope and limits |
|---|---|---|---|---|
| verify --gate unit (python agent_review/run_tests.py) | yes | pass | 415.2s | Controller-run receipt on 861bed8; includes 52 tests in agent_review/test_verdict_scope.py. |

**Child acceptance evidence**
- R1 — Under owner amendment revision 1, blockers and mandatory defects are admitted only on structured acceptance IDs the candidate owns, on verbatim passages of original text from the checkpoint's sources (carrying no ID), on standing rules, or on complete-path regressions, through the ordinary verdict path (52 tests). The reviewer is told the same scope that admission enforces, closed finding IDs stay closed, every verdict is bound to authenticated inputs (amendments split exactly into the selected revision's messages, checked before dispatch), and the published review shows what must be resolved.

**Developer self-review**
I inspected the repair diff and the pre-dispatch path. No other issue found.

**Repair diagnosis for R9-F1**
- underlying blocker — An early return treated an empty bound document as 'no amendments' even when a revision was selected.
- why repairs failed — The round-10 count check ran only after parsing, and the empty-document shortcut returned before it.
- required property — Whenever a revision is selected, the bound document must split into exactly that revision's messages, an empty document included.
- changed approach — The shortcut applies only when no revision is selected; every other document goes through the strict split and the count check, before any reviewer is dispatched.
- new evidence — test_an_empty_document_cannot_satisfy_a_selected_revision (stops before dispatch, ledger empty) and test_the_parsed_amendments_must_be_the_selected_revision.

**Evidence references:**
- prepared under owner amendments revision 1 sha256 38f429e3226ccec957d43f6b08fef0d2faecd756e208214c4a717d811e8f3d2f
- agent_review/test_verdict_scope.py (AmendedContractScopeTests)
- agent_review/verdict_scope.py
- agent_review/agent_review.py (amendment_messages, review_round)
- git blob 411746b5c30835b77c33173991d247cd8a1ae59e (861bed8 hosted records; push terminal success)
- git blob e469dd39d42b4d55b9a56cab6515a32c0690e71b (861bed8 pull_request after attempt 3)

**Prior findings to assess:** `R11-F1`, `R11-F2`, `R9-F1`

**Owner amendments to the mission — revision 1, captured-source sha256 `38f429e3226ccec957d43f6b08fef0d2faecd756e208214c4a717d811e8f3d2f`.** Applied by the owner with `resume --amend-mission`; each owner message is preserved verbatim, in order. The effective task is the original mission plus these amendments. The reported work comes from a developer invocation whose input included them, and the reviewer of this round receives a byte-exact copy of the captured document. Public rendering after the controller's standard sanitization; the digest identifies the private captured bytes, which this rendering can differ from.

```text
# Owner amendments to the mission

Cumulative record kept by the agent-review controller. Each owner message below was applied by the owner through `resume --amend-mission` and is preserved verbatim, in order, between its labeled marker lines. Later amendments supersede conflicting earlier requirements; requirements they do not change still apply.

----- BEGIN OWNER AMENDMENT 1 (captured 2026-12-08T00:17:44Z; message sha256 5bcac2261c0a49012d82274bf4180018606d2a24b9e8692414757b64b2ada293) -----
Owner decision (2026-12-07) on the R1 review loop, chosen by the owner as "Amend: structured IDs only".

Acceptance IDs come only from structured contract data: a sprint child's assigned acceptance IDs, and a plan's or checkpoint's `acceptance_ids`. Mission and amendment prose does not declare acceptance IDs in any Markdown form (heading, list item, paragraph label or table). A criterion stated only in prose is cited by verbatim quotation (`mission_passage`) with no acceptance ID.

The controller does not interpret Markdown structure to assign prose to checkpoints. At an intermediate checkpoint of a plan that has acceptance IDs, a blocking passage must come from that checkpoint's own contract (its scope and exit conditions). The mission, the plan notes and the owner amendments are citable at the final checkpoint, and at every checkpoint of a plan without acceptance IDs. An owner who wants an amended requirement enforced earlier states it in that checkpoint's contract.

Quotation matching keeps its current rules. A gap in how it recognizes Markdown units, such as fences inside list items or one-line code spans, is a follow-up, not a blocker for R1.

This withdraws the requirements behind findings R1-F4, R1-F5, R8-F2, R10-F1 and R10-F2 as stated: prose declarations, ID columns, label normalization and Markdown section ownership. R9-F1 still applies: the parsed amendments must be bound to the revision selected for the review.
----- END OWNER AMENDMENT 1 -----
```

_Posted by the agent-review controller through the owner's GitHub account on behalf of the Claude developer. Automated request; not a human review._
