<!-- agent-review:v1 enrollment=devproc-claude-machine-portability-20261127213301-ca87 key=r06-review part=1/1 sha256=0de08355ffd46b48b67b5a64297c64fe86ee7383548100ed18d0d2b4f757261c -->
### Codex GPT-6.2 Astra — review — round 6 — candidate `46679b7bd4`

**Decision:** `changes_required` — The required unit gate passed, and five of the six pending fixes are verified. Windows executable lookup can still miss an installed launcher or select a different file from the one configured. A malformed project home can also bypass enrollment validation and break both onboarding reports.

Continuation for Claude

Correct executable selection at the shared resolver. Preserve explicitly named executable files, apply PATHEXT lookup to anchored command stems, and require fully qualified directories for bare-command PATH searches. Validate project machine fields before expanding them or marking them pinned. Keep check-project's existing exit policy and the legacy empty Claude directory fallback.

Exercise these cases with the existing repository fixtures and labeled CLI shims. Run the drive-rooted test from its fixture directory using the native path functions. Limit the correction to machine-value handling and its tests, then run the required unit gate through verify on the committed and pushed candidate.

#### Findings

**R5-F4** · P2 · defect · blocks readiness — An existing command stem can still hide a later-installed Windows wrapper
- Location: `agent_review/agent_review.py:205`; acceptance: 2, 3
- Trigger: Enroll with reviewer.executable set to tools/codex while the CLI is absent. Install tools/codex.cmd together with a package directory named tools/codex.
- Expected: The reviewer finds the runnable Windows wrapper in the directory captured at enrollment.
- Actual: with_pathext returns the stem immediately whenever it exists. A directory satisfies that check, as does an extensionless shell script installed alongside a Windows wrapper. In either case the resolver returns tools/codex and skips codex.cmd.
- Why it blocks / does not: An enrollment can still fail to recover after the configured Windows CLI is installed at its intended location.
- Requested correction: Apply Windows executable matching to an anchored extensionless command. A directory or non-Windows launcher at the stem must allow selection of the installed PATHEXT wrapper.
- Requested evidence: Extend the late-install fixture with a tools/codex directory alongside tools/codex.cmd, and cover an extensionless text launcher alongside the wrapper. Invoke the version probe from the second directory and verify which shim answers.

**R6-F1** · P2 · defect · blocks readiness — A missing explicit .exe can resolve to a different filename
- Location: `agent_review/agent_review.py:205`; acceptance: 2, 3
- Trigger: Configure an absolute path ending in codex.exe where only codex.exe.cmd exists and .CMD is in PATHEXT.
- Expected: Diagnostics identify the configured executable as missing, and a probe for that filename cannot invoke a differently named wrapper.
- Actual: with_pathext appends every PATHEXT suffix to any missing absolute filename. It can return codex.exe.cmd for a configured codex.exe. The shared resolver also applies this substitution to Claude and GitHub executable paths.
- Why it blocks / does not: A pinned or explicitly configured filename can select another program without a project change.
- Requested correction: Keep a fully qualified filename with an explicit executable extension exact. Limit the added suffix lookup to command stems that need it.
- Requested evidence: Configure a missing absolute codex.exe beside a labeled codex.exe.cmd fixture. Verify the missing-file diagnostic and that the other shim receives no call. Retain the passing extensionless .cmd case.

**R6-F2** · P2 · defect · blocks readiness — Bare-command lookup still accepts drive-less PATH entries on Python 3.12
- Location: `agent_review/agent_review.py:221`; acceptance: 2, 4
- Trigger: Resolve bare claude on Windows Python 3.12 with a current-drive-rooted PATH entry before the fully qualified installation directory.
- Expected: A bare command is selected from a fully qualified PATH directory.
- Actual: find_on_path still filters directories with os.path.isabs. On Windows Python 3.12 that admits a single-leading-separator entry such as \tools. The file check uses the controller's current drive and returns a path that still lacks a drive.
- Why it blocks / does not: The portable bare-command default can select a different CLI when the invocation drive changes, even with identical PATH text. The documented absolute-directory safeguard also behaves differently across Python versions.
- Requested correction: Apply the fully qualified directory check to PATH entries as well as to explicit executable paths.
- Requested evidence: Place a drive-less PATH entry before a fully qualified fixture directory, with distinguishable CLI shims. Verify the fully qualified directory supplies the command and identify the native Windows Python version used.

**R6-F3** · P2 · defect · blocks readiness — A non-string project home can bypass validation or crash onboarding
- Location: `agent_review/agent_review.py:5608`; acceptance: 3, 5
- Trigger: Set reviewer.codex_home to JSON null in a user-local project without a profile override, then enroll or run either onboarding command.
- Expected: The controller identifies the invalid reviewer.codex_home before enrollment. check-project reports the field problem, and preflight returns its structured failure before launching either role.
- Actual: machine_value_problems skips an explicit null as if the key were absent. The reviewer section is marked pinned, and enrollment can store a null home. Both onboarding commands then pass None to re.search in stable_dir and raise TypeError. A nonzero numeric home reaches the same type error earlier during pinning.
- Why it blocks / does not: An unusable reviewer home can enter enrollment state, and the commands intended to diagnose it lose their machine reports.
- Requested correction: Distinguish an omitted field from a present invalid value. Check types before expansion and let machine_facts render the field error without passing the invalid value to path functions.
- Requested evidence: Use a user-local project with a null reviewer home and repeat with a numeric home. Verify check-project JSON, preflight stdout and --out, and enrollment refusal before state creation. Keep the omitted-home default covered.

**R6-F4** · P2 · defect · blocks readiness — The drive-rooted regression test assumes TEMP and the checkout share a drive
- Location: `agent_review/test_agent_review.py:1750`; acceptance: 6
- Trigger: Run unit from a checkout on C: with the test temporary directory on D:.
- Expected: The real-repository fixture establishes the drive relative to which its path is interpreted and exercises native filesystem behavior.
- Actual: The first pinning assertion runs before the test changes into env.root. A drive-rooted path therefore resolves against the gate's checkout drive, while the expected path uses the temporary directory's drive. That assertion also replaces os.path.isabs with a regex, outside the repository's permitted model and GitHub stubs.
- Why it blocks / does not: A correct production result fails the required gate on a valid multi-drive machine layout.
- Requested correction: Run the drive-dependent assertions from the fixture's directory and use the native path functions. Retain the assertion on the drive-qualified value persisted by real enrollment.
- Requested evidence: Show the corrected fixture passing under the unit gate. Record the actual interpreter version for any version-specific execution claim.

#### Prior finding assessments

- **R4-F1** — `fix_verified` — The explicit-path predicate now requires a drive on Windows, and pin_executable anchors the drive-less spelling. The gated real enrollment stored the fixture's drive-qualified path. R6-F2 concerns the separate bare-command PATH search, and R6-F4 concerns the test setup.
- **R5-F1** — `fix_verified` — For both unresolved absolute directory templates, the gated CLI test obtained the field error from check-project, matching preflight stdout and --out, and zero role invocations.
- **R5-F2** — `fix_verified` — GitHub uses the expanding resolver. The no-profile fixture selected the expanded absolute gh path and returned the simulated owner through check-project.
- **R5-F3** — `fix_verified` — After bare activation with a different profile present, the gated legacy fixture selected the retained project's expanded Claude executable and used its expanded reviewer home for both the child and provenance.
- **R5-F4** — `fix_rejected` — The gated probe finds the later-installed .cmd when the extensionless stem is absent. An existing directory or text launcher at that stem still suppresses the same required extension lookup.
- **R5-F5** — `fix_verified` — The setup guide gives the inherited CLAUDE_CONFIG_DIR precedence for a legacy empty setting and identifies ~/.claude as the fallback. That matches the implementation and gated fallback fixtures.

#### Evidence assessment

- **Inspected:** The enrolled mission and its digest, repository instructions and protocol, full feature diff, correction commit relative to 5583e54, developer report, foreground transcript notice, prior findings ledger, unit receipt and gate log.; The project loader, enrollment and activation paths, executable resolver, role launch and provenance code, onboarding commands, portability tests, live-smoke fixture and setup guide.
- **Executed verification:** The local origin branch reflog records the push of H at 10:31:44 UTC. The controller started the unit gate at 10:31:50 UTC on the same commit. The receipt records exit 0 and an unchanged worktree. The matching log reports 359 tests run with one skipped, and its SHA-256 matches the receipt.; The gate log records passing fixtures for child CODEX_HOME during version, login status and review execution, profile overrides and refusals, drift and explicit refresh, init-project defaults, and the six pending correction cases.
- **Source inspection only:** Traced review and preflight to the same CodexReviewer home used by child processes and rollout discovery.; Traced PATHEXT selection, drive-less PATH entries, non-string project fields and the test fixture's current-drive dependency. The supplied gate does not exercise those specific layouts.
- **Required gaps:** Correct executable selection for the filesystem and PATH layouts in R5-F4, R6-F1 and R6-F2.; Structured handling of malformed project machine fields and a drive-independent native path fixture, covered by a unit receipt on the corrected candidate.
- **Limitations:** The unit suite used simulated model and GitHub boundaries. The opt-in live-model smoke was skipped. The separate 36-test focused run appears only in the developer report.; The read-only review used source inspection for the additional failure cases. The gate's Python 3.12-specific subtest substitutes an isabs predicate.

#### Summary

- **Delivered behavior:** The controller applies the three permitted machine settings, pins effective role paths, reports profile drift, and passes the configured Codex home to review, version and login-status processes. The setup guide and init-project cover the portable defaults and dedicated login.
- **Scope reviewed:** All seven mission requirements, the six pending findings, and the correction's effects on executable lookup, enrollment, activation, onboarding and the required unit gate.
- **Pending later-phase work:** none
- **Unresolved questions:** none
- **Remaining owner review:** After a corrected candidate reaches handoff, the owner decides whether to install it on each machine and whether to refresh an existing enrollment.

#### Provenance (controller-recorded)

| | Requested | Observed |
|---|---|---|
| Model | `gpt-6.2-astra` | `gpt-6.2-astra` (turns ['gpt-6.2-astra']) |
| Reasoning effort | `max` | `max` (turns ['max']) |
| Sandbox / approvals | read-only / never | `read-only` / `never` |

Owner guidance bound to this review: none.

Owner amendments bound to this review: none.

Codex CLI `0.166.0`, thread `01a221c6-3056-7c80-b642-49ea87b12638`, duration 684.0s, response sha256 `d7419ca69c3934a319febd858daa22bad5d74e1e9b93c6d97a759d48dbe5007d`, request `devproc-claude-machine-portability-20261127213301-ca87-r06-297ff8`. Observed values come from the Codex session rollout's recorded thread settings, not from the model's own statements; the serving backend's model identity is not separately exposed.

<details><summary>Complete structured review (agent-review.review.v1)</summary>

```json
{
  "candidate_commit": "46679b7bd4ec8b3a767e7610fd71f7da187a23af",
  "checkpoint_id": "final",
  "checkpoint_type": "final",
  "decision": "changes_required",
  "decision_rationale": "The required unit gate passed, and five of the six pending fixes are verified. Windows executable lookup can still miss an installed launcher or select a different file from the one configured. A malformed project home can also bypass enrollment validation and break both onboarding reports.\n\nContinuation for Claude\n\nCorrect executable selection at the shared resolver. Preserve explicitly named executable files, apply PATHEXT lookup to anchored command stems, and require fully qualified directories for bare-command PATH searches. Validate project machine fields before expanding them or marking them pinned. Keep check-project's existing exit policy and the legacy empty Claude directory fallback.\n\nExercise these cases with the existing repository fixtures and labeled CLI shims. Run the drive-rooted test from its fixture directory using the native path functions. Limit the correction to machine-value handling and its tests, then run the required unit gate through verify on the committed and pushed candidate.",
  "evidence_assessment": {
    "executed_verification": [
      "The local origin branch reflog records the push of H at 10:31:44 UTC. The controller started the unit gate at 10:31:50 UTC on the same commit. The receipt records exit 0 and an unchanged worktree. The matching log reports 359 tests run with one skipped, and its SHA-256 matches the receipt.",
      "The gate log records passing fixtures for child CODEX_HOME during version, login status and review execution, profile overrides and refusals, drift and explicit refresh, init-project defaults, and the six pending correction cases."
    ],
    "inspected": [
      "The enrolled mission and its digest, repository instructions and protocol, full feature diff, correction commit relative to 5583e54, developer report, foreground transcript notice, prior findings ledger, unit receipt and gate log.",
      "The project loader, enrollment and activation paths, executable resolver, role launch and provenance code, onboarding commands, portability tests, live-smoke fixture and setup guide."
    ],
    "limitations": [
      "The unit suite used simulated model and GitHub boundaries. The opt-in live-model smoke was skipped. The separate 36-test focused run appears only in the developer report.",
      "The read-only review used source inspection for the additional failure cases. The gate's Python 3.12-specific subtest substitutes an isabs predicate."
    ],
    "required_gaps": [
      "Correct executable selection for the filesystem and PATH layouts in R5-F4, R6-F1 and R6-F2.",
      "Structured handling of malformed project machine fields and a drive-independent native path fixture, covered by a unit receipt on the corrected candidate."
    ],
    "source_inspection_only": [
      "Traced review and preflight to the same CodexReviewer home used by child processes and rollout discovery.",
      "Traced PATHEXT selection, drive-less PATH entries, non-string project fields and the test fixture's current-drive dependency. The supplied gate does not exercise those specific layouts."
    ]
  },
  "findings": [
    {
      "acceptance_ids": [
        "2",
        "3"
      ],
      "actual": "with_pathext returns the stem immediately whenever it exists. A directory satisfies that check, as does an extensionless shell script installed alongside a Windows wrapper. In either case the resolver returns tools/codex and skips codex.cmd.",
      "blocking_rationale": "An enrollment can still fail to recover after the configured Windows CLI is installed at its intended location.",
      "blocks_readiness": true,
      "category": "defect",
      "expected": "The reviewer finds the runnable Windows wrapper in the directory captured at enrollment.",
      "id": "R5-F4",
      "location": {
        "file": "agent_review/agent_review.py",
        "line": 205
      },
      "priority": "P2",
      "requested_correction": "Apply Windows executable matching to an anchored extensionless command. A directory or non-Windows launcher at the stem must allow selection of the installed PATHEXT wrapper.",
      "requested_evidence": "Extend the late-install fixture with a tools/codex directory alongside tools/codex.cmd, and cover an extensionless text launcher alongside the wrapper. Invoke the version probe from the second directory and verify which shim answers.",
      "title": "An existing command stem can still hide a later-installed Windows wrapper",
      "trigger": "Enroll with reviewer.executable set to tools/codex while the CLI is absent. Install tools/codex.cmd together with a package directory named tools/codex."
    },
    {
      "acceptance_ids": [
        "2",
        "3"
      ],
      "actual": "with_pathext appends every PATHEXT suffix to any missing absolute filename. It can return codex.exe.cmd for a configured codex.exe. The shared resolver also applies this substitution to Claude and GitHub executable paths.",
      "blocking_rationale": "A pinned or explicitly configured filename can select another program without a project change.",
      "blocks_readiness": true,
      "category": "defect",
      "expected": "Diagnostics identify the configured executable as missing, and a probe for that filename cannot invoke a differently named wrapper.",
      "id": "R6-F1",
      "location": {
        "file": "agent_review/agent_review.py",
        "line": 205
      },
      "priority": "P2",
      "requested_correction": "Keep a fully qualified filename with an explicit executable extension exact. Limit the added suffix lookup to command stems that need it.",
      "requested_evidence": "Configure a missing absolute codex.exe beside a labeled codex.exe.cmd fixture. Verify the missing-file diagnostic and that the other shim receives no call. Retain the passing extensionless .cmd case.",
      "title": "A missing explicit .exe can resolve to a different filename",
      "trigger": "Configure an absolute path ending in codex.exe where only codex.exe.cmd exists and .CMD is in PATHEXT."
    },
    {
      "acceptance_ids": [
        "2",
        "4"
      ],
      "actual": "find_on_path still filters directories with os.path.isabs. On Windows Python 3.12 that admits a single-leading-separator entry such as \\tools. The file check uses the controller's current drive and returns a path that still lacks a drive.",
      "blocking_rationale": "The portable bare-command default can select a different CLI when the invocation drive changes, even with identical PATH text. The documented absolute-directory safeguard also behaves differently across Python versions.",
      "blocks_readiness": true,
      "category": "defect",
      "expected": "A bare command is selected from a fully qualified PATH directory.",
      "id": "R6-F2",
      "location": {
        "file": "agent_review/agent_review.py",
        "line": 221
      },
      "priority": "P2",
      "requested_correction": "Apply the fully qualified directory check to PATH entries as well as to explicit executable paths.",
      "requested_evidence": "Place a drive-less PATH entry before a fully qualified fixture directory, with distinguishable CLI shims. Verify the fully qualified directory supplies the command and identify the native Windows Python version used.",
      "title": "Bare-command lookup still accepts drive-less PATH entries on Python 3.12",
      "trigger": "Resolve bare claude on Windows Python 3.12 with a current-drive-rooted PATH entry before the fully qualified installation directory."
    },
    {
      "acceptance_ids": [
        "3",
        "5"
      ],
      "actual": "machine_value_problems skips an explicit null as if the key were absent. The reviewer section is marked pinned, and enrollment can store a null home. Both onboarding commands then pass None to re.search in stable_dir and raise TypeError. A nonzero numeric home reaches the same type error earlier during pinning.",
      "blocking_rationale": "An unusable reviewer home can enter enrollment state, and the commands intended to diagnose it lose their machine reports.",
      "blocks_readiness": true,
      "category": "defect",
      "expected": "The controller identifies the invalid reviewer.codex_home before enrollment. check-project reports the field problem, and preflight returns its structured failure before launching either role.",
      "id": "R6-F3",
      "location": {
        "file": "agent_review/agent_review.py",
        "line": 5608
      },
      "priority": "P2",
      "requested_correction": "Distinguish an omitted field from a present invalid value. Check types before expansion and let machine_facts render the field error without passing the invalid value to path functions.",
      "requested_evidence": "Use a user-local project with a null reviewer home and repeat with a numeric home. Verify check-project JSON, preflight stdout and --out, and enrollment refusal before state creation. Keep the omitted-home default covered.",
      "title": "A non-string project home can bypass validation or crash onboarding",
      "trigger": "Set reviewer.codex_home to JSON null in a user-local project without a profile override, then enroll or run either onboarding command."
    },
    {
      "acceptance_ids": [
        "6"
      ],
      "actual": "The first pinning assertion runs before the test changes into env.root. A drive-rooted path therefore resolves against the gate's checkout drive, while the expected path uses the temporary directory's drive. That assertion also replaces os.path.isabs with a regex, outside the repository's permitted model and GitHub stubs.",
      "blocking_rationale": "A correct production result fails the required gate on a valid multi-drive machine layout.",
      "blocks_readiness": true,
      "category": "defect",
      "expected": "The real-repository fixture establishes the drive relative to which its path is interpreted and exercises native filesystem behavior.",
      "id": "R6-F4",
      "location": {
        "file": "agent_review/test_agent_review.py",
        "line": 1750
      },
      "priority": "P2",
      "requested_correction": "Run the drive-dependent assertions from the fixture's directory and use the native path functions. Retain the assertion on the drive-qualified value persisted by real enrollment.",
      "requested_evidence": "Show the corrected fixture passing under the unit gate. Record the actual interpreter version for any version-specific execution claim.",
      "title": "The drive-rooted regression test assumes TEMP and the checkout share a drive",
      "trigger": "Run unit from a checkout on C: with the test temporary directory on D:."
    }
  ],
  "prior_finding_assessments": [
    {
      "assessment": "fix_verified",
      "finding_id": "R4-F1",
      "rationale": "The explicit-path predicate now requires a drive on Windows, and pin_executable anchors the drive-less spelling. The gated real enrollment stored the fixture's drive-qualified path. R6-F2 concerns the separate bare-command PATH search, and R6-F4 concerns the test setup."
    },
    {
      "assessment": "fix_verified",
      "finding_id": "R5-F1",
      "rationale": "For both unresolved absolute directory templates, the gated CLI test obtained the field error from check-project, matching preflight stdout and --out, and zero role invocations."
    },
    {
      "assessment": "fix_verified",
      "finding_id": "R5-F2",
      "rationale": "GitHub uses the expanding resolver. The no-profile fixture selected the expanded absolute gh path and returned the simulated owner through check-project."
    },
    {
      "assessment": "fix_verified",
      "finding_id": "R5-F3",
      "rationale": "After bare activation with a different profile present, the gated legacy fixture selected the retained project's expanded Claude executable and used its expanded reviewer home for both the child and provenance."
    },
    {
      "assessment": "fix_rejected",
      "finding_id": "R5-F4",
      "rationale": "The gated probe finds the later-installed .cmd when the extensionless stem is absent. An existing directory or text launcher at that stem still suppresses the same required extension lookup."
    },
    {
      "assessment": "fix_verified",
      "finding_id": "R5-F5",
      "rationale": "The setup guide gives the inherited CLAUDE_CONFIG_DIR precedence for a legacy empty setting and identifies ~/.claude as the fallback. That matches the implementation and gated fallback fixtures."
    }
  ],
  "request_id": "devproc-claude-machine-portability-20261127213301-ca87-r06-297ff8",
  "round": 6,
  "schema_version": "agent-review.review.v1",
  "summary": {
    "delivered_behavior": "The controller applies the three permitted machine settings, pins effective role paths, reports profile drift, and passes the configured Codex home to review, version and login-status processes. The setup guide and init-project cover the portable defaults and dedicated login.",
    "pending_later_phase_work": [],
    "remaining_owner_review": [
      "After a corrected candidate reaches handoff, the owner decides whether to install it on each machine and whether to refresh an existing enrollment."
    ],
    "scope_reviewed": "All seven mission requirements, the six pending findings, and the correction's effects on executable lookup, enrollment, activation, onboarding and the required unit gate.",
    "unresolved_questions": []
  }
}
```
</details>

_Model-generated review by Codex using the requested model, posted by the agent-review controller through the owner's GitHub account. Not a human review or approval._
