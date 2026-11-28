<!-- agent-review:v1 enrollment=devproc-claude-machine-portability-20261127213301-ca87 key=r06-request part=1/1 sha256=885ac2585cb0ca467c561fced5b061f54616b662deb7c5363f21e70c43646da7 -->
### Claude Opus — review request — round 6 — candidate `46679b7bd4`

| Field | Value |
|---|---|
| Request ID | `devproc-claude-machine-portability-20261127213301-ca87-r06-297ff8` |
| Checkpoint | `final` (final) |
| Candidate H | `46679b7bd4ec8b3a767e7610fd71f7da187a23af` |
| Target B (`main`) | `a6aa2b1fcfa0f946d94183acca36b2b5ddd04c0b` |
| Merge base M | `a6aa2b1fcfa0f946d94183acca36b2b5ddd04c0b` |
| Mission | `machine-portability-mission` sha256 `6b125c2849` |
| Workflow | `6d613defe7` |
| Owner guidance | none |
| Owner amendments | none |
| Developer observed | foreground session `1dcb56b6-fd50-4acf-87a3-fc9c09cdd6b4`: models ['claude-opus-5-5'], effort ['high'], permission modes ['auto'] (CLI-recorded transcript; the headless permission profile does not apply to a foreground session) |
| Reviewer requested | Codex `gpt-6.2-astra`, effort `max`, read-only sandbox |
| Round budget | 6 of 8 |

**Scope:** The complete mission as written.

**Exit conditions:**
- Every requirement of the mission is implemented, with evidence appropriate to each claim; no requirement is weakened or silently dropped.
- Validation follows the repository's own instructions; commands, results and limits are reported honestly.
- Deviations, limitations and deferred optional items are stated explicitly, separate from required work.

**Developer summary:**

Round-5 corrections (commit 46679b7 on top of 5583e54). The round-4 literal-path rule applied to every absolute value; it now applies only to values the configuration load actually pinned.

- PINNED_MARK ('machine_values_pinned'): pin_machine_values sets it on a role section (developer, reviewer) only when every machine value in that section pinned without a problem, and removes any copy a project file carried. resolve_exe(name, literal) and stable_dir(value, ..., literal) use a value as written only when the role boundary passes literal=True for a marked section (ClaudeDeveloper.exe, claude_config_dir, CodexReviewer exe and home, machine_facts). Everything else is expanded as configured: the GitHub client's gh (R5-F2) and the raw settings of an enrollment pinned before this release, which keep them through bare activation because activation without --refresh-project does not reload the project (R5-F3). A section with an invalid value is unmarked, so diagnostics and launches re-validate it and report the refusal instead of using it literally (R5-F1).
- machine_facts adds invalid_values (machine_value_problems of the loaded configuration); check_project appends them to machine_problems without changing its exit policy; the preflight CLI refuses them through its structured failure output before preflight() launches either role.
- is_fully_qualified (absolute and, on Windows, with a drive) replaces os.path.isabs for pinning, the profile/init grammar and resolve_exe, so a current-drive-rooted executable (\\tools\\x, absolute for os.path.isabs before Python 3.13) is anchored with its drive by os.path.abspath (R4-F1).
- with_pathext: a fully qualified executable that does not exist is tried with each PATHEXT extension, so an extensionless relative path anchored before the tool was installed finds, for example, codex.cmd in that directory later (R5-F4).
- README: which values are used literally and which are expanded, drive anchoring, later installation, the preflight refusal and invalid_values, and the empty config_dir fallback (inherited CLAUDE_CONFIG_DIR when set, otherwise ~/.claude).

Test change: test_windows_variable_spellings_never_move_a_pinned_directory now passes the pinned mark (the form the load stores) for its literal-use assertions; unmarked raw values are expanded by design (R5-F3).

**Validation (developer-reported):**

| Command | Required | Result | Duration | Scope and limits |
|---|---|---|---|---|
| python C:/Dev/agent-review/agent_review.py verify --enrollment devproc-claude-machine-portability-20261127213301-ca87 --gate unit | yes | pass | 1015 s | Full behavior suite on the clean pushed candidate 46679b7: Ran 359 tests, OK (skipped=1), worktree unchanged. Model and GitHub boundaries simulated; Codex, Claude and gh command boundaries are labeled .cmd shims. |
| python -m unittest test_agent_review.MachinePortabilityTests test_agent_review.GeneralRepositoryTests | no | pass | 44 s | Focused run before the gate: Ran 36 tests, OK. |

**Evidence references:**
- agent_review/agent_review.py: PINNED_MARK, is_fully_qualified, with_pathext, resolve_exe, stable_dir, pin_executable, validate_machine_value, pin_machine_values, machine_facts, check_project, CodexReviewer.__init__, ClaudeDeveloper.exe, claude_config_dir, dispatch (preflight)
- agent_review/test_agent_review.py: MachinePortabilityTests (new: test_current_drive_rooted_executables_keep_their_drive, test_invalid_project_directories_are_shown_and_never_launched, test_github_executable_templates_still_expand, test_bare_activation_keeps_a_legacy_enrollments_expansion, test_a_relative_tool_installed_after_enrollment_is_found_with_its_extension)
- agent_review/README.md: Setting up a new machine

**Prior findings to assess:** `R4-F1`, `R5-F1`, `R5-F2`, `R5-F3`, `R5-F4`, `R5-F5`

_Posted by the agent-review controller through the owner's GitHub account on behalf of the Claude Opus developer. Automated request; not a human review._
