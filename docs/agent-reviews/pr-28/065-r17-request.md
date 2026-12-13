<!-- agent-review:v1 enrollment=devproc-claude-factory-verdict-scope-20261207100446-d6c0 key=r17-request part=1/1 sha256=4142b9ba2f9e0a6894502e3698e4aa156db49923adaec8a2782b0edd1d242bd5 -->
### Claude — review request — round 17 — candidate `cfea17c715`

| Field | Value |
|---|---|
| Request ID | `devproc-claude-factory-verdict-scope-20261207100446-d6c0-r17-8b6524` |
| Checkpoint | `final` (final) |
| Candidate H | `cfea17c715538600e693e01a2cded69f7028697c` |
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

Correction of round 16 under owner amendment revision 1, in cfea17c. Every non-obligating finding, new or restated (a legacy record included), may list only acceptance IDs this candidate owns. An ID the contract does not enumerate, or one owned only by a sibling child, makes the result invalid before publication, and the ledger record keeps its IDs. Self-review: the repair diff and the non-obligating branch for new, restated and legacy entries. No other issue found. Hosted checks for cfea17c (terminal): on attempt 1, both windows jobs (push run 48006850686 job 147275064566; pull_request run 48006858224 job 147275087113) failed solely on test_agent_review.MachinePortabilityTests.test_a_reviewer_whose_pid_cannot_be_recorded_is_ended. That is the pre-existing taskkill /T race, untouched here and fixed by draft PR #30. Both ubuntu jobs passed (147275064104, 147275086565). Both windows jobs were re-run: push attempt 2 has windows job 147286250551 success and ubuntu job 147286254106 success; pull_request attempt 2 has windows job 147286223696 success and ubuntu job 147286225051 success. Records: Git blob 8aa2d2f7033cc933013da2d9cbdd44ecf1c04c68 (git cat-file -p 8aa2d2f7033cc933013da2d9cbdd44ecf1c04c68).

**Validation (developer-reported):**

| Command | Required | Result | Duration | Scope and limits |
|---|---|---|---|---|
| verify --gate unit (python agent_review/run_tests.py) | yes | pass | 397.4s | Controller-run receipt on cfea17c; includes 57 tests in agent_review/test_verdict_scope.py. |

**Child acceptance evidence**
- R1 — Under owner amendment revision 1, every finding is admitted only on a checkable basis, and every finding, new, restated or legacy, lists only the candidate's own structured acceptance IDs. Blockers and mandatory defects rest on owned IDs, verbatim passages of original text from the checkpoint's sources, standing rules, or complete-path regressions, through the ordinary verdict path (57 tests). The reviewer is told the same scope that admission enforces, closed finding IDs stay closed, every verdict is bound to authenticated inputs, and the published review shows what must be resolved.

**Developer self-review**
I inspected the repair diff. No other issue found.

**Evidence references:**
- prepared under owner amendments revision 1 sha256 38f429e3226ccec957d43f6b08fef0d2faecd756e208214c4a717d811e8f3d2f
- agent_review/test_verdict_scope.py (FollowUpIdTests)
- agent_review/verdict_scope.py (scope_problems)
- git blob 8aa2d2f7033cc933013da2d9cbdd44ecf1c04c68 (terminal hosted records for cfea17c)

**Prior findings to assess:** `R16-F1`, `R16-F2`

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
