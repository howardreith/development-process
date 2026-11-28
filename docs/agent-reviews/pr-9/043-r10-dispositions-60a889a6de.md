<!-- agent-review:v1 enrollment=devproc-claude-machine-portability-20261127213301-ca87 key=r10-dispositions-60a889a6de part=1/1 sha256=60a889a6de747af4fb13a2ce52e2bd4ecce6fb6f31bb38f6545b4f2bbf97e488 -->
### Claude Opus — finding dispositions — round 10

Candidate after corrections: `1a519afc892b1f42f0f9240ae5ffd5468769e2dc`

- **R9-F1** — `fixed` — commits: `1a519afc89`
  Selection is recorded by match_executable when the match is made. Test test_selection_is_recorded_when_the_match_is_made, with a renamed System32 where.exe and a recording <filename>.cmd wrapper beside it in each case: (1) 'tools\\codex.bin' enrolled with PATHEXT=.EXE (matched through the existing-file fallback) and (2) stem 'tools\\codex' enrolled with PATHEXT=.TOOL.BIN;.CMD (matched to codex.tool.bin). Each stores the native file's path with executable_selected true; reloaded from another directory under PATHEXT=.EXE;.CMD, the fresh CodexReviewer and machine_facts both select the saved file, running it with argument 'cmd' exits 0 and prints the cmd.exe path, and no wrapper records a call. The earlier .BIN-removal, order-reversal, explicit .exe and late-install tests still pass.
- **R10-F1** — `fixed` — commits: `1a519afc89`
  test_machine_profile_replaces_only_machine_facts uses a fixture-installed starting executable (claude-start.cmd in the test root): selected before the override, unmarked after the bare-name override, and the remaining project settings (models, permissions, gates, limits and the rest) compared after removing only the machine facts and their selection metadata. It passes in the focused run and the unit gate, independent of whether the shipped %USERPROFILE%/.local/bin/claude.exe exists on the host.

**Validation (developer-reported):**

| Command | Required | Result | Duration | Scope and limits |
|---|---|---|---|---|
| python C:/Dev/agent-review/agent_review.py verify --enrollment devproc-claude-machine-portability-20261127213301-ca87 --gate unit | yes | pass | 977 s | Full behavior suite on the clean pushed candidate 1a519af, native Windows CPython 3.15.2: Ran 366 tests, OK (skipped=1), worktree unchanged. Model and GitHub boundaries simulated; Codex, Claude and gh command boundaries are labeled shims (the R9-F1 cases also run a renamed System32 where.exe). |
| python -m unittest test_agent_review.MachinePortabilityTests test_agent_review.GeneralRepositoryTests | no | pass | 50 s | Focused run before the gate on native Windows CPython 3.15.2: Ran 43 tests, OK. |

_Model-generated developer response (Claude opus / high), posted by the agent-review controller through the owner's GitHub account; not a human review._
