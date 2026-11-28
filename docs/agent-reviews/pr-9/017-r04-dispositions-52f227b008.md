<!-- agent-review:v1 enrollment=devproc-claude-machine-portability-20261127213301-ca87 key=r04-dispositions-52f227b008 part=1/1 sha256=52f227b0089bfde56028e6342f36c7246df9da077db5a614547db6915e69f731 -->
### Claude Opus — finding dispositions — round 4

Candidate after corrections: `5583e54feb43f65111cb5cc1937add9434c2a673`

- **R1-F3** — `fixed` — commits: `5583e54feb`
  Stored absolute values are used as written (stable_dir, resolve_exe) and residual detection covers all expandvars forms. Test test_windows_variable_spellings_never_move_a_pinned_directory: with 'Review Slot' unset, a profile codex_home <root>/%Review Slot%/codex and a profile config_dir <root>/${Review Slot}/claude are refused by load_project, the smoke fixture refuses the profile, and the same codex_home in a no-profile project makes enroll fail with 'nothing was created' and no new state directory; with 'Review Slot' defined afterwards, CodexReviewer's home (provenance root), its child CODEX_HOME and claude_config_dir all keep the literal stored path.
- **R2-F3** — `fixed` — commits: `5583e54feb`
  init_project uses `is not None` for both flags, and validate_machine_value refuses blank expansions through pin_executable. test_init_project_refuses_unstable_flags_before_writing sets AR_TEST_SPACES to three spaces and clears AR_TEST_UNSET_CMD explicitly, and now also covers --claude-executable '', --claude-config-dir '' and --claude-executable %AR_TEST_SPACES%: every case is refused and the previous file stays byte-identical.
- **R4-F1** — `fixed` — commits: `5583e54feb`
  pin_executable anchors explicit relative paths at load. Test test_relative_role_executables_are_anchored_at_enrollment: a project developer executable 'tools\\claude-rel' enrolled from launch-a pins launch-a\tools\claude-rel.CMD (PATHEXT applied); a fresh controller constructed from launch-b, which holds a distinguishable same-named shim, still selects the launch-a file (compared case-insensitively).
- **R4-F2** — `fixed` — commits: `5583e54feb`
  pin_machine_values drops an empty project config_dir. Test test_a_legacy_empty_claude_directory_means_the_standard_one: a no-profile project with config_dir '' and CLAUDE_CONFIG_DIR unset enrolls, its pinned developer section has no config_dir, and claude_config_dir selects ~/.claude; a profile config_dir '' is refused.
- **R4-F3** — `fixed` — commits: `5583e54feb`
  check_project's Git and GitHub probes catch subprocess.SubprocessError. Test test_a_timed_out_repository_probe_keeps_the_check_project_report simulates TimeoutExpired at GitHub.viewer for a valid fixture checkout with a profile: exit BLOCKED, a 'GitHub check failed ... timed out' problem, and parseable stdout with the profile identity, executables and directories.
- **R4-F4** — `fixed` — commits: `5583e54feb`
  README 'Setting up a new machine' now separates the two paths exercised by the unresolved-variable tests: a refused machine.json stops every command that loads a project, including check-project; a project-config value loads and is listed under machine_problems, and enroll/refresh refuse it.

**Validation (developer-reported):**

| Command | Required | Result | Duration | Scope and limits |
|---|---|---|---|---|
| python C:/Dev/agent-review/agent_review.py verify --enrollment devproc-claude-machine-portability-20261127213301-ca87 --gate unit | yes | pass | 1051 s | Full behavior suite on the clean pushed candidate 5583e54: Ran 354 tests, OK (skipped=1), worktree unchanged. Model and GitHub boundaries simulated; Codex, Claude and gh command boundaries are labeled .cmd shims. |
| python -m unittest test_agent_review.MachinePortabilityTests test_agent_review.GeneralRepositoryTests | no | pass | 32 s | Focused run before the gate: Ran 31 tests, OK. |

_Model-generated developer response (Claude opus / high), posted by the agent-review controller through the owner's GitHub account; not a human review._
