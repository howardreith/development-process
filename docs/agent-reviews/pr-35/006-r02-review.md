<!-- agent-review:v1 enrollment=devproc-claude-combined-continuation-controller-20261209185704-a5d9 key=r02-review part=1/1 sha256=e00de36e336dfe6ad7484fa1e20ebf8ebc9121c93012ea7118e7213c8ca8f6e3 -->
### Codex GPT-6.2 Astra — review — round 2 — candidate `0e46d60494`

**Decision:** `changes_required` — The combined lineage, Windows cleanup repair, and platform suites are verified. Authorization can still admit unreviewed package content or give a previously enrolled child a fresh history. A committed allowance extension can also go unreported.

Continuation for Claude

Bind the package used at enrollment to the files covered by the independent review. Make that evidence usable after the owner merges the reviewed change. Establish each child's prior enrollment and consumed grants across supported state locations, reconcile contradictory ownership, and check active gates and predecessor bindings before relying on them. Protect the interval between replacing a grant file and recording that the grant committed. Exercise the cases in the findings with real temporary repositories and controller state, then repeat the required gates and hosted checks on the repaired commit. Keep the repairs within the combined #32/#34 controller and sprint authorization. Installation belongs to the owner.

#### Findings

**R1-F1** · P1 · defect · blocks readiness — A clean source-commit label still does not prove which files were reviewed
- Location: `agent_review/agent_review.py:8652`; acceptance: Later-workflow authorization 3, Later-workflow authorization 7
- Trigger: The installer includes a local workflow file that Git status omits from a checkout of reviewed H.
- Expected: The reviewed source independently establishes the identity of the installed workflow being granted.
- Actual: installed_package verifies installed files against their own manifest. reviewed_source_evidence compares the manifest's source_commit string with handoff H. Neither compares the shipped file inventory or contents with H's Git tree. An ignored workflow file can be included by workflow_files while the installer records a clean source_commit.
- Why it blocks / does not: A genuine handoff for H can authorize a fingerprint containing files outside that review.
- Requested correction: Verify the installed package's relevant file set and contents against the reviewed controller source or an independently recorded package digest derived from that source.
- Requested evidence: Use a real installation whose manifest reports clean H but whose shipped inventory differs from H. Show refusal before a grant is written and success for the matching installation.

**R1-F2** · P1 · defect · blocks readiness — Changing agent homes makes a cancelled child appear unstarted
- Location: `agent_review/agent_review.py:8588`; acceptance: Later-workflow authorization 4, Later-workflow authorization 5, Later-workflow authorization 6
- Trigger: The owner authorizes from a different agent home after cancelling a child, or the earlier controller stored that child under a custom state root.
- Expected: Whether a child has already started is a fact about the host-wide sprint that survives cancellation and a change of caller home.
- Actual: After cancellation releases the claims, sprint_child_enrollments searches only the configured state root and the current AGENT_REVIEW_HOME. For a project without a fixed state_root, changing homes loses the earlier state from both searches. The same omission applies to an older custom --state-root. The new restriction on future --state-root arguments cannot recover either history.
- Why it blocks / does not: A cancelled child can receive a second enrollment ID with empty rounds and findings.
- Requested correction: Use durable sprint-child identity across homes and reconcile earlier supported state locations. Preserve ordinary captured-workflow enrollment options where the new authorization is uninvolved.
- Requested evidence: Enroll and cancel in one agent home, then authorize and attempt enrollment from another home sharing the host directory. Cover a legacy custom state root and show that a genuinely new sibling remains eligible.

**R1-F3** · P1 · defect · blocks readiness — A missing host claim bypasses the ownership reconciliation
- Location: `agent_review/agent_review.py:8574`; acceptance: Later-workflow authorization 6, Later-workflow authorization 7
- Trigger: A host claim is lost while the enrollment and worktree marker survive, or a historical enrollment file parses as JSON of the wrong type.
- Expected: Authorization distinguishes a completed cancellation from missing claims, inconsistent markers and invalid enrollment state.
- Actual: Physical ownership is checked only when the host claim exists. A discoverable ACTIVE child with its worktree marker intact and its host claim missing becomes ordinary history. The command can grant its siblings. A matching state file containing a JSON array is silently skipped at line 8605 and can leave the child itself eligible.
- Why it blocks / does not: The owner command can commit while the records needed to establish ownership contradict one another or cannot identify an enrollment.
- Requested correction: Reconcile discovered state with claim presence, cancellation status and applicable worktree markers. Refuse an ambiguous record before appending.
- Requested evidence: Show that a surviving active state and marker without their host claim, and a malformed saved enrollment without a claim, each refuse the command with the grant history byte-identical.

**R1-F6** · P1 · defect · blocks readiness — A lost grant can still be reissued after its consumer is cancelled
- Location: `agent_review/agent_review.py:8708`; acceptance: Later-workflow authorization 4, Later-workflow authorization 7, Later-workflow authorization 9, Later-workflow authorization 10, Later-workflow authorization 12
- Trigger: Authorization history is lost after a consumer cancels and releases its host claim.
- Expected: Every consumed authorization remains identifiable during recovery, including after cancellation. Status identifies the affected child before a competing history is created.
- Actual: The append loop verifies references only in discoverable records. If a consumer was cancelled in another home, loss of the grant file permits a different sequence 1 to be issued and consumed by a sibling. Restoring the original then invalidates that sibling. sprint-status also inspects only live claims, so even a locally stored cancelled consumer can disappear from the recovery diagnosis.
- Why it blocks / does not: Two legitimate child histories can still require different digests for the same authorization sequence.
- Requested correction: Use the durable child identity from R1-F2 to reconcile consumed grant references on append and expose missing references in sprint-status.
- Requested evidence: Consume a grant, cancel that child, lose the grant file, and retry from another home. Show the affected enrollment in status, refusal to reissue, and successful sibling enrollment after restoring the original bytes.

**R1-F8** · P2 · defect · blocks readiness — An interrupt at history replacement can still hide a committed grant
- Location: `agent_review/agent_review.py:8412`; acceptance: Sprint extension committed-grant reporting
- Trigger: The history file has been replaced and the grant writer has yet to assign committed.
- Expected: Once replacement succeeds, the caller can identify the committed sequence and allowance even if Ctrl-C arrives at that boundary.
- Actual: The durable os.replace happens inside atomic_write_json. The caller sets committed only after with_sharing_retry returns. A Ctrl-C delivered as the replacement returns reaches the committed-is-None branch and propagates without printing the entry. The workflow authorization writer has the same interval.
- Why it blocks / does not: An owner who retries the apparently interrupted sprint-extend command can add the same hours twice.
- Requested correction: Protect or reconcile the handoff from durable replacement to the in-memory committed outcome for both grant writers.
- Requested evidence: Deliver SIGINT immediately after the real history replacement. Verify one durable entry, caller-visible identification of that entry and propagation of the interrupt. Retain the pre-commit refusal case.

**R2-F1** · P1 · defect · blocks readiness — Enrollment discards the package identity recorded in the grant
- Location: `agent_review/agent_review.py:8920`; acceptance: Later-workflow authorization 3, Later-workflow authorization 6, Later-workflow authorization 7
- Trigger: Two controller packages share a behavioral fingerprint and project configuration but ship different single-checkpoint plans.
- Expected: The reviewed package or equivalent verified review inputs named by the grant govern the later child's enrollment.
- Actual: The entry records package and source_commit, but bind_foreground_sprint looks up only workflow_fingerprint. That fingerprint explicitly excludes plans/. enroll loads plans/single.json from the invoking root and saves it in the child. A second package with a different checkpoint scope or exit conditions can therefore consume the first package's grant.
- Why it blocks / does not: The new child can review its contract under a plan the owner never authorized with that package.
- Requested correction: Check the authorized package identity at consumption, or independently bind and verify the review-affecting inputs excluded from the behavioral fingerprint.
- Requested evidence: Authorize one package and attempt enrollment from another with the same behavioral fingerprint and a different single plan. Show refusal before child state or claims are created.

**R2-F2** · P1 · defect · blocks readiness — Merging the controller PR makes its reviewed package ineligible
- Location: `agent_review/agent_review.py:8655`; acceptance: Later-workflow authorization 1, Later-workflow authorization 6, Later-workflow authorization 12
- Trigger: The owner installs reviewed H and authorizes the sprint after merging the controller change.
- Expected: A verified final review of the exact installed H remains usable after the owner merges it. A predecessor child still requires its current draft handoff.
- Actual: reviewed_source_evidence requires a current AWAITING_OWNER_REVIEW handoff. handoff_superseded rejects any PR state other than OPEN. An owner who merges the reviewed controller PR and then installs its exact H cannot issue the first grant, even when the completed review and archive remain verifiable.
- Why it blocks / does not: Normal completion of the controller PR disables the requested owner command for a reviewed release.
- Requested correction: Accept durable evidence of the completed review for the installed source, including a verifiable merged review. Keep the existing freshness rules for dependent child branches.
- Requested evidence: Finalize the controller fixture, simulate an owner merge preserving its reviewed source and archive, and authorize that exact package. A different source or invalid review record must still refuse.

**R2-F3** · P2 · defect · blocks readiness — Distinct valid branch names can block each other's authorization
- Location: `agent_review/agent_review.py:8607`; acceptance: Later-workflow authorization 6
- Trigger: Two declared child branches have different spellings that normalize to the same enrollment-directory prefix.
- Expected: Discovery uses the exact branch and child identity to distinguish valid siblings.
- Actual: The directory-name search maps punctuation to hyphens. Distinct permitted branches such as claude/repair-one and claude/repair.one select the same enrollment folders. When the first child has enrolled, the second finds its sibling's valid binding and rejects the entire authorization as a wrong-child record.
- Why it blocks / does not: A declared, genuinely unstarted child can be permanently blocked by a valid sibling in the frozen plan.
- Requested correction: Resolve candidate directories using the recorded repository, exact branch and sprint-child binding. Treat a verified sibling as belonging to that sibling.
- Requested evidence: Capture both branch spellings in one sprint, enroll the first, then authorize and enroll only the second. Verify both enrollment histories.

**R2-F4** · P2 · defect · blocks readiness — A gate can outlive the lock used to decide that a child is idle
- Location: `agent_review/agent_review.py:8707`; acceptance: Later-workflow authorization 7, Later-workflow authorization 8
- Trigger: A verify helper exits after its recorded gate subprocess has started.
- Expected: A live, unfinished gate of a participating child prevents authorization through completion or recovery.
- Actual: Authorization checks helper.lock. A gate subprocess can outlive the verify helper, at which point the OS releases that lock. run_gate records gate_pid for precisely this case, and unfinished_gate_runs can detect it. Authorization never consults that record.
- Why it blocks / does not: The command can report success during a participating child's live verification or restoration work.
- Requested correction: Check the controller's existing unfinished-operation evidence while holding the child locks. Refuse a surviving active gate.
- Requested evidence: Use a fixture gate whose recorded process remains alive after its helper releases the lock. Show refusal without an append and successful authorization after the gate ends.

**R2-F5** · P2 · defect · blocks readiness — Dependency checks can accept an inconsistent predecessor workflow
- Location: `agent_review/agent_review.py:8939`; acceptance: Later-workflow authorization 7, Later-workflow authorization 11
- Trigger: The predecessor's recorded authorization is missing or its grant is lost while the dependent's own grant remains intact.
- Expected: The predecessor's authorization and transition chain resolve to its recorded workflow whenever its handoff supplies the dependent's source.
- Actual: At enrollment the caller discards the workflow returned by predecessor_controller.sprint_workflow. A missing authorization reference can therefore resolve to the captured workflow while the predecessor's state is pinned to a later one. After enrollment, sprint_dependency_problem checks the handoff identifiers and PR without revalidating the predecessor's grant.
- Why it blocks / does not: A dependent child can consume or continue using a handoff whose predecessor fails its own sprint binding check.
- Requested correction: Validate the predecessor against its own pinned workflow when binding the dependency and when checking that dependency for later review or readiness.
- Requested evidence: Show refusal at enrollment for a mismatched predecessor binding. With an already enrolled dependent on an intact earlier grant, roll back the predecessor's later grant and show that the dependent cannot use that handoff until restoration.

#### Prior finding assessments

- **R1-F1** — `fix_rejected` — The raw-checkout and dirty-install refusals are exercised. The independent review still authenticates only a commit named in the manifest, leaving the installed file set unverified against that commit.
- **R1-F2** — `fix_rejected` — The cancellation fixture passes within one home. The lookup loses cancelled enrollments in other homes and legacy custom roots, and both claims have already been released.
- **R1-F3** — `fix_rejected` — lstat now distinguishes denied access from absence and present claims reach the physical-identity check. A missing host claim still skips reconciliation with surviving ownership evidence.
- **R1-F4** — `fix_verified` — The locked plan supplies the branch set and grant. The focused run covers contention on a real branch lock and an enrolled child's helper lock. R2-F4 addresses a gate that survives the process holding that lock.
- **R1-F5** — `fix_verified` — The loader checks the final entry against head_sha256. The focused damaged-history test exercises a changed final workflow, rejects the record across consumers, and checks its bytes.
- **R1-F6** — `fix_rejected` — The tested loss and restoration path works for a registered consumer. A cancelled consumer outside the scanned roots can still be omitted when issuing a competing entry, and status omits released claims.
- **R1-F7** — `fix_verified` — Both Windows interruption points now call the cleanup recorder under the interrupt hold. The candidate-bound run confirms the PID, confirmed outcome and closed attempt after reload, with recovery preserving the state despite simulated PID reuse.
- **R1-F8** — `fix_rejected` — Interrupts during lock release and status collection now produce the committed result. The same caller-visible loss remains when the interrupt arrives after durable replacement and before committed is assigned.
- **R1-F9** — `fix_verified` — The seeded fixture now checks writer completion, writer errors, the original seed and sequences 1 through 6. That fixture passed in the focused run.

#### Evidence assessment

- **Inspected:** The mission and its digest, repository instructions, operating guide, protocol, developer report, foreground transcript guide, and all nine prior findings.; The 9ff95cf..0e46d60 repair in agent_review.py, test_agent_review.py and README.md, together with the installer, plan loader, cancellation, gate tracking and dependency checks used by the repair.; The configured unit gate, test runner, hosted workflow, exact-candidate receipt and log, and both cited Git evidence blobs.
- **Executed verification:** Read-only Git comparisons confirmed the common base and both exact reviewed parents of f9a7983. The paths and added and removed lines from each reviewed source match the corresponding delta from the other parent to the merge.; The controller unit receipt binds python agent_review/run_tests.py to H. It records 552 tests, seven skips, exit 0, 408.4 seconds and an unchanged worktree. The supplied log's SHA-256 matches the receipt.; Windows acceptance blob f246fe2a4e5a6902f03954cc8c82eaebae11aeb7 records 73 portability tests with two skips, five successful PID-race repetitions, and ten passing sprint tests. It identifies confirmed cleanup for reviewer PIDs 26844 and 26072, durable unconfirmed cleanup, and a surviving unrelated process.; Hosted record cb2f849c8ff8280e786dd6e34b61e800e5421ce2 records successful Windows and Ubuntu jobs for push run 48443535253 and PR run 48443545247 at H. The push workflow runs the full suite directly on the candidate.
- **Source inspection only:** The package mismatch, cross-home cancellation, contradictory ownership, branch-name collision, surviving gate, predecessor mismatch and interrupt at history replacement were established by tracing the candidate. The focused run covers neighboring cases.
- **Required gaps:** none
- **Limitations:** The independent review used the read-only snapshot and supplied records. The suite results and hosted conclusions come from those records.; The separate Docker run and inspection of the live sprint are developer-reported. The hosted Ubuntu full-suite result supplies the Linux evidence. The focused sprint fixtures simulate GitHub and model responses.

#### Summary

- **Delivered behavior:** The merge carries both reviewed sources. Windows now persists confirmed interrupted-reviewer cleanup. The exercised sprint paths preserve elapsed accounting and child pins, reject a damaged final grant, and distinguish predecessor source from archive. The optional #34 concurrency assertion is complete.
- **Scope reviewed:** Reviewed the round 2 repair and all nine dispositions. Inspection extended to installation, plan selection, cancellation, gate-process tracking and dependency freshness because the repaired authorization relies on those paths.
- **Pending later-phase work:** none
- **Unresolved questions:** none
- **Remaining owner review:** Final acceptance and installation of the corrected combined controller, followed by any owner-selected sprint authorization or per-child activation.

#### Provenance (controller-recorded)

| | Requested | Observed |
|---|---|---|
| Model | `gpt-6.2-astra` | `gpt-6.2-astra` (turns ['gpt-6.2-astra']) |
| Reasoning effort | `max` | `max` (turns ['max']) |
| Sandbox / approvals | read-only / never | `read-only` / `never` |

Owner guidance bound to this review: none.

Owner amendments bound to this review: none.

Codex CLI `0.174.0`, thread `01a25d84-ebed-76b1-9c56-8ab171b6f959`, duration 1122.1s, response sha256 `85fdf4ea17052357424f5ba11691a9d3e755b769a8a6dc7392af52b8412fee1f`, request `devproc-claude-combined-continuation-controller-20261209185704-a5d9-r02-7e6f5e`. Observed values come from the Codex session rollout's recorded thread settings, not from the model's own statements; the serving backend's model identity is not separately exposed.

<details><summary>Complete structured review (agent-review.review.v1)</summary>

```json
{
  "candidate_commit": "0e46d60494e7d7985810fa2ff928d025c7529245",
  "checkpoint_id": "final",
  "checkpoint_type": "final",
  "decision": "changes_required",
  "decision_rationale": "The combined lineage, Windows cleanup repair, and platform suites are verified. Authorization can still admit unreviewed package content or give a previously enrolled child a fresh history. A committed allowance extension can also go unreported.\n\nContinuation for Claude\n\nBind the package used at enrollment to the files covered by the independent review. Make that evidence usable after the owner merges the reviewed change. Establish each child's prior enrollment and consumed grants across supported state locations, reconcile contradictory ownership, and check active gates and predecessor bindings before relying on them. Protect the interval between replacing a grant file and recording that the grant committed. Exercise the cases in the findings with real temporary repositories and controller state, then repeat the required gates and hosted checks on the repaired commit. Keep the repairs within the combined #32/#34 controller and sprint authorization. Installation belongs to the owner.",
  "evidence_assessment": {
    "executed_verification": [
      "Read-only Git comparisons confirmed the common base and both exact reviewed parents of f9a7983. The paths and added and removed lines from each reviewed source match the corresponding delta from the other parent to the merge.",
      "The controller unit receipt binds python agent_review/run_tests.py to H. It records 552 tests, seven skips, exit 0, 408.4 seconds and an unchanged worktree. The supplied log's SHA-256 matches the receipt.",
      "Windows acceptance blob f246fe2a4e5a6902f03954cc8c82eaebae11aeb7 records 73 portability tests with two skips, five successful PID-race repetitions, and ten passing sprint tests. It identifies confirmed cleanup for reviewer PIDs 26844 and 26072, durable unconfirmed cleanup, and a surviving unrelated process.",
      "Hosted record cb2f849c8ff8280e786dd6e34b61e800e5421ce2 records successful Windows and Ubuntu jobs for push run 48443535253 and PR run 48443545247 at H. The push workflow runs the full suite directly on the candidate."
    ],
    "inspected": [
      "The mission and its digest, repository instructions, operating guide, protocol, developer report, foreground transcript guide, and all nine prior findings.",
      "The 9ff95cf..0e46d60 repair in agent_review.py, test_agent_review.py and README.md, together with the installer, plan loader, cancellation, gate tracking and dependency checks used by the repair.",
      "The configured unit gate, test runner, hosted workflow, exact-candidate receipt and log, and both cited Git evidence blobs."
    ],
    "limitations": [
      "The independent review used the read-only snapshot and supplied records. The suite results and hosted conclusions come from those records.",
      "The separate Docker run and inspection of the live sprint are developer-reported. The hosted Ubuntu full-suite result supplies the Linux evidence. The focused sprint fixtures simulate GitHub and model responses."
    ],
    "required_gaps": [],
    "source_inspection_only": [
      "The package mismatch, cross-home cancellation, contradictory ownership, branch-name collision, surviving gate, predecessor mismatch and interrupt at history replacement were established by tracing the candidate. The focused run covers neighboring cases."
    ]
  },
  "findings": [
    {
      "acceptance_ids": [
        "Later-workflow authorization 3",
        "Later-workflow authorization 7"
      ],
      "actual": "installed_package verifies installed files against their own manifest. reviewed_source_evidence compares the manifest's source_commit string with handoff H. Neither compares the shipped file inventory or contents with H's Git tree. An ignored workflow file can be included by workflow_files while the installer records a clean source_commit.",
      "blocking_rationale": "A genuine handoff for H can authorize a fingerprint containing files outside that review.",
      "blocks_readiness": true,
      "category": "defect",
      "expected": "The reviewed source independently establishes the identity of the installed workflow being granted.",
      "id": "R1-F1",
      "location": {
        "file": "agent_review/agent_review.py",
        "line": 8652
      },
      "priority": "P1",
      "requested_correction": "Verify the installed package's relevant file set and contents against the reviewed controller source or an independently recorded package digest derived from that source.",
      "requested_evidence": "Use a real installation whose manifest reports clean H but whose shipped inventory differs from H. Show refusal before a grant is written and success for the matching installation.",
      "title": "A clean source-commit label still does not prove which files were reviewed",
      "trigger": "The installer includes a local workflow file that Git status omits from a checkout of reviewed H."
    },
    {
      "acceptance_ids": [
        "Later-workflow authorization 4",
        "Later-workflow authorization 5",
        "Later-workflow authorization 6"
      ],
      "actual": "After cancellation releases the claims, sprint_child_enrollments searches only the configured state root and the current AGENT_REVIEW_HOME. For a project without a fixed state_root, changing homes loses the earlier state from both searches. The same omission applies to an older custom --state-root. The new restriction on future --state-root arguments cannot recover either history.",
      "blocking_rationale": "A cancelled child can receive a second enrollment ID with empty rounds and findings.",
      "blocks_readiness": true,
      "category": "defect",
      "expected": "Whether a child has already started is a fact about the host-wide sprint that survives cancellation and a change of caller home.",
      "id": "R1-F2",
      "location": {
        "file": "agent_review/agent_review.py",
        "line": 8588
      },
      "priority": "P1",
      "requested_correction": "Use durable sprint-child identity across homes and reconcile earlier supported state locations. Preserve ordinary captured-workflow enrollment options where the new authorization is uninvolved.",
      "requested_evidence": "Enroll and cancel in one agent home, then authorize and attempt enrollment from another home sharing the host directory. Cover a legacy custom state root and show that a genuinely new sibling remains eligible.",
      "title": "Changing agent homes makes a cancelled child appear unstarted",
      "trigger": "The owner authorizes from a different agent home after cancelling a child, or the earlier controller stored that child under a custom state root."
    },
    {
      "acceptance_ids": [
        "Later-workflow authorization 6",
        "Later-workflow authorization 7"
      ],
      "actual": "Physical ownership is checked only when the host claim exists. A discoverable ACTIVE child with its worktree marker intact and its host claim missing becomes ordinary history. The command can grant its siblings. A matching state file containing a JSON array is silently skipped at line 8605 and can leave the child itself eligible.",
      "blocking_rationale": "The owner command can commit while the records needed to establish ownership contradict one another or cannot identify an enrollment.",
      "blocks_readiness": true,
      "category": "defect",
      "expected": "Authorization distinguishes a completed cancellation from missing claims, inconsistent markers and invalid enrollment state.",
      "id": "R1-F3",
      "location": {
        "file": "agent_review/agent_review.py",
        "line": 8574
      },
      "priority": "P1",
      "requested_correction": "Reconcile discovered state with claim presence, cancellation status and applicable worktree markers. Refuse an ambiguous record before appending.",
      "requested_evidence": "Show that a surviving active state and marker without their host claim, and a malformed saved enrollment without a claim, each refuse the command with the grant history byte-identical.",
      "title": "A missing host claim bypasses the ownership reconciliation",
      "trigger": "A host claim is lost while the enrollment and worktree marker survive, or a historical enrollment file parses as JSON of the wrong type."
    },
    {
      "acceptance_ids": [
        "Later-workflow authorization 4",
        "Later-workflow authorization 7",
        "Later-workflow authorization 9",
        "Later-workflow authorization 10",
        "Later-workflow authorization 12"
      ],
      "actual": "The append loop verifies references only in discoverable records. If a consumer was cancelled in another home, loss of the grant file permits a different sequence 1 to be issued and consumed by a sibling. Restoring the original then invalidates that sibling. sprint-status also inspects only live claims, so even a locally stored cancelled consumer can disappear from the recovery diagnosis.",
      "blocking_rationale": "Two legitimate child histories can still require different digests for the same authorization sequence.",
      "blocks_readiness": true,
      "category": "defect",
      "expected": "Every consumed authorization remains identifiable during recovery, including after cancellation. Status identifies the affected child before a competing history is created.",
      "id": "R1-F6",
      "location": {
        "file": "agent_review/agent_review.py",
        "line": 8708
      },
      "priority": "P1",
      "requested_correction": "Use the durable child identity from R1-F2 to reconcile consumed grant references on append and expose missing references in sprint-status.",
      "requested_evidence": "Consume a grant, cancel that child, lose the grant file, and retry from another home. Show the affected enrollment in status, refusal to reissue, and successful sibling enrollment after restoring the original bytes.",
      "title": "A lost grant can still be reissued after its consumer is cancelled",
      "trigger": "Authorization history is lost after a consumer cancels and releases its host claim."
    },
    {
      "acceptance_ids": [
        "Sprint extension committed-grant reporting"
      ],
      "actual": "The durable os.replace happens inside atomic_write_json. The caller sets committed only after with_sharing_retry returns. A Ctrl-C delivered as the replacement returns reaches the committed-is-None branch and propagates without printing the entry. The workflow authorization writer has the same interval.",
      "blocking_rationale": "An owner who retries the apparently interrupted sprint-extend command can add the same hours twice.",
      "blocks_readiness": true,
      "category": "defect",
      "expected": "Once replacement succeeds, the caller can identify the committed sequence and allowance even if Ctrl-C arrives at that boundary.",
      "id": "R1-F8",
      "location": {
        "file": "agent_review/agent_review.py",
        "line": 8412
      },
      "priority": "P2",
      "requested_correction": "Protect or reconcile the handoff from durable replacement to the in-memory committed outcome for both grant writers.",
      "requested_evidence": "Deliver SIGINT immediately after the real history replacement. Verify one durable entry, caller-visible identification of that entry and propagation of the interrupt. Retain the pre-commit refusal case.",
      "title": "An interrupt at history replacement can still hide a committed grant",
      "trigger": "The history file has been replaced and the grant writer has yet to assign committed."
    },
    {
      "acceptance_ids": [
        "Later-workflow authorization 3",
        "Later-workflow authorization 6",
        "Later-workflow authorization 7"
      ],
      "actual": "The entry records package and source_commit, but bind_foreground_sprint looks up only workflow_fingerprint. That fingerprint explicitly excludes plans/. enroll loads plans/single.json from the invoking root and saves it in the child. A second package with a different checkpoint scope or exit conditions can therefore consume the first package's grant.",
      "blocking_rationale": "The new child can review its contract under a plan the owner never authorized with that package.",
      "blocks_readiness": true,
      "category": "defect",
      "expected": "The reviewed package or equivalent verified review inputs named by the grant govern the later child's enrollment.",
      "id": "R2-F1",
      "location": {
        "file": "agent_review/agent_review.py",
        "line": 8920
      },
      "priority": "P1",
      "requested_correction": "Check the authorized package identity at consumption, or independently bind and verify the review-affecting inputs excluded from the behavioral fingerprint.",
      "requested_evidence": "Authorize one package and attempt enrollment from another with the same behavioral fingerprint and a different single plan. Show refusal before child state or claims are created.",
      "title": "Enrollment discards the package identity recorded in the grant",
      "trigger": "Two controller packages share a behavioral fingerprint and project configuration but ship different single-checkpoint plans."
    },
    {
      "acceptance_ids": [
        "Later-workflow authorization 1",
        "Later-workflow authorization 6",
        "Later-workflow authorization 12"
      ],
      "actual": "reviewed_source_evidence requires a current AWAITING_OWNER_REVIEW handoff. handoff_superseded rejects any PR state other than OPEN. An owner who merges the reviewed controller PR and then installs its exact H cannot issue the first grant, even when the completed review and archive remain verifiable.",
      "blocking_rationale": "Normal completion of the controller PR disables the requested owner command for a reviewed release.",
      "blocks_readiness": true,
      "category": "defect",
      "expected": "A verified final review of the exact installed H remains usable after the owner merges it. A predecessor child still requires its current draft handoff.",
      "id": "R2-F2",
      "location": {
        "file": "agent_review/agent_review.py",
        "line": 8655
      },
      "priority": "P1",
      "requested_correction": "Accept durable evidence of the completed review for the installed source, including a verifiable merged review. Keep the existing freshness rules for dependent child branches.",
      "requested_evidence": "Finalize the controller fixture, simulate an owner merge preserving its reviewed source and archive, and authorize that exact package. A different source or invalid review record must still refuse.",
      "title": "Merging the controller PR makes its reviewed package ineligible",
      "trigger": "The owner installs reviewed H and authorizes the sprint after merging the controller change."
    },
    {
      "acceptance_ids": [
        "Later-workflow authorization 6"
      ],
      "actual": "The directory-name search maps punctuation to hyphens. Distinct permitted branches such as claude/repair-one and claude/repair.one select the same enrollment folders. When the first child has enrolled, the second finds its sibling's valid binding and rejects the entire authorization as a wrong-child record.",
      "blocking_rationale": "A declared, genuinely unstarted child can be permanently blocked by a valid sibling in the frozen plan.",
      "blocks_readiness": true,
      "category": "defect",
      "expected": "Discovery uses the exact branch and child identity to distinguish valid siblings.",
      "id": "R2-F3",
      "location": {
        "file": "agent_review/agent_review.py",
        "line": 8607
      },
      "priority": "P2",
      "requested_correction": "Resolve candidate directories using the recorded repository, exact branch and sprint-child binding. Treat a verified sibling as belonging to that sibling.",
      "requested_evidence": "Capture both branch spellings in one sprint, enroll the first, then authorize and enroll only the second. Verify both enrollment histories.",
      "title": "Distinct valid branch names can block each other's authorization",
      "trigger": "Two declared child branches have different spellings that normalize to the same enrollment-directory prefix."
    },
    {
      "acceptance_ids": [
        "Later-workflow authorization 7",
        "Later-workflow authorization 8"
      ],
      "actual": "Authorization checks helper.lock. A gate subprocess can outlive the verify helper, at which point the OS releases that lock. run_gate records gate_pid for precisely this case, and unfinished_gate_runs can detect it. Authorization never consults that record.",
      "blocking_rationale": "The command can report success during a participating child's live verification or restoration work.",
      "blocks_readiness": true,
      "category": "defect",
      "expected": "A live, unfinished gate of a participating child prevents authorization through completion or recovery.",
      "id": "R2-F4",
      "location": {
        "file": "agent_review/agent_review.py",
        "line": 8707
      },
      "priority": "P2",
      "requested_correction": "Check the controller's existing unfinished-operation evidence while holding the child locks. Refuse a surviving active gate.",
      "requested_evidence": "Use a fixture gate whose recorded process remains alive after its helper releases the lock. Show refusal without an append and successful authorization after the gate ends.",
      "title": "A gate can outlive the lock used to decide that a child is idle",
      "trigger": "A verify helper exits after its recorded gate subprocess has started."
    },
    {
      "acceptance_ids": [
        "Later-workflow authorization 7",
        "Later-workflow authorization 11"
      ],
      "actual": "At enrollment the caller discards the workflow returned by predecessor_controller.sprint_workflow. A missing authorization reference can therefore resolve to the captured workflow while the predecessor's state is pinned to a later one. After enrollment, sprint_dependency_problem checks the handoff identifiers and PR without revalidating the predecessor's grant.",
      "blocking_rationale": "A dependent child can consume or continue using a handoff whose predecessor fails its own sprint binding check.",
      "blocks_readiness": true,
      "category": "defect",
      "expected": "The predecessor's authorization and transition chain resolve to its recorded workflow whenever its handoff supplies the dependent's source.",
      "id": "R2-F5",
      "location": {
        "file": "agent_review/agent_review.py",
        "line": 8939
      },
      "priority": "P2",
      "requested_correction": "Validate the predecessor against its own pinned workflow when binding the dependency and when checking that dependency for later review or readiness.",
      "requested_evidence": "Show refusal at enrollment for a mismatched predecessor binding. With an already enrolled dependent on an intact earlier grant, roll back the predecessor's later grant and show that the dependent cannot use that handoff until restoration.",
      "title": "Dependency checks can accept an inconsistent predecessor workflow",
      "trigger": "The predecessor's recorded authorization is missing or its grant is lost while the dependent's own grant remains intact."
    }
  ],
  "prior_finding_assessments": [
    {
      "assessment": "fix_rejected",
      "finding_id": "R1-F1",
      "rationale": "The raw-checkout and dirty-install refusals are exercised. The independent review still authenticates only a commit named in the manifest, leaving the installed file set unverified against that commit."
    },
    {
      "assessment": "fix_rejected",
      "finding_id": "R1-F2",
      "rationale": "The cancellation fixture passes within one home. The lookup loses cancelled enrollments in other homes and legacy custom roots, and both claims have already been released."
    },
    {
      "assessment": "fix_rejected",
      "finding_id": "R1-F3",
      "rationale": "lstat now distinguishes denied access from absence and present claims reach the physical-identity check. A missing host claim still skips reconciliation with surviving ownership evidence."
    },
    {
      "assessment": "fix_verified",
      "finding_id": "R1-F4",
      "rationale": "The locked plan supplies the branch set and grant. The focused run covers contention on a real branch lock and an enrolled child's helper lock. R2-F4 addresses a gate that survives the process holding that lock."
    },
    {
      "assessment": "fix_verified",
      "finding_id": "R1-F5",
      "rationale": "The loader checks the final entry against head_sha256. The focused damaged-history test exercises a changed final workflow, rejects the record across consumers, and checks its bytes."
    },
    {
      "assessment": "fix_rejected",
      "finding_id": "R1-F6",
      "rationale": "The tested loss and restoration path works for a registered consumer. A cancelled consumer outside the scanned roots can still be omitted when issuing a competing entry, and status omits released claims."
    },
    {
      "assessment": "fix_verified",
      "finding_id": "R1-F7",
      "rationale": "Both Windows interruption points now call the cleanup recorder under the interrupt hold. The candidate-bound run confirms the PID, confirmed outcome and closed attempt after reload, with recovery preserving the state despite simulated PID reuse."
    },
    {
      "assessment": "fix_rejected",
      "finding_id": "R1-F8",
      "rationale": "Interrupts during lock release and status collection now produce the committed result. The same caller-visible loss remains when the interrupt arrives after durable replacement and before committed is assigned."
    },
    {
      "assessment": "fix_verified",
      "finding_id": "R1-F9",
      "rationale": "The seeded fixture now checks writer completion, writer errors, the original seed and sequences 1 through 6. That fixture passed in the focused run."
    }
  ],
  "request_id": "devproc-claude-combined-continuation-controller-20261209185704-a5d9-r02-7e6f5e",
  "round": 2,
  "schema_version": "agent-review.review.v1",
  "summary": {
    "delivered_behavior": "The merge carries both reviewed sources. Windows now persists confirmed interrupted-reviewer cleanup. The exercised sprint paths preserve elapsed accounting and child pins, reject a damaged final grant, and distinguish predecessor source from archive. The optional #34 concurrency assertion is complete.",
    "pending_later_phase_work": [],
    "remaining_owner_review": [
      "Final acceptance and installation of the corrected combined controller, followed by any owner-selected sprint authorization or per-child activation."
    ],
    "scope_reviewed": "Reviewed the round 2 repair and all nine dispositions. Inspection extended to installation, plan selection, cancellation, gate-process tracking and dependency freshness because the repaired authorization relies on those paths.",
    "unresolved_questions": []
  }
}
```
</details>

_Model-generated review by Codex using the requested model, posted by the agent-review controller through the owner's GitHub account. Not a human review or approval._
