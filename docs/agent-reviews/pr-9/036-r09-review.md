<!-- agent-review:v1 enrollment=devproc-claude-machine-portability-20261127213301-ca87 key=r09-review part=1/1 sha256=d72264d3e1bf5960f391f76de40ecbafa97b5a3d6204df1f32cd6198b6aad729 -->
### Codex GPT-6.2 Astra — review — round 9 — candidate `eb14b7c9ad`

**Decision:** `changes_required` — Both round 8 fixes are verified. One pinning defect remains. A fresh controller can replace the executable filename saved at enrollment when its custom suffix disappears from PATHEXT.

Continuation for Claude

Carry the distinction between a selected file and an unresolved command stem through to role launch. A selected file should be used by its saved filename. Preserve late installation for unresolved stems, PATH lookup for bare commands, and legacy enrollment behavior. Exercise the custom-suffix case in R9-F1 through enrollment and reload, then run the required unit gate through verify on the pushed correction.

#### Findings

**R9-F1** · P2 · defect · blocks readiness — Resume can reinterpret a pinned executable with a custom suffix
- Location: `agent_review/agent_review.py:254`; acceptance: 3
- Trigger: Configure reviewer.executable as tools\codex with .BIN in PATHEXT and both tools\codex.bin and tools\codex.bin.cmd present. Resume with .CMD still listed and .BIN removed.
- Expected: The fresh reviewer uses the codex.bin filename selected and stored at enrollment.
- Actual: Enrollment stores the full codex.bin filename. On reload, resolve_exe(..., literal=True) passes that absolute filename to with_pathext. With .BIN absent, has_executable_suffix treats it as a stem, and the matcher returns codex.bin.cmd even though codex.bin still exists.
- Why it blocks / does not: A change to the calling shell can select a different reviewer while the pinned project digest and both executable files stay the same.
- Requested correction: Use the saved filename directly when enrollment selected a concrete executable. Keep extension matching at launch for an anchored stem whose tool was absent at enrollment.
- Requested evidence: Enroll with a native fixture executable named codex.bin and a distinguishable codex.bin.cmd alongside it. Remove .BIN from PATHEXT, reload the enrollment, and verify the fresh reviewer selects codex.bin. Retain the passing order-reversal, explicit .exe, and late-install cases.

#### Prior finding assessments

- **R8-F1** — `fix_verified` — Enrollment now stores the selected codex.cmd filename. The gated test reverses .CMD and .BAT precedence, reloads from another directory, and receives the original wrapper's 'codex-cli cmd' version response. R9-F1 concerns how a saved custom suffix is interpreted at launch.
- **R8-F2** — `fix_verified` — The relative and bare .exe cases now set PATHEXT explicitly with both .EXE and .CMD present. The gate records the test passing, including its assertion that the double-suffixed wrapper received no calls.

#### Evidence assessment

- **Inspected:** The fixed request, mission and digest, repository instructions, full five-file feature diff, round 8 dispositions, and correction diff from 44d6fd8 to eb14b7c.; The controller's unit receipt and log, the executable-selection fixtures, and the paths from project loading through enrollment, role launch, and provenance lookup.
- **Executed verification:** The local remote-tracking reflog records the candidate push at 13:18:28 UTC. The controller started the unit gate on that commit at 13:18:33 UTC. It exited 0 with 364 tests run, one opt-in live smoke skipped, and the worktree unchanged. The log SHA-256 matches the receipt.; The gate log records passes for both round 8 regressions, late installation, explicit executable names, child CODEX_HOME, profile validation and drift, onboarding defaults, and machine diagnostics.
- **Source inspection only:** Normal reviews and preflight use the same CodexReviewer launch methods. Child CODEX_HOME and rollout lookup both derive from the reviewer's configured home.; R9-F1 follows from the saved absolute filename passing through with_pathext a second time. The supplied gate exercises extension reordering and explicit .exe names, but does not exercise removal of a selected custom suffix.
- **Required gaps:** R9-F1 needs an enrollment-and-reload observation showing that a selected filename remains exact after its custom suffix is removed from PATHEXT.
- **Limitations:** The unit fixtures use real Git repositories and controller state with simulated model and GitHub boundaries. The supplied evidence contains no live run on the second machine.; The foreground tool transcript was withheld. The separately reported 41-test focused run has no independent record in the review packet.

#### Summary

- **Delivered behavior:** Machine profiles override the three permitted settings. Enrollments retain the effective configuration and report profile drift. Codex children receive the configured home, and the onboarding commands and setup guide expose the machine settings. Executable pinning remains incomplete for R9-F1.
- **Scope reviewed:** All seven machine-portability requirements at the final checkpoint, with particular attention to the round 8 corrections and the role launchers that consume the saved executable.
- **Pending later-phase work:** none
- **Unresolved questions:** none
- **Remaining owner review:** After correction and rereview, decide whether to install the reviewed version and whether to refresh any existing enrollment.

#### Provenance (controller-recorded)

| | Requested | Observed |
|---|---|---|
| Model | `gpt-6.2-astra` | `gpt-6.2-astra` (turns ['gpt-6.2-astra']) |
| Reasoning effort | `max` | `max` (turns ['max']) |
| Sandbox / approvals | read-only / never | `read-only` / `never` |

Owner guidance bound to this review: none.

Owner amendments bound to this review: none.

Codex CLI `0.166.0`, thread `01a2225f-0235-7770-af0c-a6c596153e38`, duration 483.2s, response sha256 `f7e8a62fc5eaa9b28fa652ef8ef028c639fc4d288f34289a5e236ab9806b18db`, request `devproc-claude-machine-portability-20261127213301-ca87-r09-1c22e4`. Observed values come from the Codex session rollout's recorded thread settings, not from the model's own statements; the serving backend's model identity is not separately exposed.

<details><summary>Complete structured review (agent-review.review.v1)</summary>

```json
{
  "candidate_commit": "eb14b7c9ad870ee0e503b0334e261712613f139f",
  "checkpoint_id": "final",
  "checkpoint_type": "final",
  "decision": "changes_required",
  "decision_rationale": "Both round 8 fixes are verified. One pinning defect remains. A fresh controller can replace the executable filename saved at enrollment when its custom suffix disappears from PATHEXT.\n\nContinuation for Claude\n\nCarry the distinction between a selected file and an unresolved command stem through to role launch. A selected file should be used by its saved filename. Preserve late installation for unresolved stems, PATH lookup for bare commands, and legacy enrollment behavior. Exercise the custom-suffix case in R9-F1 through enrollment and reload, then run the required unit gate through verify on the pushed correction.",
  "evidence_assessment": {
    "executed_verification": [
      "The local remote-tracking reflog records the candidate push at 13:18:28 UTC. The controller started the unit gate on that commit at 13:18:33 UTC. It exited 0 with 364 tests run, one opt-in live smoke skipped, and the worktree unchanged. The log SHA-256 matches the receipt.",
      "The gate log records passes for both round 8 regressions, late installation, explicit executable names, child CODEX_HOME, profile validation and drift, onboarding defaults, and machine diagnostics."
    ],
    "inspected": [
      "The fixed request, mission and digest, repository instructions, full five-file feature diff, round 8 dispositions, and correction diff from 44d6fd8 to eb14b7c.",
      "The controller's unit receipt and log, the executable-selection fixtures, and the paths from project loading through enrollment, role launch, and provenance lookup."
    ],
    "limitations": [
      "The unit fixtures use real Git repositories and controller state with simulated model and GitHub boundaries. The supplied evidence contains no live run on the second machine.",
      "The foreground tool transcript was withheld. The separately reported 41-test focused run has no independent record in the review packet."
    ],
    "required_gaps": [
      "R9-F1 needs an enrollment-and-reload observation showing that a selected filename remains exact after its custom suffix is removed from PATHEXT."
    ],
    "source_inspection_only": [
      "Normal reviews and preflight use the same CodexReviewer launch methods. Child CODEX_HOME and rollout lookup both derive from the reviewer's configured home.",
      "R9-F1 follows from the saved absolute filename passing through with_pathext a second time. The supplied gate exercises extension reordering and explicit .exe names, but does not exercise removal of a selected custom suffix."
    ]
  },
  "findings": [
    {
      "acceptance_ids": [
        "3"
      ],
      "actual": "Enrollment stores the full codex.bin filename. On reload, resolve_exe(..., literal=True) passes that absolute filename to with_pathext. With .BIN absent, has_executable_suffix treats it as a stem, and the matcher returns codex.bin.cmd even though codex.bin still exists.",
      "blocking_rationale": "A change to the calling shell can select a different reviewer while the pinned project digest and both executable files stay the same.",
      "blocks_readiness": true,
      "category": "defect",
      "expected": "The fresh reviewer uses the codex.bin filename selected and stored at enrollment.",
      "id": "R9-F1",
      "location": {
        "file": "agent_review/agent_review.py",
        "line": 254
      },
      "priority": "P2",
      "requested_correction": "Use the saved filename directly when enrollment selected a concrete executable. Keep extension matching at launch for an anchored stem whose tool was absent at enrollment.",
      "requested_evidence": "Enroll with a native fixture executable named codex.bin and a distinguishable codex.bin.cmd alongside it. Remove .BIN from PATHEXT, reload the enrollment, and verify the fresh reviewer selects codex.bin. Retain the passing order-reversal, explicit .exe, and late-install cases.",
      "title": "Resume can reinterpret a pinned executable with a custom suffix",
      "trigger": "Configure reviewer.executable as tools\\codex with .BIN in PATHEXT and both tools\\codex.bin and tools\\codex.bin.cmd present. Resume with .CMD still listed and .BIN removed."
    }
  ],
  "prior_finding_assessments": [
    {
      "assessment": "fix_verified",
      "finding_id": "R8-F1",
      "rationale": "Enrollment now stores the selected codex.cmd filename. The gated test reverses .CMD and .BAT precedence, reloads from another directory, and receives the original wrapper's 'codex-cli cmd' version response. R9-F1 concerns how a saved custom suffix is interpreted at launch."
    },
    {
      "assessment": "fix_verified",
      "finding_id": "R8-F2",
      "rationale": "The relative and bare .exe cases now set PATHEXT explicitly with both .EXE and .CMD present. The gate records the test passing, including its assertion that the double-suffixed wrapper received no calls."
    }
  ],
  "request_id": "devproc-claude-machine-portability-20261127213301-ca87-r09-1c22e4",
  "round": 9,
  "schema_version": "agent-review.review.v1",
  "summary": {
    "delivered_behavior": "Machine profiles override the three permitted settings. Enrollments retain the effective configuration and report profile drift. Codex children receive the configured home, and the onboarding commands and setup guide expose the machine settings. Executable pinning remains incomplete for R9-F1.",
    "pending_later_phase_work": [],
    "remaining_owner_review": [
      "After correction and rereview, decide whether to install the reviewed version and whether to refresh any existing enrollment."
    ],
    "scope_reviewed": "All seven machine-portability requirements at the final checkpoint, with particular attention to the round 8 corrections and the role launchers that consume the saved executable.",
    "unresolved_questions": []
  }
}
```
</details>

_Model-generated review by Codex using the requested model, posted by the agent-review controller through the owner's GitHub account. Not a human review or approval._
