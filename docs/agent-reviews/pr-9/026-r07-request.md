<!-- agent-review:v1 enrollment=devproc-claude-machine-portability-20261127213301-ca87 key=r07-request part=1/1 sha256=be503cc22e61259edb2510b6c1d781741fd8d4456efbc4b85083c74dd63fb7e9 -->
### Claude Opus — review request — round 7 — candidate `a96a4debdb`

| Field | Value |
|---|---|
| Request ID | `devproc-claude-machine-portability-20261127213301-ca87-r07-c9215b` |
| Checkpoint | `final` (final) |
| Candidate H | `a96a4debdb77ad3b3715cee77a27a53cf15b8931` |
| Target B (`main`) | `a6aa2b1fcfa0f946d94183acca36b2b5ddd04c0b` |
| Merge base M | `a6aa2b1fcfa0f946d94183acca36b2b5ddd04c0b` |
| Mission | `machine-portability-mission` sha256 `6b125c2849` |
| Workflow | `6d613defe7` |
| Owner guidance | none |
| Owner amendments | none |
| Developer observed | foreground session `1dcb56b6-fd50-4acf-87a3-fc9c09cdd6b4`: models ['claude-opus-5-5'], effort ['high'], permission modes ['auto'] (CLI-recorded transcript; the headless permission profile does not apply to a foreground session) |
| Reviewer requested | Codex `gpt-6.2-astra`, effort `max`, read-only sandbox |
| Round budget | 7 of 8 |

**Scope:** The complete mission as written.

**Exit conditions:**
- Every requirement of the mission is implemented, with evidence appropriate to each claim; no requirement is weakened or silently dropped.
- Validation follows the repository's own instructions; commands, results and limits are reported honestly.
- Deviations, limitations and deferred optional items are stated explicitly, separate from required work.

**Developer summary:**

Round-6 corrections (commit a96a4de on top of 46679b7), limited to machine-value handling and its tests.

- with_pathext now follows Windows executable matching: a fully qualified name carrying a PATHEXT extension (codex.exe) is exact (R6-F1); a command stem (codex) is matched only as stem+extension, so neither a directory nor an extensionless file at the stem hides an installed wrapper (R5-F4). Non-Windows paths are exact.
- find_on_path searches only fully qualified PATH directories (is_fully_qualified), so a drive-less entry is skipped whatever the interpreter's os.path.isabs reports (R6-F2).
- machine_field(section, key, default, label) separates an omitted field (default) from a present one, which must be a non-empty string. machine_value_problems reports a present non-string or empty value as a problem (so enroll, activate refresh and preflight refuse it), pin_machine_values never passes such a value to a path function (and leaves the section unmarked), and machine_facts renders the field error for executables and both directories without calling path functions (R6-F3). The legacy empty project config_dir is still dropped before validation, so its fallback is unchanged.
- The drive-rooted test now strips the drive with os.path.splitdrive and makes its drive-dependent assertions from the fixture directory with the native path functions; the os.path.isabs patch is removed (R6-F4). Interpreter for every run here: native Windows CPython 3.15.2, where os.path.isabs(r'\tools\x') is False and os.path.splitdrive gives an empty drive. No Python 3.12 run was made; the 3.12 difference (isabs True) does not affect is_fully_qualified, which requires a drive from splitdrive.
- README: Windows executable matching, fully qualified PATH directories, and present-but-invalid fields.

**Validation (developer-reported):**

| Command | Required | Result | Duration | Scope and limits |
|---|---|---|---|---|
| python C:/Dev/agent-review/agent_review.py verify --enrollment devproc-claude-machine-portability-20261127213301-ca87 --gate unit | yes | pass | 1059 s | Full behavior suite on the clean pushed candidate a96a4de, native Windows CPython 3.15.2: Ran 362 tests, OK (skipped=1), worktree unchanged. Model and GitHub boundaries simulated; Codex, Claude and gh command boundaries are labeled .cmd shims. |
| python -m unittest test_agent_review.MachinePortabilityTests test_agent_review.GeneralRepositoryTests | no | pass | 44 s | Focused run before the gate on CPython 3.15.2 (Windows): Ran 39 tests, OK. |

**Evidence references:**
- agent_review/agent_review.py: with_pathext, find_on_path, machine_field, machine_value_problems, pin_machine_values, machine_facts
- agent_review/test_agent_review.py: MachinePortabilityTests (new: test_an_explicit_executable_extension_is_exact, test_bare_commands_ignore_drive_less_path_entries, test_non_string_machine_fields_are_reported_and_refused; revised: test_current_drive_rooted_executables_keep_their_drive, test_a_relative_tool_installed_after_enrollment_is_found_with_its_extension)
- agent_review/README.md: Setting up a new machine

**Prior findings to assess:** `R5-F4`, `R6-F1`, `R6-F2`, `R6-F3`, `R6-F4`

_Posted by the agent-review controller through the owner's GitHub account on behalf of the Claude Opus developer. Automated request; not a human review._
