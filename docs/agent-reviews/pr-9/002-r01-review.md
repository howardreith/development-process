<!-- agent-review:v1 enrollment=devproc-claude-machine-portability-20261127213301-ca87 key=r01-review part=1/1 sha256=15ae1b5a4e95839ee21b4be254b9dcbe16d5f471db36c3af692dcafd90d6ce67 -->
### Codex GPT-6.2 Astra — review — round 1 — candidate `df01926929`

**Decision:** `changes_required` — The required unit gate passed on the pushed candidate. The controller supplies the configured Codex home for the tested absolute-path case, but active enrollments do not report profile drift. Several accepted settings can still select a different account or executable depending on the calling shell, and the live-smoke fixture bypasses the profile entirely.

## Continuation for Claude

Resolve machine settings from trusted inputs and use the same values for launch, provenance and diagnostics. Make a change to the effective profile observable during an enrollment while keeping adoption behind the owner's explicit project refresh. Correct the onboarding defaults, carry the effective machine facts into the live-smoke fixture, and keep unit tests independent of installed model CLIs. Update the setup guide to match the resulting behavior. Preserve the shipped project configs, owner model policy, permission checks, pinned-version compatibility and existing gate policy. Exercise the cases in the findings with temporary repositories and labeled boundary shims, then run `verify --gate unit` on the committed and pushed correction.

#### Findings

**R1-F1** · P1 · required_gap · blocks readiness — An active enrollment never reports a changed machine profile
- Location: `agent_review/agent_review.py:1659`; acceptance: 3, 6
- Trigger: Change reviewer.codex_home in machine.json after enrollment, then resume or review the enrollment before requesting a project refresh.
- Expected: An ordinary enrollment check surfaces the changed effective configuration. The pinned settings remain authoritative until the owner refreshes the project.
- Actual: Controller.reload reads state['project'], and verify_inputs checks the workflow fingerprint, mission and permission file. None compares the current effective machine facts with the pin. Only `activate --refresh-project` reloads the profile. The new test invokes that operation before observing a difference.
- Why it blocks / does not: The mission explicitly requires detection during a run. Recording the change when the owner later requests a refresh leaves the active run unaware of it.
- Requested correction: Retain enough information at enrollment to compare the effective machine settings at a normal guarded entry point and report a meaningful difference. Preserve explicit activation and compatibility with earlier pinned enrollments.
- Requested evidence: Enroll with an existing profile, edit one effective value, and demonstrate the mismatch through a normal enrollment operation before activation. Show the old pin still in use and the new value adopted on explicit project refresh.

**R1-F2** · P1 · defect · blocks readiness — The portable Claude default can select an executable from the worktree
- Location: `agent_review/agent_review.py:6013`; acceptance: 2, 4
- Trigger: Invoke the controller from a Windows worktree containing a same-named command while the intended WinGet installation is on PATH.
- Expected: A bare `claude` selects the executable on the owner's PATH. An unrelated file in the controller's current directory must not acquire precedence merely because the controller was invoked there.
- Actual: The new portable default reaches resolve_exe, which calls shutil.which. On Windows configurations with implicit current-directory search enabled, this can select a worktree-local command ahead of the owner's PATH installation.
- Why it blocks / does not: The portable default introduces a route for repository content to select the developer program launched by the controller.
- Requested correction: Resolve the bare developer command against the configured PATH entries without Windows' implicit working-directory lookup. Use the selected path consistently for launch and diagnostics.
- Requested evidence: Use harmless fixture commands with the same name in the worktree and a PATH directory. With the worktree absent from PATH, verify that the PATH command is selected.

**R1-F3** · P2 · defect · blocks readiness — Accepted directory settings can still follow the calling shell
- Location: `agent_review/agent_review.py:5427`; acceptance: 1, 2, 3
- Trigger: Use `%CODEX_HOME%` in reviewer.codex_home, or supply a relative machine directory and invoke the pinned enrollment from another directory.
- Expected: The reviewer home is independent of inherited CODEX_HOME. Each configured directory identifies the same location for the child and the provenance reader across controller invocations.
- Actual: The profile accepts any nonblank directory string. CodexReviewer later expands it with the current environment, including CODEX_HOME itself, and leaves relative paths relative. A different shell or working directory can therefore change the directory used by the same pinned project. For a relative Claude config directory, the child also starts in a different working directory from the controller that searches for its transcript.
- Why it blocks / does not: The project digest can stay identical while the review's account, rollout directory or developer transcript directory changes.
- Requested correction: Prevent the configured reviewer home from resolving through inherited CODEX_HOME. Give profile directory values a stable absolute meaning, or clearly refuse unsupported relative forms before launch. Keep documented home and user-profile expansion working.
- Requested evidence: Cover a reviewer home referencing `%CODEX_HOME%` with two different inherited values. Also exercise relative directory input from different working directories and show a stable absolute selection or a clear refusal.

**R1-F4** · P1 · defect · blocks readiness — A machine profile can resolve outside the trusted configuration location
- Location: `agent_review/agent_review.py:5413`; acceptance: 2
- Trigger: The machine.json entry in the agent home links to a file maintained in a feature worktree.
- Expected: The source of machine facts meets the controller's existing owner-controlled configuration boundary.
- Actual: load_machine_profile follows a machine.json link directly through read_json. Unlike the existing trusted project loader, it never checks where the selected file resolves.
- Why it blocks / does not: A worktree-controlled target can supply developer.executable and the provenance directories for future enrollments through an apparently owner-local profile.
- Requested correction: Apply the existing trusted-location principle to the resolved machine profile before consuming its contents. Give a clear refusal when the selected file resolves into an untrusted location.
- Requested evidence: Use a benign temporary profile linked to a file in the fixture worktree and verify refusal. Verify an ordinary owner-local profile still loads.

**R1-F5** · P2 · defect · blocks readiness — Duplicate JSON members can hide a disallowed profile setting
- Location: `agent_review/agent_review.py:5413`; acceptance: 2, 6
- Trigger: A hand-edited machine.json contains two sections with the same name.
- Expected: Ambiguous machine profiles are refused before their sections are applied.
- Actual: read_json uses ordinary json.loads, which discards earlier duplicate members. If an earlier developer section contains a disallowed policy key and a later developer section contains only valid facts, the validator sees only the later section and accepts the file.
- Why it blocks / does not: The mission requires a clear refusal for any attempt to set policy through the profile. A shadowed policy entry currently produces a successful load.
- Requested correction: Use duplicate-aware JSON decoding for machine.json. The controller already has a duplicate-key hook. Keep the resulting diagnostic specific to the profile.
- Requested evidence: Write a profile containing a repeated section with an earlier disallowed setting and verify that loading the project raises a clear UsageError.

**R1-F6** · P2 · defect · blocks readiness — init-project does not reliably select the standard Claude directory
- Location: `agent_review/agent_review.py:6014`; acceptance: 3, 4, 6
- Trigger: Initialize a project outside nima from a shell with CLAUDE_CONFIG_DIR set, with no profile override or explicit config-dir flag.
- Expected: With neither a flag nor a profile value, a newly initialized project uses the standard Claude directory. The nima default applies to the nima directory and its descendants.
- Actual: For an ordinary repository, init-project omits config_dir. ClaudeDeveloper.env then inherits CLAUDE_CONFIG_DIR, and claude_config_dir explicitly selects that inherited directory. The generated project can use a different account on each invocation. The nearby nima test also uses a string prefix, so a sibling such as C:/Dev/nima-tools receives the nima generation rule.
- Why it blocks / does not: The documented standard-directory fallback is unstable under a normal account-specific shell, and the special default can be written for repositories outside the named directory.
- Requested correction: Give newly generated projects an explicit portable standard-directory fallback and use a directory-component check for nima. Preserve flag precedence when generating the file and the global overlay when loading it.
- Requested evidence: Initialize with a conflicting inherited CLAUDE_CONFIG_DIR, then load the generated project and inspect the effective child directory. Cover a nima descendant and a similarly named sibling with a profile default.

**R1-F7** · P2 · defect · blocks readiness — Machine diagnostics can report the wrong executable and profile status
- Location: `agent_review/agent_review.py:5446`; acceptance: 2, 5, 6
- Trigger: Check a shipped project on the WinGet machine, or create or remove machine.json while check-project is performing its GitHub checks.
- Expected: Both commands report the executable actually selected or its unavailability, the effective directories, and whether that configuration load applied a profile. New informational fields preserve the existing no-profile acceptance behavior.
- Actual: machine_facts echoes `claude` or the literal `%USERPROFILE%` executable template. check-project discards the lookup result, and resolve_exe accepts a missing absolute path as resolved. The profile indicator comes from a second filesystem check, so it can name a profile created after the config was loaded. Conversely, a missing Codex home or PATH command now changes a previously successful no-profile check into EXIT_BLOCKED.
- Why it blocks / does not: On the target machine, check-project can miss the obsolete absolute Claude path that prompted the mission. The new diagnostics also change existing no-profile command outcomes beyond the requested reporting.
- Requested correction: Build diagnostics from the actual configuration load and executable resolution. Distinguish a missing absolute executable from a successful lookup, retain the applied-profile identity from the load, and keep local availability reporting compatible with the no-profile command.
- Requested evidence: Exercise command output with a known PATH shim, an absent absolute executable and an absent Codex home. Change profile presence between load and reporting and verify that the reported application status still describes the loaded values.

**R1-F8** · P2 · defect · blocks readiness — The live-smoke fixture discards the owner's machine profile
- Location: `agent_review/test_live_smoke.py:81`; acceptance: 1, 2
- Trigger: Select the documented live-smoke gate on the second machine with a valid machine.json.
- Expected: A real-model fixture enrollment uses the owner's effective machine facts while its Git repositories, claims and controller state remain isolated.
- Actual: The live-smoke entry point reads the shipped Gunslinger JSON directly. Env then switches AGENT_REVIEW_HOME to an empty temporary home. The real fixture enrollment receives the original machine's Claude path and config directory, and loses any owner reviewer-home override.
- Why it blocks / does not: The repository's supported supplemental gate cannot launch its developer on the described WinGet-only machine even after the owner completes the documented setup.
- Requested correction: Capture the effective developer and reviewer machine facts before entering the isolated fixture home and pass them to the fixture enrollment. Keep its simulated GitHub boundary and fixture permissions.
- Requested evidence: A unit-level fixture setup check can demonstrate that a WinGet-style developer setting and a distinct reviewer home reach the smoke enrollment. The mission's mandatory gate remains unit.

**R1-F9** · P2 · defect · blocks readiness — The profile unit test requires a real Codex installation
- Location: `agent_review/test_agent_review.py:1278`; acceptance: 6
- Trigger: Run the required unit suite on a development host with Python and Git available before installing Codex.
- Expected: The unit test exercises real project loading with an isolated model boundary.
- Actual: The profile-overlay test constructs CodexReviewer with the shipped reviewer executable, `codex`. Its constructor immediately calls resolve_exe, so the required unit test fails when the real CLI is absent from PATH before it reaches the home assertion.
- Why it blocks / does not: A test intended to verify local configuration now depends on a host model installation outside its fixture.
- Requested correction: Use a fixture executable for this boundary, or assert the effective home through a path that does not resolve an unrelated host executable.
- Requested evidence: Run the focused profile test with the real Codex CLI absent from the test PATH and retain the separate simulated-child environment assertions.

**R1-F10** · P2 · defect · blocks readiness — The setup guide misstates the minimal profile and refresh operation
- Location: `agent_review/README.md:165`; acceptance: 2, 3, 7
- Trigger: Create a one-setting profile by omitting the version header, or follow the guide's bare activation instruction after changing a profile.
- Expected: The guide identifies the required format metadata, the optional fact keys and the precise operation that adopts changed facts.
- Actual: The setup guide says every key is optional, while the loader and its test require schema_version. It also names `activate` for picking up a changed profile, although bare activation retains the old project and only `--refresh-project` reloads it.
- Why it blocks / does not: Following the requested setup guide can produce either an immediately refused profile or an enrollment that continues using the old machine settings.
- Requested correction: Make the documented minimal profile agree with the loader and show `activate --enrollment <id> --refresh-project <project>` as the owner's between-run refresh operation.
- Requested evidence: Check the guide's minimal example against project loading and the documented refresh command against the activation behavior test.

#### Evidence assessment

- **Inspected:** The enrolled mission and its digest, fixed request, developer report, foreground transcript notice, empty prior-findings ledger, complete feature diff and all four changed files.; AGENTS.md, the operating guide, the behavioral protocol, the shipped project config, enrollment and activation paths, both model launchers, diagnostic command dispatch and the live-smoke fixture.
- **Executed verification:** The local remote-tracking reflog records candidate df01926929345c835106c94948bcdb8fd56ed3e4 pushed at 02:38:10 UTC. The controller's unit receipt records the same commit, a start at 02:38:27 UTC, exit code 0, a duration of 910.3 seconds and an unchanged worktree.; The supplied log matches the receipt's SHA-256. It records 335 tests run with one live-smoke skip. All seven MachinePortabilityTests passed, including the simulated Codex processes observing the configured absolute home for version, login status and exec.
- **Source inspection only:** Review attempts and preflight share CodexReviewer.run. Provenance searches self.home/sessions. Enrollment snapshots the overlaid project, and an explicit project refresh compares its digest and can invalidate previous results.; The failure paths involving profile edits, directory-dependent resolution, diagnostic output and live-smoke setup follow from the inspected source. They were not executed in the reviewer snapshot.
- **Required gaps:** The current tests observe a profile difference only after explicit activation. They do not establish detection during an active run.; The corrected candidate needs behavior evidence for the path selection, profile validation, onboarding, diagnostic and fixture cases named in the findings, followed by its own unit receipt.
- **Limitations:** This review used the read-only snapshot and controller-recorded evidence. The reported real preflight used an earlier installed controller with an environment workaround. The foreground transcript was withheld, so that claim supplies no candidate preflight observation.; The unit shim establishes the child environment it received. The candidate's real-model smoke was skipped, as permitted by the gate policy.

#### Summary

- **Delivered behavior:** For the documented versioned profile with absolute or home-expanded directories, project loading overlays the three machine facts, enrollment stores the resulting project, and the Codex child receives its selected home. The required unit gate passed. The findings identify where those guarantees break in enrollment, setup and verification.
- **Scope reviewed:** The complete seven-requirement portability mission at the final checkpoint, including the direct consumers of project configuration and the candidate-bound validation evidence.
- **Pending later-phase work:** none
- **Unresolved questions:** none
- **Remaining owner review:** After correction and rereview, decide whether to install the reviewed package and which existing enrollments, if any, to refresh between runs.

#### Provenance (controller-recorded)

| | Requested | Observed |
|---|---|---|
| Model | `gpt-6.2-astra` | `gpt-6.2-astra` (turns ['gpt-6.2-astra']) |
| Reasoning effort | `max` | `max` (turns ['max']) |
| Sandbox / approvals | read-only / never | `read-only` / `never` |

Owner guidance bound to this review: none.

Owner amendments bound to this review: none.

Codex CLI `0.166.0`, thread `01a22013-26a5-7b11-8aa5-c8ea8837952c`, duration 766.2s, response sha256 `7e1af9440843da9acdbc2db6f932f7dcfa1cec5e29070104b8f115fea41dd4cd`, request `devproc-claude-machine-portability-20261127213301-ca87-r01-e7e2f0`. Observed values come from the Codex session rollout's recorded thread settings, not from the model's own statements; the serving backend's model identity is not separately exposed.

<details><summary>Complete structured review (agent-review.review.v1)</summary>

```json
{
  "candidate_commit": "df01926929345c835106c94948bcdb8fd56ed3e4",
  "checkpoint_id": "final",
  "checkpoint_type": "final",
  "decision": "changes_required",
  "decision_rationale": "The required unit gate passed on the pushed candidate. The controller supplies the configured Codex home for the tested absolute-path case, but active enrollments do not report profile drift. Several accepted settings can still select a different account or executable depending on the calling shell, and the live-smoke fixture bypasses the profile entirely.\n\n## Continuation for Claude\n\nResolve machine settings from trusted inputs and use the same values for launch, provenance and diagnostics. Make a change to the effective profile observable during an enrollment while keeping adoption behind the owner's explicit project refresh. Correct the onboarding defaults, carry the effective machine facts into the live-smoke fixture, and keep unit tests independent of installed model CLIs. Update the setup guide to match the resulting behavior. Preserve the shipped project configs, owner model policy, permission checks, pinned-version compatibility and existing gate policy. Exercise the cases in the findings with temporary repositories and labeled boundary shims, then run `verify --gate unit` on the committed and pushed correction.",
  "evidence_assessment": {
    "executed_verification": [
      "The local remote-tracking reflog records candidate df01926929345c835106c94948bcdb8fd56ed3e4 pushed at 02:38:10 UTC. The controller's unit receipt records the same commit, a start at 02:38:27 UTC, exit code 0, a duration of 910.3 seconds and an unchanged worktree.",
      "The supplied log matches the receipt's SHA-256. It records 335 tests run with one live-smoke skip. All seven MachinePortabilityTests passed, including the simulated Codex processes observing the configured absolute home for version, login status and exec."
    ],
    "inspected": [
      "The enrolled mission and its digest, fixed request, developer report, foreground transcript notice, empty prior-findings ledger, complete feature diff and all four changed files.",
      "AGENTS.md, the operating guide, the behavioral protocol, the shipped project config, enrollment and activation paths, both model launchers, diagnostic command dispatch and the live-smoke fixture."
    ],
    "limitations": [
      "This review used the read-only snapshot and controller-recorded evidence. The reported real preflight used an earlier installed controller with an environment workaround. The foreground transcript was withheld, so that claim supplies no candidate preflight observation.",
      "The unit shim establishes the child environment it received. The candidate's real-model smoke was skipped, as permitted by the gate policy."
    ],
    "required_gaps": [
      "The current tests observe a profile difference only after explicit activation. They do not establish detection during an active run.",
      "The corrected candidate needs behavior evidence for the path selection, profile validation, onboarding, diagnostic and fixture cases named in the findings, followed by its own unit receipt."
    ],
    "source_inspection_only": [
      "Review attempts and preflight share CodexReviewer.run. Provenance searches self.home/sessions. Enrollment snapshots the overlaid project, and an explicit project refresh compares its digest and can invalidate previous results.",
      "The failure paths involving profile edits, directory-dependent resolution, diagnostic output and live-smoke setup follow from the inspected source. They were not executed in the reviewer snapshot."
    ]
  },
  "findings": [
    {
      "acceptance_ids": [
        "3",
        "6"
      ],
      "actual": "Controller.reload reads state['project'], and verify_inputs checks the workflow fingerprint, mission and permission file. None compares the current effective machine facts with the pin. Only `activate --refresh-project` reloads the profile. The new test invokes that operation before observing a difference.",
      "blocking_rationale": "The mission explicitly requires detection during a run. Recording the change when the owner later requests a refresh leaves the active run unaware of it.",
      "blocks_readiness": true,
      "category": "required_gap",
      "expected": "An ordinary enrollment check surfaces the changed effective configuration. The pinned settings remain authoritative until the owner refreshes the project.",
      "id": "R1-F1",
      "location": {
        "file": "agent_review/agent_review.py",
        "line": 1659
      },
      "priority": "P1",
      "requested_correction": "Retain enough information at enrollment to compare the effective machine settings at a normal guarded entry point and report a meaningful difference. Preserve explicit activation and compatibility with earlier pinned enrollments.",
      "requested_evidence": "Enroll with an existing profile, edit one effective value, and demonstrate the mismatch through a normal enrollment operation before activation. Show the old pin still in use and the new value adopted on explicit project refresh.",
      "title": "An active enrollment never reports a changed machine profile",
      "trigger": "Change reviewer.codex_home in machine.json after enrollment, then resume or review the enrollment before requesting a project refresh."
    },
    {
      "acceptance_ids": [
        "2",
        "4"
      ],
      "actual": "The new portable default reaches resolve_exe, which calls shutil.which. On Windows configurations with implicit current-directory search enabled, this can select a worktree-local command ahead of the owner's PATH installation.",
      "blocking_rationale": "The portable default introduces a route for repository content to select the developer program launched by the controller.",
      "blocks_readiness": true,
      "category": "defect",
      "expected": "A bare `claude` selects the executable on the owner's PATH. An unrelated file in the controller's current directory must not acquire precedence merely because the controller was invoked there.",
      "id": "R1-F2",
      "location": {
        "file": "agent_review/agent_review.py",
        "line": 6013
      },
      "priority": "P1",
      "requested_correction": "Resolve the bare developer command against the configured PATH entries without Windows' implicit working-directory lookup. Use the selected path consistently for launch and diagnostics.",
      "requested_evidence": "Use harmless fixture commands with the same name in the worktree and a PATH directory. With the worktree absent from PATH, verify that the PATH command is selected.",
      "title": "The portable Claude default can select an executable from the worktree",
      "trigger": "Invoke the controller from a Windows worktree containing a same-named command while the intended WinGet installation is on PATH."
    },
    {
      "acceptance_ids": [
        "1",
        "2",
        "3"
      ],
      "actual": "The profile accepts any nonblank directory string. CodexReviewer later expands it with the current environment, including CODEX_HOME itself, and leaves relative paths relative. A different shell or working directory can therefore change the directory used by the same pinned project. For a relative Claude config directory, the child also starts in a different working directory from the controller that searches for its transcript.",
      "blocking_rationale": "The project digest can stay identical while the review's account, rollout directory or developer transcript directory changes.",
      "blocks_readiness": true,
      "category": "defect",
      "expected": "The reviewer home is independent of inherited CODEX_HOME. Each configured directory identifies the same location for the child and the provenance reader across controller invocations.",
      "id": "R1-F3",
      "location": {
        "file": "agent_review/agent_review.py",
        "line": 5427
      },
      "priority": "P2",
      "requested_correction": "Prevent the configured reviewer home from resolving through inherited CODEX_HOME. Give profile directory values a stable absolute meaning, or clearly refuse unsupported relative forms before launch. Keep documented home and user-profile expansion working.",
      "requested_evidence": "Cover a reviewer home referencing `%CODEX_HOME%` with two different inherited values. Also exercise relative directory input from different working directories and show a stable absolute selection or a clear refusal.",
      "title": "Accepted directory settings can still follow the calling shell",
      "trigger": "Use `%CODEX_HOME%` in reviewer.codex_home, or supply a relative machine directory and invoke the pinned enrollment from another directory."
    },
    {
      "acceptance_ids": [
        "2"
      ],
      "actual": "load_machine_profile follows a machine.json link directly through read_json. Unlike the existing trusted project loader, it never checks where the selected file resolves.",
      "blocking_rationale": "A worktree-controlled target can supply developer.executable and the provenance directories for future enrollments through an apparently owner-local profile.",
      "blocks_readiness": true,
      "category": "defect",
      "expected": "The source of machine facts meets the controller's existing owner-controlled configuration boundary.",
      "id": "R1-F4",
      "location": {
        "file": "agent_review/agent_review.py",
        "line": 5413
      },
      "priority": "P1",
      "requested_correction": "Apply the existing trusted-location principle to the resolved machine profile before consuming its contents. Give a clear refusal when the selected file resolves into an untrusted location.",
      "requested_evidence": "Use a benign temporary profile linked to a file in the fixture worktree and verify refusal. Verify an ordinary owner-local profile still loads.",
      "title": "A machine profile can resolve outside the trusted configuration location",
      "trigger": "The machine.json entry in the agent home links to a file maintained in a feature worktree."
    },
    {
      "acceptance_ids": [
        "2",
        "6"
      ],
      "actual": "read_json uses ordinary json.loads, which discards earlier duplicate members. If an earlier developer section contains a disallowed policy key and a later developer section contains only valid facts, the validator sees only the later section and accepts the file.",
      "blocking_rationale": "The mission requires a clear refusal for any attempt to set policy through the profile. A shadowed policy entry currently produces a successful load.",
      "blocks_readiness": true,
      "category": "defect",
      "expected": "Ambiguous machine profiles are refused before their sections are applied.",
      "id": "R1-F5",
      "location": {
        "file": "agent_review/agent_review.py",
        "line": 5413
      },
      "priority": "P2",
      "requested_correction": "Use duplicate-aware JSON decoding for machine.json. The controller already has a duplicate-key hook. Keep the resulting diagnostic specific to the profile.",
      "requested_evidence": "Write a profile containing a repeated section with an earlier disallowed setting and verify that loading the project raises a clear UsageError.",
      "title": "Duplicate JSON members can hide a disallowed profile setting",
      "trigger": "A hand-edited machine.json contains two sections with the same name."
    },
    {
      "acceptance_ids": [
        "3",
        "4",
        "6"
      ],
      "actual": "For an ordinary repository, init-project omits config_dir. ClaudeDeveloper.env then inherits CLAUDE_CONFIG_DIR, and claude_config_dir explicitly selects that inherited directory. The generated project can use a different account on each invocation. The nearby nima test also uses a string prefix, so a sibling such as C:/Dev/nima-tools receives the nima generation rule.",
      "blocking_rationale": "The documented standard-directory fallback is unstable under a normal account-specific shell, and the special default can be written for repositories outside the named directory.",
      "blocks_readiness": true,
      "category": "defect",
      "expected": "With neither a flag nor a profile value, a newly initialized project uses the standard Claude directory. The nima default applies to the nima directory and its descendants.",
      "id": "R1-F6",
      "location": {
        "file": "agent_review/agent_review.py",
        "line": 6014
      },
      "priority": "P2",
      "requested_correction": "Give newly generated projects an explicit portable standard-directory fallback and use a directory-component check for nima. Preserve flag precedence when generating the file and the global overlay when loading it.",
      "requested_evidence": "Initialize with a conflicting inherited CLAUDE_CONFIG_DIR, then load the generated project and inspect the effective child directory. Cover a nima descendant and a similarly named sibling with a profile default.",
      "title": "init-project does not reliably select the standard Claude directory",
      "trigger": "Initialize a project outside nima from a shell with CLAUDE_CONFIG_DIR set, with no profile override or explicit config-dir flag."
    },
    {
      "acceptance_ids": [
        "2",
        "5",
        "6"
      ],
      "actual": "machine_facts echoes `claude` or the literal `%USERPROFILE%` executable template. check-project discards the lookup result, and resolve_exe accepts a missing absolute path as resolved. The profile indicator comes from a second filesystem check, so it can name a profile created after the config was loaded. Conversely, a missing Codex home or PATH command now changes a previously successful no-profile check into EXIT_BLOCKED.",
      "blocking_rationale": "On the target machine, check-project can miss the obsolete absolute Claude path that prompted the mission. The new diagnostics also change existing no-profile command outcomes beyond the requested reporting.",
      "blocks_readiness": true,
      "category": "defect",
      "expected": "Both commands report the executable actually selected or its unavailability, the effective directories, and whether that configuration load applied a profile. New informational fields preserve the existing no-profile acceptance behavior.",
      "id": "R1-F7",
      "location": {
        "file": "agent_review/agent_review.py",
        "line": 5446
      },
      "priority": "P2",
      "requested_correction": "Build diagnostics from the actual configuration load and executable resolution. Distinguish a missing absolute executable from a successful lookup, retain the applied-profile identity from the load, and keep local availability reporting compatible with the no-profile command.",
      "requested_evidence": "Exercise command output with a known PATH shim, an absent absolute executable and an absent Codex home. Change profile presence between load and reporting and verify that the reported application status still describes the loaded values.",
      "title": "Machine diagnostics can report the wrong executable and profile status",
      "trigger": "Check a shipped project on the WinGet machine, or create or remove machine.json while check-project is performing its GitHub checks."
    },
    {
      "acceptance_ids": [
        "1",
        "2"
      ],
      "actual": "The live-smoke entry point reads the shipped Gunslinger JSON directly. Env then switches AGENT_REVIEW_HOME to an empty temporary home. The real fixture enrollment receives the original machine's Claude path and config directory, and loses any owner reviewer-home override.",
      "blocking_rationale": "The repository's supported supplemental gate cannot launch its developer on the described WinGet-only machine even after the owner completes the documented setup.",
      "blocks_readiness": true,
      "category": "defect",
      "expected": "A real-model fixture enrollment uses the owner's effective machine facts while its Git repositories, claims and controller state remain isolated.",
      "id": "R1-F8",
      "location": {
        "file": "agent_review/test_live_smoke.py",
        "line": 81
      },
      "priority": "P2",
      "requested_correction": "Capture the effective developer and reviewer machine facts before entering the isolated fixture home and pass them to the fixture enrollment. Keep its simulated GitHub boundary and fixture permissions.",
      "requested_evidence": "A unit-level fixture setup check can demonstrate that a WinGet-style developer setting and a distinct reviewer home reach the smoke enrollment. The mission's mandatory gate remains unit.",
      "title": "The live-smoke fixture discards the owner's machine profile",
      "trigger": "Select the documented live-smoke gate on the second machine with a valid machine.json."
    },
    {
      "acceptance_ids": [
        "6"
      ],
      "actual": "The profile-overlay test constructs CodexReviewer with the shipped reviewer executable, `codex`. Its constructor immediately calls resolve_exe, so the required unit test fails when the real CLI is absent from PATH before it reaches the home assertion.",
      "blocking_rationale": "A test intended to verify local configuration now depends on a host model installation outside its fixture.",
      "blocks_readiness": true,
      "category": "defect",
      "expected": "The unit test exercises real project loading with an isolated model boundary.",
      "id": "R1-F9",
      "location": {
        "file": "agent_review/test_agent_review.py",
        "line": 1278
      },
      "priority": "P2",
      "requested_correction": "Use a fixture executable for this boundary, or assert the effective home through a path that does not resolve an unrelated host executable.",
      "requested_evidence": "Run the focused profile test with the real Codex CLI absent from the test PATH and retain the separate simulated-child environment assertions.",
      "title": "The profile unit test requires a real Codex installation",
      "trigger": "Run the required unit suite on a development host with Python and Git available before installing Codex."
    },
    {
      "acceptance_ids": [
        "2",
        "3",
        "7"
      ],
      "actual": "The setup guide says every key is optional, while the loader and its test require schema_version. It also names `activate` for picking up a changed profile, although bare activation retains the old project and only `--refresh-project` reloads it.",
      "blocking_rationale": "Following the requested setup guide can produce either an immediately refused profile or an enrollment that continues using the old machine settings.",
      "blocks_readiness": true,
      "category": "defect",
      "expected": "The guide identifies the required format metadata, the optional fact keys and the precise operation that adopts changed facts.",
      "id": "R1-F10",
      "location": {
        "file": "agent_review/README.md",
        "line": 165
      },
      "priority": "P2",
      "requested_correction": "Make the documented minimal profile agree with the loader and show `activate --enrollment <id> --refresh-project <project>` as the owner's between-run refresh operation.",
      "requested_evidence": "Check the guide's minimal example against project loading and the documented refresh command against the activation behavior test.",
      "title": "The setup guide misstates the minimal profile and refresh operation",
      "trigger": "Create a one-setting profile by omitting the version header, or follow the guide's bare activation instruction after changing a profile."
    }
  ],
  "prior_finding_assessments": [],
  "request_id": "devproc-claude-machine-portability-20261127213301-ca87-r01-e7e2f0",
  "round": 1,
  "schema_version": "agent-review.review.v1",
  "summary": {
    "delivered_behavior": "For the documented versioned profile with absolute or home-expanded directories, project loading overlays the three machine facts, enrollment stores the resulting project, and the Codex child receives its selected home. The required unit gate passed. The findings identify where those guarantees break in enrollment, setup and verification.",
    "pending_later_phase_work": [],
    "remaining_owner_review": [
      "After correction and rereview, decide whether to install the reviewed package and which existing enrollments, if any, to refresh between runs."
    ],
    "scope_reviewed": "The complete seven-requirement portability mission at the final checkpoint, including the direct consumers of project configuration and the candidate-bound validation evidence.",
    "unresolved_questions": []
  }
}
```
</details>

_Model-generated review by Codex using the requested model, posted by the agent-review controller through the owner's GitHub account. Not a human review or approval._
