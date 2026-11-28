<!-- agent-review:v1 enrollment=devproc-claude-machine-portability-20261127213301-ca87 key=r04-review part=1/1 sha256=b44802fee4fda415f96c3b68bed7838e6b32e4e6e7fb94dead3c66055ad2f0f5 -->
### Codex GPT-6.2 Astra — review — round 4 — candidate `29a3b77e01`

**Decision:** `changes_required` — The required unit gate passed. A resumed enrollment can still select a different reviewer home or role executable, and onboarding can overwrite a working project with an unusable command. A compatibility regression and a missing diagnostic also remain.

## Continuation for Claude

Resolve machine values in the enrollment context so stored directories and explicit executable paths keep their meaning on resume. Preserve PATH lookup for bare command names. Validate the effective value of an explicitly supplied onboarding flag before replacing a project file, and preserve the existing empty-directory default when reading older project configs. Return the machine report when a bounded `check-project` probe times out. Keep the correction within machine configuration, its diagnostics, the setup guide and the affected fixtures. Exercise the cases in the findings and run `verify --gate unit` on the revised, pushed candidate.

#### Findings

**R1-F3** · P2 · defect · blocks readiness — A valid Windows variable spelling still allows the reviewer home to move
- Location: `agent_review/agent_review.py:230`; acceptance: 1, 2, 3
- Trigger: Enroll with `C:/ReviewHomes/%Review Slot%/codex` while `Review Slot` is unset, then set it to `blue` before the next review.
- Expected: The controller refuses an unresolved home before enrollment or consumes the accepted directory literally on every later use.
- Actual: `RESIDUAL_VAR_RE` excludes whitespace between percent signs. Windows `expandvars` accepts a variable name containing a space. The first load therefore accepts the literal path, and a later `CodexReviewer` expands it to `C:/ReviewHomes/blue/codex` under the same project digest.
- Why it blocks / does not: An enrollment can change both the review account directory and the rollout search root without an owner refresh.
- Requested correction: Consume pinned directories literally, or make residual-reference validation cover the variable syntax the Windows expander accepts. Apply the same rule to the Claude directory and smoke fixture.
- Requested evidence: Use an absolute home containing `%Review Slot%` in a real enrollment fixture. Show refusal before state creation, or define the variable after enrollment and verify that both the child home and provenance root retain their captured values.

**R2-F3** · P2 · defect · blocks readiness — An effectively blank executable can still overwrite a working project
- Location: `agent_review/agent_review.py:5521`; acceptance: 4, 6
- Trigger: Run `init-project --force` with `--claude-executable=%AR_TOOL%` while `AR_TOOL` contains three spaces.
- Expected: An explicitly supplied flag must yield a usable nonblank setting before the project file is replaced.
- Actual: The nonblank check examines `%AR_TOOL%` before expansion. `is_command_name` accepts the resulting spaces, so `init-project` replaces the file and a subsequent enrollment rejects its executable. An explicit `--claude-executable=` also bypasses validation because line 6203 selects a default.
- Why it blocks / does not: A supported executable template can still cause `--force` to replace a working configuration with one the controller immediately refuses.
- Requested correction: Distinguish an omitted flag from an explicitly empty argument and check the expanded executable for a nonblank value before writing.
- Requested evidence: Extend the existing `--force` fixture with an explicitly empty flag and a template whose variable contains only spaces. Set or clear each fixture variable explicitly and verify that each refusal preserves the previous bytes.

**R4-F1** · P2 · defect · blocks readiness — Explicit relative role executables are resolved again from the resume directory
- Location: `agent_review/agent_review.py:5545`; acceptance: 2, 3
- Trigger: Enroll with `developer.executable` set to `tools/claude.cmd`, then resume the same enrollment from another directory.
- Expected: An explicit executable path continues to identify the file selected relative to the enrollment invocation directory.
- Actual: `pin_machine_values` stores the expanded string `tools/claude.cmd` without its directory of origin. `resolve_exe` makes the path absolute only when the next controller resolves the executable. It can select a different file or fail to find the original.
- Why it blocks / does not: A supported project configuration can lose or switch its role executable solely because the owner resumed from another directory.
- Requested correction: Anchor explicit relative role executable paths when capturing the effective project configuration. Preserve the existing extension lookup for explicit paths and PATH lookup for bare names.
- Requested evidence: Enroll with a project-relative role executable from one fixture directory, then construct a fresh controller from another directory containing a distinguishable same-named fixture command. Verify selection of the original file.

**R4-F2** · P2 · defect · blocks readiness — Enrollment rejects an existing representation of the default Claude directory
- Location: `agent_review/agent_review.py:5560`; acceptance: 2
- Trigger: Enroll an existing user-local project with `developer.config_dir` set to `""` and no machine profile.
- Expected: An existing no-profile project can continue using the standard Claude directory through its previously supported empty setting.
- Actual: At the merge base, an empty `developer.config_dir` selected the same default as an omitted value. The current Claude boundary and machine report still interpret it that way, but the new enrollment validator rejects the project before enrollment.
- Why it blocks / does not: An existing user-local project that worked without a profile now requires a configuration edit.
- Requested correction: Normalize the legacy empty project `developer.config_dir` using its established fallback before enrollment validation. Keep strict validation for values supplied through `machine.json` and onboarding flags.
- Requested evidence: Enroll a no-profile fixture with `developer.config_dir` set to the empty string and `CLAUDE_CONFIG_DIR` unset. Verify it selects the standard directory, alongside refusal of an empty profile value.

**R4-F3** · P2 · defect · blocks readiness — A timed-out repository probe discards the check-project report
- Location: `agent_review/agent_review.py:6147`; acceptance: 5
- Trigger: Run `check-project` with a valid profile and checkout when `gh api user` exceeds its deadline.
- Expected: `check-project` exits unsuccessfully with a JSON report containing the timeout, effective machine settings and applied profile.
- Actual: `GitHub._json` runs with a 180-second timeout. `subprocess.TimeoutExpired` escapes the `check_project` handler and the outer dispatch, so stdout loses the machine facts already collected. The bounded Git probes have the same exception path.
- Why it blocks / does not: A network timeout during onboarding suppresses the machine settings that `check-project` is required to report.
- Requested correction: Carry the existing facts through subprocess timeouts at the Git and GitHub probes and return the operational error through the command's normal failure result.
- Requested evidence: Simulate `TimeoutExpired` at the GitHub boundary of a valid fixture checkout. Assert a blocked exit and parseable stdout containing the timeout, profile identity, executables and directories.

**R4-F4** · P3 · optional_polish · non-blocking — The guide points to the wrong output field for an invalid profile
- Location: `agent_review/README.md:186`; acceptance: 7
- Trigger: Follow the setup guide with an unresolved directory variable in `machine.json`.
- Expected: The guide tells the owner where to find the diagnostic for an invalid machine profile.
- Actual: The setup guide says `check-project` reports an unresolved value under `machine_problems`. An unresolved value in `machine.json` fails during profile loading and produces a `refused` message on stderr before the project report is built.
- Why it blocks / does not: The owner still receives a clear refusal identifying the invalid setting.
- Requested correction: Clarify the output for a profile-load refusal and the `machine_problems` output for a project that loaded successfully.
- Requested evidence: Match the wording to the two paths exercised by the unresolved-variable fixture.

#### Prior finding assessments

- **R1-F3** — `fix_rejected` — The gate confirms refusal for `%AR_TEST_UNSET%` and `$AR_TEST_UNSET`. A space-containing Windows variable name still survives pinning and is expanded by the next reviewer.
- **R2-F3** — `fix_rejected` — The literal three-space flag now receives the requested refusal and the gated fixture verifies byte preservation. The same effective whitespace-only executable still passes validation when supplied through a supported template.
- **R3-F1** — `fix_verified` — The gated enrollment stores `claude-first` as the command name. After the variable changes to `claude-second` on the same PATH, a new controller selects the first shim. R4-F1 concerns an explicit relative path.
- **R3-F2** — `fix_verified` — The passing availability fixture gives both model executables absent absolute paths under its temporary root. It verifies all three diagnostics, a successful repository check and a failing unapproved-origin check independently of host Codex lookup.
- **R3-F3** — `fix_verified` — The gated public-command fixture returns machine facts and a blocked exit for all three reported cases: a plain directory, a missing origin and a missing absolute `gh` executable. R4-F3 covers a process that starts and exceeds its deadline.
- **R3-F4** — `fix_verified` — Preflight catches `subprocess.SubprocessError`. The passing timeout fixture verifies a blocked exit, a named timeout and matching machine reports on stdout and in `--out`.
- **R3-F5** — `fix_verified` — Preflight now removes its work directory in `finally`. The gated missing-executable fixture observes an empty isolated temporary root after failure.

#### Evidence assessment

- **Inspected:** The enrolled mission, AGENTS.md, operating guide, protocol, full feature diff, round-four correction diff, developer report, foreground transcript notice and prior-findings ledger.; The project loader, enrollment and refresh paths, role constructors, subprocess environment and provenance lookup, onboarding commands, setup guide, behavior fixtures and candidate-bound gate evidence.
- **Executed verification:** The controller receipt binds `python -m unittest discover -s agent_review -p "test_*.py" -v` to the requested commit. It records exit 0, 1283.2 seconds and an unchanged worktree. The log reports 350 tests, with only the opt-in live smoke skipped.; The gate log records passing tests for all three simulated Codex child invocations, profile overrides and policy refusal, profile drift and explicit refresh, onboarding defaults, the missing-tool fixtures, preflight timeout reporting and temporary-directory cleanup.; Read-only checks confirmed the detached HEAD, the enrolled mission digest and the gate log SHA-256 recorded in the receipt. `git diff --check` passed for the feature diff.
- **Source inspection only:** The remaining failure paths were traced through configuration loading, state persistence, command resolution and exception handling. The supplied gate covers neighboring cases.; The setup guide includes installation, the dedicated Codex login command, preflight and repository onboarding. The shipped project files and owner model policy have no feature diff.
- **Required gaps:** The corrected candidate needs fixture observations for the residual Windows variable, an explicit relative executable across working directories, effectively blank onboarding flags, an existing empty Claude directory setting and a timed-out `check-project` probe.
- **Limitations:** The review used the supplied gate evidence and read-only inspection. The model and GitHub boundaries in the unit fixtures are simulated.; The foreground transcript is withheld. The separate 27-test run with model CLIs removed from PATH is developer-reported only. The gated availability fixture independently controls both executable paths.

#### Summary

- **Delivered behavior:** For the documented absolute homes and PATH command names, Codex children receive the selected home, profile overrides are restricted to the three machine facts, and onboarding uses portable defaults. The gate also confirms drift reporting, explicit refresh and the corrected preflight failure paths.
- **Scope reviewed:** The complete machine-portability mission at the final checkpoint, with the seven pending findings assessed against the fixed candidate.
- **Pending later-phase work:** none
- **Unresolved questions:** none
- **Remaining owner review:** After the corrections pass review, the owner decides whether to install the reviewed build, activate any existing enrollment, and merge or release.

#### Provenance (controller-recorded)

| | Requested | Observed |
|---|---|---|
| Model | `gpt-6.2-astra` | `gpt-6.2-astra` (turns ['gpt-6.2-astra']) |
| Reasoning effort | `max` | `max` (turns ['max']) |
| Sandbox / approvals | read-only / never | `read-only` / `never` |

Owner guidance bound to this review: none.

Owner amendments bound to this review: none.

Codex CLI `0.166.0`, thread `01a22186-82d9-7970-a60e-b24e269e5c5b`, duration 738.5s, response sha256 `1da8ef2cd2faffa97433442a7e706adb8344d3c9cd359a4e6ff480db61cfdf8a`, request `devproc-claude-machine-portability-20261127213301-ca87-r04-69b354`. Observed values come from the Codex session rollout's recorded thread settings, not from the model's own statements; the serving backend's model identity is not separately exposed.

<details><summary>Complete structured review (agent-review.review.v1)</summary>

```json
{
  "candidate_commit": "29a3b77e01cd650d3bef645f266726efeebeadac",
  "checkpoint_id": "final",
  "checkpoint_type": "final",
  "decision": "changes_required",
  "decision_rationale": "The required unit gate passed. A resumed enrollment can still select a different reviewer home or role executable, and onboarding can overwrite a working project with an unusable command. A compatibility regression and a missing diagnostic also remain.\n\n## Continuation for Claude\n\nResolve machine values in the enrollment context so stored directories and explicit executable paths keep their meaning on resume. Preserve PATH lookup for bare command names. Validate the effective value of an explicitly supplied onboarding flag before replacing a project file, and preserve the existing empty-directory default when reading older project configs. Return the machine report when a bounded `check-project` probe times out. Keep the correction within machine configuration, its diagnostics, the setup guide and the affected fixtures. Exercise the cases in the findings and run `verify --gate unit` on the revised, pushed candidate.",
  "evidence_assessment": {
    "executed_verification": [
      "The controller receipt binds `python -m unittest discover -s agent_review -p \"test_*.py\" -v` to the requested commit. It records exit 0, 1283.2 seconds and an unchanged worktree. The log reports 350 tests, with only the opt-in live smoke skipped.",
      "The gate log records passing tests for all three simulated Codex child invocations, profile overrides and policy refusal, profile drift and explicit refresh, onboarding defaults, the missing-tool fixtures, preflight timeout reporting and temporary-directory cleanup.",
      "Read-only checks confirmed the detached HEAD, the enrolled mission digest and the gate log SHA-256 recorded in the receipt. `git diff --check` passed for the feature diff."
    ],
    "inspected": [
      "The enrolled mission, AGENTS.md, operating guide, protocol, full feature diff, round-four correction diff, developer report, foreground transcript notice and prior-findings ledger.",
      "The project loader, enrollment and refresh paths, role constructors, subprocess environment and provenance lookup, onboarding commands, setup guide, behavior fixtures and candidate-bound gate evidence."
    ],
    "limitations": [
      "The review used the supplied gate evidence and read-only inspection. The model and GitHub boundaries in the unit fixtures are simulated.",
      "The foreground transcript is withheld. The separate 27-test run with model CLIs removed from PATH is developer-reported only. The gated availability fixture independently controls both executable paths."
    ],
    "required_gaps": [
      "The corrected candidate needs fixture observations for the residual Windows variable, an explicit relative executable across working directories, effectively blank onboarding flags, an existing empty Claude directory setting and a timed-out `check-project` probe."
    ],
    "source_inspection_only": [
      "The remaining failure paths were traced through configuration loading, state persistence, command resolution and exception handling. The supplied gate covers neighboring cases.",
      "The setup guide includes installation, the dedicated Codex login command, preflight and repository onboarding. The shipped project files and owner model policy have no feature diff."
    ]
  },
  "findings": [
    {
      "acceptance_ids": [
        "1",
        "2",
        "3"
      ],
      "actual": "`RESIDUAL_VAR_RE` excludes whitespace between percent signs. Windows `expandvars` accepts a variable name containing a space. The first load therefore accepts the literal path, and a later `CodexReviewer` expands it to `C:/ReviewHomes/blue/codex` under the same project digest.",
      "blocking_rationale": "An enrollment can change both the review account directory and the rollout search root without an owner refresh.",
      "blocks_readiness": true,
      "category": "defect",
      "expected": "The controller refuses an unresolved home before enrollment or consumes the accepted directory literally on every later use.",
      "id": "R1-F3",
      "location": {
        "file": "agent_review/agent_review.py",
        "line": 230
      },
      "priority": "P2",
      "requested_correction": "Consume pinned directories literally, or make residual-reference validation cover the variable syntax the Windows expander accepts. Apply the same rule to the Claude directory and smoke fixture.",
      "requested_evidence": "Use an absolute home containing `%Review Slot%` in a real enrollment fixture. Show refusal before state creation, or define the variable after enrollment and verify that both the child home and provenance root retain their captured values.",
      "title": "A valid Windows variable spelling still allows the reviewer home to move",
      "trigger": "Enroll with `C:/ReviewHomes/%Review Slot%/codex` while `Review Slot` is unset, then set it to `blue` before the next review."
    },
    {
      "acceptance_ids": [
        "4",
        "6"
      ],
      "actual": "The nonblank check examines `%AR_TOOL%` before expansion. `is_command_name` accepts the resulting spaces, so `init-project` replaces the file and a subsequent enrollment rejects its executable. An explicit `--claude-executable=` also bypasses validation because line 6203 selects a default.",
      "blocking_rationale": "A supported executable template can still cause `--force` to replace a working configuration with one the controller immediately refuses.",
      "blocks_readiness": true,
      "category": "defect",
      "expected": "An explicitly supplied flag must yield a usable nonblank setting before the project file is replaced.",
      "id": "R2-F3",
      "location": {
        "file": "agent_review/agent_review.py",
        "line": 5521
      },
      "priority": "P2",
      "requested_correction": "Distinguish an omitted flag from an explicitly empty argument and check the expanded executable for a nonblank value before writing.",
      "requested_evidence": "Extend the existing `--force` fixture with an explicitly empty flag and a template whose variable contains only spaces. Set or clear each fixture variable explicitly and verify that each refusal preserves the previous bytes.",
      "title": "An effectively blank executable can still overwrite a working project",
      "trigger": "Run `init-project --force` with `--claude-executable=%AR_TOOL%` while `AR_TOOL` contains three spaces."
    },
    {
      "acceptance_ids": [
        "2",
        "3"
      ],
      "actual": "`pin_machine_values` stores the expanded string `tools/claude.cmd` without its directory of origin. `resolve_exe` makes the path absolute only when the next controller resolves the executable. It can select a different file or fail to find the original.",
      "blocking_rationale": "A supported project configuration can lose or switch its role executable solely because the owner resumed from another directory.",
      "blocks_readiness": true,
      "category": "defect",
      "expected": "An explicit executable path continues to identify the file selected relative to the enrollment invocation directory.",
      "id": "R4-F1",
      "location": {
        "file": "agent_review/agent_review.py",
        "line": 5545
      },
      "priority": "P2",
      "requested_correction": "Anchor explicit relative role executable paths when capturing the effective project configuration. Preserve the existing extension lookup for explicit paths and PATH lookup for bare names.",
      "requested_evidence": "Enroll with a project-relative role executable from one fixture directory, then construct a fresh controller from another directory containing a distinguishable same-named fixture command. Verify selection of the original file.",
      "title": "Explicit relative role executables are resolved again from the resume directory",
      "trigger": "Enroll with `developer.executable` set to `tools/claude.cmd`, then resume the same enrollment from another directory."
    },
    {
      "acceptance_ids": [
        "2"
      ],
      "actual": "At the merge base, an empty `developer.config_dir` selected the same default as an omitted value. The current Claude boundary and machine report still interpret it that way, but the new enrollment validator rejects the project before enrollment.",
      "blocking_rationale": "An existing user-local project that worked without a profile now requires a configuration edit.",
      "blocks_readiness": true,
      "category": "defect",
      "expected": "An existing no-profile project can continue using the standard Claude directory through its previously supported empty setting.",
      "id": "R4-F2",
      "location": {
        "file": "agent_review/agent_review.py",
        "line": 5560
      },
      "priority": "P2",
      "requested_correction": "Normalize the legacy empty project `developer.config_dir` using its established fallback before enrollment validation. Keep strict validation for values supplied through `machine.json` and onboarding flags.",
      "requested_evidence": "Enroll a no-profile fixture with `developer.config_dir` set to the empty string and `CLAUDE_CONFIG_DIR` unset. Verify it selects the standard directory, alongside refusal of an empty profile value.",
      "title": "Enrollment rejects an existing representation of the default Claude directory",
      "trigger": "Enroll an existing user-local project with `developer.config_dir` set to `\"\"` and no machine profile."
    },
    {
      "acceptance_ids": [
        "5"
      ],
      "actual": "`GitHub._json` runs with a 180-second timeout. `subprocess.TimeoutExpired` escapes the `check_project` handler and the outer dispatch, so stdout loses the machine facts already collected. The bounded Git probes have the same exception path.",
      "blocking_rationale": "A network timeout during onboarding suppresses the machine settings that `check-project` is required to report.",
      "blocks_readiness": true,
      "category": "defect",
      "expected": "`check-project` exits unsuccessfully with a JSON report containing the timeout, effective machine settings and applied profile.",
      "id": "R4-F3",
      "location": {
        "file": "agent_review/agent_review.py",
        "line": 6147
      },
      "priority": "P2",
      "requested_correction": "Carry the existing facts through subprocess timeouts at the Git and GitHub probes and return the operational error through the command's normal failure result.",
      "requested_evidence": "Simulate `TimeoutExpired` at the GitHub boundary of a valid fixture checkout. Assert a blocked exit and parseable stdout containing the timeout, profile identity, executables and directories.",
      "title": "A timed-out repository probe discards the check-project report",
      "trigger": "Run `check-project` with a valid profile and checkout when `gh api user` exceeds its deadline."
    },
    {
      "acceptance_ids": [
        "7"
      ],
      "actual": "The setup guide says `check-project` reports an unresolved value under `machine_problems`. An unresolved value in `machine.json` fails during profile loading and produces a `refused` message on stderr before the project report is built.",
      "blocking_rationale": "The owner still receives a clear refusal identifying the invalid setting.",
      "blocks_readiness": false,
      "category": "optional_polish",
      "expected": "The guide tells the owner where to find the diagnostic for an invalid machine profile.",
      "id": "R4-F4",
      "location": {
        "file": "agent_review/README.md",
        "line": 186
      },
      "priority": "P3",
      "requested_correction": "Clarify the output for a profile-load refusal and the `machine_problems` output for a project that loaded successfully.",
      "requested_evidence": "Match the wording to the two paths exercised by the unresolved-variable fixture.",
      "title": "The guide points to the wrong output field for an invalid profile",
      "trigger": "Follow the setup guide with an unresolved directory variable in `machine.json`."
    }
  ],
  "prior_finding_assessments": [
    {
      "assessment": "fix_rejected",
      "finding_id": "R1-F3",
      "rationale": "The gate confirms refusal for `%AR_TEST_UNSET%` and `$AR_TEST_UNSET`. A space-containing Windows variable name still survives pinning and is expanded by the next reviewer."
    },
    {
      "assessment": "fix_rejected",
      "finding_id": "R2-F3",
      "rationale": "The literal three-space flag now receives the requested refusal and the gated fixture verifies byte preservation. The same effective whitespace-only executable still passes validation when supplied through a supported template."
    },
    {
      "assessment": "fix_verified",
      "finding_id": "R3-F1",
      "rationale": "The gated enrollment stores `claude-first` as the command name. After the variable changes to `claude-second` on the same PATH, a new controller selects the first shim. R4-F1 concerns an explicit relative path."
    },
    {
      "assessment": "fix_verified",
      "finding_id": "R3-F2",
      "rationale": "The passing availability fixture gives both model executables absent absolute paths under its temporary root. It verifies all three diagnostics, a successful repository check and a failing unapproved-origin check independently of host Codex lookup."
    },
    {
      "assessment": "fix_verified",
      "finding_id": "R3-F3",
      "rationale": "The gated public-command fixture returns machine facts and a blocked exit for all three reported cases: a plain directory, a missing origin and a missing absolute `gh` executable. R4-F3 covers a process that starts and exceeds its deadline."
    },
    {
      "assessment": "fix_verified",
      "finding_id": "R3-F4",
      "rationale": "Preflight catches `subprocess.SubprocessError`. The passing timeout fixture verifies a blocked exit, a named timeout and matching machine reports on stdout and in `--out`."
    },
    {
      "assessment": "fix_verified",
      "finding_id": "R3-F5",
      "rationale": "Preflight now removes its work directory in `finally`. The gated missing-executable fixture observes an empty isolated temporary root after failure."
    }
  ],
  "request_id": "devproc-claude-machine-portability-20261127213301-ca87-r04-69b354",
  "round": 4,
  "schema_version": "agent-review.review.v1",
  "summary": {
    "delivered_behavior": "For the documented absolute homes and PATH command names, Codex children receive the selected home, profile overrides are restricted to the three machine facts, and onboarding uses portable defaults. The gate also confirms drift reporting, explicit refresh and the corrected preflight failure paths.",
    "pending_later_phase_work": [],
    "remaining_owner_review": [
      "After the corrections pass review, the owner decides whether to install the reviewed build, activate any existing enrollment, and merge or release."
    ],
    "scope_reviewed": "The complete machine-portability mission at the final checkpoint, with the seven pending findings assessed against the fixed candidate.",
    "unresolved_questions": []
  }
}
```
</details>

_Model-generated review by Codex using the requested model, posted by the agent-review controller through the owner's GitHub account. Not a human review or approval._
