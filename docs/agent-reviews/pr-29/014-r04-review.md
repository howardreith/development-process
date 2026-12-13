<!-- agent-review:v1 enrollment=devproc-claude-factory-ci-work-20261207101050-5142 key=r04-review part=1/1 sha256=6d5a679788df547b46ea61afc614274c542350f7d5735b2cfd0216c4a1925f3b -->
### Codex GPT-6.2 Astra — review — round 4 — candidate `abf2f58d22`

**Decision:** `changes_required` — The scheduler now preserves coverage across an archive push, and the required unit gate passed. The hosted results for this candidate still lack an inspectable provider record. The guide also overstates what readiness verifies. Two defects in the repair can waste runner time or cause a valid unit gate to fail.

### Continuation for Claude

Keep the tree comparison and completed platform results on H as the conditions for skipping. Start the PR matrix when the matching push cannot supply both results, and give the failed-summary test a private temporary path. Correct the guide against the existing readiness implementation. After those repairs, hold the submitted SHA fixed and make its terminal GitHub run and job responses readable in the review snapshot. Keep the work within C1 scheduling, tests, documentation and evidence.

#### Findings

**R1-F2** · P2 · defect · blocks readiness — The guide still says readiness waits for every check on H
- Location: `docs/CI-SCHEDULING.md:9`; acceptance: C1
- Trigger: An owner relies on readiness to establish Windows completion while the target has no required check contexts.
- Expected: The guide accurately distinguishes the scheduler's proof before a duplicate skip from the controller's rules for pending and failed checks.
- Actual: The guide says every check on H must have completed and also records that main has no required contexts. In `agent_review.py` lines 6956–6966, completion is enforced for configured required contexts. The separate scan of all returned checks rejects listed failure conclusions. An optional pending check has no such conclusion.
- Why it blocks / does not: The guide still tells the owner that controller readiness establishes terminal hosted coverage. A handoff can pass this part of readiness while an optional Windows job is pending. This was an explicit outstanding part of R1-F2.
- Requested correction: Correct the readiness description. Also update the workflow comment at `unit.yml` line 16 to describe completed platform results. The scheduling repair for H can stand.
- Requested evidence: The revised guide should correctly predict the outcome for a pending optional Windows check on an unprotected target and for a pending required context. The existing readiness code suffices to verify that distinction.

**R2-F2** · P2 · evidence_gap · blocks readiness — The candidate's terminal hosted results are still unverified
- Location: `—`; acceptance: C1
- Trigger: Final acceptance relies on the reported Linux and Windows successes and the PR matrix skip on abf2f58.
- Expected: The reviewer can inspect the terminal GitHub run and job records for the submitted SHA without advancing that SHA to commit its own evidence.
- Actual: Only the developer report gives the outcomes for push run 47874492228 and PR run 47874509939. The committed REST capture covers two earlier SHAs. The only controller-captured execution on abf2f58 is the local unit gate, which finished before the reported Windows completion.
- Why it blocks / does not: The mission requires each candidate to satisfy its hosted checks. The report supplies precise identifiers and terminal claims, but the review packet contains no provider response or recorded command output against which to verify them.
- Requested correction: Make the sanitized provider responses readable from the detached review worktree. One option is to cite the Git blob ID of the captured responses in `evidence_refs`, which allows read-only inspection with `git cat-file` while H stays fixed.
- Requested evidence: Provide the event, workflow path, full head SHA, run IDs and terminal job conclusions. For abf2f58 the reported push jobs are 146822410002 and 146822410820, and the PR scope and matrix jobs are 146822469248 and 146836649907. If the source changes, collect the corresponding records for the replacement SHA.

**R4-F1** · P2 · defect · blocks readiness — Scope waits even when the push cannot supply both platform results
- Location: `agent_review/ci_scope.py:79`; acceptance: C1
- Trigger: An equal-tree PR comes from a same-repository branch outside `claude/**` with no push run for H, or the sole matching push already has a timed-out platform while its sibling is queued.
- Expected: Reserve the long result wait for a push that could still supply the pair. Start the matrix promptly when no eligible push was triggered or every matching run already has a disqualifying platform result.
- Actual: An empty run list leaves `matched` false and polls until the 45-minute deadline. An in-progress run with one terminally unusable platform and a queued sibling also sets `pending`. In both cases the PR matrix still has to run.
- Why it blocks / does not: One equal-tree PR with no eligible push can consume about 2,700 Ubuntu runner-seconds and delay both required jobs by the same interval. That one wait nearly consumes the audit's projected 2,850 net runner-seconds saved across eleven duplicates.
- Requested correction: Distinguish waiting for a viable push's results from the absence of a matching run. Account for the `claude/**` push filter and terminally unusable platform outcomes when deciding to run the PR matrix early. Continue to require affirmative exact-source proof for every skip.
- Requested evidence: With simulated GitHub responses and a clock, show prompt fallback for an ineligible head with no push run and for a sole push with one timed-out job and one queued job. Retain the case where a viable queued job completes and permits a skip.

**R4-F2** · P2 · defect · blocks readiness — The failed-summary regression shares a fixed temporary path
- Location: `agent_review/test_ci_scope.py:210`; acceptance: C1
- Trigger: Two copies of the regression overlap under the same temporary parent, or an earlier interrupted invocation left its directory behind.
- Expected: Each test owns its failing summary destination and can exercise the entry point independently of other gate runs.
- Actual: `self.repo.root.parent` is the system temporary directory. Every invocation calls `mkdir()` on its `not-a-file` child. A pre-existing file or directory there raises `FileExistsError` before the regression invokes `ci_scope.py`.
- Why it blocks / does not: Concurrent gates in separate worktrees, or a directory left by an interrupted run, can fail the required unit gate independently of the candidate's scheduling behavior.
- Requested correction: Use the fixture's private directory as the unwritable-as-a-file summary destination, or create the destination beneath that private root.
- Requested evidence: Run the focused regression with an existing `not-a-file` entry in the shared temporary parent, or run two copies concurrently. Each should reach the nonzero-exit and retained-output assertions.

#### Prior finding assessments

- **R1-F2** — `fix_rejected` — The archive race is fixed. A queued or cancelled Windows job on H cannot authorize a skip, a successful run on A cannot substitute for H, and two completed results on H do qualify. The previously requested correction to the guide's pending-check claim remains open.
- **R2-F2** — `fix_rejected` — The report now gives terminal conclusions and job IDs for both events. Those identifiers occur only in the developer report. The supplied GitHub capture and local gate receipt do not establish the hosted conclusions on abf2f58.
- **R3-F1** — `fix_verified` — The repair removes the workflow-run guard and its dispatch POST. Retrying the former recovery path can no longer enqueue another matrix. Explicit manual dispatch retains both platforms.
- **R3-F2** — `fix_verified` — The YAML slicing and Python eval are gone. The replacement exercises the real script and verifies the output retained after a summary-write failure. Its temporary-path collision is a separate defect in the replacement test.

#### Evidence assessment

- **Inspected:** The C1 mission, repository instructions, developer report, prior ledger, foreground transcript guide and candidate-bound gate evidence.; The repair diff from bb66eba to abf2f58, the complete unit workflow, `ci_scope.py`, its tests and the revised scheduling audit. The detached HEAD and its tree `1a49ab5e810c` match the reported source identity.; The historical normal and stacked draft comparison and the committed GitHub capture for 51c3cce and 3acf98f. The capture identifies terminal platform and scope outcomes on those earlier revisions.
- **Executed verification:** The controller ran `python agent_review/run_tests.py` on abf2f58. The receipt records exit 0, 460.2 seconds and an unchanged worktree. The log reports 519 tests with seven skipped. I verified its SHA-256 against the receipt.; The passing suite includes nine CI scope tests. They exercise real temporary Git checkouts, including the same source on two bases, with simulated GitHub responses. The failed-summary regression invokes the script and checks both its nonzero exit and retained `run=false` output.
- **Source inspection only:** The downstream job condition leaves the matrix eligible after a failed scope with a retained `false` output. The executed regression establishes the script's exit and output. Its downstream scheduling consequence comes from `unit.yml`.; The readiness behavior for pending optional checks, the unnecessary polling paths and the shared temporary-directory collision follow from the candidate source.
- **Required gaps:** An inspectable GitHub record of the terminal push platform jobs and PR scope and matrix outcomes on the exact submitted SHA remains missing under R2-F2.
- **Limitations:** The read-only review used the recorded gate and provider artifacts. The foreground transcript contains no hosted-check command output for abf2f58.; The audit's 11,734 gross runner-seconds are historical. The 8,880 Ubuntu seconds spent waiting and roughly 2,850 seconds of net savings are projections. Scope queueing and polling can also make PR completion later than push completion.

#### Summary

- **Delivered behavior:** An equal-tree PR can skip its matrix once a push of the same workflow on H has a completed success or failure for both platforms. Distinct integration trees retain their matrix. Pushes to `claude/**` and manual dispatch retain both platforms, and the workflow performs no automatic redispatch.
- **Scope reviewed:** Final C1 review of PR #29, focused on bb66eba..abf2f58, the four pending findings and the scheduling, test and evidence paths affected by the repair. The existing readiness consumer was inspected to resolve the disputed documentation claim.
- **Pending later-phase work:** none
- **Unresolved questions:** none
- **Remaining owner review:** After the findings close, decide whether to adopt the scheduling policy on main, weighing the projected Windows capacity savings against Ubuntu polling time.

#### Provenance (controller-recorded)

| | Requested | Observed |
|---|---|---|
| Model | `gpt-6.2-astra` | `gpt-6.2-astra` (turns ['gpt-6.2-astra']) |
| Reasoning effort | `max` | `max` (turns ['max']) |
| Sandbox / approvals | read-only / never | `read-only` / `never` |

Owner guidance bound to this review: none.

Owner amendments bound to this review: none.

Codex CLI `0.174.0`, thread `01a2518d-cd11-7973-acd8-edc8f9f60be2`, duration 536.1s, response sha256 `32d8f6a71d5fc7ae0c7a9288b7d0a688e293708bd45d900a3f0f24c865e309aa`, request `devproc-claude-factory-ci-work-20261207101050-5142-r04-5580b2`. Observed values come from the Codex session rollout's recorded thread settings, not from the model's own statements; the serving backend's model identity is not separately exposed.

<details><summary>Complete structured review (agent-review.review.v1)</summary>

```json
{
  "candidate_commit": "abf2f58d22d9dbd2d2737304def14c87000a6a4f",
  "checkpoint_id": "final",
  "checkpoint_type": "final",
  "decision": "changes_required",
  "decision_rationale": "The scheduler now preserves coverage across an archive push, and the required unit gate passed. The hosted results for this candidate still lack an inspectable provider record. The guide also overstates what readiness verifies. Two defects in the repair can waste runner time or cause a valid unit gate to fail.\n\n### Continuation for Claude\n\nKeep the tree comparison and completed platform results on H as the conditions for skipping. Start the PR matrix when the matching push cannot supply both results, and give the failed-summary test a private temporary path. Correct the guide against the existing readiness implementation. After those repairs, hold the submitted SHA fixed and make its terminal GitHub run and job responses readable in the review snapshot. Keep the work within C1 scheduling, tests, documentation and evidence.",
  "evidence_assessment": {
    "executed_verification": [
      "The controller ran `python agent_review/run_tests.py` on abf2f58. The receipt records exit 0, 460.2 seconds and an unchanged worktree. The log reports 519 tests with seven skipped. I verified its SHA-256 against the receipt.",
      "The passing suite includes nine CI scope tests. They exercise real temporary Git checkouts, including the same source on two bases, with simulated GitHub responses. The failed-summary regression invokes the script and checks both its nonzero exit and retained `run=false` output."
    ],
    "inspected": [
      "The C1 mission, repository instructions, developer report, prior ledger, foreground transcript guide and candidate-bound gate evidence.",
      "The repair diff from bb66eba to abf2f58, the complete unit workflow, `ci_scope.py`, its tests and the revised scheduling audit. The detached HEAD and its tree `1a49ab5e810c` match the reported source identity.",
      "The historical normal and stacked draft comparison and the committed GitHub capture for 51c3cce and 3acf98f. The capture identifies terminal platform and scope outcomes on those earlier revisions."
    ],
    "limitations": [
      "The read-only review used the recorded gate and provider artifacts. The foreground transcript contains no hosted-check command output for abf2f58.",
      "The audit's 11,734 gross runner-seconds are historical. The 8,880 Ubuntu seconds spent waiting and roughly 2,850 seconds of net savings are projections. Scope queueing and polling can also make PR completion later than push completion."
    ],
    "required_gaps": [
      "An inspectable GitHub record of the terminal push platform jobs and PR scope and matrix outcomes on the exact submitted SHA remains missing under R2-F2."
    ],
    "source_inspection_only": [
      "The downstream job condition leaves the matrix eligible after a failed scope with a retained `false` output. The executed regression establishes the script's exit and output. Its downstream scheduling consequence comes from `unit.yml`.",
      "The readiness behavior for pending optional checks, the unnecessary polling paths and the shared temporary-directory collision follow from the candidate source."
    ]
  },
  "findings": [
    {
      "acceptance_ids": [
        "C1"
      ],
      "actual": "The guide says every check on H must have completed and also records that main has no required contexts. In `agent_review.py` lines 6956\u20136966, completion is enforced for configured required contexts. The separate scan of all returned checks rejects listed failure conclusions. An optional pending check has no such conclusion.",
      "blocking_rationale": "The guide still tells the owner that controller readiness establishes terminal hosted coverage. A handoff can pass this part of readiness while an optional Windows job is pending. This was an explicit outstanding part of R1-F2.",
      "blocks_readiness": true,
      "category": "defect",
      "expected": "The guide accurately distinguishes the scheduler's proof before a duplicate skip from the controller's rules for pending and failed checks.",
      "id": "R1-F2",
      "location": {
        "file": "docs/CI-SCHEDULING.md",
        "line": 9
      },
      "priority": "P2",
      "requested_correction": "Correct the readiness description. Also update the workflow comment at `unit.yml` line 16 to describe completed platform results. The scheduling repair for H can stand.",
      "requested_evidence": "The revised guide should correctly predict the outcome for a pending optional Windows check on an unprotected target and for a pending required context. The existing readiness code suffices to verify that distinction.",
      "title": "The guide still says readiness waits for every check on H",
      "trigger": "An owner relies on readiness to establish Windows completion while the target has no required check contexts."
    },
    {
      "acceptance_ids": [
        "C1"
      ],
      "actual": "Only the developer report gives the outcomes for push run 47874492228 and PR run 47874509939. The committed REST capture covers two earlier SHAs. The only controller-captured execution on abf2f58 is the local unit gate, which finished before the reported Windows completion.",
      "blocking_rationale": "The mission requires each candidate to satisfy its hosted checks. The report supplies precise identifiers and terminal claims, but the review packet contains no provider response or recorded command output against which to verify them.",
      "blocks_readiness": true,
      "category": "evidence_gap",
      "expected": "The reviewer can inspect the terminal GitHub run and job records for the submitted SHA without advancing that SHA to commit its own evidence.",
      "id": "R2-F2",
      "location": {
        "file": null,
        "line": null
      },
      "priority": "P2",
      "requested_correction": "Make the sanitized provider responses readable from the detached review worktree. One option is to cite the Git blob ID of the captured responses in `evidence_refs`, which allows read-only inspection with `git cat-file` while H stays fixed.",
      "requested_evidence": "Provide the event, workflow path, full head SHA, run IDs and terminal job conclusions. For abf2f58 the reported push jobs are 146822410002 and 146822410820, and the PR scope and matrix jobs are 146822469248 and 146836649907. If the source changes, collect the corresponding records for the replacement SHA.",
      "title": "The candidate's terminal hosted results are still unverified",
      "trigger": "Final acceptance relies on the reported Linux and Windows successes and the PR matrix skip on abf2f58."
    },
    {
      "acceptance_ids": [
        "C1"
      ],
      "actual": "An empty run list leaves `matched` false and polls until the 45-minute deadline. An in-progress run with one terminally unusable platform and a queued sibling also sets `pending`. In both cases the PR matrix still has to run.",
      "blocking_rationale": "One equal-tree PR with no eligible push can consume about 2,700 Ubuntu runner-seconds and delay both required jobs by the same interval. That one wait nearly consumes the audit's projected 2,850 net runner-seconds saved across eleven duplicates.",
      "blocks_readiness": true,
      "category": "defect",
      "expected": "Reserve the long result wait for a push that could still supply the pair. Start the matrix promptly when no eligible push was triggered or every matching run already has a disqualifying platform result.",
      "id": "R4-F1",
      "location": {
        "file": "agent_review/ci_scope.py",
        "line": 79
      },
      "priority": "P2",
      "requested_correction": "Distinguish waiting for a viable push's results from the absence of a matching run. Account for the `claude/**` push filter and terminally unusable platform outcomes when deciding to run the PR matrix early. Continue to require affirmative exact-source proof for every skip.",
      "requested_evidence": "With simulated GitHub responses and a clock, show prompt fallback for an ineligible head with no push run and for a sole push with one timed-out job and one queued job. Retain the case where a viable queued job completes and permits a skip.",
      "title": "Scope waits even when the push cannot supply both platform results",
      "trigger": "An equal-tree PR comes from a same-repository branch outside `claude/**` with no push run for H, or the sole matching push already has a timed-out platform while its sibling is queued."
    },
    {
      "acceptance_ids": [
        "C1"
      ],
      "actual": "`self.repo.root.parent` is the system temporary directory. Every invocation calls `mkdir()` on its `not-a-file` child. A pre-existing file or directory there raises `FileExistsError` before the regression invokes `ci_scope.py`.",
      "blocking_rationale": "Concurrent gates in separate worktrees, or a directory left by an interrupted run, can fail the required unit gate independently of the candidate's scheduling behavior.",
      "blocks_readiness": true,
      "category": "defect",
      "expected": "Each test owns its failing summary destination and can exercise the entry point independently of other gate runs.",
      "id": "R4-F2",
      "location": {
        "file": "agent_review/test_ci_scope.py",
        "line": 210
      },
      "priority": "P2",
      "requested_correction": "Use the fixture's private directory as the unwritable-as-a-file summary destination, or create the destination beneath that private root.",
      "requested_evidence": "Run the focused regression with an existing `not-a-file` entry in the shared temporary parent, or run two copies concurrently. Each should reach the nonzero-exit and retained-output assertions.",
      "title": "The failed-summary regression shares a fixed temporary path",
      "trigger": "Two copies of the regression overlap under the same temporary parent, or an earlier interrupted invocation left its directory behind."
    }
  ],
  "prior_finding_assessments": [
    {
      "assessment": "fix_rejected",
      "finding_id": "R1-F2",
      "rationale": "The archive race is fixed. A queued or cancelled Windows job on H cannot authorize a skip, a successful run on A cannot substitute for H, and two completed results on H do qualify. The previously requested correction to the guide's pending-check claim remains open."
    },
    {
      "assessment": "fix_rejected",
      "finding_id": "R2-F2",
      "rationale": "The report now gives terminal conclusions and job IDs for both events. Those identifiers occur only in the developer report. The supplied GitHub capture and local gate receipt do not establish the hosted conclusions on abf2f58."
    },
    {
      "assessment": "fix_verified",
      "finding_id": "R3-F1",
      "rationale": "The repair removes the workflow-run guard and its dispatch POST. Retrying the former recovery path can no longer enqueue another matrix. Explicit manual dispatch retains both platforms."
    },
    {
      "assessment": "fix_verified",
      "finding_id": "R3-F2",
      "rationale": "The YAML slicing and Python eval are gone. The replacement exercises the real script and verifies the output retained after a summary-write failure. Its temporary-path collision is a separate defect in the replacement test."
    }
  ],
  "request_id": "devproc-claude-factory-ci-work-20261207101050-5142-r04-5580b2",
  "round": 4,
  "schema_version": "agent-review.review.v1",
  "summary": {
    "delivered_behavior": "An equal-tree PR can skip its matrix once a push of the same workflow on H has a completed success or failure for both platforms. Distinct integration trees retain their matrix. Pushes to `claude/**` and manual dispatch retain both platforms, and the workflow performs no automatic redispatch.",
    "pending_later_phase_work": [],
    "remaining_owner_review": [
      "After the findings close, decide whether to adopt the scheduling policy on main, weighing the projected Windows capacity savings against Ubuntu polling time."
    ],
    "scope_reviewed": "Final C1 review of PR #29, focused on bb66eba..abf2f58, the four pending findings and the scheduling, test and evidence paths affected by the repair. The existing readiness consumer was inspected to resolve the disputed documentation claim.",
    "unresolved_questions": []
  }
}
```
</details>

_Model-generated review by Codex using the requested model, posted by the agent-review controller through the owner's GitHub account. Not a human review or approval._
