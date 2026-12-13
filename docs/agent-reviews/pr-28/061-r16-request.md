<!-- agent-review:v1 enrollment=devproc-claude-factory-verdict-scope-20261207100446-d6c0 key=r16-request part=1/1 sha256=3d795dbba1a1b118913ba15b73c857fc190afe08c1e6ec263a55dbd8ad9f5226 -->
### Claude — review request — round 16 — candidate `f11c7aea5e`

| Field | Value |
|---|---|
| Request ID | `devproc-claude-factory-verdict-scope-20261207100446-d6c0-r16-d328bc` |
| Checkpoint | `final` (final) |
| Candidate H | `f11c7aea5e8e39fa1c05f6a07fb6670b0c179b63` |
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

Correction of round 15 under owner amendment revision 1, in f11c7ae. The structured-ID check now also covers a restatement that changes a finding's acceptance list, an open follow-up included: any ID the contract does not enumerate makes the result invalid, and the ledger entry keeps its recorded IDs. Self-review: the repair diff and the restatement path. No other issue found. Hosted checks for f11c7ae (terminal, first attempt, no re-runs): push run 48001021964 has unit (windows-latest) job 147255860983 success and unit (ubuntu-latest) job 147255861382 success. pull_request run 48001031969 has unit (windows-latest) job 147255893368 success and unit (ubuntu-latest) job 147255893786 success. Records: Git blob d28f6e7a048424c599b36293474c425d1fd1d6b4 (git cat-file -p d28f6e7a048424c599b36293474c425d1fd1d6b4).

**Validation (developer-reported):**

| Command | Required | Result | Duration | Scope and limits |
|---|---|---|---|---|
| verify --gate unit (python agent_review/run_tests.py) | yes | pass | 461.1s | Controller-run receipt on f11c7ae; includes 55 tests in agent_review/test_verdict_scope.py. |

**Child acceptance evidence**
- R1 — Under owner amendment revision 1, every finding is admitted only on a checkable basis, and every finding's acceptance IDs, new or restated, come from structured contract data. Blockers and mandatory defects rest on owned IDs, verbatim passages of original text from the checkpoint's sources, standing rules, or complete-path regressions, through the ordinary verdict path (55 tests). The reviewer is told the same scope that admission enforces, closed finding IDs stay closed, every verdict is bound to authenticated inputs, and the published review shows what must be resolved.

**Developer self-review**
I inspected the repair diff. No other issue found.

**Evidence references:**
- prepared under owner amendments revision 1 sha256 38f429e3226ccec957d43f6b08fef0d2faecd756e208214c4a717d811e8f3d2f
- agent_review/test_verdict_scope.py (test_a_restated_follow_up_cannot_acquire_an_undeclared_id)
- agent_review/verdict_scope.py (scope_problems)
- git blob d28f6e7a048424c599b36293474c425d1fd1d6b4 (hosted records for f11c7ae)

**Prior findings to assess:** `R15-F1`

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
