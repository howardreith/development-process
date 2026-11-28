<!-- agent-review:v1 enrollment=devproc-claude-machine-portability-20261127213301-ca87 key=r11-review part=1/1 sha256=80430a647639ca554b16b1fb6ffbdda4005da41c0019d585acd0c2ce0694ebff -->
### Codex GPT-6.2 Astra — review — round 11 — candidate `1a519afc89`

**Decision:** `changes_required` — Both pending fixes are verified, and the required unit gate passed on the pushed candidate. Two Windows executable lookup cases still block readiness. One prevents a resumed enrollment from finding a newly installed wrapper. The other can pin a different program from the one named in the project.

## Continuation for Claude

Keep the correction within the shared executable matcher and its existing behavior fixtures. Keep suffix lookup available when an extensionless command stem contains only a text launcher. Recognize a complete PATHEXT entry when the configured filename already includes it. Preserve the verified selection of renamed native files and wrappers found at enrollment. For each correction, check the stored setting, the diagnostic path and which child answers. Run `verify --gate unit` on the committed and pushed correction.

#### Findings

**R11-F1** · P2 · defect · blocks readiness — A text launcher present at enrollment hides a later-installed Windows wrapper
- Location: `agent_review/agent_review.py:322`; acceptance: 2, 3
- Trigger: Enroll with reviewer.executable set to tools\codex while only an extensionless shell text file exists there. Install tools\codex.cmd before the next review, with .CMD in PATHEXT.
- Expected: The enrollment retains the anchored command stem, and a fresh reviewer finds the Windows wrapper once it is installed.
- Actual: With no suffixed sibling at enrollment, with_pathext returns the text file. match_executable marks it selected solely because it is a regular file. On reload, resolve_exe returns that saved filename and skips the installed .cmd. The passing late-install test creates its text launcher after enrollment.
- Why it blocks / does not: An existing project can remain unable to start its reviewer after the Windows CLI has been installed in the configured directory. The preceding candidate kept suffix lookup available in this case.
- Requested correction: Keep an extensionless Windows stem eligible for suffix lookup when its only occupant is a non-runnable text launcher. Retain the exact filename for the native .bin fallback and for files found through PATHEXT.
- Requested evidence: Create the extensionless shell launcher before enrollment. Install the labeled .cmd afterward, reload from a second directory, and verify that machine_facts reports the wrapper and the fresh reviewer's version probe receives its response.

**R11-F2** · P2 · defect · blocks readiness — An explicit compound PATHEXT filename can select a sibling wrapper
- Location: `agent_review/agent_review.py:232`; acceptance: 2, 3
- Trigger: Set PATHEXT to .TOOL.BIN;.CMD and configure an absolute path ending in codex.tool.bin, with the native file and codex.tool.bin.cmd beside each other.
- Expected: A configured filename that already ends in the active .TOOL.BIN entry resolves to that exact file.
- Actual: has_executable_suffix compares only the last suffix, .bin, with .tool.bin. With both files present, with_pathext finds the appended .cmd and enrollment pins the wrapper. Bare-name PATH lookup uses the same predicate and also skips the exact filename. The passing compound-extension test configures the stem codex.
- Why it blocks / does not: The base controller honored an absolute executable filename directly. The candidate can select and persist a different program for that same project setting.
- Requested correction: Compare the end of the filename with each complete executable extension, case-insensitively, in the predicate shared by path and bare-name lookup.
- Requested evidence: Use the renamed-native fixture with the full codex.tool.bin filename configured. Verify the saved and reported paths, the native child's response, and an empty sibling-wrapper call log. Check the same explicit filename through PATH.

#### Prior finding assessments

- **R10-F1** — `fix_verified` — The gated override test supplies its own installed claude-start.cmd, checks the selection marker before and after the bare claude override, and compares all remaining project settings. A reviewer-only profile also preserves the starting executable and its marker.
- **R9-F1** — `fix_verified` — The gated cases retain the native codex.bin selected through fallback and the codex.tool.bin selected by completing a stem. After PATHEXT changes, the fresh reviewer and diagnostics retain each saved path, the native file answers, and the sibling wrapper records no call. R11-F2 concerns which file is selected at initial enrollment.

#### Evidence assessment

- **Inspected:** The mission, repository instructions, operating guide, workflow protocol, full five-file feature diff, and correction from 6884b07 to 1a519af.; The prior findings ledger, developer dispositions, foreground transcript notice, candidate-bound unit receipt, gate log and local Git history.
- **Executed verification:** The local branch reflog records the push of 1a519af at 14:40:39 UTC. The controller started the unit gate on that commit at 14:40:45 UTC. The receipt records exit 0 and an unchanged worktree. The log SHA-256 matches the receipt. The suite ran 366 tests with one opt-in live smoke skipped.; The gate records passing tests for both pending fixes, child CODEX_HOME, profile validation and drift, explicit refresh, onboarding defaults, diagnostics, extension-order changes and late installation into an initially empty location.
- **Source inspection only:** Traced review and preflight subprocesses to the configured Codex home, provenance lookup to the same home, and the effective project to enrollment and digest consumers.; Traced both new findings through initial matching, selection metadata, diagnostics and launch. The supplied gate covers adjacent cases with different initial files or configured names.
- **Required gaps:** The corrected candidate needs gate evidence for a text launcher present before enrollment and for an explicitly named file with a compound PATHEXT extension.
- **Limitations:** The review used read-only inspection. The gate exercised fixture subprocesses with simulated model and GitHub boundaries. The separate 43-test run is developer-reported because the foreground transcript was withheld.

#### Summary

- **Delivered behavior:** The controller applies the restricted machine profile, pins effective role settings, detects profile changes, supplies the configured CODEX_HOME to reviewer processes, and reports machine facts during onboarding and preflight. The setup guide covers installation, dedicated-home login and portable project defaults.
- **Scope reviewed:** All seven mission requirements for draft PR #9, with the correction review focused on executable selection, reload behavior, diagnostics and the two pending findings.
- **Pending later-phase work:** none
- **Unresolved questions:** none
- **Remaining owner review:** After correction and rereview, the owner decides whether to merge and install the reviewed controller and whether to refresh an existing enrollment.

#### Provenance (controller-recorded)

| | Requested | Observed |
|---|---|---|
| Model | `gpt-6.2-astra` | `gpt-6.2-astra` (turns ['gpt-6.2-astra']) |
| Reasoning effort | `max` | `max` (turns ['max']) |
| Sandbox / approvals | read-only / never | `read-only` / `never` |

Owner guidance bound to this review: none.

Owner amendments bound to this review: none.

Codex CLI `0.166.0`, thread `01a222a9-3396-74d3-9b03-ff24da06e297`, duration 310.6s, response sha256 `c5c2522390f476b5b3c4fac3eb23760defd8895643bd4f7d8eafec4d28bf4ee5`, request `devproc-claude-machine-portability-20261127213301-ca87-r11-936590`. Observed values come from the Codex session rollout's recorded thread settings, not from the model's own statements; the serving backend's model identity is not separately exposed.

<details><summary>Complete structured review (agent-review.review.v1)</summary>

```json
{
  "candidate_commit": "1a519afc892b1f42f0f9240ae5ffd5468769e2dc",
  "checkpoint_id": "final",
  "checkpoint_type": "final",
  "decision": "changes_required",
  "decision_rationale": "Both pending fixes are verified, and the required unit gate passed on the pushed candidate. Two Windows executable lookup cases still block readiness. One prevents a resumed enrollment from finding a newly installed wrapper. The other can pin a different program from the one named in the project.\n\n## Continuation for Claude\n\nKeep the correction within the shared executable matcher and its existing behavior fixtures. Keep suffix lookup available when an extensionless command stem contains only a text launcher. Recognize a complete PATHEXT entry when the configured filename already includes it. Preserve the verified selection of renamed native files and wrappers found at enrollment. For each correction, check the stored setting, the diagnostic path and which child answers. Run `verify --gate unit` on the committed and pushed correction.",
  "evidence_assessment": {
    "executed_verification": [
      "The local branch reflog records the push of 1a519af at 14:40:39 UTC. The controller started the unit gate on that commit at 14:40:45 UTC. The receipt records exit 0 and an unchanged worktree. The log SHA-256 matches the receipt. The suite ran 366 tests with one opt-in live smoke skipped.",
      "The gate records passing tests for both pending fixes, child CODEX_HOME, profile validation and drift, explicit refresh, onboarding defaults, diagnostics, extension-order changes and late installation into an initially empty location."
    ],
    "inspected": [
      "The mission, repository instructions, operating guide, workflow protocol, full five-file feature diff, and correction from 6884b07 to 1a519af.",
      "The prior findings ledger, developer dispositions, foreground transcript notice, candidate-bound unit receipt, gate log and local Git history."
    ],
    "limitations": [
      "The review used read-only inspection. The gate exercised fixture subprocesses with simulated model and GitHub boundaries. The separate 43-test run is developer-reported because the foreground transcript was withheld."
    ],
    "required_gaps": [
      "The corrected candidate needs gate evidence for a text launcher present before enrollment and for an explicitly named file with a compound PATHEXT extension."
    ],
    "source_inspection_only": [
      "Traced review and preflight subprocesses to the configured Codex home, provenance lookup to the same home, and the effective project to enrollment and digest consumers.",
      "Traced both new findings through initial matching, selection metadata, diagnostics and launch. The supplied gate covers adjacent cases with different initial files or configured names."
    ]
  },
  "findings": [
    {
      "acceptance_ids": [
        "2",
        "3"
      ],
      "actual": "With no suffixed sibling at enrollment, with_pathext returns the text file. match_executable marks it selected solely because it is a regular file. On reload, resolve_exe returns that saved filename and skips the installed .cmd. The passing late-install test creates its text launcher after enrollment.",
      "blocking_rationale": "An existing project can remain unable to start its reviewer after the Windows CLI has been installed in the configured directory. The preceding candidate kept suffix lookup available in this case.",
      "blocks_readiness": true,
      "category": "defect",
      "expected": "The enrollment retains the anchored command stem, and a fresh reviewer finds the Windows wrapper once it is installed.",
      "id": "R11-F1",
      "location": {
        "file": "agent_review/agent_review.py",
        "line": 322
      },
      "priority": "P2",
      "requested_correction": "Keep an extensionless Windows stem eligible for suffix lookup when its only occupant is a non-runnable text launcher. Retain the exact filename for the native .bin fallback and for files found through PATHEXT.",
      "requested_evidence": "Create the extensionless shell launcher before enrollment. Install the labeled .cmd afterward, reload from a second directory, and verify that machine_facts reports the wrapper and the fresh reviewer's version probe receives its response.",
      "title": "A text launcher present at enrollment hides a later-installed Windows wrapper",
      "trigger": "Enroll with reviewer.executable set to tools\\codex while only an extensionless shell text file exists there. Install tools\\codex.cmd before the next review, with .CMD in PATHEXT."
    },
    {
      "acceptance_ids": [
        "2",
        "3"
      ],
      "actual": "has_executable_suffix compares only the last suffix, .bin, with .tool.bin. With both files present, with_pathext finds the appended .cmd and enrollment pins the wrapper. Bare-name PATH lookup uses the same predicate and also skips the exact filename. The passing compound-extension test configures the stem codex.",
      "blocking_rationale": "The base controller honored an absolute executable filename directly. The candidate can select and persist a different program for that same project setting.",
      "blocks_readiness": true,
      "category": "defect",
      "expected": "A configured filename that already ends in the active .TOOL.BIN entry resolves to that exact file.",
      "id": "R11-F2",
      "location": {
        "file": "agent_review/agent_review.py",
        "line": 232
      },
      "priority": "P2",
      "requested_correction": "Compare the end of the filename with each complete executable extension, case-insensitively, in the predicate shared by path and bare-name lookup.",
      "requested_evidence": "Use the renamed-native fixture with the full codex.tool.bin filename configured. Verify the saved and reported paths, the native child's response, and an empty sibling-wrapper call log. Check the same explicit filename through PATH.",
      "title": "An explicit compound PATHEXT filename can select a sibling wrapper",
      "trigger": "Set PATHEXT to .TOOL.BIN;.CMD and configure an absolute path ending in codex.tool.bin, with the native file and codex.tool.bin.cmd beside each other."
    }
  ],
  "prior_finding_assessments": [
    {
      "assessment": "fix_verified",
      "finding_id": "R10-F1",
      "rationale": "The gated override test supplies its own installed claude-start.cmd, checks the selection marker before and after the bare claude override, and compares all remaining project settings. A reviewer-only profile also preserves the starting executable and its marker."
    },
    {
      "assessment": "fix_verified",
      "finding_id": "R9-F1",
      "rationale": "The gated cases retain the native codex.bin selected through fallback and the codex.tool.bin selected by completing a stem. After PATHEXT changes, the fresh reviewer and diagnostics retain each saved path, the native file answers, and the sibling wrapper records no call. R11-F2 concerns which file is selected at initial enrollment."
    }
  ],
  "request_id": "devproc-claude-machine-portability-20261127213301-ca87-r11-936590",
  "round": 11,
  "schema_version": "agent-review.review.v1",
  "summary": {
    "delivered_behavior": "The controller applies the restricted machine profile, pins effective role settings, detects profile changes, supplies the configured CODEX_HOME to reviewer processes, and reports machine facts during onboarding and preflight. The setup guide covers installation, dedicated-home login and portable project defaults.",
    "pending_later_phase_work": [],
    "remaining_owner_review": [
      "After correction and rereview, the owner decides whether to merge and install the reviewed controller and whether to refresh an existing enrollment."
    ],
    "scope_reviewed": "All seven mission requirements for draft PR #9, with the correction review focused on executable selection, reload behavior, diagnostics and the two pending findings.",
    "unresolved_questions": []
  }
}
```
</details>

_Model-generated review by Codex using the requested model, posted by the agent-review controller through the owner's GitHub account. Not a human review or approval._
