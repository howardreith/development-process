<!-- agent-review:v1 enrollment=devproc-claude-machine-portability-20261127213301-ca87 key=r01-request part=1/1 sha256=57b8fabaae45bb810cbd7aa15b5d235e1afbec064cfb29b3eb6c76d354fd060d -->
### Claude Opus — review request — round 1 — candidate `df01926929`

| Field | Value |
|---|---|
| Request ID | `devproc-claude-machine-portability-20261127213301-ca87-r01-e7e2f0` |
| Checkpoint | `final` (final) |
| Candidate H | `df01926929345c835106c94948bcdb8fd56ed3e4` |
| Target B (`main`) | `a6aa2b1fcfa0f946d94183acca36b2b5ddd04c0b` |
| Merge base M | `a6aa2b1fcfa0f946d94183acca36b2b5ddd04c0b` |
| Mission | `machine-portability-mission` sha256 `6b125c2849` |
| Workflow | `6d613defe7` |
| Owner guidance | none |
| Owner amendments | none |
| Developer observed | foreground session `1dcb56b6-fd50-4acf-87a3-fc9c09cdd6b4`: models ['claude-opus-5-5'], effort ['high'], permission modes ['auto'] (CLI-recorded transcript; the headless permission profile does not apply to a foreground session) |
| Reviewer requested | Codex `gpt-6.2-astra`, effort `max`, read-only sandbox |
| Round budget | 1 of 5 |

**Scope:** The complete mission as written.

**Exit conditions:**
- Every requirement of the mission is implemented, with evidence appropriate to each claim; no requirement is weakened or silently dropped.
- Validation follows the repository's own instructions; commands, results and limits are reported honestly.
- Deviations, limitations and deferred optional items are stated explicitly, separate from required work.

**Developer summary:**

Machine portability for the controller (all seven mission requirements).

1. Reviewer Codex home is explicit: CodexReviewer.env() returns the inherited environment with CODEX_HOME set to the configured reviewer.codex_home; version(), auth_route() and every review/preflight Popen use it, so the rollout the reviewer writes is the one provenance() reads from self.home. An inherited CODEX_HOME (on the second machine, a home dedicated to another project) no longer decides where a review runs or is verified.
2. Machine profile: <agent home>/machine.json (schema agent-review.machine.v1) may set only developer.executable, developer.config_dir and reviewer.codex_home (MACHINE_KEYS). load_machine_profile() refuses unreadable JSON, a missing/wrong schema_version, any other section or key (models, effort, permissions, gates, limits) and non-string or blank values with a UsageError. load_project() applies it (apply_machine_profile, deep copy) before check_policy, so it covers shipped and user-local projects alike. Without the file nothing changes.
3. Pinning: enroll() and activate(refresh_project) both obtain the config through load_project(), so state['project'] (and project_digest) is the effective, profile-applied configuration; a later profile change does not reach a running enrollment until activate refreshes it, where project_history records the changed digest, as for any other project change. No state format change; existing enrollments load unchanged.
4. init-project: explicit --claude-executable (new flag) / --claude-config-dir win; then the nima rule (config_dir ~/.claude) is preserved; then the machine profile (developer keys and reviewer.codex_home); otherwise executable 'claude' on PATH and no config_dir key, i.e. Claude Code's own standard directory. The hardcoded %USERPROFILE%/.local/bin/claude.exe and %USERPROFILE%/.claude-personal defaults are gone.
5. Visibility: machine_facts() (profile path or null, effective developer executable, effective Claude config dir, effective Codex home) is added to check-project facts and to the preflight output. check-project also reports a missing developer/reviewer executable and a missing Codex home as problems.
   Related consistency fix: claude_config_dir() is now the single source for where developer transcripts are read (ClaudeDeveloper._transcripts and the permission probe's user-settings lookup): the configured dir, else an inherited CLAUDE_CONFIG_DIR (which the child CLI also inherits, since env() does not strip it), else ~/.claude. Previously an unset config_dir with an inherited CLAUDE_CONFIG_DIR read transcripts from the wrong place.
6. Tests: MachinePortabilityTests (7 tests) with the real Env fixture (real temporary repositories, enrollment, activation): a simulated Codex CLI (.cmd shim, the external boundary) records CODEX_HOME for --version, login status and exec while a different CODEX_HOME is inherited; the profile replaces only the three facts (everything else identical, partial profiles keep other facts); ten policy-changing or malformed profiles plus missing schema and invalid JSON are refused; a profile change leaves the pinned enrollment config untouched until activate(refresh_project) applies it with a changed digest in project_history; re-enrollment pins the effective config; claude_config_dir precedence; init-project precedence (defaults, profile, flags).
7. Documentation: 'Setting up a new machine' in agent_review/README.md (profile format and semantics, explicit CODEX_HOME, dedicated Codex home login in bash syntax for Claude Code's ! prefix, install/check-project/preflight, slow-gate timeouts), plus init-project's new defaults in 'Onboarding a repository'.

Shipped project configs are unchanged and keep their explicit paths, so the original machine (no profile) behaves exactly as before. The owner model policy is untouched. This review runs under the installed controller 9cbb1e3 with a user-local project config (development-process-local) carrying this machine's paths and a 120-minute unit timeout, and with CODEX_HOME set in the controller's environment as the pre-fix workaround; the candidate removes the need for that workaround.

**Validation (developer-reported):**

| Command | Required | Result | Duration | Scope and limits |
|---|---|---|---|---|
| python C:/Dev/agent-review/agent_review.py verify --enrollment devproc-claude-machine-portability-20261127213301-ca87 --gate unit | yes | pass | 910 s | Full behavior suite on the clean pushed candidate df01926: Ran 335 tests, OK (skipped=1), worktree unchanged. Includes the 7 new MachinePortabilityTests. Model and GitHub boundaries are simulated as in the rest of the suite; the Codex boundary is a labeled .cmd shim. |
| python C:/Dev/agent-review/agent_review.py preflight --project development-process-local (installed 9cbb1e3, CODEX_HOME=~/.codex in the environment) | no | pass | about 2 min | Run before this change on the installed controller to prove the machine works: developer claude-opus-5-5 effort high; reviewer gpt-6.2-astra effort max, read-only, approval never, pro plan, no problems. Not rerun on the candidate (the candidate is not installed during this run, per AGENTS.md); permission-isolation probe skipped because no user-level status allowance exists on this machine. |

**Evidence references:**
- planning/MACHINE-PORTABILITY-MISSION.md
- agent_review/agent_review.py: CodexReviewer.env/version/auth_route/run; claude_config_dir; MACHINE_SCHEMA, MACHINE_KEYS, load_machine_profile, apply_machine_profile, machine_facts, load_project; check_project; preflight; init_project; build_parser init-project --claude-executable
- agent_review/test_agent_review.py: FakeOnboardingGitHub, MachinePortabilityTests
- agent_review/README.md: Setting up a new machine; Onboarding a repository

_Posted by the agent-review controller through the owner's GitHub account on behalf of the Claude Opus developer. Automated request; not a human review._
