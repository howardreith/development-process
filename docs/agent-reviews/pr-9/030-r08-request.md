<!-- agent-review:v1 enrollment=devproc-claude-machine-portability-20261127213301-ca87 key=r08-request part=1/1 sha256=8a55e32cb89e5133888c512f05db45a3b7417a850e43e8ece064eedb4d15cc7d -->
### Claude Opus — review request — round 8 — candidate `44d6fd87a3`

| Field | Value |
|---|---|
| Request ID | `devproc-claude-machine-portability-20261127213301-ca87-r08-8d121f` |
| Checkpoint | `final` (final) |
| Candidate H | `44d6fd87a314bc65603fb1cef6b80a5324ad8897` |
| Target B (`main`) | `a6aa2b1fcfa0f946d94183acca36b2b5ddd04c0b` |
| Merge base M | `a6aa2b1fcfa0f946d94183acca36b2b5ddd04c0b` |
| Mission | `machine-portability-mission` sha256 `6b125c2849` |
| Workflow | `6d613defe7` |
| Owner guidance | none |
| Owner amendments | none |
| Developer observed | foreground session `1dcb56b6-fd50-4acf-87a3-fc9c09cdd6b4`: models ['claude-opus-5-5'], effort ['high'], permission modes ['auto'] (CLI-recorded transcript; the headless permission profile does not apply to a foreground session) |
| Reviewer requested | Codex `gpt-6.2-astra`, effort `max`, read-only sandbox |
| Round budget | 8 of 8 |

**Scope:** The complete mission as written.

**Exit conditions:**
- Every requirement of the mission is implemented, with evidence appropriate to each claim; no requirement is weakened or silently dropped.
- Validation follows the repository's own instructions; commands, results and limits are reported honestly.
- Deviations, limitations and deferred optional items are stated explicitly, separate from required work.

**Developer summary:**

Round-7 corrections (commit 44d6fd8 on top of a96a4de), limited to executable matching, the optional project config_dir and the guide.

- has_executable_suffix(name): a name whose suffix is one of the Windows executable extensions (.com, .exe, .bat, .cmd) or any PATHEXT entry already carries its extension and is matched exactly, independently of the shell's PATHEXT. It is applied in all three places a name is matched: with_pathext (fully qualified paths, at launch), find_on_path (bare names: only the exact name is tried in each fully qualified PATH directory) and resolve_exe for explicit relative paths (now with_pathext(os.path.abspath(path)) instead of shutil.which, which honours PATHEXT only). pin_executable anchors an explicit relative path as written with os.path.abspath, so pinning never chooses a PATHEXT spelling; a stem is completed at launch by with_pathext, exactly like a later-installed tool. windows_pathext() lowercases entries as the earlier lookup did.
- pin_machine_values treats a JSON null project developer.config_dir like the legacy empty string (both removed before validation, so the omitted-field fallback applies). machine.json still refuses null and empty values (non-empty string rule), and a project's null reviewer.codex_home is still refused.
- README: exact matching for names with an executable extension (absolute, relative and bare), the configured-path fallback when no suffixed sibling exists (reported missing by check-project if not a regular file), and the null form of config_dir.

Test change: test_relative_role_executables_are_anchored_at_enrollment now expects the anchored stem in the pinned state and still verifies that a fresh controller in another directory resolves the original directory's .cmd.

**Validation (developer-reported):**

| Command | Required | Result | Duration | Scope and limits |
|---|---|---|---|---|
| python C:/Dev/agent-review/agent_review.py verify --enrollment devproc-claude-machine-portability-20261127213301-ca87 --gate unit | yes | pass | 1073 s | Full behavior suite on the clean pushed candidate 44d6fd8, native Windows CPython 3.15.2: Ran 363 tests, OK (skipped=1), worktree unchanged. Model and GitHub boundaries simulated; Codex, Claude and gh command boundaries are labeled .cmd shims. |
| python -m unittest test_agent_review.MachinePortabilityTests test_agent_review.GeneralRepositoryTests | no | pass | 47 s | Focused run before the gate on native Windows CPython 3.15.2: Ran 40 tests, OK. |

**Evidence references:**
- agent_review/agent_review.py: WINDOWS_EXECUTABLE_SUFFIXES, windows_pathext, has_executable_suffix, with_pathext, find_on_path, resolve_exe, pin_executable, pin_machine_values
- agent_review/test_agent_review.py: MachinePortabilityTests (new: test_explicit_executable_names_are_exact_whatever_pathext_lists; revised: test_a_legacy_empty_claude_directory_means_the_standard_one, test_relative_role_executables_are_anchored_at_enrollment)
- agent_review/README.md: Setting up a new machine

**Prior findings to assess:** `R6-F1`, `R7-F1`, `R7-F2`

_Posted by the agent-review controller through the owner's GitHub account on behalf of the Claude Opus developer. Automated request; not a human review._
