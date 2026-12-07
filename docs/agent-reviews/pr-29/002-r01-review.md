<!-- agent-review:v1 enrollment=devproc-claude-factory-ci-work-20261207101050-5142 key=r01-review part=1/1 sha256=e0200eeea3f16f73ec3ac33d37df83be3ee4609751ebcf89a629ccec6c85e084 -->
### Codex GPT-6.2 Astra — review — round 1 — candidate `3acf98f3c4`

**Decision:** `changes_required` — C1 still permits a reviewed source to receive neither platform check. The unit gate passed, but the supplied evidence also leaves the hosted stacked-draft comparison and the claimed 29% saving unverified.

## Continuation for Claude

Preserve an Ubuntu and Windows run at every SHA the controller can select as its reviewed source, including a former archive tip. Skip a PR matrix only when the equal tree has matching source coverage. Let mandatory matrices run when the scope job fails or produces no decision. Record the hosted checks for normal and stacked drafts, then recalculate the savings using the bases and trees those runs actually tested. Keep the repair within C1 scheduling, evidence and operating documentation. The existing controller admission rules and sprint budgets are outside this repair.

#### Findings

**R1-F1** · P1 · defect · blocks readiness — The archive path filter drops checks for a commit the controller can later review
- Location: `.github/workflows/unit.yml:9`; acceptance: C1
- Trigger: After a final archive push, an owner amendment reopens the handoff and the developer submits a fresh report on the unchanged branch tip A.
- Expected: Both platform checks are available at the commit selected for the new review.
- Actual: `paths-ignore` suppresses the push workflow for A. The amendment-and-rereview path in `agent_review/test_agent_review.py` reviews the branch at that existing tip. No new push event occurs, so checks on the earlier H are the only source results available. The filter also matches edits and deletions under the archive directory.
- Why it blocks / does not: C1 requires hosted proof at the exact source the controller uses. A valid archive exemption for one handoff cannot supply checks for a subsequent review of A as H.
- Requested correction: Preserve exact-source scheduling for archive tips that can become review candidates. Keeping the push matrix is sufficient if the workflow cannot reliably distinguish that future use.
- Requested evidence: Show the checked SHA and both platform results for an archive tip subsequently used as the reviewed source without another source commit.

**R1-F2** · P1 · defect · blocks readiness — An eligible branch name is treated as proof that a push tested the head
- Location: `agent_review/ci_scope.py:44`; acceptance: C1
- Trigger: A draft is opened or reopened on an equal-tree `claude/**` head whose push workflow never reached its platform jobs, for example after an earlier run was cancelled.
- Expected: A skip is backed by a matching source workflow on the exact head that covers both platform obligations.
- Actual: `decide` returns `run=false` from repository name, branch prefix and tree equality alone. Its equal-tree test expects a skip in a repository with no push run. The audit also overstates the controller's backstop at lines 8–10. `readiness` requires presence and completion for configured required contexts. On the reported unprotected target, an absent or pending platform check can pass the hosted-check portion of readiness.
- Why it blocks / does not: Tree equality establishes which files would run. Suppressing the PR matrix without establishing that either platform tested those files can remove the only remaining run.
- Requested correction: Bind the skip to verifiable source coverage or arrange equivalent coverage through the workflow. Run the PR matrix when that coverage is absent or uncertain. Correct the readiness description in the CI guide.
- Requested evidence: Exercise the same equal-tree PR with matching source coverage and with no matching platform jobs. Show the respective skip and run decisions, including the source SHA and check identities used.

**R1-F3** · P2 · defect · blocks readiness — A failed or empty scope decision skips the required matrix
- Location: `.github/workflows/unit.yml:37`; acceptance: C1
- Trigger: The scope job fails before the decision script writes its output, or finishes without a `run` output.
- Expected: Only a successful, explicit duplicate decision suppresses the matrix. An inconclusive decision leaves the platform jobs eligible to run.
- Actual: The job requires a successful `scope` dependency and the literal output `true`. A failed checkout, a script launch failure or a missing output skips `unit`. A scope failure makes the workflow fail, but both platform observations are still lost. Push and manual runs also wait for an Ubuntu checkout whose decision for those events is constant.
- Why it blocks / does not: A scheduling failure suppresses distinct integration work and can suppress an explicitly dispatched run. The Python exception handler covers only errors inside `decide`.
- Requested correction: Make the workflow condition default to running both platforms when scope fails or its output is missing. Avoid the scope dependency on events that always require the matrix.
- Requested evidence: Exercise a failed or output-less scope step at the workflow boundary and show that the required matrix is scheduled. Verify that push and manual dispatch still schedule both platforms.

**R1-F4** · P1 · evidence_gap · blocks readiness — The required hosted comparison is missing for a stacked draft
- Location: `docs/CI-SCHEDULING.md:33`; acceptance: C1
- Trigger: An unchanged source is compared against a contained base and a stacked base carrying additional content.
- Expected: Recorded workflow and check observations connect each draft's source and base to its tested tree, event, check identity and conclusion.
- Actual: The report names a push and PR run for normal draft #29. The supplied audit contains aggregate counts and short source hashes. The same-source/different-base comparison appears in a local test, with no hosted stacked-draft record identifying the base, checked-out merge tree or resulting platform checks.
- Why it blocks / does not: C1 expressly calls for inspection of hosted checks on normal and stacked drafts. The local fixture cannot establish which event GitHub delivered, which SHA carried each check or which jobs GitHub ran.
- Requested correction: Include compact, inspectable hosted records for a normal and a stacked draft. Connect the same-source/different-base case to that evidence and identify any reconstructed values. Align the operating guide's Tests section with the resulting scheduling policy.
- Requested evidence: Supply run and job IDs or URLs with recorded fields for PR/base, source SHA, merge SHA or tree, event, check name, attached SHA and conclusion for both platforms. Existing hosted records can provide this evidence.

**R1-F5** · P2 · defect · blocks readiness — The historical base lookup can select a feature commit before it landed
- Location: `docs/CI-SCHEDULING.md:35`; acceptance: C1
- Trigger: The audit reconstructs an earlier base from today's merged history using a commit-date cutoff.
- Expected: Historical classifications use the base and checkout associated with the run. Pairs with an unrecoverable tree stay outside the proven savings total.
- Actual: At 11:05 −05:00 on December 6, the documented `git log -1 --before` query on B selects `864ddaa`. That feature commit entered `main` at 13:08. The first-parent main tip at 11:05 was `0e0bf62`, which `80c7117` already contained. The method can therefore change a pair's classification. A base outside the head's ancestry can also produce an identical merge tree.
- Why it blocks / does not: The reported seven redundant pairs and 7,394 runner-seconds depend on assigning the correct tree to each event. Commit timestamps and ancestry alone cannot establish the 29% figure.
- Requested correction: Reclassify the pairs from event-time base/head or checkout records and compare actual trees. Recalculate or qualify the estimate. Distinguish gross avoided job time from any added scope-job time and elapsed wait.
- Requested evidence: Provide per-pair tree identities or an explicit unknown, job durations supporting the runner total, and elapsed times supporting the wait comparison. Keep CI accounting separate from model usage.

#### Evidence assessment

- **Inspected:** The governing C1 contract, checkpoint report, foreground transcript notice, gate receipt and log, empty prior-findings ledger, and complete four-file feature diff.; The workflow, scheduling script, five real-Git tests, CI audit, operating guide, protocol, project gate configuration, and controller paths for archive reuse and hosted readiness.
- **Executed verification:** The controller's unit receipt binds `python agent_review/run_tests.py` to 3acf98f3c479375efd1035db0270cc20341b4cf4. It records 515 tests, 7 skipped, exit 0, 424.9 seconds and an unchanged worktree. The supplied log's SHA-256 matches the receipt.; Read-only Git inspection confirmed that B is H's parent and reproduced the historical base-selection discrepancy in R1-F5.
- **Source inspection only:** Traced the push path filter, PR tree comparison and Actions job dependency. The real-Git tests exercise the Python entry point. GitHub evaluates the event filters and job conditions outside that entry point.; Traced the controller's use of `ready["H"]` for hosted checks and its supported amendment flow that reviews an existing archive tip.
- **Required gaps:** Evidence of both platform checks for a reused archive SHA, correct fallback for an equal-tree PR lacking source coverage, and matrix scheduling after an inconclusive scope job.; Hosted normal and stacked draft records covering source, base, merge tree, event, check identity and result, including the same-source/different-base comparison.; A historical runner-time calculation bound to the tested trees, with uncertain cases identified.
- **Limitations:** The review used the read-only snapshot. The foreground transcript points to the local unit receipt. Hosted run IDs 47850790448 and 47850870457 appear in the developer report, but their job and checkout records are absent from the supplied evidence.; The stacked-base test constructs a merge locally. Production runner savings remain an estimate.

#### Summary

- **Delivered behavior:** The candidate compares Git tree IDs, retains the Ubuntu and Windows matrix for differing merge trees, keeps manual dispatch configured and introduces no cancellation. Five real-Git tests exercise the scheduling script.
- **Scope reviewed:** The complete C1 change from 6cac04e to 3acf98f, including exact-source proof, stacked PR integration, scheduling failure paths and the historical CI accounting.
- **Pending later-phase work:** none
- **Unresolved questions:** none
- **Remaining owner review:** Final acceptance and merge timing for draft PR #29 after C1 is verified.

#### Provenance (controller-recorded)

| | Requested | Observed |
|---|---|---|
| Model | `gpt-6.2-astra` | `gpt-6.2-astra` (turns ['gpt-6.2-astra']) |
| Reasoning effort | `max` | `max` (turns ['max']) |
| Sandbox / approvals | read-only / never | `read-only` / `never` |

Owner guidance bound to this review: none.

Owner amendments bound to this review: none.

Codex CLI `0.174.0`, thread `01a25120-cfd7-78a3-8d9a-da15aaf6c758`, duration 653.1s, response sha256 `6953732af21b51ff404a67ccab1909b7e3dec5dfdc58af3fbb59b416dd7908df`, request `devproc-claude-factory-ci-work-20261207101050-5142-r01-eb6c31`. Observed values come from the Codex session rollout's recorded thread settings, not from the model's own statements; the serving backend's model identity is not separately exposed.

<details><summary>Complete structured review (agent-review.review.v1)</summary>

```json
{
  "candidate_commit": "3acf98f3c479375efd1035db0270cc20341b4cf4",
  "checkpoint_id": "final",
  "checkpoint_type": "final",
  "decision": "changes_required",
  "decision_rationale": "C1 still permits a reviewed source to receive neither platform check. The unit gate passed, but the supplied evidence also leaves the hosted stacked-draft comparison and the claimed 29% saving unverified.\n\n## Continuation for Claude\n\nPreserve an Ubuntu and Windows run at every SHA the controller can select as its reviewed source, including a former archive tip. Skip a PR matrix only when the equal tree has matching source coverage. Let mandatory matrices run when the scope job fails or produces no decision. Record the hosted checks for normal and stacked drafts, then recalculate the savings using the bases and trees those runs actually tested. Keep the repair within C1 scheduling, evidence and operating documentation. The existing controller admission rules and sprint budgets are outside this repair.",
  "evidence_assessment": {
    "executed_verification": [
      "The controller's unit receipt binds `python agent_review/run_tests.py` to 3acf98f3c479375efd1035db0270cc20341b4cf4. It records 515 tests, 7 skipped, exit 0, 424.9 seconds and an unchanged worktree. The supplied log's SHA-256 matches the receipt.",
      "Read-only Git inspection confirmed that B is H's parent and reproduced the historical base-selection discrepancy in R1-F5."
    ],
    "inspected": [
      "The governing C1 contract, checkpoint report, foreground transcript notice, gate receipt and log, empty prior-findings ledger, and complete four-file feature diff.",
      "The workflow, scheduling script, five real-Git tests, CI audit, operating guide, protocol, project gate configuration, and controller paths for archive reuse and hosted readiness."
    ],
    "limitations": [
      "The review used the read-only snapshot. The foreground transcript points to the local unit receipt. Hosted run IDs 47850790448 and 47850870457 appear in the developer report, but their job and checkout records are absent from the supplied evidence.",
      "The stacked-base test constructs a merge locally. Production runner savings remain an estimate."
    ],
    "required_gaps": [
      "Evidence of both platform checks for a reused archive SHA, correct fallback for an equal-tree PR lacking source coverage, and matrix scheduling after an inconclusive scope job.",
      "Hosted normal and stacked draft records covering source, base, merge tree, event, check identity and result, including the same-source/different-base comparison.",
      "A historical runner-time calculation bound to the tested trees, with uncertain cases identified."
    ],
    "source_inspection_only": [
      "Traced the push path filter, PR tree comparison and Actions job dependency. The real-Git tests exercise the Python entry point. GitHub evaluates the event filters and job conditions outside that entry point.",
      "Traced the controller's use of `ready[\"H\"]` for hosted checks and its supported amendment flow that reviews an existing archive tip."
    ]
  },
  "findings": [
    {
      "acceptance_ids": [
        "C1"
      ],
      "actual": "`paths-ignore` suppresses the push workflow for A. The amendment-and-rereview path in `agent_review/test_agent_review.py` reviews the branch at that existing tip. No new push event occurs, so checks on the earlier H are the only source results available. The filter also matches edits and deletions under the archive directory.",
      "blocking_rationale": "C1 requires hosted proof at the exact source the controller uses. A valid archive exemption for one handoff cannot supply checks for a subsequent review of A as H.",
      "blocks_readiness": true,
      "category": "defect",
      "expected": "Both platform checks are available at the commit selected for the new review.",
      "id": "R1-F1",
      "location": {
        "file": ".github/workflows/unit.yml",
        "line": 9
      },
      "priority": "P1",
      "requested_correction": "Preserve exact-source scheduling for archive tips that can become review candidates. Keeping the push matrix is sufficient if the workflow cannot reliably distinguish that future use.",
      "requested_evidence": "Show the checked SHA and both platform results for an archive tip subsequently used as the reviewed source without another source commit.",
      "title": "The archive path filter drops checks for a commit the controller can later review",
      "trigger": "After a final archive push, an owner amendment reopens the handoff and the developer submits a fresh report on the unchanged branch tip A."
    },
    {
      "acceptance_ids": [
        "C1"
      ],
      "actual": "`decide` returns `run=false` from repository name, branch prefix and tree equality alone. Its equal-tree test expects a skip in a repository with no push run. The audit also overstates the controller's backstop at lines 8\u201310. `readiness` requires presence and completion for configured required contexts. On the reported unprotected target, an absent or pending platform check can pass the hosted-check portion of readiness.",
      "blocking_rationale": "Tree equality establishes which files would run. Suppressing the PR matrix without establishing that either platform tested those files can remove the only remaining run.",
      "blocks_readiness": true,
      "category": "defect",
      "expected": "A skip is backed by a matching source workflow on the exact head that covers both platform obligations.",
      "id": "R1-F2",
      "location": {
        "file": "agent_review/ci_scope.py",
        "line": 44
      },
      "priority": "P1",
      "requested_correction": "Bind the skip to verifiable source coverage or arrange equivalent coverage through the workflow. Run the PR matrix when that coverage is absent or uncertain. Correct the readiness description in the CI guide.",
      "requested_evidence": "Exercise the same equal-tree PR with matching source coverage and with no matching platform jobs. Show the respective skip and run decisions, including the source SHA and check identities used.",
      "title": "An eligible branch name is treated as proof that a push tested the head",
      "trigger": "A draft is opened or reopened on an equal-tree `claude/**` head whose push workflow never reached its platform jobs, for example after an earlier run was cancelled."
    },
    {
      "acceptance_ids": [
        "C1"
      ],
      "actual": "The job requires a successful `scope` dependency and the literal output `true`. A failed checkout, a script launch failure or a missing output skips `unit`. A scope failure makes the workflow fail, but both platform observations are still lost. Push and manual runs also wait for an Ubuntu checkout whose decision for those events is constant.",
      "blocking_rationale": "A scheduling failure suppresses distinct integration work and can suppress an explicitly dispatched run. The Python exception handler covers only errors inside `decide`.",
      "blocks_readiness": true,
      "category": "defect",
      "expected": "Only a successful, explicit duplicate decision suppresses the matrix. An inconclusive decision leaves the platform jobs eligible to run.",
      "id": "R1-F3",
      "location": {
        "file": ".github/workflows/unit.yml",
        "line": 37
      },
      "priority": "P2",
      "requested_correction": "Make the workflow condition default to running both platforms when scope fails or its output is missing. Avoid the scope dependency on events that always require the matrix.",
      "requested_evidence": "Exercise a failed or output-less scope step at the workflow boundary and show that the required matrix is scheduled. Verify that push and manual dispatch still schedule both platforms.",
      "title": "A failed or empty scope decision skips the required matrix",
      "trigger": "The scope job fails before the decision script writes its output, or finishes without a `run` output."
    },
    {
      "acceptance_ids": [
        "C1"
      ],
      "actual": "The report names a push and PR run for normal draft #29. The supplied audit contains aggregate counts and short source hashes. The same-source/different-base comparison appears in a local test, with no hosted stacked-draft record identifying the base, checked-out merge tree or resulting platform checks.",
      "blocking_rationale": "C1 expressly calls for inspection of hosted checks on normal and stacked drafts. The local fixture cannot establish which event GitHub delivered, which SHA carried each check or which jobs GitHub ran.",
      "blocks_readiness": true,
      "category": "evidence_gap",
      "expected": "Recorded workflow and check observations connect each draft's source and base to its tested tree, event, check identity and conclusion.",
      "id": "R1-F4",
      "location": {
        "file": "docs/CI-SCHEDULING.md",
        "line": 33
      },
      "priority": "P1",
      "requested_correction": "Include compact, inspectable hosted records for a normal and a stacked draft. Connect the same-source/different-base case to that evidence and identify any reconstructed values. Align the operating guide's Tests section with the resulting scheduling policy.",
      "requested_evidence": "Supply run and job IDs or URLs with recorded fields for PR/base, source SHA, merge SHA or tree, event, check name, attached SHA and conclusion for both platforms. Existing hosted records can provide this evidence.",
      "title": "The required hosted comparison is missing for a stacked draft",
      "trigger": "An unchanged source is compared against a contained base and a stacked base carrying additional content."
    },
    {
      "acceptance_ids": [
        "C1"
      ],
      "actual": "At 11:05 \u221205:00 on December 6, the documented `git log -1 --before` query on B selects `864ddaa`. That feature commit entered `main` at 13:08. The first-parent main tip at 11:05 was `0e0bf62`, which `80c7117` already contained. The method can therefore change a pair's classification. A base outside the head's ancestry can also produce an identical merge tree.",
      "blocking_rationale": "The reported seven redundant pairs and 7,394 runner-seconds depend on assigning the correct tree to each event. Commit timestamps and ancestry alone cannot establish the 29% figure.",
      "blocks_readiness": true,
      "category": "defect",
      "expected": "Historical classifications use the base and checkout associated with the run. Pairs with an unrecoverable tree stay outside the proven savings total.",
      "id": "R1-F5",
      "location": {
        "file": "docs/CI-SCHEDULING.md",
        "line": 35
      },
      "priority": "P2",
      "requested_correction": "Reclassify the pairs from event-time base/head or checkout records and compare actual trees. Recalculate or qualify the estimate. Distinguish gross avoided job time from any added scope-job time and elapsed wait.",
      "requested_evidence": "Provide per-pair tree identities or an explicit unknown, job durations supporting the runner total, and elapsed times supporting the wait comparison. Keep CI accounting separate from model usage.",
      "title": "The historical base lookup can select a feature commit before it landed",
      "trigger": "The audit reconstructs an earlier base from today's merged history using a commit-date cutoff."
    }
  ],
  "prior_finding_assessments": [],
  "request_id": "devproc-claude-factory-ci-work-20261207101050-5142-r01-eb6c31",
  "round": 1,
  "schema_version": "agent-review.review.v1",
  "summary": {
    "delivered_behavior": "The candidate compares Git tree IDs, retains the Ubuntu and Windows matrix for differing merge trees, keeps manual dispatch configured and introduces no cancellation. Five real-Git tests exercise the scheduling script.",
    "pending_later_phase_work": [],
    "remaining_owner_review": [
      "Final acceptance and merge timing for draft PR #29 after C1 is verified."
    ],
    "scope_reviewed": "The complete C1 change from 6cac04e to 3acf98f, including exact-source proof, stacked PR integration, scheduling failure paths and the historical CI accounting.",
    "unresolved_questions": []
  }
}
```
</details>

_Model-generated review by Codex using the requested model, posted by the agent-review controller through the owner's GitHub account. Not a human review or approval._
