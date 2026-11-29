# Rollout and rollback: policy 2 (complete PR chunks, shared work envelope)

Prepared for the owner's review by the complete-chunks sprint (PRs A-D, see
[SPRINT-PLAN.md](SPRINT-PLAN.md)). Nothing here has been performed on the
live installation: installation, activation and adoption are owner actions.
The procedure was exercised in disposable locations only (see "Evidence").

## 1. Source and package

1. The owner merges the stacked PRs in order (A into `main`, then B, C and D,
   each retargeted to `main` as its base merges), or merges D after A-C. Only
   reviewed content is installed: the source is the reviewed head of the last
   PR (D's `ready_for_owner_review` candidate H) or a merge commit of `main`
   whose tree is identical to it.
2. Install from a fresh, clean, detached checkout of that commit, never from
   a working copy:

```powershell
$sha = '<reviewed commit>'
$src = "C:/Dev/agent-review-src-$sha"
git -C C:/Dev/development-process fetch origin
git -C C:/Dev/development-process worktree add --detach $src $sha
git -C $src rev-parse HEAD             # must print $sha
git -C $src status --porcelain         # must print nothing
python $src/agent_review/agent_review.py install --dest C:/Dev/agent-review
# record the printed fingerprint; the package lands in C:/Dev/agent-review/versions/<package>/
git -C C:/Dev/development-process worktree remove $src
```

`install` adds an immutable version beside the existing ones and atomically
points `C:\Dev\agent-review\current.json` (the launcher) at it. Existing
versions are never modified or removed.

## 2. Before installing: compatibility checks

```powershell
python C:/Dev/agent-review/agent_review.py list      # every enrollment, read-only
```

- Note every enrollment that is `ACTIVE`, `BLOCKED` or `PAUSED` (on DESKTOP
  at the time of writing: the Kingmaker Flight, Buff Planner reservation,
  Mounted Combat reservation and Waking Rune reservation enrollments, all
  pinned to package `85dece1c...`). They are legacy (`agent-review.state.v1`)
  and stay legacy.
- After the launcher points at the new version, an enrollment driven through
  `C:/Dev/agent-review/agent_review.py` pauses with "workflow version changed;
  ... run `activate`" (unchanged behavior). To keep a running lab untouched,
  drive it through its pinned `versions/<package>/agent_review.py` path, or
  activate it as an explicit owner decision between runs. Activation moves it
  to the new code without changing its policy: the round cap, no-progress
  rules and invocation budget still apply.
- Machine facts: this release includes the machine-portability release (#9),
  so new enrollments run Codex with the configured `reviewer.codex_home`;
  the `CODEX_HOME="$HOME/.codex"` prefix is only needed for enrollments still
  pinned to `85dece1c...`.

## 3. After installing: verification

```powershell
$ar = 'C:/Dev/agent-review/agent_review.py'
python $ar check-project --project development-process --repo C:/Dev/development-process
python $ar preflight --project development-process      # one real Opus and one real Astra call
python $ar status --enrollment <each active id>          # workflow_fingerprint_matches tells whether it is pinned elsewhere
```

Optionally run the supplemental live smoke from the installed source checkout
(real models, simulated GitHub). It exercises a legacy headless enrollment and
a policy-2 sprint child; give it a disposable agent home with a machine
profile when the machine has none:

```powershell
$env:AGENT_REVIEW_HOME = "$env:TEMP/agent-review-live-home"   # holds only machine.json for the smoke
$env:AGENT_REVIEW_LIVE = "1"; python -m unittest agent_review/test_live_smoke.py -v
```

## 4. Eligibility after installation

| Enrollment | Policy | How |
|---|---|---|
| New, shipped project config | policy 2, 24 h envelope (implicit one-chunk sprint) | `enroll ...` (default) |
| New, sprint child | policy 2, the sprint's envelope | `sprint create ...`, then `enroll --sprint <id> --chunk <c>` |
| New, explicit legacy | legacy limits | `enroll ... --legacy-limits` |
| New, machine-local config without `work_envelope_hours` | legacy limits | unchanged; add the key or pass `--allowance-hours` for policy 2 |
| Existing (legacy) | legacy, pinned | unchanged; `activate` keeps legacy |
| Existing, owner adopts | policy 2 with an explicit future allowance | between runs: `adopt-policy --enrollment <id> --allowance-hours H --reason "..."` |

Adoption preserves rounds, finding IDs, assessments, evidence, guidance and
amendments, records the known legacy usage and labels the earlier active time
unknown, and lists the readiness to renew (the next report is v2). It is
refused with nothing changed at an unsafe boundary.

## 5. Rollback

1. `python <dest>/agent_review.py install --dest <dest> --rollback` points
   the launcher back at the exact package that was current before the last
   switch (each `install` records it in `current.json` as `previous`,
   including an installation of the earlier fingerprint-keyed layout). It is
   refused, changing nothing, unless the destination is an installation the
   installer owns and the previous version has its intact `MANIFEST.json`,
   whose files, fingerprint and package digest verify against the record; for
   a predecessor in the earlier fingerprint-keyed layout (whose manifest has no
   package digest), `install` records the digest of its full file set (configs,
   plans and README included) at upgrade, and rollback requires it. Installing
   the previous reviewed source again (for example `e97f3c8`, the
   machine-portability release) has the same effect. Both versions stay on
   disk.
2. Legacy enrollments are unaffected.
3. Policy-2 enrollments (state `agent-review.state.v2`) cannot be driven by a
   controller that does not know policy 2: it refuses their state
   ("unsupported enrollment state version") rather than silently applying the
   legacy limits. Keep driving them through their pinned
   `versions/<new package>/agent_review.py` path until they finish, or cancel
   them (`cancel` through that same pinned path). Sprint records under
   `~/.agent-review/sprints/` are left in place for the record.
4. Shipped project configs of the rolled-back version have no
   `work_envelope_hours`; new enrollments are legacy again.

## 6. Evidence (disposable locations only)

- `DisposableInstallTests` (unit suite): installs the actual pre-policy-2
  release (`e97f3c8`, exported from the repository history) and the candidate
  into a temporary destination; a legacy enrollment stays legacy and readable
  by both installed readers across the upgrade; the candidate's defaults
  enroll policy 2; `install --rollback` restores the recorded previous
  package; the rolled-back launcher refuses the v2 state, while the pinned new
  package keeps reading it.
- `AdoptionTests`, `AtomicAdjustmentTests`, `DefaultPolicyTests` (unit suite):
  activation keeps a legacy enrollment legacy; adoption preserves history and
  refuses unsafe boundaries and invalid input with byte-identical state; a v2
  state cannot be relabeled v1; shipped defaults enroll policy 2 and
  `--legacy-limits` stays available.
- The live demonstration's summary (real Opus developer, real Astra reviewer,
  simulated GitHub) is reported in the D PR's handoff.
