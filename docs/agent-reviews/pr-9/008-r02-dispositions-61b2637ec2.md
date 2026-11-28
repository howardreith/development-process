<!-- agent-review:v1 enrollment=devproc-claude-machine-portability-20261127213301-ca87 key=r02-dispositions-61b2637ec2 part=1/1 sha256=61b2637ec29019b8f276c4f4424b379f8c8839bf3be3714cc4fcb14ba89124e3 -->
### Claude Opus — finding dispositions — round 2

Candidate after corrections: `c2f28fc0d93ec4be9503ab3f6ff1e0f4ec78f5a5`

- **R1-F3** — `fixed` — commits: `c2f28fc0d9`
  pin_machine_values in load_project_effective. Test test_directory_templates_are_pinned_when_the_configuration_is_loaded: a real fixture enrollment whose reviewer.codex_home is %AR_TEST_REVIEW_ROOT%/codex is made with the variable set to <root>/first; state.json pins <root>/first/codex; with the variable changed to <root>/second, a new controller instance's CodexReviewer has home (provenance root) and child CODEX_HOME <root>/first/codex. smoke_machine_config, called while the variable was 'first' with a profile codex_home %AR_TEST_REVIEW_ROOT%/profile-codex, returns <root>/first/profile-codex, which stays fixed after the change.
- **R1-F7** — `fixed` — commits: `c2f28fc0d9`
  check_project reports machine_problems outside problems. Test test_local_availability_does_not_change_the_check_project_result runs `check-project` through ar.main against a valid fixture repository with a simulated gh (.cmd shim), no profile, an absent absolute developer executable and an absent Codex home: exit OK, problems [], machine_profile null, developer_executable.problem 'does not exist', codex_home path reported, two machine_problems. With an unapproved origin the same command exits BLOCKED with the origin problem.
- **R2-F1** — `fixed` — commits: `c2f28fc0d9`
  Preflight CLI failure path. Test test_preflight_reports_the_machine_when_a_cli_is_missing runs `preflight --project <fixture> --out <file>` through ar.main with a missing absolute developer executable (nothing launches): exit BLOCKED, ok false, an error, the machine report naming the missing executable on stdout, and the --out file identical to stdout.
- **R2-F2** — `fixed` — commits: `c2f28fc0d9`
  resolve_exe checks explicit relative paths as given and returns them absolute. Test test_explicit_relative_tool_paths_still_work_without_a_profile: from the fixture root, GitHub('owner/repo', gh='tools\\gh-sim.cmd') selects <root>/tools/gh-sim.cmd and viewer() returns the simulated login. The bare-name shadowing test still selects the PATH copy over the worktree copy and refuses the bare name when only the worktree has it, and now also shows '.\\claude-sim.cmd' resolving to the worktree file's absolute path.
- **R2-F3** — `fixed` — commits: `c2f28fc0d9`
  init_project calls validate_machine_value for the three machine values before check_policy and the atomic write. Test test_init_project_refuses_unstable_flags_before_writing: after a valid user-local project is written, init-project --force with --claude-config-dir %CLAUDE_CONFIG_DIR%, with a relative config dir, and with a relative executable path each raises UsageError and the previous file stays byte-identical; the existing flag-precedence test still passes.

**Validation (developer-reported):**

| Command | Required | Result | Duration | Scope and limits |
|---|---|---|---|---|
| python C:/Dev/agent-review/agent_review.py verify --enrollment devproc-claude-machine-portability-20261127213301-ca87 --gate unit | yes | pass | 898 s | Full behavior suite on the clean pushed candidate c2f28fc: Ran 346 tests, OK (skipped=1), worktree unchanged. Model and GitHub boundaries simulated; Codex, Claude and gh command boundaries are labeled .cmd shims. |
| python -m unittest test_agent_review.MachinePortabilityTests test_agent_review.GeneralRepositoryTests | no | pass | 25 s | Focused run before the gate: Ran 23 tests, OK (18 MachinePortabilityTests, 5 GeneralRepositoryTests). |

_Model-generated developer response (Claude opus / high), posted by the agent-review controller through the owner's GitHub account; not a human review._
