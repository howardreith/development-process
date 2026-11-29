# agent-review: Claude Opus develops, Codex GPT-6.2 Astra reviews

A machine-level development workflow for the GitHub repositories under
`C:\Dev`. Claude Opus (high effort) implements a mission; Codex with GPT-6.2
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
  opus / high             gpt-6.2-astra / max             draft PR comments,
  developer worktree      detached snapshot of H          PR body status
  push + verify helpers   structured review JSON          (controller only)
```

- **Controller** owns enrollment, candidate identity (H reviewed commit, B
  target tip, M merge base), model launch settings and provenance checks,
  schema and semantic validation of reviews, host-wide and worktree locks,
  idempotent publication, retries, round budgets, gate receipts, archive
  commits and readiness. It is the only component that writes to GitHub.
- **Developer**: Claude Code. *Foreground mode* (the default for interactive
  work): the owner's interactive Claude session is the developer, submits
  reports with `review --report` and receives each accepted review in that
  command's output; reports are bound to the session's CLI-recorded models,
  effort and permission mode. *Headless mode* (unattended missions, only on the
  owner's explicit request): the controller launches
  `claude -p --model opus --effort high --session-id <uuid>` and later
  `--resume <uuid>` (never `--continue`), with `--permission-mode dontAsk`, the
  enrollment's hash-pinned permission file, no MCP servers and a required
  structured report.
- **Reviewer**: `codex -a never exec --ignore-user-config -m gpt-6.2-astra
  -c model_reasoning_effort="max" -c windows.sandbox="elevated" --sandbox
  read-only --disable <connectors/agents/browser/...> -C <snapshot>
  --output-schema <schema> -o <result> --json -`, prompt on stdin, in a
  detached worktree of H. Its inputs (mission, diff, prior findings, report,
  gate receipts, headless tool transcript) are copied into a reserved
  `.agent-review-inputs/` folder inside that workspace.
- **Owner model policy** is pinned in code (`POLICY`); a project file cannot
  select other models.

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
   posts **Claude Opus — review request**.
3. Codex reviews the fixed snapshot.
4. Controller validates exit status, complete JSON, schema
   `agent-review.review.v1`, echoed identity, decision vs checkpoint type,
   finding/evidence consistency (no pass with blocking findings or required
   gaps; a `required_gap` must block; open blocking findings stay blocking),
   prior-finding assessments (unique, pending, compatible with the
   disposition, no deferral of blocking items, rejections restated) and
   provenance from the Codex rollout (model and effort per turn, read-only
   sandbox, approval `never`, no sub-agents). Failed attempts retry with
   backoff and never count as rounds; wrong model or effort and usage limits
   stop at once. A valid attempt is promoted atomically, its envelope bound by
   digest and workflow version.
5. Before and after publishing, the controller re-checks PR head, branch head
   and merge base; a move makes the review HISTORICAL with a visible
   correction. Otherwise **Codex GPT-6.2 Astra — review** is posted and the
   round, findings ledger, counters, next phase and any stop are saved in one
   write.
6. `changes_required` → the developer disposes every pending finding; the
   controller posts **Claude Opus — finding dispositions** (keyed by the full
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
python C:/Dev/agent-review/agent_review.py preflight --project <name>                          # one real Opus and one real Astra call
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

## Running a mission

Normal interactive work is **foreground**: the owner's main Claude conversation
is the developer (see [Foreground development](#foreground-development-the-default-for-interactive-work)).
Use a separate headless developer only when the owner explicitly asks for
unattended work. An omitted `--mode` selects foreground when `enroll` runs inside an
interactive Claude session (that session becomes the developer); outside one it
is refused, so an omission never silently selects a separate headless developer.
Unattended runs always pass `--mode headless` explicitly.

```powershell
git -C C:/Dev/<repo> worktree add -b claude/<feature> <worktree> origin/<default>
# commit the mission file (or a first change) and push it
# Interactive (default): run from the Claude session that will develop; it becomes the enrolled developer
python $ar enroll  --project <name> --worktree <worktree> --plan single --mission <MISSION.md> --mode foreground
python $ar status  --enrollment <id>      # foreground_session.problems must be [] (model, effort, permission mode)
# ... develop in the conversation, commit, push, verify, then:
python $ar review  --enrollment <id> --report <report.json>   # one Codex review; prints the accepted review
python $ar finalize --enrollment <id>     # after ready_for_owner_review: archive and owner handoff
# Unattended, only on the owner's explicit request:
python $ar enroll  --project <name> --worktree <worktree> --plan single --mission <MISSION.md> --mode headless
python $ar run     --enrollment <id>      # develop → verify → review → correct → … → owner handoff
python $ar list                          # every enrollment on this machine (read-only)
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

### Foreground development (the default for interactive work)

In foreground mode the owner's main interactive Claude session (Opus, high
effort) is the developer. It investigates, edits, tests and corrects in the
conversation the owner is reading; the controller still owns publication,
review rounds, gate receipts, archives and the handoff. Ordinary review
iterations need no owner relay.

**The cycle, as the session runs it:**

1. Enroll from the developing session with `--mode foreground` (the enrollment
   binds to `CLAUDE_CODE_SESSION_ID`). Enrollment first verifies the session's
   CLI-recorded transcript (next paragraph) and refuses, creating nothing, if
   it does not match the owner policy. `status` shows the same check as
   `foreground_session`.
2. Develop in the worktree: commit, push through the project's push route
   (its own repository wrapper where the project config sets `push_command`,
   for example the Kingmaker Gunslinger and Buff Planner wrappers; otherwise
   the guarded helper `push --enrollment <id>`), then run
   `verify --enrollment <id> --gate <id>` for every required gate. The review
   result's `next` names the route that applies.
3. Write the developer report (schema `agent-review.developer.v1`, or
   `agent-review.developer.v2` for a policy-2 enrollment (see "Readiness
   before formal review"), with a
   disposition for every pending finding) to a file and run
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

**Session verification (models, effort, permissions).** A foreground session
runs under the owner's own Claude Code settings and interactive approvals. The
enrollment's hash-pinned headless permission profile is **not** applied to it.
What the controller verifies instead, from the session's CLI-recorded
transcript, at enrollment, at every `review --report` and in `status`:
every main-thread turn's model matches `allowed_model_pattern` (Opus), every
turn's effort is the policy effort (`high`), and the recorded permission mode
is present and is not `bypassPermissions`. A mismatch refuses enrollment
(nothing created) or stops a review `BLOCKED` before any reviewer launch. The
guarded `push` and `verify` helpers enforce their own rules whatever the
session's settings are, and the developer provenance in each review request
names the recorded models, effort and permission modes.

Limits of this check: it reads what the CLI recorded. Every logical main-thread
turn (records sharing a message id; CLI-generated `<synthetic>` messages are
not model turns) must carry both a model and an effort, and every recorded
permission mode must be one of `default`, `acceptEdits`, `plan`, `auto` or
`dontAsk`; an empty or unknown mode, a turn without either observation, or
`bypassPermissions` is refused. A permission mode says how the CLI asks for
approval; it does not show which allowances or denials the owner configured in
their settings, which remain the owner's responsibility.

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
2. **Claude develops (controller).** Claude Opus/high develops on the draft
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
   coordinated correction approach, the scope boundaries and the evidence the
   next review needs. The structured findings stay the authoritative record.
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
| Permissions, models, required gates, budgets or project policy must change | Use the existing explicit operation under the owner's actual authorization (`resume --max-rounds`, re-enrollment, between-run `activate`). Neither guidance nor an amendment applies these changes. |
| An instruction arrives while an agent is working | Save it as pending, `stop`, wait until `status` shows the run stopped (not `ACTIVE`, `developer_running` false, `lock_holder` null), then apply it (`--amend-mission` for a task change, `--guidance` for an approach change in `develop`). Foreground: wait for the running `review`/`finalize`/`verify` command to return (its locks refuse the amendment meanwhile), then apply it. There is no live injection into a running agent. |
| The background run exits | Inspect its result. At `AWAITING_OWNER_REVIEW`, verify with `status --remote` and notify the owner here (item 6 above); otherwise report the exact stop and the next decision. |
| A budget is exhausted, or the same approach has repeatedly failed | Legacy enrollments: report the concrete blocker, the actual counters, and the specific owner decision that can advance the run (below). No automatic resume or cap increase. Policy 2: counts do not stop the work; a repeated failure requires the developer's diagnosis (no owner stop), and only an exhausted work envelope or an owner-chosen hard limit needs an owner decision (`resume --extend-hours H`, alone or with `--guidance`, or `resume --max-rounds N` for a hard limit). |

**No-progress stop versus exhausted budget.** These are different stops, but
they can coincide, so always check the counters in `status`:
`rounds_completed[<checkpoint>]` against `round_limit`, and
`developer_invocations` against the enrollment's limit (`limits.max_developer_invocations`
in its `state.json`; default 30). The stop reason names whichever cap was hit.

- A no-progress stop (`status_reason` starts with `no progress`) means the
  same blocking findings stayed open. The no-progress check runs before the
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
  selection.
- **Legacy enrollments only:** guidance is refused while a budget is
  exhausted and never accompanies a budget change. If both are needed, the
  owner extends the budget first and accepts that the run continues under the
  current approach; the supervisor then requests `stop`, waits for the
  stopped state and resumes with `--guidance`.
- **Policy-2 enrollments (the shipped default):** a stopped child that needs a
  new approach and more time gets both in one command, `resume --reason ...
  --guidance FILE --extend-hours H [--max-rounds N]`, validated together
  before anything changes and saved together, so the old approach is never
  launched in between (see "Atomic approach and budget change" below).
  `--max-rounds N` changes the enrollment's own hard limit; the sprint-wide
  limit is changed only with `sprint set-hard-limit --sprint <id> --rounds N
  --reason ...`. A stop names the scope whose limit was reached.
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

- **Supported state (headless only; the budget rules below are the legacy
  ones, see the policy-2 combined command above).** `--guidance` is accepted
  only for a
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

## Sprints, child PRs and the work envelope (policy 2)

A sprint can contain several PRs. Policy 2 gives the controller an explicit
**parent sprint** whose requirements are divided into **child PR chunks**,
and one **work envelope** of active time shared by every child. Each child is
an ordinary enrollment (one PR, one branch) that is reviewed against its own
complete contract; the parent tracks overall completion. New enrollments use
policy 2 by default: a shipped project's `work_envelope_hours` gives an
ordinary `enroll` an implicit one-chunk sprint (see "Defaults" below).
Enrollments made before policy 2, and any enrolled with `--legacy-limits`,
keep the legacy limits exactly as described elsewhere in this guide. A
default enrollment of a branch that already has policy-2 history (even a
cancelled one) is refused with the existing sprint named: continue it with
`--sprint <id> --chunk <chunk>` (a standalone mission's chunk `main` carries
its open findings), or pass `--allowance-hours` to choose a separate new
envelope explicitly.

```powershell
python $ar sprint create --project <name> --plan <sprint-plan.json> --mission <PARENT.md> --allowance-hours 24 [--hard-max-rounds N] [--monetary-ceiling-usd X] [--id <sprint-id>]
python $ar enroll --project <name> --worktree <wt-A> --sprint <sprint-id> --chunk A --mode foreground
python $ar sprint status --sprint <sprint-id>      # read-only parent progress
# ... when A is ready for owner review, continue with B (no owner checkpoint needed):
git -C <repo> worktree add -b claude/<feature-b> <wt-B> origin/claude/<feature-a>
# commit B's first change (or its child mission) in <wt-B> and push the new branch, then:
python $ar enroll --project <name> --worktree <wt-B> --sprint <sprint-id> --chunk B --mode foreground
# a standalone mission under policy 2 (an implicit one-chunk sprint; the plan stays as given):
python $ar enroll --project <name> --worktree <wt> --plan single --mission <MISSION.md> --allowance-hours 8 --mode foreground
# replacing a cancelled standalone enrollment keeps its sprint, frozen mission, plan and envelope:
python $ar enroll --project <name> --worktree <wt> --sprint <its implicit sprint id> --chunk main --mode foreground
```

**Sprint plan** (`agent-review.sprint-plan.v1`, JSON): `title`;
`requirements` (`id`, `text`, `required`); `chunks` in order, each with `id`,
`title`, `purpose`, `criteria` (`id`, `text`, `required`, `satisfies`: a list
of `{"requirement", "portion"}`, optional `allow_not_applicable` and
`resolves_findings`), optional `depends_on` (earlier chunk IDs),
`verification`, `limitations` and `required_gates`; optional `unresolved`
(`requirement`, `reason`). Identifiers are strings. A plan is refused unless
every required requirement is satisfied by a required criterion of some chunk
or is listed as unresolved, and a requirement satisfied in more than one chunk
must state each chunk's `portion`. Decomposition never makes required work
optional. A requirement allocated to more than one chunk (by any criterion,
required or optional) needs each portion stated, and every named portion of a
required requirement needs a required criterion (an optional criterion only
supplements a portion that is already covered) unless the requirement is
listed as unresolved. The sprint records the project it was created under
(identity, default target, required gates, the definition of every declared
gate and its cost class, `monetary_cost`); a child enrolled under another
project configuration with different settings is refused, `activate
--refresh-project` cannot change them for an enrolled child, a gate runs only
under the definition and cost class the sprint bound, and a chunk can only
require gates the sprint's project declares.

**Child contract.** `enroll --sprint --chunk` derives the child's contract
from the sprint and freezes it, content-addressed, under
`<agent home>/sprints/<id>/contracts/`: purpose, complete criteria with the
requirement portions they satisfy, target and dependency identity,
verification, established limitations and the remaining sprint obligations
assigned to other chunks (each other chunk's purpose and criteria with the
portions they satisfy), and names the parent mission's snapshot path and
digest (`status --instructions` prints them as `parent_mission`). It becomes
the enrollment's mission; the plan is one
final checkpoint whose exit conditions are exactly the chunk's criteria; its
digest is part of every review request's contract; the parent mission is
given to the reviewer as `.agent-review-inputs/parent-mission.md` (context,
not acceptance). A child reaches `ready_for_owner_review` against its own
contract; later chunks need not exist yet. Enrollment reserves the chunk under
the sprint lock before any PR is created or found; a competing enrollment, a
concurrent replan, or a branch or PR already belonging to another live child
is refused, and so is any enrollment once the envelope is exhausted. A refused
enrollment releases its reservation and removes any claim it wrote, restoring
the valid claim it overwrote (for example a completed handoff's) byte for
byte. Until the claims and the binding are complete the enrollment's state is
`ENROLLING` (the `enroll` command prints the resulting status and reason and
exits non-zero when enrollment completed `BLOCKED`): an enrolling process that
died, before or after the sprint
binding was written, leaves an abandoned enrollment (not live) that a later
`enroll` of the branch replaces normally (its draft PR is named in the
abandoned state and reused with `--pr`). Development is handed to the child
only inside the envelope, checked when enrollment completes: a child whose
envelope ran out meanwhile is enrolled `BLOCKED`.

**Stacked children.** A chunk with `depends_on` targets the dependency's
enrolled branch (the last listed dependency; earlier ones must be contained
in it), must already contain that dependency's head when it enrolls, and
records the dependency's enrollment and head in the contract. Review compares
against that base and sees the resulting tree. Every report admission and
every readiness check verifies that the candidate contains the dependency's
*current* head and that the dependency enrollment was not replaced (an
unchanged head is checked too). If the dependency advances (for example a
correction to A after B's approval), B's report is returned and any readiness
is invalidated (`dependency changed: ...`): merge the dependency forward,
re-run the gates and submit again. If the dependency was replaced
(`dependency replaced: ...`), re-enroll the child on the current dependency.
No owner merge is needed between children.

**Replanning** (`sprint replan --plan FILE --reason ...`) records a new plan
revision (the full plan of every revision stays in the record). It is refused,
changing nothing, when it would drop, reword or make optional a parent
requirement, leave a previously required *portion* of a requirement without
required work (move it to another chunk under the same portion, or list the
requirement as unresolved; the sprint keeps a registry of every required
portion, so clearing an unresolved requirement later needs all of them
assigned again), change the contract of a chunk whose enrollment
is live (cancel that enrollment first), or leave any open finding of a
cancelled (replaced) child, whatever its category, without a required
criterion that carries it (`resolves_findings`:
`<chunk>/<enrollment>:<finding>`). A replaced chunk is re-enrolled only after
its open findings are carried; the new contract shows each carried finding's
category, priority, blocking state, expected and actual behavior, requested
correction and acceptance links. A cancelled standalone enrollment is
replaced with `--sprint <implicit sprint> --chunk main`: the same frozen
mission, plan and envelope, with its open findings copied into the new
enrollment as pending findings named `X<n>-<id>` (each must be disposed of and
assessed again). `--allowance-hours` always starts a new, separate envelope.

**Counts are diagnostic.** Under policy 2 the review-round count, finding age
and the developer-invocation count never stop ordinary development or review
while the envelope remains: there is no per-checkpoint round cap, no
"open for N reviews" no-progress stop and no invocation budget. `status`
reports `policy.convergence_inspection_due` once the review count reaches the
diagnostic threshold (8 by default). Watchdogs and bounded retries are
unchanged: reviewer attempts per round, publication attempts, the developer's
soft deadline and grace period, gate timeouts. An owner can still choose a
**hard** review-round limit at two scopes: a sprint limit (`sprint create
--hard-max-rounds N`, raised with `sprint set-hard-limit --rounds N --reason
...`) counts the completed reviews of every child, replaced children
included. Each review round is reserved in the sprint's own round records
under its lock before the request exists, and the reservation consumes
capacity from that moment until its own enrollment settles it (accepted, or
released when the request is superseded, withdrawn or cancelled, or was never
saved after an interruption; the owning enrollment settles its own
reservations before any count check, and a decision taken before a
settlement (an owner amendment retiring a request) projects the enrollment's
own rows from its in-memory state, writing nothing to the sprint until the
child's change is committed and settling from that committed outcome (a
failed settlement is repeated by the next one); a child whose state records
it cancelled holds no capacity for
its unaccepted requests even if its settlement was interrupted, while its
accepted reviews stay charged); no
sibling ever infers from another child's unsaved state that a reservation is
free, so two children cannot spend the same last
round and a lost child's recorded rounds still count. The request holding a
reservation may finish (a failed attempt is resumed within the existing
attempt rules without an extension). An enrollment limit (`enroll
--max-rounds N`, raised with `resume --max-rounds N`, recorded in
`policy.hard_limit_history` and in the sprint's binding of the enrollment)
counts that enrollment's completed reviews across all its checkpoints. A
change is saved first as a durable intent in the enrollment, then written to
the sprint's binding, then completed; the pending value governs from the
moment it is saved, and an interrupted change is completed by the next
`resume`, `review` or developer dispatch (one grant, both copies equal). Zero or negative values are
refused, and a recovered intent is refused on load unless it only raises the
review-round limit above the reviews already spent. The stop reason names the scope with its counts and the one
extension that applies to it (`sprint set-hard-limit --sprint <id> --rounds
N --reason ...` for the sprint limit, `resume --max-rounds N` for the
enrollment's); when some counted rounds are other requests' live reservations
the stop also says that waiting for one to be released and retrying needs no
limit change, and rows of children whose state cannot be read are reported
as uncertain, never as releasable; a published request counts its own
reserved round once. Each stop formats the one decision it observed. The legacy
stop for "the same blocking findings on an unchanged candidate" does not apply
to policy 2: an identical failing resubmission is refused before dispatch
instead (below), and the same source with new evidence is a legitimate review.

**Time semantics.** The envelope is *active elapsed time*: the sum of the
sprint's active spans, the current one charged up to now. Every interval
without a recorded idle pause is charged, including waiting for models,
builds and tests, failed attempts, and a crash or other unobserved gap;
parallel work counts once (wall time). Only an **explicit idle pause**
excludes time: `sprint pause --sprint <id> --reason ...` is refused while any
mission operation is running (a stalled build is not idle), and `sprint
resume-work` ends it. Any dispatch while paused reopens active time first, and
a headless `run` that returns records an idle pause itself when nothing else
is running, unless a foreground child of the sprint is active. Enrolling a
child and any `resume` that hands work back reopen active time. Every
headless developer invocation, reviewer attempt and gate run is recorded in
the sprint ledger under the sprint's lock before it is dispatched, bound to
the process it starts (the Claude, Codex or gate process, not only the
launcher), and closed afterwards; an operation is reconciled as interrupted
only when its work verifiably stopped: every recorded process is gone and the
started process was recorded or its launch token (the developer's session
id, the reviewer's snapshot path) matches no running process. Anything else
stays open (its time charged, never twice) and is marked `uncertain` once its
launcher is gone. A started process is captured in-process at once and
attached to the ledger off the supervision path; an operation that unwinds
while its process still runs, or whose launch cannot be shown absent, stays
open (charged) with the outcome, cost and usage its launcher reported, which
the later reconciliation keeps. A gate's declaration (argv, timeout) is
validated before any operation is recorded, and a failure before process
creation closes its operation. Gate output is captured by readers that never
wait on the progress display or the ledger, so a blocked terminal or a busy
ledger never delays a gate's deadline or its evidence. The
owner closes an uncertain operation after inspection with `sprint
reconcile-operation --sprint <id> --id N --reason ...`, which is refused
while a recorded process runs or its launch token matches a running process.
An idle pause is also refused while a live child's runtime lock (a protected
restoration) exists or its developer reported a restoration as pending; a
policy-2 child with a pending restoration cannot be cancelled until the
restoration is completed and recorded: `resume --restoration-complete --reason
...` records it (refused while a runtime lock file exists; it dispatches
nothing and works at exhaustion, where development itself stays refused). An
exhausted `resume` still sends already-queued notices, such as a stop notice
an outage delayed, and changes nothing else. An operation recorded on another host stays open. The
reviewer's, the headless developer's and a gate's dispatch is authorized
again after their preparation, immediately before the process is created:
the reviewer's first rechecks a stacked child's dependency (which can wait on
the remote) and then the envelope. A dependency that advanced after the
request was saved withdraws the request (on the PR too), releases its
reserved round and returns the child to development to merge forward, verify
and report again; no owner action is needed. Opening a new
child, a new session, a restart, `resume`, cancellation or re-enrollment never
replenishes the envelope; only an owner grant (`sprint extend --hours H
--reason ...`, or `resume --extend-hours`) does. Every policy-2 enrollment of
a branch is recorded in a host-wide branch history (its own folder under the
host directory, never in the enrollment-claim namespace, so `list` and claim
readers never see it; independent of the agent home). The history is written
before the enrollment becomes usable (a failure leaves no enrollment and the
history as it was) and again before cancellation releases the last claims; a
default (configured `work_envelope_hours`) enrollment of a branch with
history is refused and names the sprint to continue, and a recorded sprint
whose record cannot be read refuses it too.

**Exhaustion.** When the envelope is used up, no developer invocation,
reviewer attempt or gate run is dispatched (the run stops `BLOCKED` with
`work envelope exhausted`) and `resume` of development or review is refused
with nothing changed. Every handoff of development checks the envelope: an
accepted review that requires changes or passes an intermediate checkpoint
stays accepted, and the enrollment stops `BLOCKED` instead of continuing. A
foreground amendment or a reopened handoff at that point is recorded but
stops `BLOCKED`, never `ACTIVE`. Candidate, findings,
evidence and usage are preserved (`status` shows `policy.current_candidate`
with its passing gates and receipts); finalizing a child whose review already
passed, or publishing an already validated review, stays possible through
`resume`, which routes this administrative recovery before reopening any active
time and makes no model call. Success
is never reported because time ran out.

**Metering.** Recorded costs are summed only where an operation reported one
(the headless Claude list-price estimate); everything else is reported as
unavailable, never as zero; operations that recorded token usage are counted
separately. A time-only envelope proceeds without cost data. With
`--monetary-ceiling-usd`, no model call (developer invocation or reviewer
attempt) is dispatched, because its spend cannot be bounded before it runs,
and a gate runs only when the reviewed project config declares
`"monetary_cost": "none"` for it (a gate such as `live-smoke` or
`permissions` launches paid models); those run until recorded costs reach the
ceiling. Reported developer token figures (`model_usage`, per model) and
reviewer usage (flat counters) are kept with their operations and their token
counters summed under `cost.token_figures_recorded` (cost stays separate).

**Owner boundary.** `sprint create`, `extend`, `set-hard-limit`, `replan`,
`pause`, `resume-work` and `reconcile-operation` are owner or supervisor
operations (`resume-work` is refused once the envelope is exhausted): the headless
developer's permission base denies every `sprint` subcommand, and the
controller refuses them from a developer's helper environment whatever a
project's allowlist says.

### Readiness before formal review (policy 2 report `agent-review.developer.v2`)

Before Claude requests a formal review it should believe the PR is a finished
chunk; Codex then assesses that claim independently. A policy-2 enrollment
requires the developer report schema `agent-review.developer.v2`
(`developer-report.v2.schema.json`; legacy enrollments keep v1). It adds:

- `submission`: `formal` (a finished candidate) or `consultation` (a labeled
  design question, asked in `summary`: it may disclose failing required
  validation or missing gates it asks about; candidate identity, restoration
  and authority checks still apply; the reviewer is told so and may answer with
  non-blocking findings; any passing decision is rejected as invalid; the PR's
  review request shows the label).
- `contract_sha256`: the enrolled contract's digest (a stale or foreign
  contract is refused).
- `coverage`: one entry per criterion of the active checkpoint (a sprint
  chunk's criteria; otherwise one per exit condition, `<checkpoint>.<n>`), with
  `disposition` `met` (`implementation_refs` of the form `path:`/`commit:` and
  `evidence_refs` of the form `gate:<id>` with a passing controller receipt
  for the candidate, `path:` or `commit:`), `not_applicable` (only where the
  contract allows it, with a justifying `note`), `authorized_limitation`
  (evidence of what was verified instead, a `note`, and an `authorization`:
  a `contract-limitation:<n>` whose owner-agreed sprint-plan entry is
  `{"text", "criteria"}` listing the criterion, or `amendment:<revision>` where
  that owner amendment (`resume --amend-mission`) holds the whole line
  `LIMITATION GRANT <criterion>: <what is verified instead>`; a later owner
  amendment line `LIMITATION WITHDRAW <criterion>` withdraws any limitation of
  the criterion and `CONTRACT LIMITATION WITHDRAW <n>` withdraws contract
  limitation n; a withdrawn contract exception stays withdrawn, and a later
  grant authorizes only itself (`amendment:<revision>`), so only the
  effective amended contract authorizes and the developer prompt lists exactly
  those authorities; other amendment text never excuses a criterion), or
  `unmet` (never for a required criterion in a formal submission). Reference
  forms are exact: `gate:<id>` names a passing controller-run receipt of a gate
  the project declares; `path:` names a file (blob) in the candidate by its
  repository-relative path (absolute, drive-qualified, backslashed or `..`
  paths are refused; `./a` and `a` are the same file), optionally `#L<n>` or
  `#L<n>-L<m>` within its exact LF-separated lines (an empty fragment is
  refused); `commit:` is a full 40-character commit in the candidate's
  history; every supplied reference must resolve, whatever the disposition,
  and its form (including the declared gate name and the path form) is checked
  even when the report's candidate is stale. A reference that fails validation
  is never resolved further (it reaches no Git command). Execution evidence is a
  controller-run gate receipt, which the reviewer receives with its log; local
  files outside the candidate are not accepted as evidence (a `file:`
  citation in the free-text `evidence_refs` is published by name only). A
  criterion marked `"evidence": "execution"` in the sprint plan needs a passing
  `gate:` receipt for the candidate.
- Repair records on every `fixed` disposition: `failure`, `correction`,
  `verification` and resolvable `verification_refs`.
- `diagnosis` (M4) and `convergence`, when the controller asks for them
  (below).

`review --report` (and the headless loop) refuses a report with every
structural problem listed at once **before any reviewer is launched**: missing
or duplicate coverage, unknown criteria, references that do not resolve for
the candidate, required behavior presented as complete while marked unmet,
failing or missing required gates, a stale contract or candidate, missing
repair records or a missing diagnosis. Contract, coverage and repair
structure are checked even when the candidate or checkpoint named in the
report is stale, so those problems are reported in the same refusal. The
same conditions are checked again immediately before every reviewer launch
for the report (a new request, a resumed or reused request, and each retry):
a report that no longer qualifies (gate evidence altered, dependency
advanced, the branch moved past the candidate, schema no longer applicable)
is returned to development with the reasons, its request is withdrawn on the
PR, and nothing is launched; an intact validated result is still published
without a new review. After the reviewer's inputs are prepared, what was
actually delivered decides: the shared selection (each gate's latest intact
receipts, passing or failing) is copied into the reviewer's inputs, each copy
is verified (the receipt still names this candidate, gate, argument list and
log, and the log matches its digest; any other pair is removed), and the
round's record is built from those copies. Every gate the report cites, and
for a formal submission every required gate, must have all of its latest
argument-list receipts passing and delivered; the pushed branch must still be
the candidate before every attempt (a request found superseded by a moved
candidate, also after a reload, is withdrawn on the PR); and the duplicate
check below runs on the delivered evidence immediately before the launch. No
report-retry counter is involved:
the developer corrects the report and submits again. The controller checks
completeness, identity and that references exist and are current; it cannot
prove that prose is true, and a mapping is not proof of correctness. The
reviewer verifies the claims.

**Repeated unsuccessful repairs.** A correction attempt is a `fixed`
disposition answered with `fix_rejected` or `still_open` by the review that
assessed that report (each accepted assessment records the disposition it
answered; history written before that member existed takes it from the report
that accepted round reviewed, else the latest earlier disposition, whatever
requests were superseded in between); the round that discovered a finding is
not one. Under policy 2 the finding's disposition
history is recorded once, when the review assessing it is accepted, so a
replayed or interrupted submission never duplicates it, and a cancelled
standalone enrollment's replacement carries each open finding's assessments
(with the disposition each answered), dispositions and diagnoses with it,
and the candidate they were last reviewed on, so the replacement's first
correction can cite the files it changed. After two rejected corrections of the same finding (the project's
`policy_diagnostics.repair_trigger`, recorded per enrollment under
`policy.diagnostics`), its
next correction must carry a `diagnosis`: the remaining failure (shown through
the production path or a faithful fixture), why the previous correction and
its verification were insufficient, the property to preserve, the changed
approach with its neighboring cases, and `evidence_refs` produced by that
approach: at least one must be a new output of the recovery (a passing gate
receipt for the candidate that no reviewer has received, by receipt identity,
and that was stamped after the last accepted review (recorded with
microseconds, so an execution later in the same second counts), so a
restored older log is not a new execution; an accepted round recorded before delivered evidence
was recorded counts every receipt of its candidate stamped by its acceptance
as assessed; or a file this correction changed since the last reviewed
candidate, compared by its canonical repository path); observations already
assessed may only
support it. A diagnosis supplied before it is due is checked for complete,
distinct fields, resolvable references and reuse of a diagnosis a review
already assessed; the new-recovery-output requirement applies only to a due
diagnosis. A standalone replacement whose predecessor completed no review
keeps the reviewed candidate it inherited. A diagnosis is required only for a
`fixed` disposition of a due finding (a rebuttal needs none) and the
convergence assessment only in a formal submission; the reviewer is told
exactly what admission required of the report it reviews. Blank fields, the same text in several fields, missing evidence or a
diagnosis identical to one a review already assessed for that finding are
refused (a diagnosis counts as used only once a review assessed it, so
resubmitting an unreviewed report is not a copy). Ordinary
development stays authorized throughout; the finding keeps its ID and full
history, and fixing other findings never closes it. `status` lists
`policy.diagnosis_due`. Once a checkpoint's review count reaches
`policy.diagnostics.convergence_rounds` (8; project key
`policy_diagnostics.convergence_rounds`), each formal report must also carry
a `convergence` assessment (verified fixes, remaining failures, regressions,
failed approaches and what changes now) that is not a word-for-word repeat.
If credible recovery cannot resolve an engineering blocker, the developer
reports that blocker (`blocked`) with the preserved state rather than asking
for more rounds.

**Identical resubmission.** A report whose submission matches one an earlier
review of this checkpoint already reviewed without passing (same source tree,
so an empty commit does not count; same contract and owner instructions; the
same delivered evidence, meaning the gate receipts the reviewer receives
(each gate's latest intact receipts for the candidate, passing or failing,
with their outcome, and with only run metadata normalized: a timestamp that
recognisably prefixes a log line (bracketed, or followed by a log level such
as `INFO`), a line that only stamps the run (`at`,
`started`, `finished at`, `time:` and similar labels before a timestamp), and
the unittest runner's elapsed time; a timestamp alone on its line, or after
any other label, stays part of the observation; so a timestamp-only rerun compares equal while a changed
measurement, a timestamp-valued result such as an expiry time, or the same
output with another outcome does not) and what the cited evidence paths and
commits observe (resolved: the canonical path, the cited line range and its
bytes, a commit's patch; a whole file equals its full range, the same text on
other lines is other evidence, an empty commit observes nothing, and
implementation references only name the source and do not count); the same
finding dispositions; for a consultation, the same question) is refused
before dispatch, at admission and again on the delivered evidence
immediately before the reviewer launch. Rewording prose is not new evidence. The
same source with new evidence (a gate run that observes something different,
or an evidence file answering an evidence gap) is reviewed normally. A
cosmetic source edit changes the tree and passes this mechanical check; the
reviewer judges its substance.

**Public record.** Each review request shows the submission kind and the
criterion coverage table; each disposition comment shows the repair record
(failure, correction, verification), any diagnosis and the convergence
assessment. Both are sanitized like every published body and archived as
before; a local file named in a citation appears only by its name.

**Roles.** Claude owns the design, implementation, self-verification,
assessment of affected behavior and each coherent repair batch, and may rebut
a finding with evidence (only the reviewer accepts a rebuttal). Codex owns the
independent assessment of the complete child: for each blocking issue the
violated requirement, the triggering behavior, its consequence, the supporting
evidence and what would establish a correction; any implementation approach
it suggests is advisory. First reviews stay thorough and consolidated;
correction rounds examine earlier findings, changed code and directly
affected consumers, and a concrete defect discovered late is still
reportable. For a sprint child the reviewer is told that the child contract
governs and the parent mission is context.

**Status.** `status --enrollment <id>` adds `policy` (version, sprint, chunk,
contract digest, hard limits with the rounds spent at each scope, the current
candidate with its passing gates and receipts, diagnostics, the report schema,
`diagnosis_due`, `convergence_note_due` and the envelope: allowance, used,
remaining, paused, open operations, observed median durations, cost).
`sprint status` is generated from the sprint record and each child's state
(read-only and local: it never contacts the remote or fetches; dependency
currency there compares recorded heads, and evidence missing locally is
reported as unknown, not as a change): every requirement's portions and
state, each chunk's child state
(`planned`, `enrolling`, `in_progress`, `stopped`, `dependency_changed`,
`dependency_unknown`, `verdict_pending_publication`, `approved_pending_finalization`
(administrative recovery of any child is recommended before a grant),
`ready_for_owner_review`; a dependency is compared at its latest confirmed
branch head (recorded at each admitted pushed report, approval and archive
push, and kept when an approval or report is retired; another recorded head
replaces it only when it descends from it), the dependency identities from the sprint's binding,
and missing local evidence or an unreadable dependency state keeps the child
from counting as ready; the next action recommends `resume` to publish a
validated verdict and an owner decision once the sprint's hard limit is
spent), replaced enrollments,
carried and still uncarried findings (for a standalone mission, each finding's
lineage across replacement enrollments), remaining obligations, the
envelope and the next action that is permitted now (for example a replan that
must carry findings before a replacement enrolls, re-enrolling a cancelled
standalone mission, the owner decision a stopped child or an unresolved
requirement needs). Work is authorized only while the enrollment's policy
record matches the sprint's binding of it (chunk, contract digest, dependency
identities, hard limits); a damaged copy of either authorizes nothing, checked
before dispatch, before a preserved result is published and at finalization. A child ready for
owner review is not a complete sprint: `sprint_complete` stays false until
every child is ready and the combined resulting state is verified.

**Combined verification.** `sprint verify-combined --sprint <id>` (once every
chunk has an approved review) checks the resulting sprint state. Its
requirements are derived first, locally: every child must still match its
sprint binding, its required gates must be exactly the set the sprint binds
for it (the project binding's required gates plus the chunk's own gates in the
plan revision it was enrolled under; a child's saved list cannot drop one),
each required gate must match the definition the sprint bound
(its cost class is the bound one; a child cannot substitute a command, an
argument outside the bound argument policy or a cheaper cost class), and each
gate's qualifying argument vectors come from the child's own receipt rules
(`gate_status`: latest run per argument list, damage and pending runs failing
it, carried receipts revalidated); lost or unqualified evidence refuses the
run with nothing launched, and there is no implicit fallback to the base
command. Extra arguments run literally, exactly as the child qualified them;
an argument naming the child's own worktree (or the `{repo_root}` text) has no
faithful meaning in another tree, so certification is refused rather than
rewritten. One run credited to several children uses the shortest of their
declared deadlines. The attempt is then numbered, recorded with its disposable worktree,
admitted and charged before any fetch or remote check (a paused sprint is
reopened); that operation stays open, charged, through the gates, the final
freshness checks and settlement, so the sprint cannot be paused as idle while
the command runs. It establishes that every approval is current: the verifying
clone's origin must be an approved remote of the enrolled repository (checked
before any fetch), each
child branch still at its reviewed head or a controller archive successor of
it, its dependencies reconciled, and a finalized child's PR still an open
draft whose head is its handoff, enrolled repository, branch and base (a
retargeted PR is not current) and no requested reviewers; a refusal is recorded
as the current (failing) result, naming each affected child, so an earlier
completion is withdrawn and kept as history. Status lists such a child as
`approval_not_current` (not ready) with a reconciliation action until its
approval changes.
When one approved
head contains all the others (a stacked chain) that head is used, otherwise
the approved heads are merged, in plan order, onto the first chunk's target in
a disposable detached worktree (a conflict fails it). Each distinct required
gate invocation the children qualified with (each exact argument vector has
its own result and log identity, even when two render alike) runs there with
the ordinary gate safeguards: the tree must be clean at the combined commit
before each launch, including the first, admission against the envelope
immediately before each launch (a cost-free gate under the sprint binding
needs only time), a charged operation bound to the started process, heartbeats
in `<sprint>/combined/live.log` with the same timing fields as an ordinary
gate (silence, abnormal duration against the observed median, envelope state
and time to the deadline), the children's runtime locks honoured at the
deadline and through an interruption (while a descendant still restores, the
operation stays open and charged, operation reconciliation waits for the
recorded lock, and the worktree is kept; a gate whose launcher exits while a
descendant still restores is outstanding, never a pass, and nothing after it
runs; a later attempt removes retained worktrees once no lock exists), and a
commit and
cleanliness check after each run (a gate that changes the tree fails, and
nothing after it qualifies). Preparation (worktree and merge) is a charged operation too. The
result records the heads, the requirements it covers (each child's contract
digest, required gates and invocations), method, commit, and each
invocation's exit code and log digest; completed partial evidence is kept
when the envelope stops the run. The worktree is removed only once no started
process is alive; no child enrollment changes. `sprint_complete` becomes true
only when every child is ready for owner review (with dependency evidence
established), nothing is unresolved and the recorded combined result still
certifies the current state: it is the result of the latest attempt (a newer
attempt that is running, or that ended without publishing, for example a
killed controller, withdraws completion), with the same approved heads,
contracts, required gates and exact invocation records (definition,
arguments, cost class, covered children and deadlines), a combined commit that
contains every approved head, and for each invocation a result recording that
invocation as executed on that commit, exit code 0, an unchanged tree and an
intact log. An earlier attempt that finishes later is kept as history only,
and the command's output names its own attempt (`this_attempt`, and
`this_invocation` saying whether it is the current result; a superseded pass
exits non-zero) separately from the current status. `sprint status` shows a stale
or damaged result with the reason, recommends `verify-combined` only when the
envelope would admit it, and states that it reports the last verified result
(child branch currency is certified by `verify-combined`, not by the local
status).

### Readiness dimensions, early prerequisites and generated status

**Early handoff prerequisites.** `enroll` exercises the GitHub operations the
owner handoff depends on, each independently: the target's required-check
inventory (branch protection and rulesets) and the check listing of the
target's current commit. It records the result under
`state.prerequisites.handoff` with each operation's outcome and prints it
(`prerequisites`, `prerequisite_problems`). The capability is `verified` only
when both operations returned a meaningful answer; a missing commit identity,
a 403, an empty or malformed protection answer, a null rules answer, or a
rule without a readable type is
`unavailable` (with `permanent` when every failure is permanent), never "no
required checks"; GitHub's explicit answer that nothing is required is a
verified absence. Development and review may proceed, but finalization will
not pass until the capability works; `check-project` remains the onboarding
check. `finalize` rechecks the inventory fresh under the same rules. No
alternative to a required check inventory is supported; a failing endpoint is
never treated as success.

**Bounded external recovery.** At enrollment and during finalization the
inventory and check listings follow one policy from the project's limits:
transient failures (5xx, timeouts, connection errors) and explicit throttling
(429, or a 403 reporting a rate limit) are retried up to
`limits.external_attempts` (3) with `limits.retry_backoff_seconds`; any other
client answer (401, 403, 404, 422) is reported at once as a precise blocker
naming the failed operation. Retries are never counted as reviews, and
reviewer attempts keep their own bound (`max_review_attempts_per_round`).

**Separate readiness.** `status` reports `readiness` with three dimensions.
`implementation_review` shows the state that applies now to the active
checkpoint, candidate and owner instruction revisions: `approved`,
`in_review`, `changes_required` (only for a verdict made under the instruction
revisions in force), `fresh_review_required` (an accepted result was
invalidated, an instruction changed after a verdict, or the checkpoint
advanced past an intermediate pass) or `not_reviewed`, with round, candidate, contract digest,
instruction revisions and pending findings; an earlier decision that no longer
applies is shown separately as `history`. `verification` always lists the
required gates, for the identified candidate (reviewed, reported, under review,
or the worktree HEAD before any report; `pending` when none), the scope and
limits of each recorded validation (passing ones too) and recorded limitations
only when the report was made for that candidate, checkpoint and instruction
revisions (an earlier report's validation appears as `historical_validation`
naming its own candidate),
and the hosted-check outcomes recorded at finalization with the candidate they
apply to. `finalization` is `not_due`, `pending`, `blocked` with its reason,
or `done`, plus the handoff capability. An administrative failure after an
accepted `ready_for_owner_review` (for example a 403 or outage on the check
inventory), whether at the first check, after the handoff receipt is posted,
after the PR description is edited, or when `resume` rechecks a completed
handoff (the same material/administrative classification everywhere: a
requested human reviewer, a pending required hosted check or a runtime lock
is administrative), leaves the approval in place: the hold is saved first,
together with its public corrections (a premature receipt's retirement and the
PR index), which are then delivered; if GitHub fails meanwhile the hold stays
recorded and the next `resume` replays the corrections before anything else; finalization shows `blocked`, and after access is restored an
ordinary `resume` finalizes the unchanged candidate without another code
review. A changed source, dependency, contract or owner instruction still
invalidates the affected readiness.

**Generated current status.** `status --enrollment <id> --handoff` prints the
owner-facing current status as Markdown generated from persisted state:
run state, implementation/review (with history), pending findings,
verification with its candidate and scope, finalization, review counts and,
under policy 2, the work envelope and the sprint's completion, remaining
obligations and next action. Use it instead of copying counts or pending
findings into documents by hand; the dated review comments and archived
records stay the immutable history. `status` also reports `telemetry` derived
from recorded events only: findings of each checkpoint's first review by the
category they were raised under (from the review's authenticated result,
checked against its recorded digest; a restatement, including of a finding
carried in from a replaced enrollment, is not a new discovery), rejected
repairs, owner interruptions by their reason (each stop counted once, at the
transition that recorded it: one persisted by its own transaction is not
copied again, and a stop at enrollment completion is recorded too; the cause
is kept with only identifiers and counts removed; when an earlier review result
cannot be authenticated, its findings keep the discovery round the ledger
recorded), time from enrollment to the
first accepted ready review (kept when that approval is later reopened),
findings carried in from a replaced enrollment (not discovered here), and
defects first raised after the first review. It is not a success score.

**Scoped evidence reuse.** A clerical correction (for example a status record)
need not discard unchanged qualification, but only where the reviewed project
config says so: a gate may declare `reuse_when_only_changed`, a list of glob
patterns of paths that are not inputs to that gate (a scalar is refused when
the project is loaded; under policy 2 the sprint binds the scope, so a child
cannot widen it). `verify --enrollment <id> --gate <g> --reuse-from <ancestor>
--reason "..."` then carries the ancestor's receipt (same gate definition and
arguments) to the candidate only if it is the latest run of that gate and
those arguments on the ancestor (a newer failure, damage or unanswered run
wins) and passed intact, the candidate has no run of its own for those
arguments (its own execution always stands, and a later own run replaces a
carried receipt), and every changed path (exact Git paths, read without any
trimming, including submodule revisions whatever the local
`diff.ignoreSubmodules` setting) matches the scope; the only other exemption is the controller's own
authenticated records added as regular files with the recorded content (a
mode change or modification of an existing record is not exempt). Damage of
the gate on the ancestor whose scope is unknowable (an earlier receipt format)
refuses the reuse, as it fails the gate there. The new receipt names the
commit the gate ran on (`reused_from.ran_on`), the source receipt, its digest
and time, the changed paths, the scope and the reason; all of it is
re-validated every time it is used, including the source run's execution
time; malformed or missing attribution makes the receipt non-passing. A
carried receipt is identified independently of that attribution (the
controller's wording, a per-receipt marker and an append-only registry in the
evidence folder), so removing the attribution never turns it into an
apparent execution. `verify` prints `reused_from` and that the gate did not
execute; the reviewer receives the source receipt beside the carried one; a
carried receipt never counts as a new observation for a repeated-repair
diagnosis. There is no blanket documentation exemption: documentation can hold
acceptance criteria, operational instructions or evidence claims, so declare
only paths that genuinely cannot affect the gate. A gate without a declared
scope always runs on the candidate.

**Long operations.** While a gate runs, the live log receives a heartbeat
every `heartbeat_seconds` (300 when omitted; a supplied value, including an
explicit null, must be a positive number and is validated when the project is
loaded and again before any run marker or process exists) for the gate's whole lifetime, including while a descendant
keeps its output open and while a protected runtime restoration finishes past
the deadline: the phase, the elapsed time, how long the gate has been silent,
an abnormal-duration note when it exceeds twice the sprint's observed median,
the actual envelope state (remaining time, or exhausted), and the time left
before its deadline. The gate's run marker records the last heartbeat and
phase, written atomically. A quiet gate is never terminated for silence: only
its configured deadline ends it (and never during a configured runtime
restoration). An interrupted run keeps its marker (an unanswered run fails its
gate) and its time stays charged.

### Defaults, adoption and rollout (policy 2)

**Defaults.** Every shipped project config (and every config `init-project`
writes) declares `"work_envelope_hours": 24`: an enrollment made without
`--sprint` or `--allowance-hours` gets policy 2 with an implicit one-chunk
sprint of that envelope. The legacy policy remains an explicit owner choice
with `enroll --legacy-limits`; an owner-chosen hard review-round limit stays
expressible with `--max-rounds` (and `sprint create --hard-max-rounds`). A
machine-local config without `work_envelope_hours` keeps enrolling legacy, so
nothing changes silently.

**Versioned state.** A policy-2 enrollment's `state.json` is
`agent-review.state.v2`; legacy enrollments stay `agent-review.state.v1`. A
controller that does not know policy 2 (for example after a rollback) refuses
a v2 state ("unsupported enrollment state version") instead of applying the
legacy limits to it, and this controller refuses a state whose label and
policy disagree.

**Existing enrollments.** Installing this version never changes an active
enrollment: each stays pinned to its installed version, and `activate` moves
it to the new version's code *without* changing its policy (a legacy
enrollment keeps its round cap, no-progress rules and invocation budget).
Adoption is a separate, explicit owner decision at an idle boundary between
runs:

```powershell
python $ar adopt-policy --enrollment <id> --allowance-hours <H> --reason "..." [--hard-max-rounds N]
# run it through the package the enrollment is activated on (`activate` first after an upgrade)
```

Adoption is checked read-only before anything is created: the requested ID,
both ownership claims, the worktree root, the activated workflow (an
enrollment still pinned to an older package must be activated on the
policy-capable package first), the frozen mission and the permission file.
The boundary must be idle for the enrollment's mode: no live developer or
reviewer, no open round, no helper, settled publications, no runtime lock and
no reported pending restoration; a foreground enrollment must have stopped
(`BLOCKED`, `PAUSED`, awaiting owner review) unless the enrolled session
itself adopts between its commands. The project's `policy_diagnostics` apply
as for a new policy-2 enrollment. The adoption's sprint is written privately
and published whole (one rename), under an id distinct for every enrollment.
Before the sprint exists, the adoption's identity, its sprint location and its
terms (allowance and `--hard-max-rounds`) are saved in the legacy state
(`adoption_pending`). An interrupted adoption is retried with the same
command and exactly those terms (from any agent home, it completes the
recorded sprint; changed terms are refused before anything changes; a
recorded sprint that was never published is created only in its recorded
home). A published sprint is never deleted, so anything recorded there
meanwhile (a grant, an operation) survives; a binding already present must
carry the same hard limits. The enrolled branch must be checked out from an
approved origin, and the runtime boundary (no lock, no reported pending
restoration) is checked again immediately before the policy change is
committed; a refusal there keeps the enrollment legacy, keeps the published
sprint for an exact retry and puts the host branch history back to its prior
bytes or absence. `adopt-policy` is an
owner command: the headless permission base denies it and the controller
refuses it from a developer's helper environment.

It is refused, changing nothing, while a developer or reviewer runs, a round
is open, a helper holds the enrollment, a publication or archive is pending,
or a runtime transaction is active; or when the enrollment already uses
policy 2 or is cancelled. On success it creates the enrollment's implicit
sprint with exactly the given future allowance (legacy enrollments never
recorded active time, so none is derived from their counts), records
`policy.legacy_history` (the legacy limits, review rounds, developer
invocations, review attempts, any recorded developer cost, the enrollment
span, the status at adoption, and `active_time_before_adoption: unknown ...`),
keeps every round, finding ID, assessment, evidence receipt, guidance and
amendment unchanged, and lists `policy.renewals`: the next report must be
`agent-review.developer.v2` (an accepted v1 report not yet reviewed is not
reused), while an accepted ready review stays approved and finalization
rechecks readiness as before. A legacy enrollment stopped by its round cap or
no-progress rule continues with an ordinary `resume` after adoption.

**Atomic approach and budget change (headless).** For a policy-2 enrollment,
`resume --reason ... --guidance FILE --extend-hours H` (and, for an
owner-chosen hard limit, `--max-rounds N`) validates the guidance, the grant
and the limit together before anything changes; if any part is invalid,
nothing is captured, granted or launched. Every part of a grant (a finite
amount of at least one second and at most 10000 hours, a non-blank
`--reason`, the requested enrollment and both of its ownership claims, an
owner context rather than a developer's helper environment, the selected
sprint actually binding the enrollment, and, when work would resume, no
reported pending restoration or runtime lock, no running reviewer, an
effective review-round limit that is not spent, and a net credit that lets the
work proceed) is decided once, read-only, before any guard, rebinding,
capture or stop consumption; the command's guard stays read-only (a due
permission rebinding is saved with the commit) and the commit reuses that
decision instead of deciding again. A grant has one durable identity: the enrollment, the hours and
the reason; the same request is the same grant whatever happened meanwhile
(a retry credits it once, and its net credit is zero), and an additional grant
states its own reason. When every check has passed, the complete
admitted decision (grant, `--max-rounds`, guidance digest) is saved in the
child's state (`policy.pending_adjustment`); then the grant is credited to the
shared sprint (idempotently by that identity), so every child and combined
verification see it at once; then the guidance selection, the hard limit (a
durable intent completed right after), the resume and the clearing of the
adjustment are saved in one state transaction. If the process is lost after
the credit, a `resume` without options completes exactly the recorded
adjustment (a resume with different options is refused until it is
complete); the child itself launches nothing before that
transaction, so its old approach is never launched with the new time. A
grant offered with a current handoff is refused (use `sprint extend` for a
sibling's work), and a stale handoff is reopened after the credit and the
limit are durable, before its notices are published. A hard-limit change
saved with the resume governs dispatch from that moment, also after an
interruption, until it is completed in the sprint binding.
Legacy enrollments keep their rules (guidance never accompanies a budget
change).
Foreground sessions receive approach changes directly from the owner, as
before; the envelope, readiness and report rules are the same in both modes.

**Rollout.** The reviewed installation, eligibility, compatibility checks
and rollback are in
[planning/complete-chunks/ROLLOUT.md](../planning/complete-chunks/ROLLOUT.md).
Live installation and adoption are owner actions.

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
| GitHub | The existing `gh` login (ADMIN on every onboarded repository) is reused; no new tokens, Actions, webhooks or status writes. The token is not branch-limited, so the controller enforces repository, PR number, same-repository head, head/base, draft state, the actor at every mutation, and the author of every posted comment. |
| Push | Repository wrapper where configured (Gunslinger, Buff Planner), otherwise the guarded helper: live enrollment in development, open draft PR, enrolled branch matching the project's prefix, clean tree, every effective push URL approved, fast-forward, no credential patterns in the feature diff, never force. |
| Headless developer | `settings/developer.base.json` + project extras, composed and hash-pinned per enrollment; `--permission-mode dontAsk`. Reads anywhere; edits only inside the worktree; git inspection/add/`commit -m/-F` (no amend/no-verify); the `push` (when no wrapper) and `verify` helpers for its own enrollment; the project's validation commands. Denied: direct push, `gh`, history rewriting, network fetchers, every other controller subcommand, edits to transcripts, `.claude/`, `AGENTS.md`, `CLAUDE.md`, plus per-project deploy/publish/production paths. The prompt lists the allowed prefixes. Running tests and builds the developer writes is inherent to development; the boundary is no blanket shell, no bypass mode and no GitHub writes. |
| Foreground session | The owner's own Claude Code settings and interactive approvals; the enrollment's headless permission profile is **not** applied. User-level allowances in `~/.claude-personal/settings.json` cover the controller's `status`, `review`, `finalize`, `archive`, `stop` and `push` subcommands (owner-authorized 2026-11-20). `run`, `resume` (including `--amend-mission` and `--extend-hours`), `enroll`, `activate`, `adopt-policy`, `install`, `cancel`, `init-project` and `sprint create|extend|replan` stay owner-initiated (an agent never grants itself allowance); `sprint status`, `sprint pause`, `sprint resume-work`, `sprint verify-combined` and `status --handoff` are supervisor operations. The controller verifies the session's recorded model, effort and permission mode (not `bypassPermissions`) at enrollment, at every review and in `status`. |
| Reviewer | Read-only filesystem sandbox, restricted network, approvals `never`, user config ignored (no MCP servers, plugins, hooks), connectors/browser/computer-use/image generation disabled; any sub-agent call invalidates the review. `~/.codex/config.toml` is untouched. |

## Recovery

| Situation | Behavior | Owner action |
|---|---|---|
| Host restart / crash | OS locks released by the kernel; pending publications reconciled (single same-actor marker, identical body) and sent before advancing; interrupted developer launch reconciled by session-process lookup; interrupted archive completed from its intent | `resume --reason "host restart"` |
| GitHub outage while publishing | PAUSED with the validated result preserved; resume re-checks binding and freshness, then publishes without rerunning the review | `resume` |
| Reviewer failure / malformed output | Up to 3 attempts per round, then BLOCKED; attempt files numbered monotonically | `resume` (fresh attempt budget) |
| Wrong model/effort, usage limit | BLOCKED at once; never downgrades | Restore access, `resume` |
| Head or merge base moved | HISTORICAL review or correction comment; new report needed | Reconcile, `resume` |
| Material change after ready or handoff | Ready result invalidated; superseded handoffs detected and reopened | `resume` |
| No progress (`no progress: …`) | BLOCKED with a visible status comment | Check `rounds_completed` against `round_limit` (no progress can fall on the last round). With budget left: read the outstanding findings, then either `resume --reason … --guidance <file>` to change the approach or `resume --reason …`. Either restarts the no-progress counting. With no rounds left: handle it as the round-cap row |
| Round cap (`review-round cap reached`, or no progress on the last round) | BLOCKED with a visible status comment | Owner budget decision: `resume --reason … --max-rounds N`. This continues the run immediately; guidance cannot be added in the same command. To change the approach as well, `stop` the continued run, wait, then `resume --guidance` |
| Developer invocation budget exhausted | BLOCKED (`developer invocation budget exhausted`) | Separate owner decision. No `resume` option raises it (`--max-rounds` does not), and guidance is refused. Use the existing re-enrollment procedure |
| Work envelope exhausted (policy 2) | BLOCKED (`work envelope exhausted`); nothing new is dispatched; candidate, findings, evidence and usage preserved | Owner decision: `resume --reason … --extend-hours H` (with `--guidance FILE` too when the approach should change: both are validated and applied together), or `sprint extend` then `resume`. Finalizing an approved child needs no grant |
| Enrollment hard review-round limit (policy 2) | BLOCKED (`owner-selected hard review-round limit of this enrollment reached (N/M)`) | `resume --reason … --max-rounds N` with N above the spent count (a new owner-chosen enrollment limit, recorded in `policy.hard_limit_history`); with `--guidance` it is validated and applied together |
| Sprint hard review-round limit (policy 2) | BLOCKED (`owner-selected hard review-round limit of sprint <id> reached (N/M rounds across the sprint…)`) | `sprint set-hard-limit --sprint <id> --rounds N --reason …` with N above the spent count, then `resume --reason …` (`--max-rounds` changes only the enrollment limit). When the stop says some counted rounds are other requests' live reservations, waiting for one to be released and retrying needs no limit change |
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
1M (mostly cached) input tokens. These round, invocation and no-progress
limits are legacy limits; a policy-2 enrollment is bounded by its sprint's
work envelope and any owner-chosen hard limit instead (see
[Sprints, child PRs and the work envelope](#sprints-child-prs-and-the-work-envelope-policy-2)).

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
   AWAITING_OWNER_REVIEW). Cancel itself refuses, leaving the enrollment PAUSED,
   while a developer, a push/verify helper or a runtime transaction is still
   live. Repeat it until it reports `CANCELLED`, which releases both ownership
   claims.
3. Only then delete or rename `C:\Dev\agent-review\`, remove the allowances
   from `~/.claude-personal/settings.json`, and delete the state in
   `~/.agent-review\` and the host files in `C:\ProgramData\agent-review\`.

No GitHub settings, tokens, Actions or webhooks exist to revoke, and the Codex
configuration was never edited. A claim whose enrollment state is missing or
unreadable blocks a new enrollment of that branch until you inspect it (see
"First-release scope and limitations").

## Tests

```powershell
python -m unittest discover -s agent_review -p "test_*.py" -v
$env:AGENT_REVIEW_LIVE = "1"; python -m unittest agent_review/test_live_smoke.py -v   # real models
```

The behavior suite uses real temporary Git repositories, OS locks, state and
archive commits, and stubs only the model and GitHub boundaries with labeled
simulated responses. The live smoke runs a real headless Claude Opus developer
(including the `verify` gate and the guarded push helper) and a real Astra
reviewer against a harmless temporary repository with simulated GitHub.
