<!-- agent-review:v1 enrollment=devproc-claude-machine-portability-20261127213301-ca87 key=r12-review part=1/1 sha256=d98bf871332306d07802bdf2ed087a5a0282075b8eca202dbb707d226d51fce0 -->
### Codex GPT-6.2 Astra — review — round 12 — candidate `6b421955eb`

**Decision:** `changes_required` — Both round 11 fixes are verified. Two Windows path-selection cases still block readiness. Enrollment can replace a working executable named by its full path with a sibling wrapper. It can also permanently select an incomplete file and overlook a wrapper installed later.

Continuation for Claude

Correct the enrollment-time choice for explicit Windows paths. Preserve an existing native executable named in full, including a filename with a custom suffix. Keep an unresolved command stem eligible for a later wrapper when its occupant cannot be identified as a native executable. Limit the change to the shared matcher, its documentation and its behavior tests. The existing renamed where.exe and recording .cmd fixtures can demonstrate both which path is saved and which child answers. Run the required unit gate through verify on the committed and pushed correction.

#### Findings

**R12-F1** · P2 · defect · blocks readiness — An explicit native filename can be replaced by a sibling wrapper at enrollment
- Location: `agent_review/agent_review.py:334`; acceptance: 2, 3
- Trigger: Without a machine profile, configure an absolute reviewer.executable ending in codex.bin. Put a runnable native codex.bin and a codex.bin.cmd beside each other, with .CMD in PATHEXT and .BIN absent.
- Expected: The absolute path continues to launch the native codex.bin. The base controller passed that path directly to the process launcher, and the gated renamed-native fixture establishes that Windows can run the file.
- Actual: with_pathext finds codex.bin.cmd before match_executable examines the native file at the configured path. Enrollment then marks the wrapper as selected. The existing native-fallback test sets PATHEXT to .EXE at enrollment, which makes the competing .cmd invisible during that choice.
- Why it blocks / does not: An existing project can launch a different reviewer after the controller upgrade even though its configuration and both installed files are identical.
- Requested correction: Honor an existing native executable named by an explicit path before completing that filename with a PATHEXT suffix. Preserve suffix completion for unresolved command stems.
- Requested evidence: Use the existing renamed where.exe and recording codex.bin.cmd together, with .CMD present and .BIN absent at enrollment. Configure the absolute codex.bin path. Verify the saved filename, the diagnostic path, the native child's response and an empty wrapper log.

**R12-F2** · P2 · defect · blocks readiness — A two-byte MZ file is permanently pinned as a native program
- Location: `agent_review/agent_review.py:243`; acceptance: 3
- Trigger: Enroll with tools\codex as the reviewer while the extensionless file contains only an incomplete MZ header. Install tools\codex.cmd before the next review.
- Expected: An incomplete file at the stem leaves suffix lookup available. Once codex.cmd is installed, diagnostics report it and the reviewer receives its version response.
- Actual: is_native_program accepts the first two bytes alone. match_executable therefore sets executable_selected on the incomplete file. A fresh reviewer uses that saved filename directly and skips the installed wrapper.
- Why it blocks / does not: A partial installation can leave an enrollment unable to start its reviewer after the Windows wrapper becomes available.
- Requested correction: Give a fallback file the permanent selection marker only when it can be identified as a native executable. Leave the stem open when the header is inconclusive, and update the match_executable docstring to describe that rule.
- Requested evidence: Use the late-install fixture with an extensionless file containing only the two MZ bytes before enrollment. Verify that the stem has no selection marker and that a fresh reviewer reaches the later .cmd. Retain the passing real-native fallback case.

**R12-F3** · P3 · optional_polish · non-blocking — The new late-install test depends on the host's extension order
- Location: `agent_review/test_agent_review.py:2026`; acceptance: 6
- Trigger: Run test_a_text_launcher_at_enrollment_leaves_the_stem_open with .PY ahead of .CMD in PATHEXT.
- Expected: The late-install test establishes the extension order needed for its .cmd assertion.
- Actual: command_shim creates both codex.py and codex.cmd. The test inherits PATHEXT, so a host that lists .PY first selects the Python file and fails the wrapper-path assertion.
- Why it blocks / does not: The gate establishes the intended .cmd behavior on the recorded host. This affects the fixture's repeatability.
- Requested correction: Set PATHEXT explicitly around the fixture's enrollment and reload, as the compound-extension test already does.
- Requested evidence: Run the focused test from a shell with .PY ahead of .CMD and confirm that the fixture still reaches its intended wrapper.

#### Prior finding assessments

- **R11-F1** — `fix_verified` — The gated fixture creates the extensionless shell launcher before enrollment and verifies that the stem has no selection marker. After installing codex.cmd, it reloads from another directory, reports the wrapper path and receives the wrapper's version response.
- **R11-F2** — `fix_verified` — The shared predicate now matches the complete .TOOL.BIN extension case-insensitively. With that entry active, the gated fixture saves and reports the native filename, runs the renamed where.exe successfully, resolves the same bare filename through PATH and records no sibling-wrapper call.

#### Evidence assessment

- **Inspected:** The enrolled mission, repository instructions, operating guide, protocol, full feature diff, round 11 correction diff, developer dispositions and prior-findings ledger.; The executable matcher and its enrollment, reload, diagnostic and launch callers, alongside the Windows fixtures and candidate-bound gate evidence.
- **Executed verification:** Confirmed that the detached HEAD and the local origin/claude/machine-portability ref both identify the requested candidate. The mission digest and gate-log checksum match the supplied records.; The controller's unit receipt records exit code 0, an unchanged worktree and 1241.9 seconds on this candidate. The log reports 368 tests run with one skip.; The gate records both round 11 regression tests passing. It also records passing tests for the reviewer child environment, permitted and refused profile settings, drift and refresh, onboarding defaults, and machine diagnostics.
- **Source inspection only:** Traced both outstanding selection cases through with_pathext, match_executable and resolve_exe. The gate exercises neighboring cases, but neither outstanding trigger.; Verified that preflight and review use the same CodexReviewer child environment and that provenance lookup reads sessions under the configured home. Inspected the new-machine setup and login instructions.
- **Required gaps:** Demonstrate that a working native file named by an absolute path retains precedence over its sibling wrapper when its custom suffix is absent from PATHEXT.; Demonstrate that an incomplete file at a command stem leaves a subsequently installed Windows wrapper discoverable.
- **Limitations:** The read-only review used the controller's recorded gate execution. Model and GitHub responses in the unit suite were simulated. The real-model smoke was the single skipped test.; The foreground transcript was withheld. The separately reported 45-test focused run has no independent execution record in the supplied inputs.

#### Summary

- **Delivered behavior:** The controller applies the three allowed machine-profile overrides, records the effective project at enrollment, reports profile drift, supplies portable onboarding defaults and passes the configured CODEX_HOME to reviewer processes. The setup guide documents the dedicated-home login and onboarding commands.
- **Scope reviewed:** All seven machine-portability requirements for draft PR #9, with correction-round inspection focused on executable selection, its callers and the evidence for both pending findings.
- **Pending later-phase work:** none
- **Unresolved questions:** none
- **Remaining owner review:** After a corrected final candidate passes review, decide whether to accept and install it on the owner's machines and whether to refresh any existing enrollment.

#### Provenance (controller-recorded)

| | Requested | Observed |
|---|---|---|
| Model | `gpt-6.2-astra` | `gpt-6.2-astra` (turns ['gpt-6.2-astra']) |
| Reasoning effort | `max` | `max` (turns ['max']) |
| Sandbox / approvals | read-only / never | `read-only` / `never` |

Owner guidance bound to this review: none.

Owner amendments bound to this review: none.

Codex CLI `0.166.0`, thread `01a222c5-1c75-73a0-8a64-d0d3c109e728`, duration 572.7s, response sha256 `c6982d9fe9f19267ab8d562c70e1b43d39c2183cb2b8fd9c2c4de1eebb5cb5a7`, request `devproc-claude-machine-portability-20261127213301-ca87-r12-30b621`. Observed values come from the Codex session rollout's recorded thread settings, not from the model's own statements; the serving backend's model identity is not separately exposed.

<details><summary>Complete structured review (agent-review.review.v1)</summary>

```json
{
  "candidate_commit": "6b421955eb649b9218c2c9c5ca89add225d59a7a",
  "checkpoint_id": "final",
  "checkpoint_type": "final",
  "decision": "changes_required",
  "decision_rationale": "Both round 11 fixes are verified. Two Windows path-selection cases still block readiness. Enrollment can replace a working executable named by its full path with a sibling wrapper. It can also permanently select an incomplete file and overlook a wrapper installed later.\n\nContinuation for Claude\n\nCorrect the enrollment-time choice for explicit Windows paths. Preserve an existing native executable named in full, including a filename with a custom suffix. Keep an unresolved command stem eligible for a later wrapper when its occupant cannot be identified as a native executable. Limit the change to the shared matcher, its documentation and its behavior tests. The existing renamed where.exe and recording .cmd fixtures can demonstrate both which path is saved and which child answers. Run the required unit gate through verify on the committed and pushed correction.",
  "evidence_assessment": {
    "executed_verification": [
      "Confirmed that the detached HEAD and the local origin/claude/machine-portability ref both identify the requested candidate. The mission digest and gate-log checksum match the supplied records.",
      "The controller's unit receipt records exit code 0, an unchanged worktree and 1241.9 seconds on this candidate. The log reports 368 tests run with one skip.",
      "The gate records both round 11 regression tests passing. It also records passing tests for the reviewer child environment, permitted and refused profile settings, drift and refresh, onboarding defaults, and machine diagnostics."
    ],
    "inspected": [
      "The enrolled mission, repository instructions, operating guide, protocol, full feature diff, round 11 correction diff, developer dispositions and prior-findings ledger.",
      "The executable matcher and its enrollment, reload, diagnostic and launch callers, alongside the Windows fixtures and candidate-bound gate evidence."
    ],
    "limitations": [
      "The read-only review used the controller's recorded gate execution. Model and GitHub responses in the unit suite were simulated. The real-model smoke was the single skipped test.",
      "The foreground transcript was withheld. The separately reported 45-test focused run has no independent execution record in the supplied inputs."
    ],
    "required_gaps": [
      "Demonstrate that a working native file named by an absolute path retains precedence over its sibling wrapper when its custom suffix is absent from PATHEXT.",
      "Demonstrate that an incomplete file at a command stem leaves a subsequently installed Windows wrapper discoverable."
    ],
    "source_inspection_only": [
      "Traced both outstanding selection cases through with_pathext, match_executable and resolve_exe. The gate exercises neighboring cases, but neither outstanding trigger.",
      "Verified that preflight and review use the same CodexReviewer child environment and that provenance lookup reads sessions under the configured home. Inspected the new-machine setup and login instructions."
    ]
  },
  "findings": [
    {
      "acceptance_ids": [
        "2",
        "3"
      ],
      "actual": "with_pathext finds codex.bin.cmd before match_executable examines the native file at the configured path. Enrollment then marks the wrapper as selected. The existing native-fallback test sets PATHEXT to .EXE at enrollment, which makes the competing .cmd invisible during that choice.",
      "blocking_rationale": "An existing project can launch a different reviewer after the controller upgrade even though its configuration and both installed files are identical.",
      "blocks_readiness": true,
      "category": "defect",
      "expected": "The absolute path continues to launch the native codex.bin. The base controller passed that path directly to the process launcher, and the gated renamed-native fixture establishes that Windows can run the file.",
      "id": "R12-F1",
      "location": {
        "file": "agent_review/agent_review.py",
        "line": 334
      },
      "priority": "P2",
      "requested_correction": "Honor an existing native executable named by an explicit path before completing that filename with a PATHEXT suffix. Preserve suffix completion for unresolved command stems.",
      "requested_evidence": "Use the existing renamed where.exe and recording codex.bin.cmd together, with .CMD present and .BIN absent at enrollment. Configure the absolute codex.bin path. Verify the saved filename, the diagnostic path, the native child's response and an empty wrapper log.",
      "title": "An explicit native filename can be replaced by a sibling wrapper at enrollment",
      "trigger": "Without a machine profile, configure an absolute reviewer.executable ending in codex.bin. Put a runnable native codex.bin and a codex.bin.cmd beside each other, with .CMD in PATHEXT and .BIN absent."
    },
    {
      "acceptance_ids": [
        "3"
      ],
      "actual": "is_native_program accepts the first two bytes alone. match_executable therefore sets executable_selected on the incomplete file. A fresh reviewer uses that saved filename directly and skips the installed wrapper.",
      "blocking_rationale": "A partial installation can leave an enrollment unable to start its reviewer after the Windows wrapper becomes available.",
      "blocks_readiness": true,
      "category": "defect",
      "expected": "An incomplete file at the stem leaves suffix lookup available. Once codex.cmd is installed, diagnostics report it and the reviewer receives its version response.",
      "id": "R12-F2",
      "location": {
        "file": "agent_review/agent_review.py",
        "line": 243
      },
      "priority": "P2",
      "requested_correction": "Give a fallback file the permanent selection marker only when it can be identified as a native executable. Leave the stem open when the header is inconclusive, and update the match_executable docstring to describe that rule.",
      "requested_evidence": "Use the late-install fixture with an extensionless file containing only the two MZ bytes before enrollment. Verify that the stem has no selection marker and that a fresh reviewer reaches the later .cmd. Retain the passing real-native fallback case.",
      "title": "A two-byte MZ file is permanently pinned as a native program",
      "trigger": "Enroll with tools\\codex as the reviewer while the extensionless file contains only an incomplete MZ header. Install tools\\codex.cmd before the next review."
    },
    {
      "acceptance_ids": [
        "6"
      ],
      "actual": "command_shim creates both codex.py and codex.cmd. The test inherits PATHEXT, so a host that lists .PY first selects the Python file and fails the wrapper-path assertion.",
      "blocking_rationale": "The gate establishes the intended .cmd behavior on the recorded host. This affects the fixture's repeatability.",
      "blocks_readiness": false,
      "category": "optional_polish",
      "expected": "The late-install test establishes the extension order needed for its .cmd assertion.",
      "id": "R12-F3",
      "location": {
        "file": "agent_review/test_agent_review.py",
        "line": 2026
      },
      "priority": "P3",
      "requested_correction": "Set PATHEXT explicitly around the fixture's enrollment and reload, as the compound-extension test already does.",
      "requested_evidence": "Run the focused test from a shell with .PY ahead of .CMD and confirm that the fixture still reaches its intended wrapper.",
      "title": "The new late-install test depends on the host's extension order",
      "trigger": "Run test_a_text_launcher_at_enrollment_leaves_the_stem_open with .PY ahead of .CMD in PATHEXT."
    }
  ],
  "prior_finding_assessments": [
    {
      "assessment": "fix_verified",
      "finding_id": "R11-F1",
      "rationale": "The gated fixture creates the extensionless shell launcher before enrollment and verifies that the stem has no selection marker. After installing codex.cmd, it reloads from another directory, reports the wrapper path and receives the wrapper's version response."
    },
    {
      "assessment": "fix_verified",
      "finding_id": "R11-F2",
      "rationale": "The shared predicate now matches the complete .TOOL.BIN extension case-insensitively. With that entry active, the gated fixture saves and reports the native filename, runs the renamed where.exe successfully, resolves the same bare filename through PATH and records no sibling-wrapper call."
    }
  ],
  "request_id": "devproc-claude-machine-portability-20261127213301-ca87-r12-30b621",
  "round": 12,
  "schema_version": "agent-review.review.v1",
  "summary": {
    "delivered_behavior": "The controller applies the three allowed machine-profile overrides, records the effective project at enrollment, reports profile drift, supplies portable onboarding defaults and passes the configured CODEX_HOME to reviewer processes. The setup guide documents the dedicated-home login and onboarding commands.",
    "pending_later_phase_work": [],
    "remaining_owner_review": [
      "After a corrected final candidate passes review, decide whether to accept and install it on the owner's machines and whether to refresh any existing enrollment."
    ],
    "scope_reviewed": "All seven machine-portability requirements for draft PR #9, with correction-round inspection focused on executable selection, its callers and the evidence for both pending findings.",
    "unresolved_questions": []
  }
}
```
</details>

_Model-generated review by Codex using the requested model, posted by the agent-review controller through the owner's GitHub account. Not a human review or approval._
