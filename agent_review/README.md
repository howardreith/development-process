# agent-review: Claude or Codex develops, Codex GPT-6.2 Astra reviews

A machine-level development workflow for the GitHub repositories under
`C:\Dev`. Claude Code or interactive Codex implements a mission. Codex with GPT-6.2
Astra (`gpt-6.2-astra`, max reasoning effort) independently reviews each
checkpoint; a small local controller runs both, verifies every result and
keeps the whole exchange on a GitHub **draft PR**. The owner is involved only
for a human decision, a precise blocker, or the final review. Nothing merges,
releases, tags or requests human reviewers.

Behavioral specification: [../docs/GITHUB-AGENT-REVIEW-PROTOCOL.md](../docs/GITHUB-AGENT-REVIEW-PROTOCOL.md).

## Layout on this machine

| Path | What it is |
|---|---|
| `C:\Dev\development-process\agent_review\` | Source (this folder): controller, schemas, prompts, permission base, project configs, plans, tests. |
| `C:\Dev\agent-review\` | Pinned installed copy with `MANIFEST.json`, installed from a reviewed checkout; never edited in place. |
| `C:\ProgramData\agent-review\` | Host-wide claims: one writer lock and one registry entry per repository branch, shared by every clone and every state home. |
| `<worktree git dir>\agent-review.lock`, `agent-review-enrollment.json` | Physical guard: the same worktree cannot be owned twice. |
| `~\.agent-review\projects\`, `plans\` | Optional user-local configs (`init-project` writes here); shipped ones live in this folder. |
| `~\.agent-review\state\<enrollment>\` | Private enrollment state (unless a project sets `state_root`): `state.json`, outbox, round inputs, envelopes, developer logs, gate receipts. Never committed. |
| `<repo>\docs\agent-reviews\pr-<N>\` | Committed, sanitized review records for each PR. |

## Onboarded repositories

Every primary repository under `C:\Dev` except nima has a project config in
[projects/](projects/), validated with `check-project` on 2026-11-20:

| Project | Repository | Target | Branches | Push | Gates |
|---|---|---|---|---|---|
| `development-process` | howardreith/development-process | main | `claude/*` | built-in | `unit` |
| `kingmaker-gunslinger` | howardreith/KingmakerGunslingerAndOtherTabletopRules | master | `codex/*` | repo wrapper | `focused` (`Invoke-KmgGate.ps1 -Filter …`) |
| `kingmaker-buff-planner` | howardreith/KingmakerBuffPlanner | main | `codex/kingmaker-buff-planner…` | repo wrapper | `focused` (`Test-Development.ps1 -Only …`) |
| `kingmaker-mounted-combat` | howardreith/KingmakerMountedCombat | main | `codex/*` | built-in | `focused` (`Test-Tiers.ps1 -Tier … -Focused …`) |
| `kingmaker-dice-roller` | howardreith/KingmakerDiceRoller | main | `claude/*` | built-in | `domain` |
| `kingmaker-last-azlanti-preserver` | howardreith/KingmakerLastAzlantiPreserver | main | `claude/*` | built-in | `qualify` |
| `kingmaker-skip-cinematic` | howardreith/KingmakerSkipCinematic | main | `claude/*` | built-in | `test` |
| `kingmaker-memory-leaks` | howardreith/KingmakerMemoryLeaksFix | main | — | — | enrollment refused: its AGENTS.md forbids pushes and PRs |
| `civ5-1836` | howardreith/Civ5_1836 | main | `claude/*` | built-in | `unit` |
| `theatre-game` | howardreith/theatre-game | main | `claude/*` | built-in | `validate` |
| `auditionintel-backend` | LeitbyteLLC/AuditionIntelBackEnd | main | `claude/*` | built-in | `unit`, `lint` |
| `auditionintel-frontend` | LeitbyteLLC/AuditionIntelFrontEnd | master | `claude/*` | built-in | `smoke` |
| `noelle-backend` | LeitbyteLLC/NoelleBackEnd | main | `claude/*` | built-in | `unit`, `lint` |
| `noelle-native-app` | LeitbyteLLC/NoelleNativeApp | main | `claude/*` | built-in | `unit`, `lint` |
| `getnoellecom` | LeitbyteLLC/getnoellecom | main | `claude/*` | built-in | `unit` |

The Kingmaker projects list all six shared runtime transaction locks, so a
developer is never terminated and a handoff never declared while any lab's
game transaction is active. `kingmaker-gunslinger` also lists its
loader-compat game-copy lock (`game-copies/loader-compat.lock`), and its
developer may run `Build-Local.ps1` and the loader-compat harness/session
scripts, which operate only on the disposable game copy (owner decision
2026-11-21, PR #195). Deploy, install, publish, live-mod, store-submit,
migration and production scripts are denied to the headless developer per
project. Plans: `single` (any mission), `black-tentacles`, `agent-review-setup`.

## Architecture

```text
 owner ──start/stop/resume──▶ controller (python, this host, one writer per branch)
          ┌─────────────────────┼──────────────────────────────┐
          ▼                     ▼                              ▼
  Claude Code -p          Codex exec (read-only)          gh (owner's auth)
  project defaults        gpt-6.2-astra / max             draft PR comments,
  developer worktree      detached snapshot of H          PR body status
  push + verify helpers   structured review JSON          (controller only)
```

- **Controller** owns enrollment, candidate identity (H reviewed commit, B
  target tip, M merge base), model launch settings and provenance checks,
  schema and semantic validation of reviews, host-wide and worktree locks,
  idempotent publication, retries, round budgets, gate receipts, archive
  commits and readiness. It is the only component that writes to GitHub.
- **Developer**: Claude Code by default, or Codex with `--developer codex`.
  In foreground mode the owner's interactive session develops, submits
  reports with `review --report` and receives each accepted review in that
  command's output; reports are bound to the authenticated session. The controller verifies its permission profile. *Headless mode* (unattended missions, only on the
  owner's explicit request): the controller launches
  `claude -p --model opus --effort high --session-id <uuid>` and later
  `--resume <uuid>` (never `--continue`), with `--permission-mode dontAsk`, the
  enrollment's hash-pinned permission file, no MCP servers and a required
  structured report.
- **Reviewer**: `codex -a never exec --ignore-user-config -m gpt-6.2-astra
  -c model_reasoning_effort="max" -c windows.sandbox="elevated"
  -c approval_policy="never" --sandbox read-only
  --disable <connectors/agents/browser/...> -C <snapshot>
  --output-schema <schema> -o <result> --json -`, prompt on stdin, in a
  detached worktree of H. The config override sets the approval policy on
  every Codex CLI version: 0.174.0 records `-a never` alone as on-request,
  which the controller rejects. No CLI version is pinned, and the recorded
  read-only/never policy is still verified before a result is admitted.
  While the reviewer runs, the controller reads its rollout every few seconds
  (the event stream's thread, that thread's verified rollout, new complete
  records only). A record that explicitly states an approval policy other
  than `never`, permissions outside the restricted read-only profile, or
  another model or effort than requested (a turn context, applied thread
  settings or a model reroute) means no result could be admitted: the
  reviewer and every process it started (the Windows process tree, the POSIX
  process group) are stopped at once and the attempt fails with that reason,
  without a retry, instead of spending a full review first. A field a record
  leaves out is not a conflict; the final admission check decides from all
  the evidence. The prompt is written in full to a temporary file that is the
  reviewer's standard input, so delivery never depends on the polling. If the
  controller is interrupted (Ctrl-C) or fails at any point from the launch on
  (recording the reviewer's PID included), it ends the reviewer and its
  process group before the interrupt propagates. On POSIX that is the group
  set up at launch, signalled even when the launcher itself has already
  exited and left children behind. POSIX reviewer launch and cleanup are
  otherwise unchanged by the Windows containment below.

  On Windows the reviewer runs inside a kill-on-close job object from before
  its first instruction: it is created suspended, put in the job, confirmed a
  member, then resumed, so every process it starts joins the job, including one
  created while the tree is being ended. Ctrl-C is held back from creation until
  the reviewer is owned by the controller's cleanup guard, then delivered through
  the SIGINT disposition installed before (nothing if it was ignored). If Windows
  refuses a containment step, the suspended process is ended and that is
  confirmed through its handle; once a resume was attempted, the whole job must
  be confirmed empty instead. The error (or the held-back interrupt) carries its
  PID and whether its end was confirmed, a cleanup failure is noted on the
  original interrupt rather than replacing it, and "ended before it ran" is said
  only when no resume was attempted. When a launch fails after creating a
  process that may still run, or that was resumed, the review attempt saves its
  PID (so it counts as launched), the diagnosis and whether its end was
  confirmed (`cleanup`), in one save with Ctrl-C held from the failure until that
  record is written; a confirmed end also closes the attempt (it is finished
  for `watch` and recovery), while an unresolved one keeps it open so recovery
  still checks whether it runs. The original error still propagates, with any
  held interrupt noted on it rather than replacing it. Ending the reviewer (stopped, timed out, interrupted, or
  after it exits on its own, so nothing it left running survives) terminates
  its job and waits until the job has no active process, under one 30-second
  deadline set before the first termination attempt and kept through any retry.
  An uncontained Windows process falls back to `taskkill /T` without captured
  output, bounded (its shutdown included) by the same deadline; only its
  success counts, since a missing target says nothing about descendants. A tree
  that cannot be confirmed ended fails the run. The original exception always
  propagates with the cleanup outcome and PID attached: for an ordinary
  operational failure they appear in the local `status` reason; after Ctrl-C an
  unconfirmed cleanup is saved on the review attempt (`cleanup` and
  `cleanup_unconfirmed`) and reported in that attempt's interrupted record when
  the controller recovers it.
  Only the reviewer's own tree is touched. Its inputs (mission, diff, prior findings, report,
  gate receipts, headless tool transcript) are copied into a reserved
  `.agent-review-inputs/` folder inside that workspace.
- The developer chooses their model, reasoning effort and personality. Headless project settings are launch preferences. The independent reviewer has a fixed model and effort.

The host must stay on, signed in and online while a run is active. Nothing
continues after it sleeps or loses access; `resume` reconciles state and
GitHub afterwards.

### Round lifecycle

1. Developer commits, pushes (repository wrapper or the controller's guarded
   `push` helper) and runs the checkpoint's required gates with
   `verify --gate <id>`; the controller runs each gate on the clean candidate
   and writes a receipt bound to H (command, exit code, output digest, whether
   the worktree stayed unchanged). Then it reports `checkpoint_ready`.
2. Controller verifies identity (worktree, origin, actor, PR number,
   same-repository head, base, draft), H = pushed head = PR head, the report's
   binding to H, required gate receipts for H, the transcript tree delta, and
   posts **Developer — review request**.
3. Codex reviews the fixed snapshot.
4. Controller validates exit status, complete JSON, schema
   `agent-review.review.v1`, echoed identity, decision vs checkpoint type,
   finding/evidence consistency (no pass with blocking findings or required
   gaps; a `required_gap` must block; open blocking findings stay blocking),
   review scope (`verdict_scope.py`: a blocker or a mandatory non-blocking
   defect rests on an acceptance ID the contract enumerates and the
   candidate owns (a sprint child's IDs, or a plan's declared
   `acceptance_ids`), a verbatim mission passage, a verbatim standing
   repository rule, or a regression attributed by complete path; optional
   polish and follow-ups never block; protocol section 6), prior-finding assessments
   (unique, pending, compatible with the disposition, no deferral of blocking
   items, rejections restated) and provenance from the Codex rollout (model
   and effort per turn, read-only sandbox, approval `never`, no sub-agents).
   Failed attempts retry with backoff and never count as rounds; a retry's
   prompt names why the previous result was rejected. Wrong model or effort
   and usage limits stop at once. A valid attempt is promoted atomically, its envelope bound by
   digest and workflow version.
5. Before and after publishing, the controller re-checks PR head, branch head
   and merge base; a move makes the review HISTORICAL with a visible
   correction. Otherwise **Codex GPT-6.2 Astra — review** is posted and the
   round, findings ledger, counters, next phase and any stop are saved in one
   write.
6. `changes_required` → the developer disposes every pending finding; the
   controller posts **Developer — finding dispositions** (keyed by the full
   body, so replays are idempotent). `checkpoint_passed` (intermediate)
   advances automatically. `ready_for_owner_review` (final) goes to finalize.

### Records, archive and handoff

After a ready review of H the controller authenticates every outgoing body and
accepted envelope against their recorded digests, persists an archive intent
(including the record contents), writes the records to
`docs/agent-reviews/pr-<N>/`, commits them as archive commit A and pushes it.
Interrupted archives resume from the intent; a commit made just before a crash
is adopted only if it contains exactly the intended records. Readiness at A
requires every commit in H..A to be a non-merge pure addition of plain files
the controller wrote for this PR, with matching hashes; every substantive
publication sent and still intact on the PR; required gates and hosted checks
(per provider) passing on H; no runtime lock; an unchanged merge base. The
handoff is re-checked after posting the receipt and after editing the PR body;
`status --remote` re-runs the same checks (including the receipt) to tell
whether a handoff is still current, and `resume` reopens a superseded one.

## Setting up a new machine

Project configs name machine facts: where Claude Code is installed
(`developer.executable`), its config directory (`developer.config_dir`) and
the reviewer's Codex home (`reviewer.codex_home`). The shipped configs record
the original machine's values. On another machine, put that machine's values
in an optional **machine profile**, `~/.agent-review/machine.json` (under
`AGENT_REVIEW_HOME` when that is set):

```json
{
  "schema_version": "agent-review.machine.v1",
  "developer": {"executable": "claude", "config_dir": "%USERPROFILE%/.claude"},
  "reviewer": {"codex_home": "~/.codex"}
}
```

`schema_version` is required; each of the three settings is optional, so the
smallest useful profile is `{"schema_version": "agent-review.machine.v1",
"reviewer": {"codex_home": "~/.codex"}}`. When the file exists, its values
replace those keys in every project config the controller loads, shipped or
user-local. Nothing else can be set there: models, effort, permissions, gates,
limits, unknown keys, duplicate JSON members and a file that resolves outside
the agent home (through a link) are refused. `executable` is a command name or
an absolute path; `config_dir` and `codex_home` must expand (`~`,
`%USERPROFILE%`) to absolute directories and may not refer to the variable they
set (`%CLAUDE_CONFIG_DIR%`, `%CODEX_HOME%`). Without a profile nothing changes.
A machine whose projects need different Claude config directories (for example
a work account for one repository) leaves `developer.config_dir` out of the
profile and sets it per project.

Loading a project expands its Claude config directory, Codex home and
executables once (environment templates included, so `%TOOL%` naming a command
is stored as that command, and an explicit relative or current-drive-rooted
executable path is anchored to a full path with its drive, naming the installed
file the matcher selects at that moment when one exists; such a selected file is
later launched by that exact filename, whatever PATHEXT lists then), so the values an
enrollment pins keep their meaning whatever environment or directory a later
controller instance runs in. The load marks each role section it pinned, and
the controller uses those values exactly as written; it never expands them
again. Values it did not pin (the GitHub client's `gh`, and the raw settings of
an enrollment made before this release, including after a bare `activate`) are
expanded as before. Executable names are matched as Windows does: a name that
already carries an executable extension (`.exe`, `.cmd`, `.bat`, `.com` or any
PATHEXT entry) is exact, whether absolute, relative or bare, whatever PATHEXT
lists; a command stem (`codex`) is completed with PATHEXT, so it still finds,
for example, `codex.cmd` installed there later even if a directory or
extensionless file shares the stem. When no suffixed sibling exists, the
configured path itself is used, and `check-project` reports it as missing if it
is not a regular file. Bare names search only fully qualified PATH directories.
A machine field present with a non-string or empty value is reported and
refused like any other invalid value; an omitted field keeps its default. A
project's empty or null `developer.config_dir` keeps its established meaning: the
inherited `CLAUDE_CONFIG_DIR` when set, otherwise `~/.claude`.

A value that would still contain an unresolved variable after expansion
(`C:/x/%UNSET%/codex`, `%Review Slot%`, `${NAME}`), a blank value, or a
relative or self-referencing directory is refused:

- in `machine.json`, by the profile loader, so every command that loads a
  project (including `check-project`) stops with that refusal;
- in a project config, at `enroll` and `activate --refresh-project` before
  anything changes, and by `preflight` before it launches either role;
  `check-project` still loads such a project and lists the value under
  `machine_problems` (and `invalid_values`) without changing its result. An enrollment pins that effective configuration and the
profile identity it was loaded under. If the profile changes later, `status` (and the next `review`
result) reports `machine_profile.changed: true`, and the enrollment keeps using
its pinned values. Adopting the new profile is an owner decision between runs:

```powershell
python C:/Dev/agent-review/agent_review.py activate --enrollment <id> --refresh-project <project>
```

Bare executable names (`claude`, `codex`, `gh`) are looked up only in PATH's
absolute directories, never in the current directory, so a file in a worktree
cannot stand in for them. An explicit relative path in a project config (not
allowed in the profile) still names the file relative to the invoking
directory, resolved to an absolute path. Every Codex process the controller starts runs with
`CODEX_HOME` set to the configured `reviewer.codex_home`, whatever `CODEX_HOME`
the shell inherits, so the reviewer writes the rollout the controller verifies.
Give reviews a dedicated Codex home and sign it in once. From Claude Code's `!`
prefix (a bash shell):

```bash
CODEX_HOME="$HOME/.codex" codex login
```

Then, from a reviewed checkout (see the install section below):

```powershell
python agent_review/agent_review.py install --dest C:/Dev/agent-review
python C:/Dev/agent-review/agent_review.py check-project --project <name> --repo C:/Dev/<repo>   # reports the resolved executables, Claude config dir, Codex home and applied profile
python C:/Dev/agent-review/agent_review.py preflight --project <name>                          # one real developer and one real reviewer call
```

`check-project` lists missing local tools under `machine_problems`; they do not
change its result, which still reflects the repository, GitHub and policy
checks. The machine report is printed even when those checks fail early (not a
Git repository, no origin, `gh` missing). `preflight` fails when a configured
CLI cannot be resolved, started or finished in time, and its output (and
`--out` file) still carries the machine report; its temporary work directory is
removed either way.

A gate that runs much slower on the new machine (for example while antivirus
scans the test suite's temporary Git repositories) needs a larger
`timeout_minutes` in a user-local copy of its project config.

### Known limitations of the machine-portability release (PR #9)

PR #9 was merged by owner decision on 2026-11-28 without a final
`ready_for_owner_review` verdict: the review stopped at its 12-round cap with
the findings below open (the full exchange is on the PR and archived, as of
round 12, in `docs/agent-reviews/pr-9/`). Everything else in this
section was reviewed and verified. The open cases all concern how an
**explicit executable path** in a project config is matched on Windows; bare
command names (`claude`, `codex`) and full paths to an existing `.exe`/`.cmd`
are not affected.

- **R12-F1: an explicit native file with a custom suffix can lose to a
  sibling wrapper.** If a project names `C:/tools/codex.bin` (a native program
  whose suffix is not in `PATHEXT`) and `C:/tools/codex.bin.cmd` also exists,
  enrollment selects and pins the `.cmd` wrapper. Workaround: give native
  executables a standard extension (`.exe`), or make sure no `<name>.cmd` /
  `<name>.bat` sibling exists.
- **R12-F2: a non-executable file starting with `MZ` at a command stem is
  treated as a native program.** The check reads only the first two bytes, so
  an extensionless file at a stem such as `tools/codex` that merely begins
  with `MZ` is pinned permanently, and a `codex.cmd` installed later is not
  found for that enrollment. Workaround: do not leave such files at the stem,
  or configure the wrapper's full filename.
- **R12-F3 (test only): `test_a_text_launcher_at_enrollment_leaves_the_stem_open`
  inherits the host's `PATHEXT`.** On a host whose `PATHEXT` lists an entry
  ahead of `.CMD` that also matches a file at the stem, the test could reach
  the wrong file. It passes on the default Windows list.
- **Design limit behind these findings.** Selection for explicit relative and
  extensionless paths uses heuristics (anchoring, PATHEXT completion, a
  native-program check) that review kept finding new corners of. The
  recommended follow-up is to drop them: accept only a bare command name
  (PATH lookup) or a full path to an existing file, used exactly as written.
- **Bootstrap on this machine (DESKTOP).** Enrollments made with the
  controller installed before this release (package `85dece1c…`) still let
  Codex inherit the user-level `CODEX_HOME`; their commands need
  `CODEX_HOME="$HOME/.codex"` until they are activated onto this release
  (an owner decision between runs). New enrollments made after installing this
  release do not.

## Onboarding a repository

```powershell
$ar = 'C:/Dev/agent-review/agent_review.py'
python $ar init-project --repo C:/Dev/<repo> --name <name> [--branch-prefix claude/] [--allow "npm test"] [--push-command '[...]'] [--claude-executable <path>] [--claude-config-dir <dir>]
# add "gates" (id -> argv, optional extra_args_pattern, timeout_minutes) and protected-path denials, then:
python $ar check-project --project <name> --repo C:/Dev/<repo>
python $ar preflight --project <name>
```

Shipped configs belong in `projects/` here (reviewed); `init-project` writes
user-local ones to `~/.agent-review/projects/`. It takes the Claude Code
executable and config directory from its flags, otherwise from the machine
profile, otherwise `claude` on PATH with `config_dir` `~/.claude`, written
explicitly so an inherited `CLAUDE_CONFIG_DIR` cannot redirect it (a repository
in or below `C:\Dev\nima` keeps `%USERPROFILE%/.claude`). A project with
`"enrollment_allowed": false` can be checked but never enrolled.

Required gates: a project's `required_gates` (by default every declared gate)
are required at every checkpoint of every plan, including the generic `single`
plan. A plan checkpoint can add gates but cannot drop them. Declare
supplemental gates and list only the required ones, as development-process
does (`"required_gates": ["unit"]`).

### Required scenarios (`scenario_evidence.py`)

A passing gate does not show which behavior ran. When a mission needs a
specific observed scenario, declare it so the controller can check it. A
scenario can be declared in three places:

- a plan checkpoint (`required_scenarios`);
- the plan's top level (`required_scenarios`), due at the final checkpoint;
- a sprint child (`scenarios` in the contracts file).

A scenario names:

- a declared gate;
- the exact extra arguments, which the gate's `extra_args_pattern` must
  permit;
- one or more `observations`, which are regular expressions that a line of
  the controller-captured log must match.

```json
{"id": "save-load", "gate": "focused", "args": ["-Filter", "SaveLoadRoundTrip"],
 "observations": ["^PASS SaveLoadRoundTrip\\b"], "acceptance_ids": ["E1"]}
```

How the controller checks a scenario:

- **Evidence that counts.** It uses only the newest controller-written
  receipt, on the candidate, of that gate under its current settings (command,
  argument policy, deadline and every other declared field) and with exactly
  those arguments; a run recorded under other settings is history only when
  its own start marker, written before the gate started, records the same
  settings as its receipt. An unfinished or damaged run, one from before
  settings were recorded (in the receipt or its marker), one whose receipt and
  marker disagree, or one whose settings, run identity or log name is
  malformed still counts as newest and blocks, so editing a receipt's settings
  field never revives an older pass. A selected receipt satisfies a scenario
  only when its start marker records the same current settings as the receipt
  and, in its own body, the receipt's candidate, gate and exact argument list
  (a receipt claiming new settings its run never had is refused; so is one
  whose marker records no settings, or another invocation) (damage stays local to its own receipt and invocation; a
  supplemental gate's damaged or unreadable receipt never blocks another
  gate's scenario). A run's start marker is settled only by the receipt of the
  same invocation (named by both files and recorded in both bodies), run and
  start (a marker restored under another start's name
  stays outstanding; so does one without a start record). The reviewer's
  inputs stage each receipt together with its log, reading both before writing
  either: a supplemental pair that cannot be read is left out whole; a pair the
  launch needs (a required gate's latest receipt under the same settings rule
  as admission, or a bound scenario receipt) that cannot be read stops the
  launch (as does a required gate that is not passing or has no receipt to
  stage), and every such pair is verified inside the snapshot before dispatch,
  receipt bytes and log alike; at the final check before dispatch, every
  required gate must pass and every due scenario (on a required or a
  supplemental gate) must be satisfied by exactly the staged receipts, each
  failure classified by its own invocation (a failed sibling invocation is
  found even when only its start marker remains), and the request's cited
  receipt, log and observation lines must be intact both in storage and in the
  snapshot (every mandatory pair is opened in the snapshot itself, every staged
  mandatory invocation must still be current, and the reviewer's own request
  file must carry the round's scenario references);
  a failure writing the snapshot is a preparation failure. Which recovery
  applies is decided by invocation, never by wording: losing a scenario's own
  run (even when its gate is also project-required) returns to development,
  while an independent required-gate failure takes the gate stop, whichever
  loss is noticed first. The last check before launch covers the
  required gates as well as the scenarios and the round's binding; invalid
  required-gate evidence there takes the established gate stop (paused, not
  charged; re-run the gates and report).
  A qualifying receipt needs a well-formed run identity, which its reference
  records. When a required scenario
  binds an invocation of a project-required gate, that gate's status for the
  invocation follows the same settings rule. That receipt must pass and its
  log must show every observation.
- **Evidence that does not count.** A prose claim, an unfiltered smoke run, a
  failed or interrupted run, a receipt for an older commit or a replaced
  definition, a run under other gate settings, and a run whose log lacks an
  observation are all refused at `review --report`, before any reviewer is
  launched.
- **Lines.** Observations are matched against the saved log's own lines, split
  only at a newline (a form feed or other separator inside a line never starts
  a new one; a trailing carriage return is ignored). Standard error always
  starts on its own line, even after unterminated standard output. Gate names
  may contain dots.
- **Several claims from one run.** One run can satisfy several scenarios.
- **Stable references.** A satisfied scenario becomes a reference: the
  receipt name, digest and run, the log name and digest, and each
  observation's line number and the digest of that line's bytes. The request
  publishes these references in full (and the archive keeps them), and the
  reviewer receives them in `request.json`, with the receipts in `evidence/`.
- **A round is bound to its evidence.** The complete set must resolve before
  a request is recorded. Before a request is replayed or published and before
  every reviewer attempt (retries and resumed requests included), the
  scenarios must still be satisfied now (a newer failing or unfinished run
  blocks) and the round's own references must verify: the same receipt bytes,
  still valid, under the current settings, with every observation at its line.
  The reviewer's snapshot receives exactly the receipt and log the request
  names, checked again after staging. Every verdict, whatever its decision, is
  accepted only if that binding still verifies, and the handoff checks it
  again. Another run, even a passing one, cannot stand in for the one the
  reviewer saw.
- **When evidence is missing or no longer verifies.** No reviewer is launched
  and no verdict is accepted or charged. No replay path (`review`, `resume`,
  `run`) sends a request whose evidence fails, and every new POST of a request
  part (retries and later parts included) re-checks it last, after the
  controller's own GitHub reads. A request that is not completely posted never
  goes to review: it is withdrawn, or completed once its evidence verifies
  again. The scenarios are checked once more after the reviewer's inputs are
  staged, immediately before launch, and every verdict is accepted only if they
  are satisfied now and its binding verifies. Every path that
  withdraws such a request first reconciles its parts with the PR: unsent
  parts are never sent, a visible request gets one correction, and a part
  whose delivery is still unconfirmed is corrected in advance. A withdrawn
  record is archived like a superseded one: unconfirmed parts are resolved
  first (the handoff waits), and parts confirmed later are added as an
  append-only supplement that readiness requires. A
  reviewer attempt that may still be running is reconciled first: while its
  process lives, the round is kept and nothing new launches. A verdict is
  retired and kept as history. The enrollment stays active in develop: run the
  scenario again and submit a report. At `finalize`, the ready review's
  scenario conditions are checked directly (satisfied now, and its bound
  receipts intact) before readiness, after the handoff receipt is posted and
  at the handoff decision itself, after the PR status edit and the last
  hosted-check lookup; if they fail at any of these points, the handoff is
  retired (corrected where visible) and development reopens for a new review
  (a headless enrollment continues in its `run` loop). An independent
  readiness failure found together with the loss (an altered published record
  or a separately failing gate invocation, for example; the scenario's own run
  is not one) reopens development but holds the enrollment BLOCKED, naming
  every cause: the handoff is retired and the PR status corrected (queued in
  the same save, before anything is published), and the owner's resume lets
  the developer re-verify and report for a new review. Such causes, and the cap
  reason when reopening exhausts the allowance, and an ordinary not-ready
  stop's causes, are kept as structured state:
  every later stop (a failed notice or PR edit, a capped resume, a capped
  amendment) names them beside its own reason, with its own notice, until the
  owner resumes with allowance left. Public notices name a failed command
  only by its name and exit status; its output stays in local state. A late
  readiness failure at the handoff saves its cause, retires each receipt with
  one retraction, queues the PR status correction and invalidates the ready
  result, with the stop and its notice, in one save before any delivery. From
  the moment the awaiting-owner-review edit may land, any stop (including a
  restart's, or an operational failure) queues the PR status correction and
  the receipt retractions without needing to read the PR; likewise from the
  moment the receipt itself may be posted. Which receipts to retract is decided
  from the recorded delivery state, so no GitHub read can roll the stop back;
  source movement on a replay (including a remote-only push found by the
  archive step, or by the retry of a pending archive through `finalize`,
  `resume` or `archive`) takes the same durable path, and in the same save the
  superseded source's pending archive stops being pending with its exact
  inventory kept. Whether it landed is established afterwards, only by a
  command holding the enrollment's writer lock (`resume`, `review`, `archive`,
  `finalize`), from an observation of the approved repository: each read
  runs in the enrolled worktree through the named `origin` remote, so every
  setting the enrolled remote uses (authentication, upload service, proxy,
  URL rewriting) applies exactly as for ordinary Git access, and counts only
  when origin's effective URL (`remote get-url`, the same single rewrite the
  transport applies) is approved before the read and unchanged after it;
  no configuration is written, and only the exact `refs/heads/<branch>` row
  of the advertisement counts. Fetched history goes to a flat,
  digest-named controller ref (never the tracking refs the push scan
  trusts) and counts only when its tip is the head that read reports.
  One source verifier serves gates and reviewer preparation. It first
  checks that the checkout is at exactly the commit (a checkout hook that
  commits is caught). It refuses legacy grafts and shallow history, since
  history-dependent inputs cannot be certified there and deepening never
  rehabilitates a receipt (none is issued). Status, read on the recorded
  objects with every submodule compared, must show no untracked or staged
  files. It then compares every entry of the commit's recorded tree with
  what is actually present, never trusting Git's stat cache or index marks:
  - regular files byte for byte against exactly what a checkout of the
    commit writes. Conversions Git computes from the blob, the
    configuration and the commit's attributes alone (line endings,
    built-in `ident`, `working-tree-encoding`) are reproduced. A tracked
    file whose `filter` attribute names a configured driver runs an
    external program that may read any context, so verification holds
    and names it (exact driver names, dots included; only filters a path
    actually has, so a driver named like Git's "unspecified" state never
    matches an unfiltered file). The driver query and the checkout read
    the same effective configuration (`GIT_CONFIG`, which redirects only
    `git config`, is not passed to them). An unreadable configuration
    also holds.
  - The reference is written with Git's own `read-tree` and
    `checkout-index` into a scratch index and directory. Every Git
    location is set explicitly, and hooks are disabled for those two
    scratch commands only (the repository's installed hooks are untouched;
    the scratch index must still hold exactly the commit's entries). It
    never touches the enrolled files or index, and is compared file by
    file in fixed-size chunks (bounded memory).
  - Entries whose names alias on a case-insensitive scratch volume, links
    written as files included, hold. Every tracked path must also be
    listed under its exact recorded spelling in its directory, since a
    lookup can open another entry (a case-only rename, or a Windows short
    alias). Listings are kept per recorded directory spelling, so sibling
    directories that differ only by case in a case-sensitive Windows
    directory stay distinct. A directory that cannot be listed holds with
    a named, retryable reason;
  - no tracked path reached through a redirected directory (a link or
    Windows junction anywhere in its ancestry);
  - the POSIX owner execute bit against the recorded mode;
  - symbolic links in the representation a checkout writes: a real link,
    or with `core.symlinks=false` a plain file holding the link text. The
    setting is read as checkout reads it (never through `GIT_CONFIG`),
    and an unreadable value holds;
  - gitlinks as real directories (never a link or Windows junction). Each
    initialized submodule is verified recursively in the same way: commit,
    history, untracked or staged files, and contents. A populated gitlink
    that is not an initialized submodule, or nesting deeper than eight
    levels, refuses.
  Verification also holds while `GIT_DIR`, `GIT_WORK_TREE`,
  `GIT_INDEX_FILE` or `GIT_COMMON_DIR` redirect Git. Path names are read
  losslessly, and a name Git output cannot carry
  exactly (not UTF-8, or containing a line break) is refused. The refusal
  names the paths and the safe next step; the controller never changes
  the index, the files or the hooks.
  - A `verify` gate runs the verifier before and after the run.
  - A self-contained gate may declare `"checkout": "isolated"` to run in a
    controller-owned checkout of exactly H, verified after the project's
    checkout hooks and again after the run. Its receipt keeps the enrolled
    invocation identity and records `"checkout": "isolated"` together with
    the command and directory it actually executed. That record must agree
    between the receipt and its own start marker for the receipt to count.
  - The isolated checkout lives at `<enrollment>/checkouts/<run id>`. It is
    created with a worktree lock whose reason names this enrollment and
    run, so `git worktree prune` never takes it.
  - Only the run that just finished in the same process removes its own
    checkout, and only while that lock is still this enrollment's: never
    a double-forced removal or a repository-wide prune. Anything left
    there (an interrupted, timed-out or uncleanable run) is never removed
    automatically, because records alone cannot establish that its run is
    over. Each leftover is listed neutrally: it is described as this
    enrollment's checkout only when it is locked as one, and the guidance
    is to inspect it and keep any local changes before removing it by
    hand. Nothing is written to enrollment state. Root-bound gates stay in place, verified;
    no project is migrated.
  - The reviewer's detached checkout is verified after checkout hooks and
    input preparation, before launch. An altered snapshot launches no
    reviewer.
  - A merge base from a shallow repository (at capture, at freshness
    revalidation and at handoff readiness) counts only when every shallow
    boundary commit is an ancestor of it. Otherwise review holds and a
    handoff stays unknown, never superseded. Legacy grafts also hold the
    revalidation of a preserved review.
  - A correction reviewer receives `.agent-review-inputs/correction.diff`,
    the controller's exact previous-H-to-H comparison (no external diff
    helper, no text conversion, gitlinks included).
  - Controller comparisons (review inputs, verdict attribution,
    archive-only checks) always include gitlink changes.
  - Gates run with `GIT_NO_REPLACE_OBJECTS=1`, and the reviewer's Git and
    verdict validation (changed paths, standing rules, correction ancestry,
    cited fix commits) read recorded objects. Each cited fix commit is
    resolved once and stored as validated; a report citing fixes is
    refused, with nothing saved, while legacy grafts exist. The
    repository's own unit suite clears that variable for its disposable
    fixture repositories, which exercise replacement refs explicitly.
  Legacy grafts,
  which `--no-replace-objects` does not disable, hold review admission and
  archive adoption, publication and registration with an actionable
  reason. A shallow boundary holds an archive decision only when it hides
  the needed parent or membership; a readable parent list, tree or
  interval still decides (a visible source change, an exact archive).
  Membership, the reviewed-source-to-archive comparison and its
  fallback all read the recorded objects (replacement refs are ignored in every
  namespace; a shallow boundary or legacy graft that hides the ancestry
  holds the handoff; with a graft the parent walk is never trusted, even
  when it succeeds, and only a tree-level difference outside the transcript
  records, both sides of a move included, proves a material change; the
  target merge base is likewise read from recorded history), every
  transcript check
  for a handoff (names, modes, contents, delivered parts) reads archive A's
  recorded tree with literal path names (inventory comparisons and the
  archive's own status check included), and during finalization an
  inconclusive check, failed observation or retryable push failure
  anywhere holds the ready verdict unless its bound scenario evidence is
  lost (decided once, from one read; the original stop otherwise stands
  unchanged), which reopens development with any independently failing
  required gate, definite stop or readiness cause already observed (such
  as a runtime lock) held, an ambiguous receipt keeping its retirement
  obligation (on every route, archive stops and source movement included:
  zero corrections until delivery is established, then exactly one), a
  committed pending archive kept as an unresolved intent (registered once
  if that exact commit lands, even by a later push; an observed landing is
  recorded durably and holds every review admission, whatever the
  candidate contains, until its registration completes. A landing is
  registered only when the recorded inventory is exactly what the archive
  commit added, and an unresolved intent whose inventory is missing or
  empty holds admission with a named repair; and a candidate
  that contains an archive recorded unlanded, or whose containment its
  local history cannot establish (an unreadable archive commit counts as
  absent only when a complete walk of the candidate's history succeeds),
  is held the same way, so neither an
  earlier unlanded result nor missing file names establish its inventory; an archive whose
  SHA was never saved stays unknown until the visible history after its
  recorded parent locates that exact commit or proves none was made), and
  an uncommitted one's records removed as an obligation recorded with the
  reopening (every index stage of a path is read first, from the recorded
  objects the index names: only a single
  stage-zero entry holding exactly the recorded record is unstaged, and
  only a matching regular file removed; a differently staged or edited
  version is the user's and stays; conflict stages leave the path
  untouched and the obligation open; a locked index leaves the obligation
  for the next writer-locked command; an interrupted archive is never
  restaged over another staged version); interrupted-archive adoption (held whenever a
  graft, or a shallow boundary hiding the recorded parent, makes the parent
  list unreliable), the merge base bound at candidate capture and the review
  inputs (diff, changed files, snapshot) use the same recorded history as
  the final checks, and the pinned predecessor check still
  uses the attributed target tip when the merge base is uncertain; an unreadable archived
  record, wherever its
  recorded path lies (including an earlier enrollment's transcript
  directory), is inconclusive, never an altered transcript; origin's URL
  is compared byte-exactly as Git prints it; a worktree with legacy grafts, or a shallow
  boundary that hides the needed history, decides nothing, and the pause names the override, which the
  controller never changes. A movement the built-in push helper reads from
  origin (whose URLs it rechecks after the read) is re-read through such an
  observation; if that read is unavailable, the helper's established
  reading still supersedes the ready review. The controller assumes a cooperative local
  environment: deliberately transient substitution of Git configuration,
  executables, hooks or history overrides during a single operation is
  outside its guarantees (owner amendment 2; issue #41). Anything
  unattributable decides nothing: records that reached the
  branch are registered (state and host ledger in one save), and records that
  did not are archived again for the next candidate. Only Git's own answers
  decide, from complete history: membership is read from a complete walk of
  the fetched branch's commits (so a pruned obsolete archive is settled from
  the branch alone), and in a shallow repository only a visible commit
  counts (its absence decides nothing); a failed fetch
  or walk, an unreadable object, a failed ancestry test or an unwritable
  ledger leaves the landing unknown, never undoes the recorded
  movement, and is retried by the next locked command. While any landing is
  unknown, every transcript check refuses (review admission, archiving and
  handoff pause), whatever files the candidate holds, and an unknown landing
  alone is never taken for a superseded handoff: `resume` of a completed
  handoff refuses with the handoff and its accepted review unchanged until a
  retry verifies it, while any independently established failure (for
  example the branch, as the approved repository reports it, observed
  beyond the handoff's archive after any wait for the PR view, or lost
  bound scenario evidence) still retires it; a branch or target read, the
  reviewed-source-to-archive comparison (an unreadable commit or tree is
  never read as "not an ancestor") or a target merge-base comparison that
  fails or cannot be attributed is itself inconclusive, and its public
  description names only the failed operation.
  - Finalization records, in its own save before any later fallible step,
    that the ready verdict is retired once its bound scenario evidence is
    confirmed lost (wherever first observed on a mutating path, finalize
    or resume: inside the gate scan at the receipt read that establishes
    it, with its invocation identity, or a damaged bound receipt;
    classified by kind, never by display text; each scan's loss saved
    as each individual scenario or bound reference is resolved, before the
    next one is read, from the first pre-archive scan through every
    mutating recovery path; status stays read-only). The saved
    retirement is decisive whenever the field is present, even if it is
    null, empty or its causes are blank or lost (a nonblank reason is
    supplied), and every further distinct cause observed for it is
    added (replacing an unreadable earlier record): no
    handoff receipt is created or published for a retired verdict, even
    once its evidence returns
    or a readable tree change
    separates the candidate from the reviewed H. From then on the verdict
    counts as lost everywhere, so restored evidence or a later failure
    cannot make it current. The public side (receipt duties, PR status,
    reopening) completes now or on retry.
  - A malformed or empty receipt part inventory keeps its recorded state,
    and its delivery decision waits as an obligation through settlement
    (reported as unresolved) and workflow activation. At activation, a
    recorded posted state counts as delivery, and a superseded completed
    handoff's PR description is corrected. A superseded receipt whose
    delivery is still uncertain keeps its duty until reconciliation
    decides it (one correction if it was delivered). Absence is recorded
    only from a definitive rejection or the owner's confirmation
    (`--resend-undelivered` records that confirmation). A POST attempt is
    recorded permanently, so lost metadata never reads as absence; a part
    written before that record existed counts as possibly delivered when a
    duty is recorded, and an attempt flag that is not a Boolean counts as
    possibly delivered. One delivery decision governs classification,
    settlement, pending lists and every send: a recorded attempt that has
    not appeared pauses, never a blind repeat. The same decision selects
    the parts the archive records and gates final readiness, and governs
    amendment reconciliation, review-request withdrawal on every route
    (an attempted request is corrected in advance) and verdict retirement.
    A step that would withdraw or retract a record that exists but is
    unreadable (null, not an object, or a damaged part inventory) holds
    with a named, retryable reason and changes nothing (its transaction is
    discarded); the step proceeds normally once the record is repaired.
    Facts established before such a step are saved first, on their own:
    the decision to withdraw a round's request (replay then never sends
    it, and the review path completes the withdrawal once possible) and
    authenticated comment IDs from the PR lookup. An existing unreadable
    record is never recreated. A retraction owed to an unreadable handoff
    receipt is kept by key and moves onto the record once it is repaired,
    so stops, activation and settlement never lose it, and settlement
    checks the ready review's evidence before anything else. When the
    branch advances, the superseded round's withdrawal and its
    supersession are saved together, and a request that was not
    completely posted is withdrawn rather than sent. Replay never sends a
    request whose round is superseded or whose candidate is no longer the
    local or pushed branch head (the PR head read at the publication
    boundary). An earlier-format request part whose delivery is not
    established is recorded as unknown when its request is withdrawn.
    At activation a receipt recorded as posted is
    retracted even while its comment ID is being recovered. A part
    inventory must be complete, and every part numbered (part i of n),
    before it is promoted, sent or settled; the shared send boundary
    refuses a damaged inventory with a named, retryable hold, ordinary
    replay included. A recorded duty makes the PR
    be read by marker, and an inconclusive lookup never clears it.
    Settlement never indexes a damaged part inventory, and reports a
    damaged record that still owes anything (a pending correction, an
    owed withdrawal, or a surviving unresolved attempt on a terminal
    record) as unresolved and pending. An independently failing gate stays the ordinary
    not-ready hold and never retires a review.
  A malformed preserved
  publication record (no part inventory, or part metadata missing) is a
  named readiness cause, kept unchanged, and finalization still makes its
  scenario-loss decision. Standalone settlement that
  establishes an interrupted handoff's scenario loss also retires its ready
  verdict durably, so restored evidence cannot reuse it. A shallow repository is likewise
  inconclusive for the reviewed-source-to-archive comparison when its
  boundary hides the ancestry itself: it holds the handoff (or pauses
  finalization); a readable interval that proves a source edit still
  invalidates the ready result. Observation never reconciles: `status --remote` reports the
  handoff as unknown, and a sprint successor's predecessor check refuses,
  without writing enrollment state or the ledger.
  The built-in archive push pushes exactly the verified archive commit, only
  while the local branch is at it and the remote branch was last observed at
  the recorded parent, through the helper's existing route (the approved
  `origin` remote by name, so Git's push routing, hooks and the credential
  scan's base stay those of the configured remote). The helper resolves that
  name for each step, a property it had before this change; it rechecks
  that `origin`'s fetch and push URLs are unchanged after its parent
  observation, before the upload and after its verification, and refuses
  (retryably, attributing nothing to the enrolled repository) if they
  changed. Binding every step to one receiver is tracked in issue #41. The
  parent observation precedes the push and is not atomic with it: the push carries no expected old ref (never
  force or force-with-lease), so a branch deleted after the observation and
  before Git's push negotiation can be created again at the archive commit.
  Atomic archive publication is tracked in issue #40. After a completed
  handoff, `archive` never archives: one read of the branch at the approved
  URL decides, before any local read; a branch observed elsewhere reopens the
  review (one receipt
  retraction, a PR correction, the handoff cleared), and otherwise, or when
  the branch cannot be read, it refuses without changes (records delivered
  later are archived by the next finalization). Movement is
  what the controller observes by comparing refs, including the built-in
  push's own reading (an observed ref is never replaced by a later failed
  lookup); a push wrapper's
  failure, whatever it says, is a retryable push failure that keeps the ready
  review and the pending archive, and its output stays in the local `status`
  reason, never in PR text. A receipt whose POST outcome was
  ambiguous keeps its retirement obligation until reconciliation records it as
  delivered (then it is retracted once) or confirms it absent. When the
  controller ended during the receipt's POST, `settle-publications` uses the
  recorded handoff intent: if the branch, as the approved repository
  reports it (the same observation), is observed beyond the
  handoff's archive, or the ready review's scenario
  evidence no longer verifies, the
  receipt is retracted once (or keeps a retirement obligation while its
  delivery is uncertain, or is closed without a correction once it is known
  never to have been delivered) and a possibly landed PR edit is corrected;
  otherwise the receipt is left to `finalize`, and a branch that could not be
  checked is reported as unresolved. Whenever a stop clears the handoff intent,
  a receipt known never delivered (for example a rejected POST) is withdrawn;
  `finalize` sends it again if readiness returns for the same archive. Request
  identities and scenario references are compared as JSON values, so `true`
  never stands in for `1`. Command labels in
  public text carry only the program and its subcommand words. `settle-publications` treats an undecodable PR response
  as a retryable failure. Re-verifying an existing handoff (`status --remote`,
  `resume`) applies the same scenario check last.
- **Distinct IDs.** Scenarios due together (a checkpoint's own, the plan's at
  the final checkpoint, a sprint child's) need distinct IDs; enrollment
  refuses a collision before anything is created.
- **Sprint children.** A child's scenarios are read from the verified frozen
  sprint plan, never from the enrollment's copy.
- **Headless developers** are shown, with the required gates, each distinct
  invocation once: its shell-quoted `verify` command, its exact argument list
  and the observations every scenario it serves must show.

Projects and plans that declare no scenario behave as before.

**Binding a filtered gate without changing a downstream project.** Use a
gate the project already declares with a filter argument. For example,
Kingmaker Gunslinger's `focused` gate (`scripts/Invoke-KmgGate.ps1`,
`extra_args_pattern` `-Filter [A-Za-z0-9._-]+`):

1. Add the scenario to the mission's plan checkpoint, or to the sprint
   child's contract entry. Name the gate, the filter arguments and the
   output line the runner prints for that scenario.
2. Run it on the committed candidate:
   `verify --enrollment <id> --gate focused -- -Filter SaveLoadRoundTrip`.
3. Submit the report. If the requirement is unmet, the refusal names the
   unmet scenario and what is missing.

Neither the game nor its scripts change. Only the plan or contract that
governs the mission does.

## Running a mission

Normal interactive work is **foreground**: the owner's main Claude or Codex conversation
is the developer (see [Foreground development](#foreground-development-the-default-for-interactive-work)).
Use a separate headless developer only when the owner explicitly asks for
unattended work. An omitted `--mode` selects foreground when `enroll` runs inside an
interactive session of the selected provider (that session becomes the developer); outside one it
is refused, so an omission never silently selects a separate headless developer.
Unattended runs always pass `--mode headless` explicitly.

```powershell
git -C C:/Dev/<repo> worktree add -b claude/<feature> <worktree> origin/<default>
# commit the mission file (or a first change) and push it
# Interactive (default): run from the Claude session that will develop; it becomes the enrolled developer
python $ar enroll  --project <name> --worktree <worktree> --plan single --mission <MISSION.md> --mode foreground
# Interactive Codex: run from the Codex thread that will develop
python $ar enroll --developer codex --project <name> --worktree <worktree> --plan single --mission <MISSION.md>
python $ar status  --enrollment <id>      # foreground_session.problems must be [] (session identity and permissions)
# ... develop in the conversation, commit, push, verify, then:
python $ar review  --enrollment <id> --report <report.json>   # one Codex review; prints the accepted review
python $ar finalize --enrollment <id>     # after ready_for_owner_review: archive and owner handoff
# Unattended, only on the owner's explicit request:
python $ar enroll  --project <name> --worktree <worktree> --plan single --mission <MISSION.md> --mode headless
python $ar run     --enrollment <id>      # develop → verify → review → correct → … → owner handoff
python $ar list [--check-prs]            # every enrollment on this machine (read-only)
python $ar status  --enrollment <id> [--remote | --instructions]
python $ar stop    --enrollment <id> --reason "..."
python $ar resume  --enrollment <id> --reason "what changed" [--max-rounds N] [--guidance <file> | --amend-mission <file>]
python $ar cancel  --enrollment <id> --reason "..."
```

Plans with intermediate checkpoints and `required_gates` go in `plans/` (or
`~/.agent-review/plans/`). Exit codes: 0 done/awaiting owner, 2 BLOCKED,
3 PAUSED, 4 refused.

`list` prints a JSON array with one object per claim in the host registry
(`%ProgramData%\agent-review\registry`), sorted by enrollment ID: `enrollment`,
`repository`, `branch`, and from that enrollment's `state.json` `status`,
`phase`, `pr` (number or null) and `updated_at`. It is strictly read-only: no
locks, no writes and no network or GitHub calls, so it is safe while
controllers run. A claim whose state file (or the claim itself) is missing,
unreadable or malformed is still listed, with `status` `"unknown"` and an
`error` field saying why; one damaged enrollment never fails the listing.
Enrollment resolves the state root to an absolute path, so new claims record
both `dir` and `state_dir` as absolute paths and enrollments made with a
relative `--state-root` list correctly from any directory. Older claims naming only a relative directory, paths on network
storage (a UNC/device path or a mapped network drive), and any path whose
registry folder, claim file, state directory components or `state.json` is a
symbolic link, junction or other reparse point are reported the same way
without being read (links are refused conservatively, whatever their target;
paths with `..` segments are refused, and a path with a missing component is
reported missing without being opened). A registry folder that is linked,
remote or cannot be enumerated (for example, listing permission denied) makes
`list` refuse with exit 4 rather than print `[]`; an absent registry prints
`[]`. A state file whose
`enrollment_id` differs from the claim's is reported without copying any of
its fields. `pr` is a positive integer or null even if the state file holds
something else. Cancelled
enrollments release their claim and are not listed. Use `status --enrollment
<id>` for the full detail of one enrollment.

`list --check-prs` also reads each listed PR's state from GitHub (still
read-only: nothing is written locally or to GitHub), with the GitHub CLI each
enrollment is configured with (its project's `gh`). Each row gains
`pr_state`; a row that is not cancelled while its PR is `MERGED` or `CLOSED`
gets `stale: true` and `end_with`, the `cancel` command that ends it. A PR that
cannot be read gets `pr_state_error` on its own row.

An enrollment whose worktree folder was deleted (for example after its PR
merged) still answers `status` and `cancel`, which work from its state file and
host claim; every other command (including `stop`, `push` and `verify`)
refuses (exit 4, nothing changed) and names the missing worktree. Each
enrollment records its worktree's Git directory, where its enrollment marker
lives; Git keeps that directory when a linked worktree is moved, so `cancel`
releases the marker there too. Claim cleanup never undoes a saved
cancellation: when a marker's removal cannot be verified (no location was
ever recorded, the recorded Git directory is gone, as when an ordinary clone
is renamed and takes its `.git` along, or that directory cannot be inspected,
for example for lack of permission) or a claim cannot be read, names no
enrollment, or cannot be removed, the enrollment is still `CANCELLED`, the
claim is left in place, and the result's `cleanup_incomplete` says what to
remove by hand before that worktree is enrolled again.

### Foreground sprints with complete child contracts

A foreground sprint is an explicit owner selection for several independently
reviewable PRs on one host. The ordinary enrollment path remains available.
Use one contract file to declare the parent context and assign each child its
own branch, contract and acceptance IDs. Write each child contract for a
complete outcome and include its verification, limits and work assigned to
other children. All paths are relative to the contract file.

```json
{
  "parent": "parent-mission.md",
  "children": [
    {"id": "register", "branch": "codex/example-register",
     "contract": "register.md", "acceptance_ids": ["A1", "A2"]},
    {"id": "prerequisites", "branch": "codex/example-prerequisites",
     "contract": "prerequisites.md", "acceptance_ids": ["B1", "B2"], "after": "register"}
  ]
}
```

Leave out `after` for an independent child. A dependent child names an earlier
child and targets that child's verified draft branch. Its source starts at the
predecessor's reviewed commit H. Fetch the predecessor's branch to verify A,
its archive commit. B's reviewed comparison is from H, with A on the target
side only. A change to that draft or pinned archive makes the comparison stale.
An independent child starts from the launch master recorded by `sprint-create`.

Run project and role preflight from the reviewed installed package. Once the
owner authorizes the sprint, capture the contract and allowance once, before
launching substantive work. The example carries forward 180 seconds of
already recorded work:

```powershell
python $ar sprint-create --id <sprint-id> --project kingmaker-gunslinger --repo $repo --contracts $contracts --hours 12 --prior-active-seconds 180 --developer codex
python $ar sprint-status --id <sprint-id>
# From the selected foreground session, after preparing/pushing the chosen child branch:
python $ar enroll --project kingmaker-gunslinger --worktree $wt --plan single --mode foreground --sprint <sprint-id> --chunk <child-id> --developer codex
```

Choose the foreground provider for the session running each child. A child can transfer to another supported
provider during the sprint. Historical `permitted_developers` records remain available for audit. The frozen
contract, review budget and shared clock continue to apply across transfers.
The controller captures the documents, developer role, project configuration digest, workflow
fingerprint and launch base. Each review receives the child's contract as its
governing acceptance scope and the parent document as context. The sprint ID
cannot be recreated. The shared allowance charges continuous elapsed time
from capture, plus prior active seconds, through tool waits, retries, idle time
and controller restarts.
Check `sprint-status` before starting a work chunk or using a project's
external push wrapper. Keep enough time for verification and handoff.
Exhaustion refuses new substantive controller work. In-flight operations
settle safely, and a valid review and archive can finish administrative
handoff. Per-operation timeouts, required gates and the other identity and
restoration guards still apply. Round totals are reported as activity.

The foreground developer's existing JSON report adds `self_review` (a short
summary of the diff and evidence checked) and `criterion_evidence` (an object
mapping each assigned acceptance ID to a source-bound evidence reference).
Both are required for `checkpoint_ready` in this mode. Run every required
gate and address evidence gaps before submitting. When `status` lists a
finding under `repair_diagnoses_required`, report one `repair_diagnoses`
entry for it. Each entry has `finding_id`, `underlying_blocker`,
`why_repairs_failed`, `required_property`, `changed_approach` and
`new_evidence`, all strings. The controller detects rejected repair
submissions and exact reuse of rejected evidence. The reviewer judges
whether the new evidence materially addresses the failure.

**Existing sprint children.** A child keeps the workflow its sprint captured. `activate` refuses it unless the owner
authorizes a move to a reviewed new version:

```powershell
python $ar activate --enrollment <child-id> --sprint-child-reason "<owner decision>"
```

The command takes the writer and helper locks and acts only on the requested physical enrollment: the ID, state
directory and both ownership claims must agree. The move is refused, with nothing changed, under any of these
conditions:

- The option is missing, or `--refresh-project` is given (the sprint pins the project).
- A developer helper, a gate or a runtime transaction is active, or the last report declares a runtime restoration
  pending.
- Any of the conditions that refuse an ordinary activation applies (above).
- The child already uses this version.
- The child's state is not one this version understands. That covers a recorded workflow or sprint binding that does
  not validate, a role the current owner policy does not admit, or audit records from another sprint or transfer.
- The active-round reference is incomplete: no matching round record, or a nonterminal legacy record.
- An enrolled child depends on this child's reviewed source and archive. Moving it would supersede the handoff that
  dependent compares from. The command holds each dependent branch's enrollment lock while it checks and commits,
  so a dependent enrolling at the same moment, under any installed controller version, either finishes first and is seen, or
  is refused.

The state, the selected permission file and any queued correction are written to the held physical directory.
Each workflow transition names its enrollment and child, so a sibling's restored record is not accepted.

On success, a transition naming the previous and new fingerprints, the reason, the sprint digest and the captured
workflow is appended to the child's own state. The frozen sprint file, the child's binding and contract, the mission,
the project, findings, counters and the shared clock are unchanged, and the same child validates under the new
version. As with any activation, a requested or validated round, a ready result or an owner-review handoff from the
old rules is invalidated and reviewed again; gate receipts follow their normal candidate and definition rules. Move
only children the owner selects. New children of an existing sprint still enroll under its captured workflow. Moving
a child that awaits owner review supersedes its handoff, so a dependent child not yet enrolled waits for the
predecessor's new handoff. A moved child can then change developer with `transfer-foreground`.

Inspect each child's `status --remote` for the reviewed source, source-bound
gate receipts and archive/handoff separately. Freeze finalized children while
working on the others. An independent child can continue within the shared
allowance if the previous child's substantive review is valid and its
administrative operation is pending. Before declaring the sprint complete,
check the combined source from the exact reviewed commits in a disposable
worktree, record the source and combined identities and preserve any
limitations. A stacked child's reviewed H gives the combined source when it
already contains the other reviewed changes. Leave the draft PRs for owner
approval.

### Foreground development (the default for interactive work)

For Codex, pass `--developer codex` to preflight and enrollment. The controller binds to
`CODEX_THREAD_ID` and the developer's rollout home. Choose and change the model, reasoning effort and
personality in the same session. Model and effort observations, when supplied by the CLI, are descriptive.
Preflight, enrollment, report admission and reviewer retries verify the interactive session and its permissions.
The independent reviewer runs separately at `gpt-6.2-astra` with max effort in a detached read-only worktree.
Codex uses the same push, gate, report and finalize
commands as Claude. For owner amendments, display each requested instruction
part through the shell tool. In Codex code mode, return the complete shell
result with `text(await tools.exec_command({"cmd":"..."}))` so the controller
can verify its exit code and the text delivered to the session.

With the default Claude adapter the owner's main interactive session is the developer. It investigates, edits, tests and corrects in the
conversation the owner is reading; the controller still owns publication,
review rounds, gate receipts, archives and the handoff. Ordinary review
iterations need no owner relay.

**The cycle, as the session runs it:**

1. Enroll from the developing session with `--mode foreground` (the enrollment
   binds to `CLAUDE_CODE_SESSION_ID` for Claude or `CODEX_THREAD_ID` for Codex). Enrollment first verifies the session's
   CLI-recorded transcript (next paragraph) and refuses, creating nothing, if
   the session identity or permissions cannot be verified. `status` shows the same check as
   `foreground_session`.
2. Regression evidence drives the public entry point (the command or API a
   user calls) and checks the relevant output or persisted state, with
   failure-path or recovery evidence in proportion to the actual risk. The
   role prompts state the same rule.
   Complete the checkpoint and perform a bounded self-review: inspect the full
   proposed diff on its first submission; on corrections, inspect the repair,
   affected behavior and new evidence. Fix concrete issues and recheck the
   affected behavior. Commit, push through the project's push route
   (its own repository wrapper where the project config sets `push_command`,
   for example the Kingmaker Gunslinger and Buff Planner wrappers; otherwise
   the guarded helper `push --enrollment <id>`), then run
   `verify --enrollment <id> --gate <id>` for every required gate. The review
   result's `next` names the route that applies.
3. Write the developer report (schema `agent-review.developer.v1`, with a
   disposition for every pending finding). Briefly record the self-review's
   scope, corrections and validation limits in its existing `summary`. Save
   the report to a file and run
   `review --enrollment <id> --report <file>`. Run it as a background task and
   follow the live log (below) while Codex reviews.
4. The command prints the accepted review on stdout under `review`: `round`,
   `decision`, `candidate` (the reviewed commit), `review_reference` (the PR
   comment URL), `structured_review` (the private envelope path),
   `continuation` (the reviewer's `decision_rationale`, unchanged, including
   its `Continuation for Claude`), `findings`, `pending_findings`,
   `prior_finding_assessments`, the instruction bindings and `next`. The
   session explains the correction batch to the owner in a few lines and
   continues implementing it; the structured findings stay the authoritative
   record. Progress never goes to stdout, so the result always parses as JSON.
5. Repeat until `ready_for_owner_review`, then `finalize`. The configured
   review-round limit, no-progress rule, dispositions, gates, GitHub history
   and the owner merge boundary are unchanged.

The shared `developer_self_review` instruction is delivered by `enroll`,
foreground `status`, `status --instructions`, `resume` and `review` output,
and by both headless developer prompts. It applies before independent review
submission; a draft PR may already exist. A completed PR-sized chunk can have
its own agreed scope without completing the whole sprint. Self-review is work
for the developing session, with no additional reviewer call or approval step.
The brief `summary` note makes the work visible; the controller does not verify
that the reasoning occurred or introduce a new report field or acceptance gate.

### Owner transfer to an interactive Codex thread or Claude session

The enrollment belongs to the task; its foreground developer assignment can be replaced. An owner instruction to
another eligible session ("take over enrollment X") authorizes the handoff. That session records it with
`transfer-foreground` and the owner's words in `--reason`; no second approval is needed. The outgoing conversation
does not participate and need not be alive. Its thread ID comes from `status`. If it is still open, the owner
tells it to stop editing first. Reassignment removes its controller authority but not its filesystem access.

Run the command from the incoming session, using a reviewed workflow version activated for the enrollment:

```powershell
python $ar status --enrollment <id>                                   # read developer_session (and developer_assignment)
# Codex -> Claude, or a dead Claude session -> a new Claude session (run from the incoming Claude Code session):
python $ar transfer-foreground --enrollment <id> --from-session <current-session> --developer claude --reason "<owner instruction>"
# Claude -> Codex, or Codex -> another Codex thread (run from the incoming Codex thread; --developer codex is the default):
python $ar transfer-foreground --enrollment <id> --from-session <current-session> --reason "<owner instruction>"
python $ar status --enrollment <id>                                   # confirm the incoming binding
```

The adapter is chosen by the destination provider, and each is verified as a foreground enrollment of that provider:

- **Claude.** The controller reads the calling `CLAUDE_CODE_SESSION_ID` transcript from its config directory.
  The transcript must show a recognized permission mode.
- **Codex.** The controller reads the calling `CODEX_THREAD_ID` rollout. It verifies the interactive CLI or IDE
  origin, sandbox and approval policy. Model changes within that thread do not require a transfer.

The controller never copies a session ID or relabels a transcript. A Claude session ID must be a literal identifier;
it names a transcript file and is never used as a pattern. Every foreground command treats a caller whose
environment names both a Claude session and a Codex thread as unidentifiable. That includes transfer, guarded push,
verify, report admission and reviewer launch. This happens in a process started from the other provider's session,
for example a resumed outgoing thread that inherited the incoming identifier. An unsupported client, with neither
identifier, is also refused, as is a foreground enrollment with no bound session. A Claude session bound by transfer
keeps the config directory whose transcript was verified at takeover. That directory, configured or inherited, is
resolved to an absolute path once, so later commands read the same store whatever their own `CLAUDE_CONFIG_DIR` is.

Under the writer and helper locks, transfer verifies these conditions before anything changes:

- `--from-session` is still the current binding. A session can leave and later regain the assignment, and
  after that its session ID names more than one assignment. The command must then also name the current
  assignment with `--from-transfer <developer_assignment from status>`, so an earlier takeover replayed or
  retried from history is refused. `--from-transfer` is optional otherwise and must match whenever it is given.
- Both ownership claims name this enrollment, and every recorded claim directory is the held directory.
- The enrollment is foreground and idle (`ACTIVE`, `PAUSED` or `BLOCKED`). It is in `develop`, or in `review`
  with nothing requested: a report admitted but not yet reviewed, or a review an activation retired.
- The worktree is clean, and the workflow, mission and draft PR all check out.
- Review, archive and publication work is settled; a recorded active-round reference refuses even without its record.
- No developer or helper command is running, and no runtime lock is held.
- The last report does not declare a runtime restoration pending.
- The incoming session satisfies its policy.

A refusal (`result: refused`, exit 4) leaves the enrollment unchanged, so a stale request cannot reassign it. If lock
cleanup fails after the state was replaced, the result is `committed_cleanup_failed` (exit 3); check `status` before
continuing.

**What survives.** The enrollment, PR, branch, worktree and commits survive unchanged. So do the mission, owner
amendments and guidance, rounds, findings and dispositions, and historical reports. Gate receipts, review records,
counters, limits, the sprint clock, and any pending stop and its reason also carry over. Each round keeps the developer
provenance recorded when it was submitted. The transfer is appended to `foreground_transfers`. That record names the
outgoing and incoming sessions, providers and models, the observed incoming provenance and the owner's reason. It also
keeps private rollout homes or the Claude config directory, which `status` does not show. The handoff status lists the
transfers. Transfer does not change the candidate, the instructions, the gate definitions or the workflow; their
freshness rules apply unchanged.

**What the incoming developer provides anew.** The previous report can no longer authorize a submission (`review`
returns `needs_report` for the same candidate). The next report must come from the incoming session, with its own
verified provenance. It must also carry, in `evidence_refs`, the entry
`prepared by the developer assigned by foreground transfer <transfer ID>`. The transfer result and `status` print it
as `report_transfer_citation`. A report file written before the transfer, or for an earlier one, is refused even for
an unchanged candidate. Valid gate receipts for that candidate still count. In a sprint child, the acknowledgement is
not new evidence: an otherwise unchanged resubmission of a rejected repair is still refused before review. If amendments are selected, display the complete effective task in that session with
`status --instructions` and every numbered part it lists. Each display carries the current transfer ID, so a display
in the old session or before the transfer does not count. Cite the current amendment revision. The outgoing session
loses guarded push, verify, report admission and reviewer launch. The independent reviewer is still a fresh
controller-launched Codex thread. A result from any Codex thread that ever developed the enrollment is rejected:
the current binding, either side of a recorded transfer, or a round's recorded developer. That includes a thread
that transferred out before submitting anything.

**Sprint children.** The child records each foreground assignment and keeps its sprint contract, history and
clock. Historical developer preferences in the frozen plan do not restrict future assignments.

**Session verification.** At enrollment, report admission and status, the controller checks the authenticated
foreground session and its recorded permission settings. Claude needs a recognized interactive permission mode
(`default`, `acceptEdits`, `plan`, `auto` or `dontAsk`). Codex needs an identifiable restricted sandbox
and approval policy. These checks apply when the developer changes model or the CLI omits model metadata.
The guarded push and verify helpers enforce their existing worktree and candidate checks.

**Recovering an ordinary enrollment stopped by the former developer model or effort check.**
Install the reviewed controller, then use the existing enrollment ID for `activate` and
`resume --reason "Developer model and effort are unrestricted"`. From the bound session, submit the
candidate's report with `review --report` as usual. Its mission amendments, accepted rounds, finding
history and budget carry forward. The usual candidate, gate and report freshness checks still apply.

**Publication integrity.** A published part is settled only when its recorded
comment id, the expected actor, its complete marker and its preserved body (apart
from line endings and trailing whitespace) all identify the same single comment:
the marker must appear on no other comment by that actor. The same per-part check
is used wherever the controller decides that a publication is on the PR: before a
review verdict is accepted and charged, when a capped blocker's notice is reused,
and when readiness and an owner-review handoff are verified (`finalize`, `status
--remote`, `resume`). A withdrawn part that was never sent must stay absent.

**Live output.** Reviewer activity (the commands Codex runs, their exit codes
and its messages; never reasoning) and every line of gate output are appended,
as they happen, to the enrollment's private live log, whose path `status` prints
as `live_log` (`<state>/<enrollment>/live.log`). In an interactive terminal the same lines also go to stderr.
A reviewer attempt is announced as reviewing only once its process start is
confirmed; an attempt that never launched gets one line naming its round,
attempt and candidate and the failing stage (the details stay in the private
attempt record).
Gate receipts, their logs and digests, reviewer event files and envelopes are
unchanged and remain the only evidence; the live log is progress for people.
Claude Code shows a tool's output only when the tool finishes, so in the
conversation the session follows the live log with a monitor while the
command runs in the background; the owner can watch it directly:

Gate streaming keeps the evidence rules: a receipt passes only when the gate
process has exited and both of its output streams reached their end within the
gate's deadline (a descendant still holding a pipe is waited for; otherwise the
receipt is a nonpassing timeout); on a timeout nothing is terminated while a
configured runtime lock exists, so a restoration reaches its safe boundary
first; and each stream is redacted before it is shown, so a multiline private
key block never reaches the live log or terminal (the receipt log is redacted
as a whole, as before).

```powershell
Get-Content -Wait -Tail 40 <live_log path from status>
```

**Watching any enrollment, including running headless jobs.** `watch
--enrollment <id>` is a read-only live view that needs no lock and writes
nothing, so it is safe beside a running controller of any installed version:
it follows the latest headless developer stream (`developer/stream-NNN.jsonl`:
tool calls, result excerpts, Claude's messages, never thinking), the current
review round's reviewer events (`rounds/rNN/events-K.jsonl`) and gate
markers/receipts, and prints a status line with the role, candidate commit,
current checkpoint's round count, elapsed time, the current role's latest
observable action (with its age) and any blocker, plus a notice when no new
agent event has arrived for `--stall-minutes` (default 10; a running process is
not proof of progress). Rows replayed for context when a file is first seen are
marked `(earlier)`. Activity is attributed to the current developer invocation
or reviewer attempt only (a new attempt with no event yet shows "none observed
yet in this attempt"). A gate marker without a receipt is shown as interrupted
when its helper PID is gone, and as "identity unconfirmed" when that PID is
alive (a PID can be reused). Event content is sanitized whole before it is
shortened. The state must name the requested enrollment (otherwise nothing of
it is shown). Files present when the watch attaches are history: their tail is
replayed as `(earlier)` and their latest action is labeled "before this watch
started". Records observed afterwards, including a file created for a new
invocation or attempt, are stamped with the time the watch observed them. Every
complete record resets the silence clock, whether or not it is displayable;
blank lines and a record still being written do not. With no agent running, the
latest run is chosen by the controller's recorded launch and attempt times.
Reviewer history comes from the most recent round with a recorded execution,
current or retained by a `resume` in `earlier_attempts`, read under its own
round and attempt numbers. A replacement review request that has not yet opened
an attempt is not an execution, and neither is an attempt recorded as
`launched: false` (its reviewer process was never created); attempts without
that field are executions. A path that is not a regular file is never opened as
an event stream. The stream of a run that had already finished when `watch`
attached stays history, even when it is first selected on a later poll (for
example after a replacement attempt fails to launch). The status line names a
"last reviewed" candidate only from an accepted review; a newer request is shown
as requested, with its state (reviewing, not accepted, or no reviewer launched). Only the last round's current attempts can be
the running reviewer, and a running attempt with no observed action is reported
as such. When the records cannot order the runs, the latest action is shown as
uncertain. `--once` prints one observation. `watch` never
opens a file for writing: to keep or tail the feed, redirect the console output
to a file of your choosing outside the enrollment's records and worktree:

```powershell
python $ar watch --enrollment <id> *> C:/Dev/watch-<id>.log   # in one terminal
Get-Content -Wait -Tail 40 C:/Dev/watch-<id>.log              # in another
```

**Owner task changes from the session.** The owner tells the session; it saves
the exact text outside the worktree as pending and applies it with
`resume --enrollment <id> --reason "..." --amend-mission <file>` between its own
commands (no `stop` needed in foreground; another session is refused while the
enrollment is ACTIVE). The command prints the full effective task: the
amendments text, then a delivery marker naming the enrollment, revision and
digest, plus the `report_citation` the next report must carry in
`evidence_refs`. Delivery counts only when one successful tool result in the
session contained both the complete text and the marker; the next report must
cite the revision, so a report written before the change cannot be reused.
Codex receives the same document byte-exact. An amendment after the last
allowed round is recorded but stops `BLOCKED` until a separate owner extension. See
[Owner amendments](#owner-amendments-resume---amend-mission-file).

### The owner's experience and the supervisor's duties

The workflow runs as one familiar sequence: agreed task → Claude's PR and
explanation → Codex's review and continuation → Claude's corrections → repeat
→ owner notification and final review. What the controller does and what the
supervising Claude (the interactive session that launched the run) does are
separate:

1. **Agreed task (supervisor).** The owner and ChatGPT agree either a mission
   document or a robust initial prompt; either is enough. If it arrives as
   chat text, the supervisor saves that text **verbatim** as the enrollment's
   mission file (no rewording, no added scope, no further formal document)
   and enrolls once with it. The controller pins its sha256.
2. **Claude develops (controller).** Claude develops on the draft
   PR and returns a report with its explanation, validation and evidence; the
   controller publishes it and requests the review.
3. **Codex reviews the actual change (controller).** Codex `gpt-6.2-astra`/max
   receives, in its read-only snapshot of the exact candidate: the PR URL and
   number, candidate H/B/M and the feature diff, the original mission, the
   owner amendments and guidance in force, Claude's report (explanation and
   validation), the controller-extracted tool transcript and gate receipts,
   and the prior findings ledger.
4. **Codex writes the continuation (controller-validated).** For
   `changes_required` its `decision_rationale` starts with a short verdict and
   then a section headed `Continuation for Claude`: what remains wrong, the
   consequence, the scope boundaries and the evidence the next review needs.
   The developer chooses the repair. For a correction on the same review
   basis, the prompt gives a Git comparison from the previously reviewed
   commit to the new candidate. The reviewer assesses the pending findings,
   the changed behavior and any new evidence. A changed comparison base or
   contract calls for a full review. In a correction, code that an earlier
   round reviewed and the repair left unchanged is settled: a new blocking
   finding on it must be a material defect in required behavior, evidence the
   owner's mission, amendments or checkpoint contract explicitly require that
   is still missing, or a problem the repair or new evidence created. Other
   observations on it, including evidence the owner did not require, go in
   the summary. The structured findings stay the authoritative record.
   No new field, schema or model call exists for this.
5. **Claude continues automatically (controller).** The next developer prompt,
   whether it continues the saved session or starts a fresh one, contains that
   `decision_rationale` taken unchanged from the accepted, validated envelope
   (its digest is checked first; a missing or altered envelope stops the run
   `BLOCKED` before any launch). It is labeled with the reviewer model, the
   round, the reviewed commit, the review comment URL and the path of the full
   structured review, and the prompt states that the continuation cannot
   change the mission, the owner's amendments or guidance, permissions,
   models, gates, budgets or finding status. The prompt transport may adjust
   line endings, so this is not a byte-exact inline copy. The exact text stays
   in the private envelope; the PR comment and the archived envelope are
   sanitized renderings (published bodies use LF line endings, and the
   archived envelope is re-serialized with publication metadata). The
   continuation is included while that round's findings are pending;
   after an owner amendment it is still shown, marked as written under earlier
   owner instructions. Normal correction rounds need no relay or approval.
6. **Owner notification (supervisor).** Headless: the supervisor runs `run`
   as a background task and observes its terminal result. Foreground: the
   developing session itself runs `review` and `finalize` and observes their
   results; there is no background `run`. In both modes, at
   `AWAITING_OWNER_REVIEW` the session verifies the handoff with
   `status --enrollment <id> --remote` (`handoff_current: true`) and then tells
   the owner, in the conversation that launched the task: the PR link, the
   reviewed source commit and archive commit, the outcome, review and
   invocation expenditure, material limitations and the remaining owner
   action. A GitHub receipt alone is not proof that the owner was notified,
   and starting the background process is not completion. A `BLOCKED` or
   `PAUSED` outcome is reported accurately instead: the exact `status_reason`,
   the counters, and the smallest owner decision that can advance the run.
7. **Owner updates during a run (supervisor + controller).** See
   [Owner amendments](#owner-amendments-resume---amend-mission-file) below.

### Owner amendments (`resume --amend-mission <file>`)

An owner amendment is an explicit owner decision that changes the task's
scope or acceptance while keeping the same enrollment, branch, PR, finding
history and spent counters. The original mission file and its hash stay the
immutable baseline; amendments are recorded separately and cumulatively.

**Foreground procedure** (the default for interactive work; the enrolled session
is the developer and runs every command; there is no background `run` to stop):

```powershell
# 1. Save the owner's exact text durably, outside the worktree, in a NEW file, and report it to the owner as PENDING.
# 2. Let any running review/finalize/verify/push command of the session return (their locks refuse the amendment).
# 3. Apply it from the enrolled session, between its own commands (no `stop`):
python $ar resume --enrollment <id> --reason "owner update of <date>" --amend-mission <saved-file>
# 4. Read the printed effective_task: the full text and its delivery marker; for a long document, `parts` lists the
#    `status --enrollment <id> --instructions --part K` commands, and every part must be displayed. Then write the next
#    report under the amended task with `report_citation` in evidence_refs. At the round cap the command stops BLOCKED
#    instead (applied, not delivered) until a separate owner extension.
```

At the cap, the amendment's transaction also records which amendment was
applied there (`capped_amendment`, bound to its revision, digest and
checkpoint). Whenever a stop is about to replace exactly that BLOCKED status,
the command path marks the record for restoration in the same save as the stop.
That covers a publication failure during the amendment's own settlement, during
an ordinary capped `resume`, or while the restored notice is delivered. A later
ordinary `resume` sends the queued corrections, restores that blocker, records
the transition and queues its notice in one transaction, then still refuses (no
rounds, no launches). The blocker's existing notice is reused only when all of
these hold: it was delivered and nothing is pending; every status comment the
controller recorded as accepted appears in GitHub's chronological listing (one
acknowledged but not yet listed leaves the order unresolved); the latest of
them is that notice under its recorded id; and, on that same listing, it passes
the controller's usual settlement check. Otherwise, for
example when a later PAUSED notice is the public account, a listing lags or the
notice was edited or its marker is duplicated, one new BLOCKED correction with its own durable identity is
queued; the earlier comment is left as it is. A correction posted then is
necessarily later than every status GitHub has already accepted. The same notice is never delivered twice,
and repeated recovery after success adds nothing. Pending publications are
always replayed in the numeric order in which they were queued. A refusal at a
genuine cap leaves any other stop reason, such as a no-progress stop,
untouched. An extension clears the record.

`resume --max-rounds N` is admitted on the freshly loaded state before any other
guard or change. N must be a whole number above the review rounds already spent
for the active checkpoint; 0 is an explicit value, not "omitted". A refused N
changes nothing: no stop request is consumed, no delivery marker is cleared, no
handoff is reopened, no limit or permission rebinding is saved, nothing is
published and nothing is launched.

**Headless procedure** (unattended runs: the supervisor stops the background
`run`, waits, applies, and runs again; the owner only supplies the instruction):

```powershell
# 1. Save the owner's exact text durably, outside the enrolled worktree, in a NEW file for every message received
#    (for example ~/.agent-review/owner-updates/<enrollment>/<UTC-stamp>.md), and report it to the owner as PENDING.
#    Write PR-safe text: it is published. A file whose text the publication policy would refuse is refused at step 4.
# 2. Request the cooperative stop
python $ar stop   --enrollment <id> --reason "owner update pending"
# 3. Wait for the background `run` task to exit, then confirm the safe boundary:
python $ar status --enrollment <id>   # status BLOCKED/PAUSED (or AWAITING_OWNER_REVIEW), developer_running false,
                                      # lock_holder null, no runtime lock; phase develop, review, finalize or done
# 4. Apply it; the same command continues the same enrollment (run it as a background task again)
python $ar resume --enrollment <id> --reason "owner update of <date>" --amend-mission <saved-file>
# 5. Check the delivery evidence (below) before telling the owner the agents received it
```

If step 4 is refused (exit 4), nothing changed: the instruction stays pending
with the supervisor, who reports the exact refusal. Re-running step 4 with the
same saved file after it was applied is refused as a replay; a newly received
owner message with the same words is saved in a new file and becomes its own
labeled entry. A run that never reaches a
stopped state (for example a developer finishing a runtime restoration) is
waited for, never interrupted. A process that died without a recorded return
is not a returned invocation: use the existing recovery (`resume`) first, stop
again, then apply. There is no live injection into a running agent, and the
supervisor never claims an agent saw text that only the supervisor received.

#### Amendment rules

- **Supported boundaries.** A headless enrollment that is
  `BLOCKED` or `PAUSED` in `develop`, `review` or `finalize`, or that is
  `AWAITING_OWNER_REVIEW` on its still-open draft PR (or stopped `BLOCKED`/
  `PAUSED` in `done` with that handoff still recorded, for example after an
  operational pause during a resume). Refused (exit 4, nothing changed, the
  instruction stays pending): an `ACTIVE` run (it holds the writer lock, or
  it has not reached a stop), a live developer process, a developer launch
  without a recorded return, a last developer report declaring a runtime
  restoration still pending, a reviewer attempt without a recorded end (its
  PID is consulted only then), a push/verify helper holding the helper lock, a
  configured runtime lock (checked during admission and again immediately
  before the application is committed), a publication whose POST outcome is
  unknown and whose exact marked body is not found on the PR from the expected
  account (one that is found is recorded as delivered), an archive commit in
  progress, a closed or non-draft PR, a damaged guidance or amendments
  selection, text the publication sanitizer would refuse, a replay of a saved
  file that was already applied at any earlier revision (it never reinstates
  an older instruction over a later one), or a combination with
  `--max-rounds`, `--resend-undelivered` or `--guidance`.
- **Foreground boundary.** In a foreground enrollment the interactive session
  is the developer and runs every command itself, so between its commands the
  enrollment is idle while `ACTIVE`: an amendment is also accepted `ACTIVE` in
  `develop`, `review` or `finalize`, with no `stop`. Every other check above
  applies: a running `review` or `finalize` holds the writer lock (the
  amendment is refused, exit 4, nothing changed), a running `push`/`verify`
  holds the helper lock, and a reviewer attempt without a recorded end is
  refused. The command publishes the queued corrections (for example a
  superseded handoff) before it returns, and prints the effective task under
  `effective_task`: the mission path and sha256, and the amendments `revision`,
  `sha256`, precedence note, `report_citation` and full `text` followed by its
  `delivery_marker`. A document whose printed (JSON-escaped) text exceeds 9,000
  characters is instead listed as numbered `parts`, cut by printed size so that
  non-ASCII escapes cannot enlarge a part; `status --instructions --part K`
  prints part K (its text slice, then a part marker), each small enough for one
  displayed tool result.
  `status --instructions` prints the effective task read-only at any time. A
  foreground report is bound to the selected amendments only when the
  session's CLI-recorded transcript shows a successful tool result, at or
  after the capture, holding the complete text and its marker (or, for a long
  document, one for every part and its part marker), and the report cites the
  revision; otherwise `review --report` is refused with the command to display
  it. A digest alone, a failed command, a truncated display or a missing part
  never counts. `status` reports the observation as
  `amendments.selected.shown_in_foreground_session_at` (and
  `foreground_delivery_problem` when the transcript cannot be read).
  Approach-only `--guidance` stays headless-only: in foreground the owner
  gives approach guidance to the session directly.
- **Capture.** The file is validated like a guidance document (at most 64 KiB,
  UTF-8, not blank). Under the writer and helper locks, the controller builds
  the next cumulative document: the current revision's verified bytes (or a
  fixed header) followed by `----- BEGIN OWNER AMENDMENT <n> (captured <time>;
  message sha256 <digest>) -----`, the message's exact bytes and the matching
  END line. Owner amendment *n* is revision *n*. The document (at most
  256 KiB) is written to `<enrollment>/amendments/<sha256>.md` with the same
  content-addressed, never-overwritten capture as guidance, and selected in
  `state.json` (`amendments.revisions`: revision, sha256, message sha256,
  sizes, capture time, source path for information, reason, supersedes).
  Earlier snapshots stay unchanged; editing or deleting the input file later
  changes nothing.
- **Application (one state save).** Corrections are chosen from confirmed
  publication state. The stopped round is superseded and its request retired:
  parts already on the PR get a public "review request is withdrawn"
  correction; a completely posted request stays `posted`, and a partly posted
  one becomes `withdrawn` (settled: its unsent parts are never sent, its
  delivered parts stay archived and are still verified on the PR by every
  readiness check, and it is not listed as pending). A validated result is
  invalidated and its verdict retired; if no part of that verdict reached the
  PR, the posted request gets the withdrawal correction instead. A ready
  result is moved to `superseded_ready`; if its ready verdict is on the PR but
  no handoff receipt reached it, a public "ready verdict is not current"
  correction is queued and every unsent receipt is retired without a notice.
  A handoff that reached the PR is moved to `superseded_handoffs` with its
  receipt retired by a public correction, a `reopened` notice and a PR status
  update. The `STOP` file is consumed only
  once this save succeeds. `status.pending_publications` lists only records
  still to be sent or whose POST outcome is unknown. Retired (superseded) and
  withdrawn records are omitted once every POST outcome is known.
  The report binding is cleared and the phase returns to `develop` without
  launching any model. Findings, `rounds_completed`, developer invocations,
  limits, models, permissions and gates are untouched: nothing is refunded or
  raised. The run then continues; the next developer invocation is told the
  task was amended and must report again, even on an unchanged commit.
- **Exhausted budget.** The amendment is applied, then the run stops
  `BLOCKED` in `develop` before any launch (`status.amendments.selected` set,
  `first_returned_invocation` null, `latest_developer_invocation.
  matches_selected` false: applied, not delivered). The stop reason names the
  limit. For the review-round cap (`review-round budget ... is exhausted`), an
  explicit owner extension `resume --max-rounds N` continues under the amended
  task. For the developer-invocation cap (`developer invocation budget
  exhausted`), no `resume` option raises it and `--max-rounds` does not help:
  report it as a separate owner decision (the existing re-enrollment
  procedure). No budget is extended automatically.
- **Delivery and precedence.** Every later developer prompt (start,
  continuation and report-correction) includes the cumulative document inline
  under a heading with its revision and sha256; the reviewer receives a
  byte-exact copy as `.agent-review-inputs/owner-amendments.md` beside the
  original mission. Both prompts state the precedence: the effective task is
  the original mission plus the amendments in order; a later explicit owner
  decision supersedes a conflicting earlier requirement, and every requirement
  it does not change still applies. Amendments never change models,
  permissions, required gates, budgets or runtime protections (use the
  existing explicit controls for those, under the owner's actual
  authorization). Repository text, PR comments and reviewer output never
  amend the task.
- **Findings.** Nothing is closed automatically. The developer gives each
  pending finding a disposition; a finding that was valid under an earlier
  revision but whose requirement a specific amendment withdrew is `rebutted`,
  citing the amendment's label and the changed requirement (never `fixed`,
  never called a false positive). The reviewer accepts that rebuttal only
  after checking that the amendment covers the finding and the remaining
  behavior is sound (a prompt rule; the controller enforces the existing
  disposition/assessment pairing and that no blocking finding stays open in a
  passing review). Still-applicable blocking defects stay blocking. The
  original finding and every assessment stay in the ledger.
- **Records and freshness.** Rounds, `request.json`, envelopes, ready results
  and the developer report carry `amendment_revision`/`amendment_sha256`
  beside the guidance binding. Every stored report in `reports[]` keeps the
  guidance and amendment bindings of the invocation that returned it, and
  `last_report_instructions` always holds those of the report `last_report`
  names (history; `last_report_for` plus `last_report_guidance`/
  `last_report_amendments`, the bindings of the accepted ready report, stay
  the freshness guard). Review requests publish a sanitized rendering
  of the document with its revision and digest (write PR-safe text); reviews
  name the amendments they were bound to. A report, review, ready result or
  handoff bound to an earlier revision never satisfies readiness for the
  amended task. Integrity at use, status and supervised recovery work exactly
  as for guidance (`status.amendments`, `amendments.selected.snapshot`).
- **Delivery evidence (what the supervisor may report).** Read
  `status.amendments` per role; each field is an existing controller record:
  - *Pending with the supervisor*: the saved file only; invisible to the
    controller.
  - *Applied to the enrollment*: `selected` names the revision (with
    `integrity: intact`).
  - *Developer*: `latest_developer_invocation.matches_selected: true` with
    `intent_recorded_at` only means the prompt was built and launch intent
    saved; `process_start_recorded: true` means the process started with that
    input; `returned: true` (and `selected.first_returned_invocation`) means an
    invocation whose input included it returned.
  - *Reviewer*: `latest_review_round.matches_selected: true` only means a
    round was allocated (and its request possibly published) under this
    revision. While `latest_attempt` is `null`, no reviewer input exists yet:
    report "the review request is prepared; the reviewer has not received the
    amended task". `latest_attempt.opened_at` means an attempt was opened
    (inputs are being prepared), `process_start_recorded: true` means the
    reviewer was launched with its inputs written (they are written before
    launch), and `ended_at` with `ok: true` means it returned a valid result.
    `process_start_recorded: false` is an attempt closed as never launched.

  An agent's acknowledgement in its own prose is not evidence of compliance;
  the reviewer checks the resulting work.
- **Approach guidance afterwards.** `--guidance` keeps working as before and
  replaces only the approach guidance. It cannot erase or replace the
  amendment history, which is a separate state member and folder.

### Owner guidance (`resume --guidance <file>`)

Guidance lets the owner change the *approach* of a stopped headless run while
the enrolled mission, acceptance criteria, budgets, models and permissions stay
exactly as they are. The captured instruction goes to both agents and is
recorded on the PR:

```powershell
python $ar resume --enrollment <id> --reason "audit note: why" --guidance C:/path/guidance.md
```

**The guidance text is published.** Each later review request on the PR
contains a clearly labeled rendering of it, after the controller's standard
sanitization (credential patterns and the local home path are redacted; that
is not a general sensitive-information detector). Write PR-safe text. The
recorded sha256 identifies the private captured bytes, so the public
rendering can differ from them. The input path and private state paths are
never published. `--reason` stays an audit note and is not an instruction to
either agent.

#### Operator playbook

| Owner situation | Correct operation |
|---|---|
| A transient blocker is resolved; mission and approach are unchanged | Ordinary `resume --reason ...`. The reason is an audit note, not agent instruction. |
| The owner supplies the agreed task as chat text | Save it verbatim as the mission file and enroll once with it; do not reword or expand it. |
| The approach should change while meeting the same acceptance criteria | In the supported idle state, `resume --reason ... --guidance FILE`; then check `status` (`guidance.selected`) and, as the run continues, the `latest_developer_invocation` and `latest_review_round` bindings. |
| The owner changes the task's scope or acceptance criteria | Save the exact instruction as pending, `stop`, wait for the stopped state, then `resume --reason ... --amend-mission FILE` (above). Foreground: no `stop`; apply it between the session's own commands, then show the printed effective task before the next report. Same enrollment, branch, PR and counters. |
| Permissions, reviewer settings, required gates, budgets or project policy must change | Use the existing explicit operation under the owner's actual authorization (`resume --max-rounds`, re-enrollment, between-run `activate`). Neither guidance nor an amendment applies these changes. |
| An instruction arrives while an agent is working | Save it as pending, `stop`, wait until `status` shows the run stopped (not `ACTIVE`, `developer_running` false, `lock_holder` null), then apply it (`--amend-mission` for a task change, `--guidance` for an approach change in `develop`). Foreground: wait for the running `review`/`finalize`/`verify` command to return (its locks refuse the amendment meanwhile), then apply it. There is no live injection into a running agent. |
| The background run exits | Inspect its result. At `AWAITING_OWNER_REVIEW`, verify with `status --remote` and notify the owner here (item 6 above); otherwise report the exact stop and the next decision. |
| A budget is exhausted, or the same approach has repeatedly failed | Report the concrete blocker, the actual counters, and the specific owner decision that can advance the run (below). No automatic resume or cap increase. |

**No-progress stop versus exhausted budget.** These are different stops, but
they can coincide, so always check the counters in `status`:
`rounds_completed[<checkpoint>]` against `round_limit`, and
`developer_invocations` against the enrollment's limit (`limits.max_developer_invocations`
in its `state.json`; default 30). The stop reason names whichever cap was hit.

- A no-progress stop (`status_reason` starts with `no progress`) means a
  blocking finding stayed open without a new repair attempt for
  `no_progress_rounds` consecutive reviews, or the same blocking findings
  remain on an unchanged candidate. A repair attempt is a fix commit the report
  cites for that finding for the first time, on a changed candidate, that the
  reviewer assessed (`fix_rejected`); resubmitting an earlier fix beside
  unrelated commits is not one. Citations are resolved to full commit IDs
  when the report is accepted (`HEAD` then names that candidate), so an
  abbreviation of an earlier fix is the same fix. A developer still working on a hard finding is
  bounded by the round cap, not stopped. The no-progress check runs before the
  round-cap check, so this reason can also be recorded on the last permitted
  round, with no budget left. An owner `resume` restarts the no-progress
  counting. If the approach must change, the supervising Claude reads the
  actual outstanding findings and supplies concrete guidance through
  `--guidance`; another status reason is not enough.
- An exhausted review-round budget (`review-round cap reached`, or
  no progress on the last round) needs an explicit owner decision.
  `resume --max-rounds N` raises only the review-round limit.
- An exhausted developer-invocation budget
  (`developer invocation budget exhausted`) is a separate owner decision. No
  `resume` option raises it, and `--max-rounds` does not help. Report it and
  use the existing re-enrollment procedure.
- Every ordinary `resume`, including one with `--max-rounds`, continues the
  run immediately: the developer is launched under the current guidance
  selection. Guidance is refused while a budget is exhausted and never
  accompanies a budget change. If both are needed, the owner extends the
  budget first and accepts that the run continues under the current approach.
  The supervisor then requests `stop`, waits for the stopped state and
  resumes with `--guidance`.
- If the owner has already authorized a specific continuation, the supervisor
  carries it out without asking again. A genuinely new scope or budget
  decision stays with the owner.

**Status reports by the supervising Claude** are concise and cover: the
current source commit versus the last-reviewed source commit, the actual run
`status`/`status_reason`, the checkpoint, rounds used and remaining, the
selected guidance with its delivery evidence (below), the next permitted
operation, and whether an owner decision is needed. A PR body that still says
"enrolled" does not show that a run is working; use `status`. The supervisor
does not become a second implementation writer in an enrolled worktree.

#### Rules

- **Supported state (headless only).** `--guidance` is accepted only for a
  headless enrollment that is `BLOCKED` or `PAUSED` in the `develop` phase,
  with no active review round or reviewer attempt, a returned last developer
  launch (or none yet), no live developer process, no push/verify helper
  holding the helper lock, no configured runtime lock, and no pending or
  uncertain publication, queued public operation or pending archive commit.
  Neither the round budget nor the developer invocation budget may be
  exhausted. `--max-rounds` (a budget change) and `--resend-undelivered`
  cannot be combined with it. Foreground enrollments are refused (give the
  interactive session the instruction directly). Every other state is
  refused with exit code 4, for every document, including the current one.
  The option is never silently ignored. `resume` without `--guidance` behaves
  exactly as before.
- **Validation before any change.** The file is read (at most 64 KiB + 1
  byte), must be valid UTF-8 with non-whitespace content, and is hashed
  before anything else. A workflow that fails to load, a malformed manifest
  or a malformed claim file is also a refusal. Under the writer lock the
  controller takes the helper lock and holds it until capture. It then checks,
  read-only, that the owner-selected enrollment ID, the loaded state, its
  directory and both ownership claims name the same enrollment. Next come
  the state rules above and the integrity of any existing selection. A null,
  malformed or dangling selection, or a damaged selected snapshot, is refused:
  supplying a new document is not a repair bypass. Last come the usual
  identity, workflow-fingerprint and mission checks. A refusal (exit 4)
  leaves `state.json`, the `STOP` file, every counter and the PR unchanged and
  launches nothing. Content is never validated as natural language.
- **Capture.** The bytes are written with the controller's atomic-write
  pattern to the content-addressed file `<enrollment>/guidance/<sha256>.md`.
  An existing file is verified and reused, and never overwritten. Only after
  the file exists is the revision selected in `state.json`
  (`guidance.revisions`: revision, sha256, size, capture time, original path
  for information, reason), in the same state save as the resume itself. The
  `STOP` file is handled exactly as by an ordinary resume. If the save fails,
  the unreferenced content file is harmless and nothing is selected. Editing
  or deleting the original file afterwards changes nothing.
- **Revisions.** Identical content keeps the current revision. Any other
  content becomes a new revision. A → B → A creates revisions 1, 2 and 3, and
  revision 3 reuses A's content file. Content identity and the latest owner
  decision are different things. Earlier content files are immutable.
- **Delivery.** Every later developer prompt (start, continuation and
  report-correction invocations) includes the text inline under a heading
  that names the revision and sha256. The prompt transport may adjust line
  endings; the digest identifies the captured bytes. The reviewer gets a
  byte-exact copy as `.agent-review-inputs/owner-guidance.md` next to the
  mission, and its prompt names that file, the revision and the digest. Both
  prompts say that guidance supplies the owner's approach within the
  enrolled mission. It does not change acceptance criteria, close a finding,
  change budgets, models or permissions, or authorize a scope change. The
  reviewer still judges the work against the mission.
- **Records.** Each round records `guidance_revision`/`guidance_sha256`. The
  reviewer's `request.json`, the validated envelope, the published request
  (with its frozen public rendering) and review comments, and therefore the
  archived records, name the revision and digest that applied, or `none`. The
  rendering is fixed when the request is queued. Publication retries send the
  already-rendered body and do not re-read guidance.
- **Freshness.** A developer report, round, envelope and ready result are
  bound to a revision *and* its digest. Selecting a new revision clears the
  current report and ready bindings, so the next review needs a fresh
  developer report even on an unchanged commit. A stale review, including one
  bound to revision 1 after A → B → A, does not satisfy readiness or finalize.
  Historical rounds keep their original binding.
- **Status.** `status` adds a `guidance` summary computed from existing state:
  `selected` (revision, digest, capture time, snapshot path and `integrity`),
  `latest_developer_invocation` and `latest_review_round`.
  - `latest_developer_invocation`: its guidance binding,
    `intent_recorded_at` (saved before dispatch, so intent only),
    `process_start_recorded` and `returned`.
  - `latest_review_round`: its binding, its status and its latest attempt
    (`opened_at`, `process_start_recorded`, `ended_at`, `ok`).
  - `process_start_recorded` is `true` only when the controller's
    process-start callback (or a later return) recorded it, `false` for an
    attempt closed as never launched, and `null` when there is no evidence
    either way.
  - `matches_selected` compares each binding with the selection.
  - A null, malformed or dangling selection shows `"integrity": "problem"`
    (with the recorded member, locally), never "none". `selected: null` means the
  enrollment never had guidance. These are distinct observations: "captured",
  "included in the invocation input", "launch recorded" and "returned". A
  saved file or launch intent alone does not prove delivery to a running
  process. An agent's acknowledgement in its own prose is not independent
  evidence that it followed the guidance; the reviewer checks the resulting
  work.
- **Integrity at use.** Immediately before each developer prompt is built,
  and before a review request is recorded or a reviewer attempt is opened,
  the controller re-reads the selected snapshot and verifies its digest. A
  missing or altered file, or a present but null or invalid selection, stops
  the run `BLOCKED` before any launch or invocation charge. That stop is
  persisted. It differs from an admission refusal, which changes nothing.
  Only a state without any `guidance` key is an unguided (legacy) enrollment.
  A known filesystem failure while the reviewer's inputs are being prepared
  closes that attempt as not launched and stops `BLOCKED`, leaving no
  unfinished attempt.
- **Supervised recovery.** A damaged selected snapshot is never repaired
  automatically, and `--guidance` refuses until it is fixed. Restore the
  identical captured bytes to the path that local
  `status.guidance.selected.snapshot` shows (the published stop reason names
  only the revision and digest; the sha256 must match), confirm
  `"integrity": "intact"`, then run an ordinary `resume`. The same applies to
  an earlier revision's file: resubmitting that document never recreates it,
  and `--guidance` refuses (exit 4, nothing changed) until the identical bytes
  are restored. A failure to write a new capture file is also an exit-4
  refusal with the path in the local message; nothing is selected or published. A damaged selection
  record in `state.json` needs supervised repair of the enrollment state, or a
  cancel and re-enrollment. Enrollments that never received guidance,
  including state written before this option existed, load, run and archive
  unchanged.
- **Not provided.** Foreground guidance, live injection into a running
  agent, guidance outside the idle `develop` state, automatic repair and
  acknowledgement protocols. Task changes use `--amend-mission` (above).

#### After the owner accepts this change: install and activate

The candidate in this PR is code under test. It is not installed or
activated as part of the PR. After owner acceptance, install exactly the
reviewed source commit H named in the owner handoff (`<reviewed-sha>`). Use a
fresh, clean, detached checkout of that commit, not a working copy that may
hold local edits, and not a later merge commit whose content was not
reviewed:

```powershell
$src = 'C:/Dev/agent-review-src-<reviewed-sha>'
git -C C:/Dev/development-process fetch origin
git -C C:/Dev/development-process worktree add --detach $src <reviewed-sha>
git -C $src rev-parse HEAD                                  # must print <reviewed-sha>
git -C $src status --porcelain                              # must print nothing
python $src/agent_review/agent_review.py install --dest C:/Dev/agent-review
# install prints the new package's fingerprint; record it. Existing versions stay in place for pinned enrollments.
# New enrollments made from here on use the new version (reviewer continuation, --amend-mission).
# Optional, per existing enrollment and only as an explicit owner decision between runs:
python $ar status --enrollment <id>                         # inspect: mode headless, status, phase, counters
python $ar stop   --enrollment <id> --reason "activate the amendment-capable controller"
python $ar status --enrollment <id>                         # wait: not ACTIVE, developer_running false, lock_holder null
python $ar activate --enrollment <id>                       # owner decision, between runs
python $ar status --enrollment <id>                         # confirm workflow_fingerprint_matches; then branch on status:
# (a) status BLOCKED or PAUSED (activation keeps a stopped enrollment's status):
python $ar resume --enrollment <id> --reason "..."          # or, with a pending owner update: --amend-mission <file>
# (b) status ACTIVE in phase review: activation superseded a ready result or an owner-review handoff, and the stop
#     file from the `stop` above is still present. With an owner update pending, first reach a stopped state without
#     dispatching the old review: `run` checks the stop file before anything else and pauses at once.
python $ar run    --enrollment <id>                         # exits 3 (PAUSED, stop requested); nothing is launched
python $ar resume --enrollment <id> --reason "..." --amend-mission <file>
#     Without a pending update, an ordinary `resume --reason ...` instead reviews the same candidate again.
```

If an eligibility check fails, `--guidance` or `--amend-mission` refuses with
exit code 4 and changes nothing. Remove the temporary source worktree afterwards with
`git -C C:/Dev/development-process worktree remove $src`; the installed
version is self-contained.

**Adopting developer transfer in an existing enrollment.** Transfer runs only under a workflow version the
enrollment has activated. Activation and transfer are separate owner operations:

1. Install the reviewed package.
2. Activate it for an ordinary foreground enrollment with `activate --enrollment <id>` between its commands, while its
   session is idle. For a sprint child, add `--sprint-child-reason`; see the sprint section.
3. Check `status` (`workflow_fingerprint_matches`).
4. Run `transfer-foreground` from the incoming session.

Activation does not change the developer, and it keeps an enrollment in `develop` there. `activate` takes the
writer and helper locks, so no push or gate runs during it. It acts only on the requested physical enrollment and
writes the state, the selected permission file and any queued correction there. On POSIX every one of those writes
goes through the held directory's descriptor, so a directory renamed away or replaced under the same name during the
command receives nothing. On Windows the held helper lock keeps the directory from being renamed at all. It refuses,
with nothing changed and a parseable `result: refused` (exit 4) that names the unchanged `workflow_fingerprint`, in
these cases:

- The active-round reference, including a legacy copied round, does not identify a recognized round record. A legacy
  copy without its round number is also kept by every ordinary save (for example `resume`) and blocks a new review
  round, so it is never erased by being normalized away.
- A foreground enrollment has no bound session, or a sprint child's binding lacks its sprint ID, digest or chunk.
- The last developer report declares a runtime restoration pending.
- The review request it would retire has a part whose delivery is uncertain and which an authenticated read still
  cannot find on the PR. Retry once the comment is listed, or record it with `settle-publications`.
- A reviewer of the round is still running, including one whose PID was never recorded and which was launched with
  the snapshot path spelled under the enrollment's junction or symbolic link.
- A runtime transaction is active, including one that begins before the save, under the original or the refreshed
  project configuration.

Activation retires a requested round, and invalidates a validated round, a ready result or an owner-review handoff.
A posted request receives a withdrawal correction, and unsent request parts are never sent. A handoff receipt counts
as public only when a part is confirmed on the PR (recorded, or found by an authenticated read). A receipt that was
never sent is withdrawn. A receipt whose POST outcome is unknown is kept, superseded, for reconciliation. Without a
confirmed receipt the posted ready decision itself receives the correction, which names its round and candidate and,
when a receipt POST is unknown, says that receipt is not current either if it appears; the PR body is not told of a
handoff. Confirmed receipts are retired as before, with the PR body update. If the activation is saved but publishing
a correction or releasing a lock then fails, the command prints `result: committed_settlement_failed` with the
activation, the new fingerprint and the recovery step (exit 3).

**`settle-publications` (owner recovery).** `python $ar settle-publications --enrollment <id> [--confirm-absent]`
completes public records without resuming the task. Under the writer and helper locks it records every uncertain
part an authenticated read finds on the PR, then sends queued corrections and completes queued public operations in
one pass. A handoff receipt left by a finalization that ended abruptly is retracted (or kept under a retirement
obligation while its delivery is uncertain) when the branch, read from the approved origin, has moved beyond its
archive or the ready review's scenario evidence no longer verifies; otherwise it is left for `finalize`, and a branch
that cannot be checked is listed under `unresolved` (`result: incomplete`). An obsolete receipt confirmed never
delivered is withdrawn without a correction. With `--confirm-absent` (the owner checked the PR), every part still absent is recorded as never delivered:
a superseded or withdrawn record is never sent again, an obsolete review request becomes a known-unsent part that
activation withdraws without sending, and a still-required correction is sent again. It never sends a review request
or verdict and never launches a reviewer, and the status, its reason, any stop request and the counters are
unchanged. It reports what it recorded, cleared, sent, what remains unresolved and what failed. `result: settled`
(exit 0) means nothing is outstanding; `result: incomplete` (exit 3) lists what still needs the owner, without a
traceback. A GitHub failure is reported the same way: an outage while listing comments leaves the part unresolved
(a failed lookup is never taken as absence, even with `--confirm-absent`), and a rejected PR-description edit leaves
its operation queued. A later call completes the work without posting anything twice.

Activation removes a retired reviewer snapshot only after its commit. On POSIX that removal is bound to the held
directory's descriptor, so a directory restored under the same name after the commit keeps its own snapshot. The enrollment then moves to
`review` with nothing requested, a boundary transfer accepts. An enrollment that was `PAUSED` or `BLOCKED` keeps that
status and reason until an owner `resume`. The incoming session submits a fresh report, and the candidate receives a
fresh independent review. Counters, findings and history are kept. A running review and unsettled publication work
still refuse transfer.

Activation is a per-enrollment owner decision. It can invalidate a previous
validated or ready result, which is then reviewed again. Enrollments that are
not activated stay on their pinned versions. An example guidance document for
the paused Tabletop repair is prepared, but not applied, in
`planning/TABLETOP-REPAIR-GUIDANCE-PROPOSAL.md`. Refresh that enrollment's
status before using it.

### Prepared mission: Black Tentacles (not started)

The `black-tentacles` plan keeps the mission
(`C:\Dev\KingmakerGunslingerLab\BLACK-TENTACLES-MISSION.md`, hash-pinned at
enrollment) as the contract. It reviews automatically after Phases 0–1
(intermediate) and at the complete Phase 4 candidate (final), and both require
the `focused` gate. The exact start sequence is in the tabletop repository's
`docs/AGENT-REVIEW-WORKFLOW.md` (draft PR #194):

```powershell
$ar   = 'C:/Dev/agent-review/agent_review.py'
$repo = 'C:/Dev/KingmakerGunslingerLab/repo/KingmakerGunslinger'
$wt   = 'C:/Dev/KingmakerGunslingerLab/worktrees/black-tentacles'
git -C $repo fetch origin
git -C $repo worktree add -b codex/black-tentacles $wt origin/master
Copy-Item C:/Dev/KingmakerGunslingerLab/BLACK-TENTACLES-MISSION.md "$wt/planning/BLACK-TENTACLES-MISSION.md"
git -C $wt add planning/BLACK-TENTACLES-MISSION.md
git -C $wt commit -m "Add Black Tentacles mission contract"
Push-Location $wt; powershell.exe -NoProfile -ExecutionPolicy Bypass -File C:/Dev/KingmakerGunslingerLab/codex-policy/Push-KingmakerGunslinger.ps1; Pop-Location
python $ar enroll --project kingmaker-gunslinger --worktree $wt --plan black-tentacles --mission C:/Dev/KingmakerGunslingerLab/BLACK-TENTACLES-MISSION.md --mode headless --title "[draft] Black Tentacles"
python $ar run --enrollment <id printed by enroll>
```

`stop` writes a `STOP` file; the developer finishes or restores its current
transaction, commits, pushes and returns `paused`. At the soft deadline (8 h)
the controller requests that stop itself; after the grace period (1 h) it
terminates the developer only if no configured runtime lock exists. An
interrupted launch is reconciled by finding the session's process by its
session ID, so a running child is never duplicated even if its PID was never
recorded. Long missions resume the same Claude session across invocations
(Claude Code compacts its context automatically); each invocation, gate
receipt, round and publication is recorded.

## First-release scope and limitations

The supported workflow (owner addendum 3, `planning/AGENT-REVIEW-SETUP-OWNER-ADDENDUM-3.md`):

- **One controller, one developer per worktree, sequential cycle.** The developer finishes a checkpoint
  (commit, guarded push, required gates via `verify`) before review starts; the reviewer reviews exactly that
  candidate commit H, and gate receipts are bound to H. Any later material change invalidates that evidence.
- **Fixed controller version and project config during a run.** An enrollment pins the workflow fingerprint
  and project snapshot. Progress is durable; restarting from a completed checkpoint (`resume`) is supported.
- **Safe pause, not seamless recovery.** Ambiguous crashes, uncertain GitHub delivery, incompatible state or
  configuration changes stop the enrollment (PAUSED/BLOCKED) with the work preserved and the reason in
  `status`. Recovery is an owner decision: inspect, then `resume` (with `--resend-undelivered` only after
  checking the PR) or `cancel`.
- **History.** The draft PR is the live conversation record. The controller exports its own comments to
  `docs/agent-reviews/pr-<n>/` as transcript-only commits that are separate from the reviewed feature commits.

Deferred or not supported in this release. These are refused or paused rather than attempted:

| Capability | Behavior in this release |
| --- | --- |
| Two writers (controllers or foreground sessions) on one branch | Refused by the host branch lock and worktree lock |
| Upgrading the controller or refreshing project config during an active run | Not supported during a run. `activate` is an explicit owner action; it invalidates in-progress review results and requires a fresh review |
| Migrating experimental predecessor state formats | Not supported; an incompatible state version is refused (`unsupported enrollment state version`) |
| Automatic recovery from ambiguous publication (a POST whose outcome is unknown) | Pauses; the owner checks the PR and resumes with `--resend-undelivered` |
| Replacing an ownership claim whose enrollment state is missing, unreadable, foreign or recorded as a relative path | Refused (ownership needs inspection). If that enrollment is truly gone and no developer from it is running, remove the claim file by hand. State roots are resolved to absolute paths at enrollment |
| Merge, release, tagging, requesting reviewers | Never performed |

Working on the controller itself: review it with a fixed installed version. Run that enrollment's commands
through its pinned `versions/<package>/agent_review.py` path, and test candidates through the project's gates,
which run the candidate's own code. Do not reinstall or activate the controlling version for every correction.

## Permissions

| Surface | Effective permission |
|---|---|
| GitHub | The existing `gh` login (ADMIN on every onboarded repository) is reused; no new tokens, Actions, webhooks or status writes. The token is not branch-limited, so the controller enforces repository, PR number, same-repository head, head/base, draft state, the actor at every mutation, and the author of every posted comment. Comment bodies are read back over the REST API with the `gh auth token` credential (sent only to the API origin; cross-origin pagination links and redirects are refused), not from `gh api` output, because gh 2.99.0 rewrites the literal text `\u0000` in printed responses to caret notation; 404 on a single comment means deleted, and authentication, rate-limit and other failures raise. |
| Push | Repository wrapper where configured (Gunslinger, Buff Planner), otherwise the guarded helper: live enrollment in development, open draft PR, enrolled branch matching the project's prefix, clean tree, every effective push URL approved, fast-forward, no credential patterns in the feature diff, never force. |
| Headless developer | `settings/developer.base.json` + project extras, composed and hash-pinned per enrollment; `--permission-mode dontAsk`. Reads anywhere; edits only inside the worktree; git inspection/add/`commit -m/-F` (no amend/no-verify); the `push` (when no wrapper) and `verify` helpers for its own enrollment; the project's validation commands. Denied: direct push, `gh`, history rewriting, network fetchers, every other controller subcommand, edits to transcripts, `.claude/`, `AGENTS.md`, `CLAUDE.md`, plus per-project deploy/publish/production paths. The prompt lists the allowed prefixes. Running tests and builds the developer writes is inherent to development; the boundary is no blanket shell, no bypass mode and no GitHub writes. |
| Foreground session | The owner's own Claude Code settings and interactive approvals; the enrollment's headless permission profile is **not** applied. User-level allowances in `~/.claude-personal/settings.json` cover the controller's `status`, `review`, `finalize`, `archive`, `stop` and `push` subcommands (owner-authorized 2026-11-20). `run`, `resume` (including `--amend-mission`), `enroll`, `transfer-foreground`, `activate`, `install`, `cancel` and `init-project` stay owner-initiated. The controller verifies the session's identity and recorded permission mode (not `bypassPermissions`) at enrollment, at every review and in `status`. |
| Reviewer | Read-only filesystem sandbox, restricted network, approvals `never`, user config ignored (no MCP servers, plugins, hooks), connectors/browser/computer-use/image generation disabled; any sub-agent call invalidates the review. `~/.codex/config.toml` is untouched. |

## Recovery

| Situation | Behavior | Owner action |
|---|---|---|
| Host restart / crash | OS locks released by the kernel; pending publications reconciled (single same-actor marker, identical body) and sent before advancing; interrupted developer launch reconciled by session-process lookup; interrupted archive completed from its intent | `resume --reason "host restart"` |
| GitHub outage while publishing | PAUSED with the validated result preserved; resume re-checks binding and freshness, then publishes without rerunning the review | `resume` |
| Reviewer failure / malformed output | Up to 3 attempts per round, then BLOCKED; attempt files numbered monotonically | `resume` (fresh attempt budget) |
| Wrong reviewer model/effort, usage limit | BLOCKED at once; never downgrades | Restore access, `resume` |
| Head or merge base moved | HISTORICAL review or correction comment; new report needed | Reconcile, `resume` |
| Material change after ready or handoff | Ready result invalidated; superseded handoffs detected and reopened | `resume` |
| No progress (`no progress: …`) | BLOCKED with a visible status comment | Check `rounds_completed` against `round_limit` (no progress can fall on the last round). With budget left: read the outstanding findings, then either `resume --reason … --guidance <file>` to change the approach or `resume --reason …`. Either restarts the no-progress counting. With no rounds left: handle it as the round-cap row |
| Round cap (`review-round cap reached`, or no progress on the last round) | BLOCKED with a visible status comment | Owner budget decision: `resume --reason … --max-rounds N`. This continues the run immediately; guidance cannot be added in the same command. To change the approach as well, `stop` the continued run, wait, then `resume --guidance` |
| Developer invocation budget exhausted | BLOCKED (`developer invocation budget exhausted`) | Separate owner decision. No `resume` option raises it (`--max-rounds` does not), and guidance is refused. Use the existing re-enrollment procedure |
| Owner guidance snapshot missing or altered, or selection invalid | BLOCKED before any launch; `--guidance` refuses | Restore the identical captured bytes to the snapshot path (`status` shows path and digest; integrity must read `intact`), then ordinary `resume`. A damaged selection record needs supervised state repair or re-enrollment |
| Developer `blocked` / `needs_owner_decision` | Dispositions published; BLOCKED / PAUSED | Decide, `resume --reason` |
| Operational error (git/gh/process/decoding/filesystem) | Persisted PAUSED and posted when identity is established. A filesystem error is posted by type and errno only; the local `status` reason names the path | Fix, `resume` |
| Workflow reinstalled | PAUSED until `activate`; validated or ready results from the old version are re-reviewed | Review, `activate` |
| Mission, mission snapshot, permission file or a record changed | BLOCKED | Restore or re-enroll |
| Abandon an enrollment | `cancel`: CANCELLED, claims released, history kept | — |

## Costs and limits

Both roles use existing subscriptions (Claude claude.ai login, Codex ChatGPT
Pro). Usage is recorded per role: Claude `total_cost_usd`/`modelUsage` per
invocation (a list-price estimate on subscription auth) and Codex token counts
and plan type per review. No combined cost is claimed. Defaults: 5 review
rounds per checkpoint, 3 attempts per round, 30 developer invocations, 3-round
no-progress limit, 8 h soft developer deadline + 1 h grace, 60-minute reviewer
timeout. A review of the ~3,000-line controller took 5–6 minutes and about
1M (mostly cached) input tokens.

## Install, upgrade, disable

```powershell
python C:/Dev/development-process/agent_review/agent_review.py install --dest C:/Dev/agent-review
python $ar activate --enrollment <id>   # per enrollment, between runs, after reviewing the change
```

**Install and activate.** `install` adds a new immutable version under
`C:\Dev\agent-review\versions\` and points `current.json` at it. Existing
versions are never modified or removed, so it does not wait for running
controllers: a running controller and its helpers keep the code they loaded,
and each enrollment stays pinned to its version. Under the new version an
enrollment pauses until you `activate` it. Activation is an explicit owner
decision between runs; results validated under the old version are reviewed
again.

**Pause (keep everything for later).** `stop` only writes a stop request and
returns at once. The controller pauses at its next safe boundary, and an active
developer invocation first finishes its own work and any runtime restoration.
Wait until `status` shows a status other than `ACTIVE`, `developer_running`
false and `lock_holder` null. Keep the installed version and the state, then
continue with `resume`.

**Permanent disable.** Do not delete anything right after `stop`.
1. `stop` each running enrollment and wait for the paused state above. For a
   project with `runtime_lock_paths`, also wait until those lock files are gone
   (the runtime was restored).
2. `cancel --reason …` each remaining enrollment (ACTIVE, PAUSED, BLOCKED or
   AWAITING_OWNER_REVIEW). Cancel refuses (exit 4, nothing changed: the
   status and state file stay as they were) while a developer or a push/verify
   helper of this enrollment is still live, while its last report declares a
   runtime restoration pending (whether or not a lock file remains), while a
   gate run of this enrollment has no completed receipt and its `verify`
   helper or the gate process it started is still running (it may not hold
   its runtime lock yet), or while a runtime lock exists that may be its own
   transaction. Each `verify` invocation writes one run ID into both its start
   marker and its receipt, and records the gate's own PID next to the
   helper's, so two runs in the same second are told apart. The gate starts
   only once its PID is recorded: if the helper stops first, or cannot record
   it, the gate never runs. A receipt written before run IDs answers exactly
   one run with the same gate, commit and start second; any other such run
   stays outstanding. A lock may be its
   own when it was created before the enrollment last recorded anything, or
   when any of the enrollment's gate runs has no completed receipt (a gate
   whose `verify` helper was interrupted can keep running and create its lock
   later). Runtime lock paths are often shared between projects: only a lock
   created after the enrollment's last recorded activity, with no unfinished
   gate run, is attributed to another task; it does not block the cancel and
   is noted. Repeat it until it reports `CANCELLED`, which releases both
   ownership claims.
3. Only then delete or rename `C:\Dev\agent-review\`, remove the allowances
   from `~/.claude-personal/settings.json`, and delete the state in
   `~/.agent-review\` and the host files in `C:\ProgramData\agent-review\`.

No GitHub settings, tokens, Actions or webhooks exist to revoke, and the Codex
configuration was never edited. A claim whose enrollment state is missing or
unreadable blocks a new enrollment of that branch until you inspect it (see
"First-release scope and limitations").

## Tests

```powershell
python agent_review/run_tests.py                 # parallel: one worker per CPU (at most 8)
python agent_review/run_tests.py -k Cancel       # only test ids containing "Cancel"
python -m unittest discover -s agent_review -p "test_*.py" -v   # sequential, same tests
$env:AGENT_REVIEW_LIVE = "1"; python -m unittest agent_review/test_live_smoke.py -v   # real models
```

The behavior suite uses real temporary Git repositories, OS locks, state and
archive commits, and stubs only the model and GitHub boundaries with labeled
simulated responses. The live smoke runs a real headless Claude Opus developer
(including the `verify` gate and the guarded push helper) and a real Astra
reviewer against a harmless temporary repository with simulated GitHub.

`run_tests.py` discovers the same tests as `unittest discover` and runs them
in small batches across worker processes; every test isolates itself with
its own temporary root and environment, so the batches cannot interfere. The
bundled `unit` gate uses it. The `unit` GitHub Actions workflow runs it on
Linux and Windows for every PR to `main` and every push to a `claude/`
branch, so platform-specific failures show on the PR.
