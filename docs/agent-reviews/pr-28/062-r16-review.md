<!-- agent-review:v1 enrollment=devproc-claude-factory-verdict-scope-20261207100446-d6c0 key=r16-review part=1/1 sha256=a7a34e272d5b0e15a620f459368c5a95761c7dc79f4f6c09237e5e85d26787b3 -->
### Codex GPT-6.2 Astra — review — round 16 — candidate `f11c7aea5e`

**Decision:** `changes_required` — R15-F1 is fixed. Two paths still let a follow-up publish an acceptance ID outside the reviewed contract. One repeats a prose label from an older ledger. The other introduces an ID assigned only to a sibling child.

## Continuation for Claude

Validate the acceptance list submitted with each follow-up against the applicable structured contract. Exercise both cases through ordinary verdict admission in disposable fixtures. Confirm that rejection preserves the prior finding and that a corrected restatement publishes the valid list under the same finding ID. The correction belongs to R1 verdict admission.

#### Findings

**R16-F1** · P2 · defect · blocks readiness — A legacy follow-up can republish a prose label as an acceptance ID
- Location: `agent_review/verdict_scope.py:388`; acceptance: R1
- Trigger: After activation, a reviewer restates an open optional finding as `follow_up`, assesses it `still_open` and repeats its recorded `acceptance_ids` of `["Part A.3"]` in a plan with no structured IDs.
- Expected: Admission checks the labels in the current verdict and retries an undeclared one. The reviewer can keep the stable finding ID and submit an empty acceptance list.
- Actual: Line 388 skips the membership check when the submitted list equals the stored list. A `follow_up` then leaves scope validation at line 401. The controller can accept the ready verdict and print the prose label again. This input exists in historical records. `docs/agent-reviews/pr-7/011-r03-review-envelope.json` records nonblocking optional finding R3-F5 with `Part A.3` in `acceptance_ids`.
- Why it blocks / does not: OWNER AMENDMENT 1 requires acceptance IDs in a current verdict to come from structured contract data. An owner-authorized workflow activation retains findings, so a historical prose label can appear as a declared criterion in a newly published review.
- Requested correction: Check the complete submitted acceptance list on a nonblocking follow-up even when it matches the prior entry. Preserve the historical review and finding ID.
- Requested evidence: Use a disposable enrollment with an open legacy optional finding carrying `Part A.3`. Observe the retry when the reviewer repeats it, then accept the same finding with `[]` and inspect the acceptance field in the new review.

**R16-F2** · P2 · defect · blocks readiness — A follow-up can acquire an acceptance ID owned only by a sibling child
- Location: `agent_review/verdict_scope.py:389`; acceptance: R1
- Trigger: Child A owns A1/A2 and child B owns B1. After A's blocker is fixed, the reviewer restates A's open follow-up with `["B1"]` in a ready verdict.
- Expected: A populated acceptance list on child A's finding uses an ID assigned to A. The optional follow-up can accompany a ready verdict with an empty list.
- Actual: The edited check tests membership in `enumerated`. `Controller.scope_problems` builds that set from every child at `agent_review/agent_review.py` line 4907. B1 passes the check, and the `follow_up` branch exits before ownership is checked. The accepted finding is stored and rendered with `acceptance: B1` on child A's review.
- Why it blocks / does not: R1 requires ownership validation for enumerated criteria. OWNER AMENDMENT 1 identifies the sprint child's assigned IDs as its structured source. The published acceptance field can attribute a sibling's criterion to the reviewed child.
- Requested correction: Validate acceptance IDs supplied on a sprint child's follow-up against that child's frozen assignment.
- Requested evidence: Give the A1/A2 fixture a sibling assigned B1. Observe the retry for a follow-up that adds B1, then confirm that the corrected empty list reaches readiness and is the list published for that finding.

#### Prior finding assessments

- **R15-F1** — `fix_verified` — The added two-round fixture changes an open follow-up's list from `[]` to `["UNASSIGNED-999"]`. It checks the retry reason for that finding, accepts the corrected ready verdict with `[]` under the same ID and confirms that the invented label never reaches the simulated PR comments. The candidate-bound unit gate covers this fixture.

#### Evidence assessment

- **Inspected:** The R1 mission, OWNER AMENDMENT 1, R15-F1 ledger entry, developer report, foreground transcript guide and two-file correction diff from `bbe87c1` to `f11c7ae`.; The new two-round fixture, scope validator, frozen sprint assignments, ledger update and PR rendering. To establish what can reach the new equality check, I also inspected the baseline schema, activation behavior and an archived optional finding.
- **Executed verification:** The controller ran `python agent_review/run_tests.py` on the exact candidate. The receipt records 565 tests, seven skips, exit code 0 and an unchanged worktree. The supplied log's SHA-256 matches the receipt.; Git blob `d28f6e7a048424c599b36293474c425d1fd1d6b4` records successful Windows and Ubuntu unit jobs for both push run 48001021964 and pull-request run 48001031969 at the candidate SHA.
- **Source inspection only:** The legacy-label and sibling-ID paths below were traced through admission and publication. The historical PR #7 envelope supplies a concrete example of the legacy input.
- **Required gaps:** none
- **Limitations:** The read-only review used the recorded gate and hosted results. The unit log reports batch totals. The behavior fixtures use real temporary Git repositories and controller state with simulated reviewer and GitHub responses.

#### Summary

- **Delivered behavior:** The ordinary verdict path rejects blocking optional polish and the newly added undeclared ID reported in R15-F1. The fixtures also cover a repair that breaks an unchanged caller and a missing owner-required observation.
- **Scope reviewed:** Final R1 correction under OWNER AMENDMENT 1, focused on nonblocking restatements, their source of acceptance IDs and the resulting ledger and PR records.
- **Pending later-phase work:** none
- **Unresolved questions:** none
- **Remaining owner review:** Final acceptance of the R1 child after the two admission defects are resolved.

#### Provenance (controller-recorded)

| | Requested | Observed |
|---|---|---|
| Model | `gpt-6.2-astra` | `gpt-6.2-astra` (turns ['gpt-6.2-astra']) |
| Reasoning effort | `max` | `max` (turns ['max']) |
| Sandbox / approvals | read-only / never | `read-only` / `never` |

Owner guidance bound to this review: none.

Owner amendments bound to this review: revision 1, sha256 `38f429e3226ccec957d43f6b08fef0d2faecd756e208214c4a717d811e8f3d2f`.

Codex CLI `0.174.0`, thread `01a25462-13bb-7ae0-93d8-b8daa5d3cb2d`, duration 533.8s, response sha256 `c8d95844cd081238e87ad4daf98b120bc8a6a90966bf56686f1059e274dfc72a`, request `devproc-claude-factory-verdict-scope-20261207100446-d6c0-r16-d328bc`. Observed values come from the Codex session rollout's recorded thread settings, not from the model's own statements; the serving backend's model identity is not separately exposed.

<details><summary>Complete structured review (agent-review.review.v1)</summary>

```json
{
  "candidate_commit": "f11c7aea5e8e39fa1c05f6a07fb6670b0c179b63",
  "checkpoint_id": "final",
  "checkpoint_type": "final",
  "decision": "changes_required",
  "decision_rationale": "R15-F1 is fixed. Two paths still let a follow-up publish an acceptance ID outside the reviewed contract. One repeats a prose label from an older ledger. The other introduces an ID assigned only to a sibling child.\n\n## Continuation for Claude\n\nValidate the acceptance list submitted with each follow-up against the applicable structured contract. Exercise both cases through ordinary verdict admission in disposable fixtures. Confirm that rejection preserves the prior finding and that a corrected restatement publishes the valid list under the same finding ID. The correction belongs to R1 verdict admission.",
  "evidence_assessment": {
    "executed_verification": [
      "The controller ran `python agent_review/run_tests.py` on the exact candidate. The receipt records 565 tests, seven skips, exit code 0 and an unchanged worktree. The supplied log's SHA-256 matches the receipt.",
      "Git blob `d28f6e7a048424c599b36293474c425d1fd1d6b4` records successful Windows and Ubuntu unit jobs for both push run 48001021964 and pull-request run 48001031969 at the candidate SHA."
    ],
    "inspected": [
      "The R1 mission, OWNER AMENDMENT 1, R15-F1 ledger entry, developer report, foreground transcript guide and two-file correction diff from `bbe87c1` to `f11c7ae`.",
      "The new two-round fixture, scope validator, frozen sprint assignments, ledger update and PR rendering. To establish what can reach the new equality check, I also inspected the baseline schema, activation behavior and an archived optional finding."
    ],
    "limitations": [
      "The read-only review used the recorded gate and hosted results. The unit log reports batch totals. The behavior fixtures use real temporary Git repositories and controller state with simulated reviewer and GitHub responses."
    ],
    "required_gaps": [],
    "source_inspection_only": [
      "The legacy-label and sibling-ID paths below were traced through admission and publication. The historical PR #7 envelope supplies a concrete example of the legacy input."
    ]
  },
  "findings": [
    {
      "acceptance_ids": [
        "R1"
      ],
      "actual": "Line 388 skips the membership check when the submitted list equals the stored list. A `follow_up` then leaves scope validation at line 401. The controller can accept the ready verdict and print the prose label again. This input exists in historical records. `docs/agent-reviews/pr-7/011-r03-review-envelope.json` records nonblocking optional finding R3-F5 with `Part A.3` in `acceptance_ids`.",
      "blocking_rationale": "OWNER AMENDMENT 1 requires acceptance IDs in a current verdict to come from structured contract data. An owner-authorized workflow activation retains findings, so a historical prose label can appear as a declared criterion in a newly published review.",
      "blocks_readiness": true,
      "category": "defect",
      "expected": "Admission checks the labels in the current verdict and retries an undeclared one. The reviewer can keep the stable finding ID and submit an empty acceptance list.",
      "id": "R16-F1",
      "location": {
        "file": "agent_review/verdict_scope.py",
        "line": 388
      },
      "priority": "P2",
      "requested_correction": "Check the complete submitted acceptance list on a nonblocking follow-up even when it matches the prior entry. Preserve the historical review and finding ID.",
      "requested_evidence": "Use a disposable enrollment with an open legacy optional finding carrying `Part A.3`. Observe the retry when the reviewer repeats it, then accept the same finding with `[]` and inspect the acceptance field in the new review.",
      "title": "A legacy follow-up can republish a prose label as an acceptance ID",
      "trigger": "After activation, a reviewer restates an open optional finding as `follow_up`, assesses it `still_open` and repeats its recorded `acceptance_ids` of `[\"Part A.3\"]` in a plan with no structured IDs."
    },
    {
      "acceptance_ids": [
        "R1"
      ],
      "actual": "The edited check tests membership in `enumerated`. `Controller.scope_problems` builds that set from every child at `agent_review/agent_review.py` line 4907. B1 passes the check, and the `follow_up` branch exits before ownership is checked. The accepted finding is stored and rendered with `acceptance: B1` on child A's review.",
      "blocking_rationale": "R1 requires ownership validation for enumerated criteria. OWNER AMENDMENT 1 identifies the sprint child's assigned IDs as its structured source. The published acceptance field can attribute a sibling's criterion to the reviewed child.",
      "blocks_readiness": true,
      "category": "defect",
      "expected": "A populated acceptance list on child A's finding uses an ID assigned to A. The optional follow-up can accompany a ready verdict with an empty list.",
      "id": "R16-F2",
      "location": {
        "file": "agent_review/verdict_scope.py",
        "line": 389
      },
      "priority": "P2",
      "requested_correction": "Validate acceptance IDs supplied on a sprint child's follow-up against that child's frozen assignment.",
      "requested_evidence": "Give the A1/A2 fixture a sibling assigned B1. Observe the retry for a follow-up that adds B1, then confirm that the corrected empty list reaches readiness and is the list published for that finding.",
      "title": "A follow-up can acquire an acceptance ID owned only by a sibling child",
      "trigger": "Child A owns A1/A2 and child B owns B1. After A's blocker is fixed, the reviewer restates A's open follow-up with `[\"B1\"]` in a ready verdict."
    }
  ],
  "prior_finding_assessments": [
    {
      "assessment": "fix_verified",
      "finding_id": "R15-F1",
      "rationale": "The added two-round fixture changes an open follow-up's list from `[]` to `[\"UNASSIGNED-999\"]`. It checks the retry reason for that finding, accepts the corrected ready verdict with `[]` under the same ID and confirms that the invented label never reaches the simulated PR comments. The candidate-bound unit gate covers this fixture."
    }
  ],
  "request_id": "devproc-claude-factory-verdict-scope-20261207100446-d6c0-r16-d328bc",
  "round": 16,
  "schema_version": "agent-review.review.v1",
  "summary": {
    "delivered_behavior": "The ordinary verdict path rejects blocking optional polish and the newly added undeclared ID reported in R15-F1. The fixtures also cover a repair that breaks an unchanged caller and a missing owner-required observation.",
    "pending_later_phase_work": [],
    "remaining_owner_review": [
      "Final acceptance of the R1 child after the two admission defects are resolved."
    ],
    "scope_reviewed": "Final R1 correction under OWNER AMENDMENT 1, focused on nonblocking restatements, their source of acceptance IDs and the resulting ledger and PR records.",
    "unresolved_questions": []
  }
}
```
</details>

_Model-generated review by Codex using the requested model, posted by the agent-review controller through the owner's GitHub account. Not a human review or approval._
