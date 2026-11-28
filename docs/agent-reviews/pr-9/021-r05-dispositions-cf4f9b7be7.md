<!-- agent-review:v1 enrollment=devproc-claude-machine-portability-20261127213301-ca87 key=r05-dispositions-cf4f9b7be7 part=1/1 sha256=cf4f9b7be7c4866661d48a22afe3d255a9109cc4f6b4781ac7f2109f43ba9fc6 -->
### Claude Opus — finding dispositions — round 5

Candidate after corrections: `46679b7bd4ec8b3a767e7610fd71f7da187a23af`

- **R4-F1** — `fixed` — commits: `46679b7bd4`
  is_fully_qualified in pin_executable, validate_machine_value and resolve_exe. Test test_current_drive_rooted_executables_keep_their_drive: the fixture shim's path with its drive stripped and leading separator kept; with os.path.isabs patched to Python 3.12 ntpath semantics, is_fully_qualified is False and pin_machine_values stores the full path with the drive; a real enrollment from the fixture root stores the drive-qualified path; the profile grammar refuses the drive-less spelling. The two-directory relative case still passes.
- **R5-F1** — `fixed` — commits: `46679b7bd4`
  Sections with an invalid value are not marked, machine_facts reports invalid_values, check_project lists them in machine_problems, preflight refuses them before launching. Test test_invalid_project_directories_are_shown_and_never_launched, once for developer.config_dir and once for reviewer.codex_home set to <root>/%AR_UNSET_SLOT%/<key> with the variable cleared: check-project exits OK (machine diagnostics keep the exit policy) and its JSON names the unresolved variable in machine_problems and in the directory fact (path null); preflight exits BLOCKED with the unresolved variable in error, an identical --out file, and neither recording shim (developer or reviewer) was invoked.
- **R5-F2** — `fixed` — commits: `46679b7bd4`
  GitHub keeps resolve_exe's default expansion. Test test_github_executable_templates_still_expand: a no-profile project with gh <root>/%AR_GH_DIR%/gh-sim.cmd and AR_GH_DIR=gh-shim; GitHub(...).gh is the expanded shim path and check-project exits OK with actor 'owner' from the simulated probe.
- **R5-F3** — `fixed` — commits: `46679b7bd4`
  Only marked sections are used literally. Test test_bare_activation_keeps_a_legacy_enrollments_expansion: a fixture state rewritten to the pre-pinning form (no machine_profile key, no marks, developer executable <root>/%AR_LEGACY_BIN%/claude-legacy.cmd, reviewer codex_home <root>/%AR_LEGACY_HOME%) with a different machine profile present; after a bare activate, a new controller's ClaudeDeveloper selects <root>/bin/claude-legacy.cmd and its CodexReviewer uses <root>/legacy-home as provenance root and child CODEX_HOME; the profile's codex_home was not applied.
- **R5-F4** — `fixed` — commits: `46679b7bd4`
  with_pathext in resolve_exe. Test test_a_relative_tool_installed_after_enrollment_is_found_with_its_extension: a project reviewer executable 'tools\\codex' enrolled from launch-c before any codex exists pins <launch-c>/tools/codex; codex.cmd is then installed there (and a distinguishable one in launch-d); from launch-d, a fresh CodexReviewer resolves the launch-c codex.cmd and its version probe prints 'codex-cli first'.
- **R5-F5** — `fixed` — commits: `46679b7bd4`
  README now describes the empty project config_dir as the inherited CLAUDE_CONFIG_DIR when set, otherwise ~/.claude, matching claude_config_dir and test_a_legacy_empty_claude_directory_means_the_standard_one.

**Validation (developer-reported):**

| Command | Required | Result | Duration | Scope and limits |
|---|---|---|---|---|
| python C:/Dev/agent-review/agent_review.py verify --enrollment devproc-claude-machine-portability-20261127213301-ca87 --gate unit | yes | pass | 1015 s | Full behavior suite on the clean pushed candidate 46679b7: Ran 359 tests, OK (skipped=1), worktree unchanged. Model and GitHub boundaries simulated; Codex, Claude and gh command boundaries are labeled .cmd shims. |
| python -m unittest test_agent_review.MachinePortabilityTests test_agent_review.GeneralRepositoryTests | no | pass | 44 s | Focused run before the gate: Ran 36 tests, OK. |

_Model-generated developer response (Claude opus / high), posted by the agent-review controller through the owner's GitHub account; not a human review._
