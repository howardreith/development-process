<!-- agent-review:v1 enrollment=devproc-claude-machine-portability-20261127213301-ca87 key=r07-review part=1/1 sha256=c761f5c7ea6b7e8812f09f7808e282ab81250df41c233bb9f3b9943b6d2de32c -->
### Codex GPT-6.2 Astra — review — round 7 — candidate `a96a4debdb`

**Decision:** `changes_required` — The required unit gate passed. Two defects still block readiness. An explicitly configured `codex.exe` can select `codex.exe.cmd`, and an existing project with a null Claude config directory can no longer enroll.

## Continuation for Claude

Apply the exact-filename rule consistently during project pinning, PATH lookup and launch. Preserve fully qualified PATH searches and late-installed wrapper discovery for command stems. Normalize a null project `developer.config_dir` through its established fallback while retaining strict validation for `machine.json` and `reviewer.codex_home`. Keep the corrections within these paths, their behavior tests and the setup guide. Use the existing fixtures to demonstrate which executable receives the probe and which Claude directory the enrollment uses, then run `verify --gate unit` through the pinned controller on the committed, pushed correction.

#### Findings

**R6-F1** · P2 · defect · blocks readiness — An explicit `.exe` can still resolve to a double-suffixed wrapper
- Location: `agent_review/agent_review.py:209`; acceptance: 2, 3
- Trigger: Configure an absolute `codex.exe` beside `codex.exe.cmd` and invoke the controller with `PATHEXT=.CMD`.
- Expected: An explicit `.exe` keeps its filename through pinning, diagnostics and launch. A configured command stem such as `codex` can still discover `codex.cmd`.
- Actual: `with_pathext` treats `.exe` as exact only when `.EXE` appears in the current `PATHEXT`. With `.CMD` alone it returns `codex.exe.cmd`, even if the configured `codex.exe` itself exists. Two adjacent paths also permit substitution with ordinary `.EXE` and `.CMD` settings. `find_on_path` tries appended extensions after recognizing an explicit suffix, and `pin_executable` calls `shutil.which` on a relative filename before anchoring it.
- Why it blocks / does not: Changing the calling shell or the available wrapper can change which program the controller invokes for an explicitly named executable.
- Requested correction: Keep explicit Windows executable filenames exact independently of the shell's extension-search list. Apply that distinction before relative-path pinning and during bare-name lookup as well as for absolute paths.
- Requested evidence: Extend the labeled wrapper fixture with `PATHEXT=.CMD` for the absolute `.exe` case. With both extensions enabled, cover a relative `tools/codex.exe` and a bare `codex.exe` whose exact match lies in a later PATH directory. Check the selected path or missing-file diagnostic and verify that the double-suffixed shim receives no call.

**R7-F1** · P2 · defect · blocks readiness — A null project Claude directory now blocks enrollment
- Location: `agent_review/agent_review.py:5587`; acceptance: 2, 5
- Trigger: Run preflight or enroll an existing user-local project containing `"developer": {"config_dir": null}` among its developer settings, with no machine profile.
- Expected: The project follows the omitted-directory behavior, using the inherited `CLAUDE_CONFIG_DIR` when set and `~/.claude` otherwise.
- Actual: `pin_machine_values` removes an empty string but retains null. `machine_field` then classifies the null as invalid, so preflight and enrollment refuse the project. Both the merge base and the preceding candidate allowed this value for the optional Claude directory.
- Why it blocks / does not: A previously usable no-profile project now requires an owner configuration edit to enroll.
- Requested correction: Normalize JSON null for the optional project `developer.config_dir` alongside its legacy empty-string form before field validation. Retain the null refusal in machine profiles and for a project's reviewer home.
- Requested evidence: Enroll a no-profile fixture with `developer.config_dir` set to null. Check the reported and effective directory against the omitted-field behavior with `CLAUDE_CONFIG_DIR` unset and set. Retain the passing null reviewer-home refusal.

**R7-F2** · P3 · optional_polish · non-blocking — The guide omits the extensionless-file fallback
- Location: `agent_review/README.md:190`; acceptance: 7
- Trigger: An anchored command stem contains a regular file and has no matching PATHEXT sibling.
- Expected: The setup guide describes the path that `check-project` can report when no wrapper matches.
- Actual: The guide says a stem matches only as stem plus extension. When the suffix search finds nothing, `with_pathext` returns the original path, and `machine_facts` reports it if it is a regular file.
- Why it blocks / does not: Preflight still tests whether the selected file starts. The wording affects how an owner interprets the earlier `check-project` result.
- Requested correction: Describe the fallback to the configured path when no suffixed sibling exists, consistent with the final resolver behavior.
- Requested evidence: Check the wording against the resolver's final return and the regular-file check in `machine_facts`.

#### Prior finding assessments

- **R5-F4** — `fix_verified` — The gated version probe selects the wrapper from the enrolled directory when the stem is absent, occupied by a directory, or occupied by an extensionless text launcher.
- **R6-F1** — `fix_rejected` — The gated absolute-path fixture passes with the host's extension list. The same absolute filename is still substituted when `.CMD` is present and `.EXE` is omitted from `PATHEXT`.
- **R6-F2** — `fix_verified` — PATH directories now pass through `is_fully_qualified`, which requires a Windows drive. The gated fixture places a reachable drive-less directory first and resolves the command from the fully qualified directory.
- **R6-F3** — `fix_verified` — For null and numeric reviewer homes, the gated test confirms structured `check-project` diagnostics, blocked preflight with matching `--out` JSON, and enrollment refusal before state creation. An omitted reviewer home retains its default. R7-F1 concerns the separate legacy semantics of the developer directory.
- **R6-F4** — `fix_verified` — The passing fixture uses native `splitdrive` and performs both pinning and enrollment from the temporary fixture directory. Its persisted-path assertion no longer depends on the checkout drive or a patched path function.

#### Evidence assessment

- **Inspected:** Enrolled mission and digest, repository instructions, operating guide, behavioral specification, developer dispositions and prior findings ledger.; Full feature diff from the merge base, correction diff from `46679b7`, controller-bound gate receipt and matching test log.
- **Executed verification:** The controller's `unit` receipt names the exact candidate, records exit code 0 in 1058.9 seconds and reports an unchanged worktree. The log's SHA-256 matches the receipt. Unittest counted 362 tests, with one opt-in live-model smoke test skipped.; The gate log records passing tests for all five proposed fixes, including the late-installed wrapper version probe, drive-qualified PATH selection, null and numeric reviewer-home diagnostics, and real enrollment from the fixture directory.; The gate also records passing behavior tests for the Codex child environment, profile overrides and refusals, drift detection and explicit refresh, portable onboarding defaults and legacy activation.
- **Source inspection only:** Traced absolute, relative and bare executable selection through `with_pathext`, `pin_executable` and `find_on_path`. Inspected the installed Windows Python 3.15 `shutil.which` source for the relative-path case.; Compared nullable Claude directory handling at the merge base, the preceding candidate and this candidate. The new refusal follows from the shared field validator.; Confirmed that reviewer launches and preflight use the same configured home that rollout provenance reads.
- **Required gaps:** Candidate-bound behavior evidence for exact filename selection across the remaining lookup paths and for successful no-profile enrollment with a null Claude config directory.
- **Limitations:** The foreground tool transcript withholds the session log. CPython 3.15.2 and the separate 39-test focused run are developer-reported. The gate identifies its interpreter as `python` without printing its version.; The unit fixtures simulate the model and GitHub boundaries. The supplied evidence covers neither a Python 3.12 execution nor a live rollout on the second machine.

#### Summary

- **Delivered behavior:** The controller applies the three permitted profile settings, pins them at enrollment, reports profile drift and supplies the configured home to Codex subprocesses. The portable onboarding defaults, diagnostics and setup guide are present.
- **Scope reviewed:** Final mission requirements 1–7, with correction-round inspection focused on executable lookup, field validation, their callers and the five pending dispositions.
- **Pending later-phase work:** none
- **Unresolved questions:** none
- **Remaining owner review:** After the corrections pass review, decide whether to merge PR #9 and install the reviewed controller on the owner's machines.

#### Provenance (controller-recorded)

| | Requested | Observed |
|---|---|---|
| Model | `gpt-6.2-astra` | `gpt-6.2-astra` (turns ['gpt-6.2-astra']) |
| Reasoning effort | `max` | `max` (turns ['max']) |
| Sandbox / approvals | read-only / never | `read-only` / `never` |

Owner guidance bound to this review: none.

Owner amendments bound to this review: none.

Codex CLI `0.166.0`, thread `01a221e4-8dd0-7331-b84f-7004053317e9`, duration 559.1s, response sha256 `e0f8f7e51dcbe7b7249e83d8ca2a0a97d53072c3d7f39a9874024380d143d1a8`, request `devproc-claude-machine-portability-20261127213301-ca87-r07-c9215b`. Observed values come from the Codex session rollout's recorded thread settings, not from the model's own statements; the serving backend's model identity is not separately exposed.

<details><summary>Complete structured review (agent-review.review.v1)</summary>

```json
{
  "candidate_commit": "a96a4debdb77ad3b3715cee77a27a53cf15b8931",
  "checkpoint_id": "final",
  "checkpoint_type": "final",
  "decision": "changes_required",
  "decision_rationale": "The required unit gate passed. Two defects still block readiness. An explicitly configured `codex.exe` can select `codex.exe.cmd`, and an existing project with a null Claude config directory can no longer enroll.\n\n## Continuation for Claude\n\nApply the exact-filename rule consistently during project pinning, PATH lookup and launch. Preserve fully qualified PATH searches and late-installed wrapper discovery for command stems. Normalize a null project `developer.config_dir` through its established fallback while retaining strict validation for `machine.json` and `reviewer.codex_home`. Keep the corrections within these paths, their behavior tests and the setup guide. Use the existing fixtures to demonstrate which executable receives the probe and which Claude directory the enrollment uses, then run `verify --gate unit` through the pinned controller on the committed, pushed correction.",
  "evidence_assessment": {
    "executed_verification": [
      "The controller's `unit` receipt names the exact candidate, records exit code 0 in 1058.9 seconds and reports an unchanged worktree. The log's SHA-256 matches the receipt. Unittest counted 362 tests, with one opt-in live-model smoke test skipped.",
      "The gate log records passing tests for all five proposed fixes, including the late-installed wrapper version probe, drive-qualified PATH selection, null and numeric reviewer-home diagnostics, and real enrollment from the fixture directory.",
      "The gate also records passing behavior tests for the Codex child environment, profile overrides and refusals, drift detection and explicit refresh, portable onboarding defaults and legacy activation."
    ],
    "inspected": [
      "Enrolled mission and digest, repository instructions, operating guide, behavioral specification, developer dispositions and prior findings ledger.",
      "Full feature diff from the merge base, correction diff from `46679b7`, controller-bound gate receipt and matching test log."
    ],
    "limitations": [
      "The foreground tool transcript withholds the session log. CPython 3.15.2 and the separate 39-test focused run are developer-reported. The gate identifies its interpreter as `python` without printing its version.",
      "The unit fixtures simulate the model and GitHub boundaries. The supplied evidence covers neither a Python 3.12 execution nor a live rollout on the second machine."
    ],
    "required_gaps": [
      "Candidate-bound behavior evidence for exact filename selection across the remaining lookup paths and for successful no-profile enrollment with a null Claude config directory."
    ],
    "source_inspection_only": [
      "Traced absolute, relative and bare executable selection through `with_pathext`, `pin_executable` and `find_on_path`. Inspected the installed Windows Python 3.15 `shutil.which` source for the relative-path case.",
      "Compared nullable Claude directory handling at the merge base, the preceding candidate and this candidate. The new refusal follows from the shared field validator.",
      "Confirmed that reviewer launches and preflight use the same configured home that rollout provenance reads."
    ]
  },
  "findings": [
    {
      "acceptance_ids": [
        "2",
        "3"
      ],
      "actual": "`with_pathext` treats `.exe` as exact only when `.EXE` appears in the current `PATHEXT`. With `.CMD` alone it returns `codex.exe.cmd`, even if the configured `codex.exe` itself exists. Two adjacent paths also permit substitution with ordinary `.EXE` and `.CMD` settings. `find_on_path` tries appended extensions after recognizing an explicit suffix, and `pin_executable` calls `shutil.which` on a relative filename before anchoring it.",
      "blocking_rationale": "Changing the calling shell or the available wrapper can change which program the controller invokes for an explicitly named executable.",
      "blocks_readiness": true,
      "category": "defect",
      "expected": "An explicit `.exe` keeps its filename through pinning, diagnostics and launch. A configured command stem such as `codex` can still discover `codex.cmd`.",
      "id": "R6-F1",
      "location": {
        "file": "agent_review/agent_review.py",
        "line": 209
      },
      "priority": "P2",
      "requested_correction": "Keep explicit Windows executable filenames exact independently of the shell's extension-search list. Apply that distinction before relative-path pinning and during bare-name lookup as well as for absolute paths.",
      "requested_evidence": "Extend the labeled wrapper fixture with `PATHEXT=.CMD` for the absolute `.exe` case. With both extensions enabled, cover a relative `tools/codex.exe` and a bare `codex.exe` whose exact match lies in a later PATH directory. Check the selected path or missing-file diagnostic and verify that the double-suffixed shim receives no call.",
      "title": "An explicit `.exe` can still resolve to a double-suffixed wrapper",
      "trigger": "Configure an absolute `codex.exe` beside `codex.exe.cmd` and invoke the controller with `PATHEXT=.CMD`."
    },
    {
      "acceptance_ids": [
        "2",
        "5"
      ],
      "actual": "`pin_machine_values` removes an empty string but retains null. `machine_field` then classifies the null as invalid, so preflight and enrollment refuse the project. Both the merge base and the preceding candidate allowed this value for the optional Claude directory.",
      "blocking_rationale": "A previously usable no-profile project now requires an owner configuration edit to enroll.",
      "blocks_readiness": true,
      "category": "defect",
      "expected": "The project follows the omitted-directory behavior, using the inherited `CLAUDE_CONFIG_DIR` when set and `~/.claude` otherwise.",
      "id": "R7-F1",
      "location": {
        "file": "agent_review/agent_review.py",
        "line": 5587
      },
      "priority": "P2",
      "requested_correction": "Normalize JSON null for the optional project `developer.config_dir` alongside its legacy empty-string form before field validation. Retain the null refusal in machine profiles and for a project's reviewer home.",
      "requested_evidence": "Enroll a no-profile fixture with `developer.config_dir` set to null. Check the reported and effective directory against the omitted-field behavior with `CLAUDE_CONFIG_DIR` unset and set. Retain the passing null reviewer-home refusal.",
      "title": "A null project Claude directory now blocks enrollment",
      "trigger": "Run preflight or enroll an existing user-local project containing `\"developer\": {\"config_dir\": null}` among its developer settings, with no machine profile."
    },
    {
      "acceptance_ids": [
        "7"
      ],
      "actual": "The guide says a stem matches only as stem plus extension. When the suffix search finds nothing, `with_pathext` returns the original path, and `machine_facts` reports it if it is a regular file.",
      "blocking_rationale": "Preflight still tests whether the selected file starts. The wording affects how an owner interprets the earlier `check-project` result.",
      "blocks_readiness": false,
      "category": "optional_polish",
      "expected": "The setup guide describes the path that `check-project` can report when no wrapper matches.",
      "id": "R7-F2",
      "location": {
        "file": "agent_review/README.md",
        "line": 190
      },
      "priority": "P3",
      "requested_correction": "Describe the fallback to the configured path when no suffixed sibling exists, consistent with the final resolver behavior.",
      "requested_evidence": "Check the wording against the resolver's final return and the regular-file check in `machine_facts`.",
      "title": "The guide omits the extensionless-file fallback",
      "trigger": "An anchored command stem contains a regular file and has no matching PATHEXT sibling."
    }
  ],
  "prior_finding_assessments": [
    {
      "assessment": "fix_verified",
      "finding_id": "R5-F4",
      "rationale": "The gated version probe selects the wrapper from the enrolled directory when the stem is absent, occupied by a directory, or occupied by an extensionless text launcher."
    },
    {
      "assessment": "fix_rejected",
      "finding_id": "R6-F1",
      "rationale": "The gated absolute-path fixture passes with the host's extension list. The same absolute filename is still substituted when `.CMD` is present and `.EXE` is omitted from `PATHEXT`."
    },
    {
      "assessment": "fix_verified",
      "finding_id": "R6-F2",
      "rationale": "PATH directories now pass through `is_fully_qualified`, which requires a Windows drive. The gated fixture places a reachable drive-less directory first and resolves the command from the fully qualified directory."
    },
    {
      "assessment": "fix_verified",
      "finding_id": "R6-F3",
      "rationale": "For null and numeric reviewer homes, the gated test confirms structured `check-project` diagnostics, blocked preflight with matching `--out` JSON, and enrollment refusal before state creation. An omitted reviewer home retains its default. R7-F1 concerns the separate legacy semantics of the developer directory."
    },
    {
      "assessment": "fix_verified",
      "finding_id": "R6-F4",
      "rationale": "The passing fixture uses native `splitdrive` and performs both pinning and enrollment from the temporary fixture directory. Its persisted-path assertion no longer depends on the checkout drive or a patched path function."
    }
  ],
  "request_id": "devproc-claude-machine-portability-20261127213301-ca87-r07-c9215b",
  "round": 7,
  "schema_version": "agent-review.review.v1",
  "summary": {
    "delivered_behavior": "The controller applies the three permitted profile settings, pins them at enrollment, reports profile drift and supplies the configured home to Codex subprocesses. The portable onboarding defaults, diagnostics and setup guide are present.",
    "pending_later_phase_work": [],
    "remaining_owner_review": [
      "After the corrections pass review, decide whether to merge PR #9 and install the reviewed controller on the owner's machines."
    ],
    "scope_reviewed": "Final mission requirements 1\u20137, with correction-round inspection focused on executable lookup, field validation, their callers and the five pending dispositions.",
    "unresolved_questions": []
  }
}
```
</details>

_Model-generated review by Codex using the requested model, posted by the agent-review controller through the owner's GitHub account. Not a human review or approval._
