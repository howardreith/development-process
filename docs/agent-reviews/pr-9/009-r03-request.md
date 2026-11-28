<!-- agent-review:v1 enrollment=devproc-claude-machine-portability-20261127213301-ca87 key=r03-request part=1/1 sha256=98c65951632fa758811c78bdd4438bf799beb7418ce8f5e04b17f4b0c6ebf999 -->
### Claude Opus — review request — round 3 — candidate `c2f28fc0d9`

| Field | Value |
|---|---|
| Request ID | `devproc-claude-machine-portability-20261127213301-ca87-r03-61e357` |
| Checkpoint | `final` (final) |
| Candidate H | `c2f28fc0d93ec4be9503ab3f6ff1e0f4ec78f5a5` |
| Target B (`main`) | `a6aa2b1fcfa0f946d94183acca36b2b5ddd04c0b` |
| Merge base M | `a6aa2b1fcfa0f946d94183acca36b2b5ddd04c0b` |
| Mission | `machine-portability-mission` sha256 `6b125c2849` |
| Workflow | `6d613defe7` |
| Owner guidance | none |
| Owner amendments | none |
| Developer observed | foreground session `1dcb56b6-fd50-4acf-87a3-fc9c09cdd6b4`: models ['claude-opus-5-5'], effort ['high'], permission modes ['auto'] (CLI-recorded transcript; the headless permission profile does not apply to a foreground session) |
| Reviewer requested | Codex `gpt-6.2-astra`, effort `max`, read-only sandbox |
| Round budget | 3 of 5 |

**Scope:** The complete mission as written.

**Exit conditions:**
- Every requirement of the mission is implemented, with evidence appropriate to each claim; no requirement is weakened or silently dropped.
- Validation follows the repository's own instructions; commands, results and limits are reported honestly.
- Deviations, limitations and deferred optional items are stated explicitly, separate from required work.

**Developer summary:**

Round-2 corrections (commit c2f28fc on top of 4d4b302) for the two reopened findings and the three new ones.

- pin_machine_values (agent_review.py) runs inside load_project_effective after the profile overlay: developer.config_dir and reviewer.codex_home are expanded once through stable_dir, and an executable that expands to an absolute path is stored expanded. Enrollment and activate(refresh_project) therefore pin absolute values, and later controller instances never re-expand an environment template. A value that cannot be made stable (relative or self-referencing) is left as configured so loading does not newly fail; CodexReviewer/claude_config_dir still refuse it at the boundary and machine_facts reports it. test_live_smoke.smoke_machine_config pins through the same function before the fixture's agent-home switch.
- check_project now reports machine availability as facts['machine_problems'] (unresolvable or absent executables, invalid or absent Codex home, invalid Claude config dir) and no longer adds them to problems, so the command's exit status is decided by the same repository, GitHub and policy checks as before; the resolved paths, availability details and the load's profile identity stay in the output.
- The preflight CLI catches UsageError/CommandError/OSError from preflight() (a configured CLI that cannot be resolved or started), emits {at, project, machine, ok: false, error} on stdout and to --out, and exits BLOCKED.
- resolve_exe again accepts an explicit relative path containing a separator: it is checked as given by shutil.which (no PATH search for such names, as before) and returned as an absolute path; bare names keep the PATH-only lookup. The profile grammar still refuses relative executables.
- validate_machine_value is the shared grammar (profile and init-project); init_project validates the executable, config_dir and codex_home it is about to write before check_policy and the atomic write, so a refused flag leaves the previous file byte-identical.
- README: load-time pinning, explicit relative paths in project configs, check-project machine_problems and the preflight failure report.

Intentional test expectation changes: GeneralRepositoryTests.test_init_project_onboards_a_repository_into_the_machine_home now compares the loaded project with pin_machine_values(written config) (loading pins ~ paths); the bare-command test now asserts that an explicit relative path resolves to the planted file's absolute path (the R2-F2 behavior) while the bare name is still refused; two profile expectations compare pinned absolute values.

**Validation (developer-reported):**

| Command | Required | Result | Duration | Scope and limits |
|---|---|---|---|---|
| python C:/Dev/agent-review/agent_review.py verify --enrollment devproc-claude-machine-portability-20261127213301-ca87 --gate unit | yes | pass | 898 s | Full behavior suite on the clean pushed candidate c2f28fc: Ran 346 tests, OK (skipped=1), worktree unchanged. Model and GitHub boundaries simulated; Codex, Claude and gh command boundaries are labeled .cmd shims. |
| python -m unittest test_agent_review.MachinePortabilityTests test_agent_review.GeneralRepositoryTests | no | pass | 25 s | Focused run before the gate: Ran 23 tests, OK (18 MachinePortabilityTests, 5 GeneralRepositoryTests). |

**Evidence references:**
- agent_review/agent_review.py: resolve_exe, validate_machine_value, pin_machine_values, load_project_effective, check_project, init_project, dispatch (preflight)
- agent_review/test_agent_review.py: MachinePortabilityTests (new: test_directory_templates_are_pinned_when_the_configuration_is_loaded, test_local_availability_does_not_change_the_check_project_result, test_preflight_reports_the_machine_when_a_cli_is_missing, test_explicit_relative_tool_paths_still_work_without_a_profile, test_init_project_refuses_unstable_flags_before_writing), GeneralRepositoryTests.test_init_project_onboards_a_repository_into_the_machine_home
- agent_review/test_live_smoke.py: smoke_machine_config
- agent_review/README.md: Setting up a new machine; Onboarding a repository

**Prior findings to assess:** `R1-F3`, `R1-F7`, `R2-F1`, `R2-F2`, `R2-F3`

_Posted by the agent-review controller through the owner's GitHub account on behalf of the Claude Opus developer. Automated request; not a human review._
