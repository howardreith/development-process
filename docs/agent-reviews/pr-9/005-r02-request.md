<!-- agent-review:v1 enrollment=devproc-claude-machine-portability-20261127213301-ca87 key=r02-request part=1/1 sha256=96a7b47a1f01a2fa2429256db094dbe3b7a2590aa63aa30d154ae63ced7c0974 -->
### Claude Opus — review request — round 2 — candidate `4d4b302b90`

| Field | Value |
|---|---|
| Request ID | `devproc-claude-machine-portability-20261127213301-ca87-r02-ed85b7` |
| Checkpoint | `final` (final) |
| Candidate H | `4d4b302b901654dd973c8d971a70ba73d8163c0d` |
| Target B (`main`) | `a6aa2b1fcfa0f946d94183acca36b2b5ddd04c0b` |
| Merge base M | `a6aa2b1fcfa0f946d94183acca36b2b5ddd04c0b` |
| Mission | `machine-portability-mission` sha256 `6b125c2849` |
| Workflow | `6d613defe7` |
| Owner guidance | none |
| Owner amendments | none |
| Developer observed | foreground session `1dcb56b6-fd50-4acf-87a3-fc9c09cdd6b4`: models ['claude-opus-5-5'], effort ['high'], permission modes ['auto'] (CLI-recorded transcript; the headless permission profile does not apply to a foreground session) |
| Reviewer requested | Codex `gpt-6.2-astra`, effort `max`, read-only sandbox |
| Round budget | 2 of 5 |

**Scope:** The complete mission as written.

**Exit conditions:**
- Every requirement of the mission is implemented, with evidence appropriate to each claim; no requirement is weakened or silently dropped.
- Validation follows the repository's own instructions; commands, results and limits are reported honestly.
- Deviations, limitations and deferred optional items are stated explicitly, separate from required work.

**Developer summary:**

Round-1 corrections (commits 31f1a9f and 4d4b302 on top of df01926). Machine settings now resolve from trusted inputs with one meaning for launch, provenance and diagnostics; a changed profile is observable during an enrollment while adoption stays behind the owner's explicit project refresh; onboarding defaults, the live-smoke fixture, the unit tests and the setup guide are corrected. Shipped project configs, the owner model policy, permission checks, gate policy and pinned-version compatibility (states without the new key) are unchanged.

Key changes in agent_review/agent_review.py:
- find_on_path/is_command_name/resolve_exe: a bare command is searched only in PATH's absolute directories (PATHEXT on Windows), never the current directory; a relative path with separators is refused. Used by ClaudeDeveloper.exe, CodexReviewer.exe, GitHub and the diagnostics.
- stable_dir: config_dir and codex_home must expand (~, %USERPROFILE%) to absolute paths and may not reference %CLAUDE_CONFIG_DIR% / %CODEX_HOME% / $VAR forms; applied in claude_config_dir (and so ClaudeDeveloper.config_dir), CodexReviewer.__init__ and profile validation (which also requires executable to be a command name or absolute).
- load_machine_profile: refuses a file whose resolved location is not directly in agent_home().resolve() (the _trusted rule) and decodes with _no_duplicate_keys; machine_identity gives {path, sha256 of the settings}.
- load_project_effective returns (cfg, identity); load_project wraps it. enroll stores state['machine_profile'] (passed into _enroll_into); _activate(refresh_project) replaces it with the refreshed load's identity.
- Controller.machine_profile_status compares the pinned identity with the current profile (or the load problem); status() always includes it, review_outcome() (the review command result) includes it when changed, with the exact `activate --enrollment <id> --refresh-project <project>` command. Legacy states without the key report pinned null with a note and are never compared.
- machine_facts(cfg, identity): resolved developer and reviewer executables (path or problem, including a missing absolute path), Claude config dir and Codex home (path or problem), and the identity from the load; check_project(cfg, repo, machine) and preflight(cfg, root, machine) take the identity from load_project_effective in the CLI.
- init_project: default config_dir '~/.claude' written explicitly; in_nima() compares path components (C:\Dev\nima and descendants only).
- test_live_smoke.smoke_machine_config applies the owner's profile before the fixture switches to its isolated home; developer and reviewer settings are passed as overrides.

Gate history, reported honestly: the first unit run on 31f1a9f failed 1 of 341 tests (ResumeGuidanceTests.test_missing_reviewer_executable_opens_no_attempt). That test simulated an absent reviewer by patching shutil.which, which the strict PATH lookup no longer calls, so on this machine (Codex installed) the test's lazily constructed real CodexReviewer launched the real Codex CLI read-only against the fixture snapshot for three attempts before the controller stopped. 4d4b302 moves the simulation to the find_on_path boundary; the test passes both with and without codex on PATH, and it is the only test that constructs the real reviewer lazily.

**Validation (developer-reported):**

| Command | Required | Result | Duration | Scope and limits |
|---|---|---|---|---|
| python C:/Dev/agent-review/agent_review.py verify --enrollment devproc-claude-machine-portability-20261127213301-ca87 --gate unit | yes | pass | 882 s | Full behavior suite on the clean pushed candidate 4d4b302: Ran 341 tests, OK (skipped=1), worktree unchanged. Includes 13 MachinePortabilityTests. Earlier receipt on 31f1a9f failed (1 failure, explained in the summary). Model and GitHub boundaries simulated; Codex and Claude command boundaries are labeled .cmd shims. |
| python -m unittest test_agent_review.MachinePortabilityTests (PATH stripped of the npm, WinGet and WindowsApps directories; Python invoked by absolute path) | no | pass | 12 s | R1-F9 evidence: codex and claude were not resolvable on PATH (Get-Command false for both); Ran 13 tests, OK. |
| python agent_review/agent_review.py check-project --project development-process-local --repo C:/Dev/dp-machine-portability (candidate code, real gh read-only) | no | pass | about 5 s | problems []; machine_profile null (no profile yet on this machine); developer executable resolved to the WinGet claude.exe, reviewer to npm codex.cmd, claude_config_dir ~\.claude, codex_home ~\.codex. |

**Evidence references:**
- planning/MACHINE-PORTABILITY-MISSION.md
- agent_review/agent_review.py: find_on_path, is_command_name, resolve_exe, stable_dir, claude_config_dir, CodexReviewer.__init__/env, load_machine_profile, machine_identity, machine_facts, load_project_effective, load_project, enroll/_enroll_into, Controller.machine_profile_status, status, review_outcome, _activate, check_project, preflight, in_nima, init_project
- agent_review/test_agent_review.py: MachinePortabilityTests
- agent_review/test_live_smoke.py: smoke_machine_config
- agent_review/README.md: Setting up a new machine; Onboarding a repository

**Prior findings to assess:** `R1-F1`, `R1-F10`, `R1-F2`, `R1-F3`, `R1-F4`, `R1-F5`, `R1-F6`, `R1-F7`, `R1-F8`, `R1-F9`

_Posted by the agent-review controller through the owner's GitHub account on behalf of the Claude Opus developer. Automated request; not a human review._
