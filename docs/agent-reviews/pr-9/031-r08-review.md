<!-- agent-review:v1 enrollment=devproc-claude-machine-portability-20261127213301-ca87 key=r08-review part=1/1 sha256=6779fd6bf437ca53d936a1ff10a04cb6aa75250b976b59ef22d2a0f1e103aad5 -->
### Codex GPT-6.2 Astra — review — round 8 — candidate `44d6fd87a3`

**Decision:** `changes_required` — All three pending findings are resolved, and the required unit gate passed. One pinning regression remains. Changing only the order of `PATHEXT` can make a resumed enrollment launch a different installed executable for the same explicit relative path.

Continuation for Claude

When pinning an explicit relative role executable, anchor the path and retain the filename selected by the corrected matcher if a wrapper already exists. Keep the anchored stem fallback for a tool installed later and preserve PATH lookup for bare commands. Extend the enrollment fixture with distinguishable `.cmd` and `.bat` wrappers, reverse their `PATHEXT` order for a fresh controller, and verify which wrapper answers the version probe. Run `verify --gate unit` on the committed and pushed correction.

#### Findings

**R8-F1** · P2 · defect · blocks readiness — An installed relative executable loses its selected filename at enrollment
- Location: `agent_review/agent_review.py:308`; acceptance: 3
- Trigger: Configure `reviewer.executable` as `tools/codex` with both `tools/codex.cmd` and `tools/codex.bat` present. Enroll with `.CMD` ahead of `.BAT`, then resume with their order reversed.
- Expected: An explicit relative path that matched an installed wrapper at enrollment retains that wrapper's fully qualified filename across controller invocations.
- Actual: `pin_executable` now stores the absolute stem even when a matching wrapper exists. A fresh `CodexReviewer` searches the resuming shell's `PATHEXT` and selects `codex.bat`. The preceding candidate stored the selected `codex.cmd` filename. The revised anchoring test now expects the stem.
- Why it blocks / does not: The same pinned project can launch a different reviewer while the project configuration and both executable files remain unchanged.
- Requested correction: Apply the exact-name-aware matcher to the anchored relative path at pinning time. Store the matched filename when available and retain the anchored stem when the tool is absent.
- Requested evidence: Enroll with two labeled wrappers at the same stem. Assert the stored `.cmd` path, reverse the extension order, and verify that a fresh controller's version probe still receives the `.cmd` response. Keep the existing late-install and explicit `.exe` cases passing.

**R8-F2** · P3 · optional_polish · non-blocking — Two exact-name test cases depend on the host's extension list
- Location: `agent_review/test_agent_review.py:1905`; acceptance: 6
- Trigger: Run the new exact-name fixture on a host whose `PATHEXT` omits `.CMD`.
- Expected: The fixture itself establishes the extension list used to exercise a competing `.exe.cmd` wrapper.
- Actual: Only the absolute-path cases run inside the test's explicit `PATHEXT` settings. The relative and bare cases inherit the gate runner's extension list.
- Why it blocks / does not: The shared matcher recognizes `.exe` unconditionally, and the recorded cases pass. This affects repeatability of the evidence.
- Requested correction: Set `PATHEXT` to include `.EXE` and `.CMD` around the relative and bare cases as well.
- Requested evidence: The existing test passes with those cases using the fixture's explicit extension list.

#### Prior finding assessments

- **R6-F1** — `fix_verified` — The matcher recognizes `.exe` independently of `PATHEXT`. The gated absolute-path probes reported the missing `.exe` under both tested extension lists. The relative path retained its filename, the bare lookup selected the exact file in the later PATH directory, and the double-suffixed wrapper recorded no calls.
- **R7-F1** — `fix_verified` — Real enrollments with either null or empty project `developer.config_dir` used the inherited Claude directory when set and `~/.claude` otherwise. Machine diagnostics agreed. The gate also confirmed refusal of null profile values and null project reviewer homes.
- **R7-F2** — `fix_verified` — The setup guide now describes the fallback to the configured path when an anchored stem has no suffixed sibling. That matches `with_pathext` and the regular-file check in `machine_facts`.

#### Evidence assessment

- **Inspected:** The enrolled mission, repository instructions, operating guide, protocol, full feature diff, correction commit, developer report, prior findings ledger, and controller gate receipt and log.; The snapshot HEAD and local feature-branch tracking ref both identify the requested candidate. The merge base matches the request.
- **Executed verification:** The controller receipt binds the required `unit` gate to 44d6fd87a314bc65603fb1cef6b80a5324ad8897. It records exit 0 and an unchanged worktree. The log matches the receipt's SHA-256 and reports 363 tests with one optional live-smoke skip.; The gate passed the exact `.exe` lookup tests, the late-installed wrapper version probe, and the real-enrollment cases for empty and null Claude directories with inherited configuration set and unset.; The gate also passed the child `CODEX_HOME` recording test, profile override and refusal tests, post-enrollment drift and refresh tests, onboarding defaults, and machine diagnostics.
- **Source inspection only:** Traced R8-F1 from `pin_executable` through the stored project and `CodexReviewer` to `with_pathext`. The gated fixture changes working directory while leaving extension order intact.; Checked that preflight uses the same reviewer launch boundary as review attempts and that provenance searches the configured reviewer home. Checked the setup guide's fallback wording against the resolver and diagnostics.
- **Required gaps:** R8-F1 requires a corrected pin and an enrollment test showing that a fresh controller retains the selected wrapper after `PATHEXT` is reordered.
- **Limitations:** The unit suite uses simulated model and GitHub boundaries. The foreground tool transcript is withheld, so the separate 40-test focused run and exact Python version are developer-reported.

#### Summary

- **Delivered behavior:** The candidate applies the three machine-profile overrides, supplies the configured Codex home to reviewer processes, reports profile drift, and provides portable onboarding defaults and setup instructions. Explicit `.exe` lookup and legacy null Claude directories now behave as requested.
- **Scope reviewed:** All seven mission requirements, with correction-round inspection focused on executable selection, enrollment pinning, legacy directory handling, diagnostics, tests, and setup documentation.
- **Pending later-phase work:** none
- **Unresolved questions:** none
- **Remaining owner review:** After the pinning correction and rereview, the owner decides whether to merge PR #9 and install the reviewed controller.

#### Provenance (controller-recorded)

| | Requested | Observed |
|---|---|---|
| Model | `gpt-6.2-astra` | `gpt-6.2-astra` (turns ['gpt-6.2-astra']) |
| Reasoning effort | `max` | `max` (turns ['max']) |
| Sandbox / approvals | read-only / never | `read-only` / `never` |

Owner guidance bound to this review: none.

Owner amendments bound to this review: none.

Codex CLI `0.166.0`, thread `01a22201-742a-74d0-aa2c-bc06d6b99ae2`, duration 492.3s, response sha256 `3471ba9681d2384756637d3e83164c65e730ce709ea847e520a04714b9849592`, request `devproc-claude-machine-portability-20261127213301-ca87-r08-8d121f`. Observed values come from the Codex session rollout's recorded thread settings, not from the model's own statements; the serving backend's model identity is not separately exposed.

<details><summary>Complete structured review (agent-review.review.v1)</summary>

```json
{
  "candidate_commit": "44d6fd87a314bc65603fb1cef6b80a5324ad8897",
  "checkpoint_id": "final",
  "checkpoint_type": "final",
  "decision": "changes_required",
  "decision_rationale": "All three pending findings are resolved, and the required unit gate passed. One pinning regression remains. Changing only the order of `PATHEXT` can make a resumed enrollment launch a different installed executable for the same explicit relative path.\n\nContinuation for Claude\n\nWhen pinning an explicit relative role executable, anchor the path and retain the filename selected by the corrected matcher if a wrapper already exists. Keep the anchored stem fallback for a tool installed later and preserve PATH lookup for bare commands. Extend the enrollment fixture with distinguishable `.cmd` and `.bat` wrappers, reverse their `PATHEXT` order for a fresh controller, and verify which wrapper answers the version probe. Run `verify --gate unit` on the committed and pushed correction.",
  "evidence_assessment": {
    "executed_verification": [
      "The controller receipt binds the required `unit` gate to 44d6fd87a314bc65603fb1cef6b80a5324ad8897. It records exit 0 and an unchanged worktree. The log matches the receipt's SHA-256 and reports 363 tests with one optional live-smoke skip.",
      "The gate passed the exact `.exe` lookup tests, the late-installed wrapper version probe, and the real-enrollment cases for empty and null Claude directories with inherited configuration set and unset.",
      "The gate also passed the child `CODEX_HOME` recording test, profile override and refusal tests, post-enrollment drift and refresh tests, onboarding defaults, and machine diagnostics."
    ],
    "inspected": [
      "The enrolled mission, repository instructions, operating guide, protocol, full feature diff, correction commit, developer report, prior findings ledger, and controller gate receipt and log.",
      "The snapshot HEAD and local feature-branch tracking ref both identify the requested candidate. The merge base matches the request."
    ],
    "limitations": [
      "The unit suite uses simulated model and GitHub boundaries. The foreground tool transcript is withheld, so the separate 40-test focused run and exact Python version are developer-reported."
    ],
    "required_gaps": [
      "R8-F1 requires a corrected pin and an enrollment test showing that a fresh controller retains the selected wrapper after `PATHEXT` is reordered."
    ],
    "source_inspection_only": [
      "Traced R8-F1 from `pin_executable` through the stored project and `CodexReviewer` to `with_pathext`. The gated fixture changes working directory while leaving extension order intact.",
      "Checked that preflight uses the same reviewer launch boundary as review attempts and that provenance searches the configured reviewer home. Checked the setup guide's fallback wording against the resolver and diagnostics."
    ]
  },
  "findings": [
    {
      "acceptance_ids": [
        "3"
      ],
      "actual": "`pin_executable` now stores the absolute stem even when a matching wrapper exists. A fresh `CodexReviewer` searches the resuming shell's `PATHEXT` and selects `codex.bat`. The preceding candidate stored the selected `codex.cmd` filename. The revised anchoring test now expects the stem.",
      "blocking_rationale": "The same pinned project can launch a different reviewer while the project configuration and both executable files remain unchanged.",
      "blocks_readiness": true,
      "category": "defect",
      "expected": "An explicit relative path that matched an installed wrapper at enrollment retains that wrapper's fully qualified filename across controller invocations.",
      "id": "R8-F1",
      "location": {
        "file": "agent_review/agent_review.py",
        "line": 308
      },
      "priority": "P2",
      "requested_correction": "Apply the exact-name-aware matcher to the anchored relative path at pinning time. Store the matched filename when available and retain the anchored stem when the tool is absent.",
      "requested_evidence": "Enroll with two labeled wrappers at the same stem. Assert the stored `.cmd` path, reverse the extension order, and verify that a fresh controller's version probe still receives the `.cmd` response. Keep the existing late-install and explicit `.exe` cases passing.",
      "title": "An installed relative executable loses its selected filename at enrollment",
      "trigger": "Configure `reviewer.executable` as `tools/codex` with both `tools/codex.cmd` and `tools/codex.bat` present. Enroll with `.CMD` ahead of `.BAT`, then resume with their order reversed."
    },
    {
      "acceptance_ids": [
        "6"
      ],
      "actual": "Only the absolute-path cases run inside the test's explicit `PATHEXT` settings. The relative and bare cases inherit the gate runner's extension list.",
      "blocking_rationale": "The shared matcher recognizes `.exe` unconditionally, and the recorded cases pass. This affects repeatability of the evidence.",
      "blocks_readiness": false,
      "category": "optional_polish",
      "expected": "The fixture itself establishes the extension list used to exercise a competing `.exe.cmd` wrapper.",
      "id": "R8-F2",
      "location": {
        "file": "agent_review/test_agent_review.py",
        "line": 1905
      },
      "priority": "P3",
      "requested_correction": "Set `PATHEXT` to include `.EXE` and `.CMD` around the relative and bare cases as well.",
      "requested_evidence": "The existing test passes with those cases using the fixture's explicit extension list.",
      "title": "Two exact-name test cases depend on the host's extension list",
      "trigger": "Run the new exact-name fixture on a host whose `PATHEXT` omits `.CMD`."
    }
  ],
  "prior_finding_assessments": [
    {
      "assessment": "fix_verified",
      "finding_id": "R6-F1",
      "rationale": "The matcher recognizes `.exe` independently of `PATHEXT`. The gated absolute-path probes reported the missing `.exe` under both tested extension lists. The relative path retained its filename, the bare lookup selected the exact file in the later PATH directory, and the double-suffixed wrapper recorded no calls."
    },
    {
      "assessment": "fix_verified",
      "finding_id": "R7-F1",
      "rationale": "Real enrollments with either null or empty project `developer.config_dir` used the inherited Claude directory when set and `~/.claude` otherwise. Machine diagnostics agreed. The gate also confirmed refusal of null profile values and null project reviewer homes."
    },
    {
      "assessment": "fix_verified",
      "finding_id": "R7-F2",
      "rationale": "The setup guide now describes the fallback to the configured path when an anchored stem has no suffixed sibling. That matches `with_pathext` and the regular-file check in `machine_facts`."
    }
  ],
  "request_id": "devproc-claude-machine-portability-20261127213301-ca87-r08-8d121f",
  "round": 8,
  "schema_version": "agent-review.review.v1",
  "summary": {
    "delivered_behavior": "The candidate applies the three machine-profile overrides, supplies the configured Codex home to reviewer processes, reports profile drift, and provides portable onboarding defaults and setup instructions. Explicit `.exe` lookup and legacy null Claude directories now behave as requested.",
    "pending_later_phase_work": [],
    "remaining_owner_review": [
      "After the pinning correction and rereview, the owner decides whether to merge PR #9 and install the reviewed controller."
    ],
    "scope_reviewed": "All seven mission requirements, with correction-round inspection focused on executable selection, enrollment pinning, legacy directory handling, diagnostics, tests, and setup documentation.",
    "unresolved_questions": []
  }
}
```
</details>

_Model-generated review by Codex using the requested model, posted by the agent-review controller through the owner's GitHub account. Not a human review or approval._
