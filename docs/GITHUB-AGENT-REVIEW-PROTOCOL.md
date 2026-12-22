# GitHub agent review protocol

Version 1 · November 20, 2026 · Owner: Howie Reith

> Owner-provided behavioral specification for the agent-review workflow,
> committed verbatim in substance. Table layout was restored from the pasted
> text; wording is unchanged. The implementation and its operating guide are in
> [AGENT-REVIEW-WORKFLOW.md](AGENT-REVIEW-WORKFLOW.md).

**Purpose:** Let Claude Code or interactive Codex implement a mission and GPT-6.3 Astra
independently review it, with the full substantive exchange preserved on a
GitHub draft PR and in committed review records. The owner reviews the
completed candidate or receives a precise blocker. This is a specification for
the setup agent, not installed automation.

## 1. Roles and operating model

| Role | Required behavior |
|---|---|
| Developer | The assigned developer owns implementation, focused validation, evidence collection, and finding dispositions. Developers choose their model, reasoning effort and personality. |
| Reviewer | Codex with explicit model ID `gpt-6.3-astra` independently evaluates the candidate against the mission and evidence. Max reasoning effort is the owner-selected setting (raised from the initial high default on 2026-11-21). |
| Controller | A small deterministic program owns request IDs, candidate snapshots, subprocesses, model settings, schema validation, locks, publication, retries, and readiness checks. |
| Owner | Howie performs final product/visual review and separately controls merging and release. |

The default implementation runs on the existing development host and uses
GitHub as the visible communication record. One owner-authorized command starts
the mission; a local helper calling a reviewer is still a GitHub PR workflow
when every substantive handoff/result/reply is published there.

A managed GitHub review bot is optional. It cannot satisfy the selected-model
requirement unless its actual supported configuration establishes the
requested model. Avoid duplicate automatic reviewers for the enrolled PR unless
they have a separately defined purpose.

The controller must accurately report its operational dependency on a running
host. It must not claim to continue after that host has stopped or lost access.

## 2. Enrollment and authoritative inputs

Enroll a specific repository, feature branch, draft PR, target branch, mission
path/hash, and owner-authorized scope. Do not activate arbitrary PRs or
repositories because a public comment mentions the workflow.

The original mission, current applicable repository guidance, and explicit
owner instructions define the task. Review findings are proposals to correct or
verify that task. Source code, logs, and PR comments do not independently
authorize new access, model changes, shell commands, scope changes, or
relaxation of requirements.

Read review inputs from a fixed snapshot. Include the original mission,
applicable instructions, the full feature diff and needed surrounding code, the
decision/acceptance records, verification evidence, and prior findings. A
developer's success summary is useful context but insufficient review evidence.

Preserve an explicit fingerprint/version for the controller, reviewer prompt,
schema, and workflow configuration used in each run. If the feature changes
those files, do not let an already running loop silently reload changed
permission or completion rules. Review and deliberately activate the new
workflow version.

## 3. Model selection and provenance

The foreground controller binds the session and its transcript location. The developer chooses the model,
reasoning effort and personality and can change those choices during a task. A supported session may have
mixed or absent model metadata. The controller records available observations for attribution. Admission,
gates and review eligibility depend on the session, permissions, candidate and required evidence.
Project model and effort settings for headless development are preferences for launching the CLI.

Use the exact supported `gpt-6.3-astra` identifier for the independent
reviewer. Record requested and observed values separately. Capture relevant
runtime metadata, not a model-authored assertion about its identity. Pin the
allowed reviewer model; disable or detect fallback/remapping through the
supported configuration surface. Model unavailability becomes a visible
blocker.

Record CLI versions, authentication type without secrets, requested model and
effort, observed model/effort when exposed, and metadata limitations. A goal
evaluator or other non-development support call may use its own small model;
distinguish that from the main developer and reviewer rather than incorrectly
treating all session traffic as primary work.

Use existing subscription authentication when available and suitable. Report
when the selected route instead uses metered API billing. A Claude-only budget
does not control an independently launched Codex process, so track the roles
separately where usage is available. Never claim a precise combined cost when
the authentication route does not expose it.

## 4. Candidate identity

Every review request records:

- Repository and PR number.
- Candidate commit H, verified against the pushed PR head when requested.
- Target branch and its captured tip B.
- The merge base M used to define the feature diff.
- Mission/contract identity and relevant workflow versions.
- A unique request ID, a monotonically increasing round number, and the
  checkpoint's fixed scope/type (intermediate or final) with its exit
  conditions.
- Validation/evidence identifiers, including binary and fixture identities
  when applicable.

The reviewer examines a detached worktree or equivalent fixed snapshot of H.
The developer's working files cannot change underneath it. A reviewer that
needs build outputs uses isolated output state or requests the relevant
observation from the developer. It does not run the game's
installation/fixture workflow concurrently with the developer.

Before accepting a review as current, re-read remote PR identity and status. A
new material head commit makes the old review historical. A moved target branch
must be recorded and reconciled under repository policy; do not silently retain
a verdict tied to different comparison inputs. Confirm whether required hosted
checks refer to the candidate rather than an earlier commit.

Only one controller and one developer writer may own the enrolled PR. Acquire a
process/worktree lock. On restart, reconcile recorded state with the remote
branch, PR, and running processes. Never overwrite another active writer or
reset away unrelated changes.

## 5. Normal round and result contract

1. Developer completes a coherent checkpoint, self-reviews the proposed change
   against its agreed scope, fixes concrete issues, performs appropriate
   validation, commits, and pushes through the repository's required path.
2. Controller captures immutable inputs and posts a candidate-bound review
   request.
3. Controller runs the independent reviewer and captures the final complete
   response.
4. Controller checks process outcome, structured schema, request identity,
   model configuration/provenance, and candidate identity.
5. Controller publishes the review faithfully and records the accepted
   response.
6. Developer responds to each actionable finding, makes supported corrections
   in new commits, self-reviews the repair and affected behavior, and supplies
   focused evidence.
7. Controller starts a review of the revised candidate. A substantial rebuttal
   may instead be returned to the reviewer for resolution without unnecessary
   code changes.

Self-review happens before submitting a `checkpoint_ready` report, after the
developer believes the checkpoint is complete. Its scope may be a finished
PR-sized chunk rather than the whole sprint. Inspect the full proposed diff
on the first submission; widen a correction's focused inspection when a
specific risk or changed requirement warrants it. Briefly record the inspected
scope, corrections and validation limits in the report's existing `summary`.
This is a developer instruction, not a new reviewer invocation, approval step,
report schema or controller-enforced acceptance gate.

A valid `checkpoint_passed` advances an intermediate checkpoint to the next
implementation phase automatically. Only a final review can produce
`ready_for_owner_review`; the controller rejects a result whose decision does
not match the enrolled checkpoint type.

Intermediate reviews assess the phase's defined exit evidence and whether the
design can support the remaining mission. Later-phase work that is not due yet
is recorded as pending, rather than incorrectly treated as a defect or a reason
to stop for the owner. The final checkpoint assesses the complete required
mission. Neither agent may relabel a final checkpoint as intermediate to evade
completion criteria.

Define a versioned JSON schema for the model's review and a controller-owned
envelope for provenance. The model may echo request identifiers; the controller
must compare them to its own values, never use the model's copy as the
authority.

| Field group | Required information |
|---|---|
| Controller envelope | Protocol version, request/round/checkpoint IDs, repository/PR, H/B/M, mission identity, workflow versions, timestamps, invocation/model metadata, exit/parse outcome, response hash, and published comment identifiers. |
| Review decision | `changes_required`, `checkpoint_passed` for an intermediate checkpoint, `ready_for_owner_review` for a final checkpoint, `review_passed_qualification_pending` for a final checkpoint with staged validation (Section 11.1), or `blocked`. |
| Findings | Stable finding ID, priority, whether it blocks readiness and why, concrete triggering behavior, expected/actual behavior, relevant file location, affected acceptance IDs, and requested correction/evidence. |
| Evidence assessment | Tests/observations inspected, required gaps, limitations, and explicit distinction between executed verification and source inspection. |
| Summary | Delivered behavior, scope reviewed, unresolved questions, and exact remaining owner review. |

Suggested priorities are P0 through P3, but readiness depends on correctness
and required acceptance, not a severity threshold alone. A missed required
behavior does not become acceptable because it was labeled P2. Keep optional
polish separate from defects and required work.

Exit code zero, an empty findings array without the rest of a valid report, an
emoji, a partial stream, silence, or a reassuring sentence is not readiness. A
process failure, malformed output, mismatched request, wrong/unavailable model,
timeout, or missing evidence is a failed or blocked review, never an implicit
pass.

## 6. Findings, rebuttals, and scope

Use stable finding IDs across rounds. The developer posts one of: fixed with
commit/evidence; rebutted with concrete evidence; deferred optional work with
rationale; or unresolved blocker. It cannot quietly drop a finding or mark its
own rebuttal accepted.

The reviewer checks proposed fixes and accepts or rejects rebuttals explicitly.
Every actionable finding needs a final disposition. A recurring disagreement
without new evidence triggers the no-progress policy.

The reviewer should report all supported actionable findings discovered within
the requested scope in a coherent review. It must not expand the mission into
speculative refactors or a whole-project audit. Required corrections should
receive the failing reproduction and affected-neighbor checks first.

The developer cannot lower the acceptance bar, remove a required behavior,
rewrite the mission, or weaken validation to obtain a clean review. A necessary
material adaptation is recorded with its evidence and left open for owner
judgment when the original task does not authorize it.

### 6.1 Materiality, origins, obligations and dispatch

One validator applies these rules to controller rounds and to direct CLI
reviews: `agent_review/review_policy.py`, used by the controller and by the
read-only `check-review` command. It decides from structured fields, the
findings ledger, changed-file lists, receipts and configured references. It
never parses or judges finding prose. Each round freezes its inputs (ledger,
references, required gates, changed files, new evidence, deferral authority)
when it is created, so live validation, retries and a later `check-review`
replay judge it alike. An invalid result is never rewritten. The bounded
attempts retry with the controller's reasons, and unresolved findings are
kept.

- **Materiality.** A clean review is valid. Every finding has a `basis`. A
  blocking finding, and any `defect` that is not a follow-up, establishes:
  - the governing requirement or protected guarantee:
    - `requirement`: `mission`, `amendment:<n>`, `exit:<k>` or an
      acceptance ID the checkpoint owns (a sprint child's IDs, the
      checkpoint's, and at the final checkpoint every plan ID). A finding's
      `acceptance_ids` must be owned when the enrollment declares IDs;
    - `protected_guarantee`: `guarantee:data_loss`, `false_readiness`,
      `unsafe_restoration`, `untruthful_evidence`, `security` or `safety`, or
      `instruction:<configured instruction file>`;
    - `required_evidence`: a requirement or `gate:<id>` of a gate this
      checkpoint requires (not merely a declared optional gate);
    - `regression`: `file:<changed path>`, and the affected location may be an
      unchanged caller of that dependency;
  - a credible trigger;
  - the practical consequence;
  - supporting evidence;
  - the observation that resolves it.

  Priority labels never decide materiality, and a rare but credible failure of a
  protected guarantee can block. Preferences, optional refactoring, unsupported
  constructed cases and unrelated pre-existing issues are `follow_up`. They
  never block, never become obligations and may be deferred.
  `optional_polish` is always a follow-up. An existing correctness obligation
  cannot be relabelled as a follow-up. A finding continuing one through
  `related_to` must block or remain a non-follow-up defect. Deferring a blocking finding that is not a correctness
  obligation needs a contract evidence item `amendment:<n>` bound to it.
  Correctness obligations are never deferrable.
- **First review.** It examines the complete relevant implementation, affected
  callers, adjacent paths, failure handling and acceptance evidence. It reports
  related defects together. No finding count is expected.
- **Correction review.** In a first review every finding's origin is
  `first_review`. A correction review starts from the repair diff, previous
  findings, affected guarantees and new evidence, and credits verified repairs.
  A new blocker states a checkable `origin`:
  - `repair_regression`: its `file:` is in the repair diff;
  - `new_evidence`: it cites `evidence:<kind:reference>` of an item new in this
    round, compared with everything submitted before;
  - `scope_change`: it cites `amendment:<n>`, newer than the previous review;
  - `earlier_omission`: a material defect or gap against a requirement,
    guarantee or required evidence (not a regression), with the reason it must
    be corrected now.
- **Stable obligations.** Reuse the ID for the same unresolved defect.
  `related_to` links findings that continue one behavioral obligation; it may
  name only earlier ledger findings. Material findings that cite the same owned
  acceptance ID, required `gate:<id>` or specific `exit:<n>` of one checkpoint share an obligation too.
  Validation and persistence use the obligations resulting from the entire verdict. When a parent becomes a
  defect, its linked child inherits correctness in that verdict. An earlier deferral reopens for disposition.
  Correctness closes on the reviewer's accepted fix or rebuttal. A later developer entry alone cannot close it. A repair
  of the obligation counts as unsuccessful when it is rejected, or when a
  verified material repair is followed by a continuing material finding. Reopening a resolved example
  under its existing ID can continue the obligation. Accepted verdicts establish the group's history,
  including specific requirements cited before a finding's basis was restated. When a later verdict
  links examples, that relationship applies to earlier verified repairs whose verdict opened a
  material example of the same failure. Reusing a fix commit
  counts once. Repeating a rebuttal with the same bound evidence on a sibling's repair counts once.
  Source evidence follows the tracked contents across disposition, primary and supporting citations.
  After two unsuccessful
  repairs of an outstanding correctness obligation, the next report needs a
  `repair_diagnoses` entry, or it is refused before any review. The entry gives
  why the approaches failed, the property that must hold, and what is
  materially different. A discriminating observation must come with it: a new
  `evidence_delta` item bound to a material member of the obligation. That is preferably the test or
  gate run that distinguishes success for a defect, or decisive source or
  contract evidence for a rebuttal.
- **Dispatch.** Every `evidence_delta` item is checked: known findings, a
  tracked file and in-range lines for a source, a declared gate, and a
  requirement reference. Under progress-based continuation, apply this comparison
  after a rejected review under the same amendments in foreground, headless and
  direct admission, including a changed SHA. Map the cited line through each diff.
  An unambiguous one-for-one replacement with new code can establish an ordinary
  correction. Count the inferred citation in source identity and coverage history.
  An intact move earns nothing. Ambiguous changes need explicit evidence.
  Each other fixed, rebutted or material deferred disposition needs new evidence
  bound to the finding. Require the disposition and validate deferral authority
  even for optional follow-ups. A genuinely optional deferral needs no new proof
  and cannot trigger review. Retain legacy foreground comparison on
  unchanged candidates. Evidence can include
  - a completed gate outcome that differs from the latest review of the checkpoint.
    Cite the exact `<gate>#<argument list id>` printed by `verify`, or use
    `<gate>[ -- <space-separated arguments>]`. Reviewers see
    `gate:<id>#<argument list id>=passed` or `=failed` even when the report omitted the receipt;
  - a tracked source file or contract reference absent from earlier
    `evidence_refs`, disposition evidence and `evidence_delta`. Equivalent repository paths
    have the same identity. A source trace in the same file may cite an independent corroborating
    range in `support`. Primary and supporting citations share one history, including the subranges of a cited
    range. A previously uncited primary file qualifies even with familiar supporting lines. With a corroborating
    range, either citation may supply new nonblank source lines from its file. Comparison tracks occurrences
    in source order. The complete trace, including a supporting range in another file, must have existed
    in every revision contributing coverage. Contiguous ranges match contiguous nonblank code. An intact
    block may move past uncited code, including when repeated lines are identifiable by their context.
    A range covering every nonblank line also establishes the file boundaries. An earlier longer script
    cannot establish the absence of its leading guard or final operation. A standalone source citation
    can establish a changed whole file or an edit within previously cited lines. A tracked file
    emptied by a repair can be cited by path in either citation field. Blank padding is ignored.
    Admission and diagnosis measure the novelty of a standalone citation by the edit it establishes.
    A revision can credit that edit only if the whole submitted trace existed together there.
    A bounded range can establish a change in the relative order of previously cited statements,
    including when the enclosing function moves. The function header and return need not be cited.
    Across revisions, each old occurrence matches at most one new occurrence in the file alignment.
    An intact block carries its existing lines when moved. Repeated calls can be distinguished
    by their enclosing declarations, including typed and wrapped signatures and brace-form methods.
    A bounded citation can establish a new adjacency to a cited operation, including when the
    intervening operation moved away. Either end of the same relocated block can demonstrate its move.
    Once that move is reviewed, adding previously cited surrounding text earns no second review,
    including when the developer supplies the same corroborating caller.
    A shorter citation of any occurrence in the reviewed intact portion of that move retains its credit. Independent
    changes to file boundaries or source contents still count. Two previously cited operations
    can also demonstrate a reversal when the repair inserts another operation between them.
    Historical coverage uses the same occurrence mapping as the edit comparison. A matching
    sequence in another handler cannot establish the old order in the cited handler.
    When occurrences tie inside a declaration, a unique intact sequence in a current
    or historical citation identifies its lines in both revisions. A shorter citation
    of the same sequence retains the earlier credit. Correspondence follows brace enclosures
    across directives and a uniquely named Python function across type hints. Multiple registrations
    with the same qualified name retain their distinguishing declarations.
    Disjoint ranges in one file retain their joint review history. A complete file can establish
    a lost boundary operation. An interior deletion is established at its surviving neighbors.
    Extending an already reviewed edit through unchanged lines earns no further credit.

  The first use of an owned requirement for another finding can justify dispatch for that finding.
  Its checkpoint-wide publication history still determines eligibility as a new-evidence origin.

  Each observation in a report needs a distinguishable citation. Use separate run sections for different
  measurements or put all affected finding IDs on a single measurement. Free-form observations need a distinct observed result and a new corroborating range
  when used on an unchanged candidate or to satisfy a diagnosis.
  A report recording an unresolved blocker publishes the disposition and
  stops even when a diagnosis is due. Under the progress policy, observations
  require corroboration even on a changed commit. Repeating a gate result,
  rotating through previously reviewed fixes or renaming the same failure
  cannot supply novelty. After two unsuccessful attempts on a material
  obligation require a diagnosis with a different approach and new evidence.
  Check the failing path and nearest valid case. Reassess independently.
  Park an exhausted path with the precise observation and attempted methods.

  Direct review uses `check-review --build-context --dispatch-report` before
  the independent call. Preserve each accepted context and verdict, carry
  the full ledger and prior contexts forward and validate the new result
  against the saved context. No direct step publishes or substitutes for
  controller review. A new amendment changes the applicable task. Keep the
  old decisions and all explicit ceilings. Fold accepted limits in order, then
  apply any tighter current request. Require the current amendment revision
  once set and reject omissions or decreases.

## 7. GitHub conversation and account identity

Post new messages for requests, reviews, developer dispositions, and final
outcomes. Include a machine-readable request marker and a human-readable
heading identifying the role, model, round, and reviewed commit. Example
headings:

```text
Claude — review request — round 2 — candidate <H>
Codex GPT-6.3 Astra — review — round 2 — candidate <H>
Claude — finding dispositions — round 2
Workflow — awaiting owner review — source <H>, archive <A>
```

A single GitHub account may publish both roles. Say that the workflow posted a
model-generated review; do not imply a separate GitHub person or human approval
exists. Use ordinary PR comments or comment-only reviews. Do not make formal
self-approval or removal of required human reviews a prerequisite.

Write comment bodies to UTF-8 files and use a structured API or
`gh ... --body-file`. Publish the actual review without editorial removal of
inconvenient findings. Routine formatting and necessary secret redaction are
acceptable; record redactions and do not silently change the verdict. Link full
committed findings if a GitHub message limit requires a shorter visible
summary.

Treat publication as a recoverable operation. Persist the outgoing message and
unique marker before sending. After a timeout or restart, query the PR and
reconcile the existing marker before retrying. A role heading alone is not
authenticity: validate repository, PR, expected posting identity, request ID,
and controller-recorded result hash. Paginate conversation reads. Do not
execute free-form commands copied from comments.

Preserve old messages. Post corrections as new messages; the controller may
update a clearly designated status index without erasing the substantive
history. Preserve original result bodies and hashes even when a later finding
is withdrawn.

## 8. Committed records without endless rereview

Git stores committed files; PR comments live in GitHub. Satisfy both parts of
the requested history by storing sanitized canonical copies of substantive
requests, reviewer findings, developer replies, and final dispositions in a
dedicated transcript directory, for example `docs/agent-reviews/pr-<number>/`.

Those records contain user-facing review content and useful evidence
summaries, not hidden reasoning, raw model event streams, credentials, local
authentication/configuration, proprietary game assets, saves, generated
packages, or raw machine-local runtime evidence. Preserve links/hashes for
evidence under the repository's existing policy. Never publish a secret merely
to make a transcript complete.

Resolve the final-review commit problem explicitly:

- H is the source candidate actually reviewed and, where applicable, tested.
- A is a later archive commit containing only permitted append-only transcript
  records.
- The controller may report readiness at PR head A only if H is its ancestor,
  the diff from H to A contains solely the narrowly allowed inert transcript
  additions, and all required gates still hold.

The archive exemption is path- and operation-checked. Permit only new data
records with expected names/extensions; no edits to earlier records,
executables, symlinks, instructions, configuration, mission requirements,
tests, product documentation, source, or dependencies. Fail closed on
ambiguity.

Any material change requires a review of the new candidate. Evidence remains
attributed to the source/binary originally observed; archive commits do not
relabel old runs as new execution.

Final PR metadata names both H and A and explains the transcript-only
relationship. The final receipt acknowledging storage need not recursively
create another archive commit.

An isolated journal branch is an acceptable alternative if it is simpler under
the repository's tooling and preserves the same integrity. Choose one strategy
and document it. Do not require a new full product build just to write an inert
review transcript.

## 9. Permissions and trust boundaries

Reuse existing repository access. Record actual effective permissions before
and after any change, including when no change was necessary.

| Capability | Permission scope |
|---|---|
| Read source, PRs, comments, and checks | Relevant selected-repository read access. |
| Push developer or transcript commits | Contents write through the current guarded push workflow, limited operationally to the assigned branch. |
| Create/update a draft PR and post discussions | Necessary pull-request/comment writes for the enrolled PR. |
| Read hosted validation results | Actions/checks read only when used. |
| Publish optional commit status/check | Only that permission if the design actually publishes one. |
| Modify Actions workflows or dispatch jobs | Only if chosen and necessary; not a prerequisite for the local controller. |

A token's repository contents permission is not a branch-specific security
boundary. Enforce target validation in the controller, preserve branch
protection, and do not describe a broad credential as inherently
branch-limited.

Configure specific allowed helper/validation operations rather than blanket
shell or API permissions. Helpers accept validated data and fixed operations,
not arbitrary command strings. Project-specific permissions must not overwrite
global preferences or managed restrictions.

A foreground Codex developer uses the owner's interactive sandbox and approvals.
The controller requires an identifiable restricted sandbox and approval policy
in the enrolled thread's rollout at enrollment, report admission and each fresh
review attempt. The push and gate helpers check the calling thread.

A foreground Claude developer session runs under the owner's own Claude
Code settings and approvals; the hash-pinned headless permission profile is not
applied to it, and the controller does not claim otherwise. It verifies instead,
from the session's CLI-recorded transcript, at enrollment, at every review and
in status, the bound session and a recorded permission mode other than `bypassPermissions`. The guarded push and
verify helpers keep enforcing their own rules regardless of session settings.

The reviewer uses a read-only source sandbox, narrowly scoped tools, and no
responsibility for publishing or applying fixes. A filesystem sandbox alone
does not prevent write-capable external connectors from acting; inspect the
review profile accordingly. The controller handles GitHub writes and keeps
authentication in existing secure stores. Never copy subscription auth files
into GitHub secrets or source control as a setup shortcut.

The endpoint is a draft PR. Do not weaken protected-branch requirements, turn
on automatic merging, request human reviewers, create broad new credentials, or
alter unrelated organization/repository access to make the pilot look complete.

If GitHub Actions is selected instead of the local controller, prove its real
event/authentication chain and account for default-branch requirements. Do not
assume a token-generated comment or push will start another unattended
workflow. An unmerged workflow file is not proof of an active service.

## 10. Continuation, budgets, and recovery

Persist a minimal local state record atomically: enrollment, checkpoint,
rounds, pending request/publication, current phase, saved developer session ID,
captured candidates, and last completed transition. Keep private execution
state separate from public transcripts. Recover by reconciling both local state
and GitHub; local files are not automatically authoritative after a crash.

Use explicit session IDs to resume the developer. Never run two invocations
against the same session or worktree at once. The controller may use an
existing foreground Claude session for development or own a headless session;
document which mode is implemented. If setup itself is running in Claude, avoid
recursively launching a second setup writer.

Both modes are implemented. **Foreground is the default for interactive work**:
the owner's main conversation with the selected provider is the developer (enrolled with
`--mode foreground` from that session), so the owner sees the investigation,
edits, commands and explanations as they happen. A headless developer is used
only when the owner explicitly asks for unattended work. In foreground:

- The developing session submits each candidate with `review --report`. The
  command returns the accepted review on stdout (verdict, the reviewer's
  `decision_rationale` with its `Continuation for Claude` taken unchanged from
  the authenticated envelope, the public review reference, the reviewed
  candidate, the structured findings and the next step), including when the
  command stops after the round was accepted or when an owner `resume`
  publishes a preserved review; a command that accepted no round says so
  instead of repeating an earlier verdict. The session explains
  the correction batch to the owner briefly and continues; ordinary rounds need
  no owner relay. Progress never mixes into that result.
- Reviewer activity (commands, exit codes, messages; never reasoning) and gate
  output are written line by line to the enrollment's private live log while
  they run (each stream redacted before display; a gate passes only with
  complete output within its deadline, and a timeout never interrupts a
  protected runtime restoration). A read-only `watch` command gives the same
  kind of view for any enrollment, including running headless jobs of older
  versions, from their existing developer and reviewer event files. Receipts, logs, digests, event files and envelopes are unchanged
  and remain the evidence. Where the user interface shows tool output only on
  completion, the session follows the live log with a monitor and the owner
  can tail the same file.
- An owner task change is applied from the enrolled session with
  `resume --amend-mission` between its own commands; another session is
  refused while the enrollment is ACTIVE, and the running command's locks
  refuse it meanwhile. Its output carries the full effective task, then a
  delivery marker naming the enrollment, revision and digest. The report
  binding requires CLI-recorded evidence that one successful tool result in
  the session contained both the complete text and the marker, or, for a
  document too long for one display, that every numbered part was displayed
  with its part marker (a digest alone, a failed command, a truncated display
  or a missing part does not count), and the report must
  cite the revision it was prepared for, so an earlier report cannot be
  relabeled. An amendment after the last allowed round is recorded, with the
  BLOCKED decision saved in the same transaction, until a separate owner
  extension. In foreground every review request or reviewer attempt, including
  the replacement for a preserved result that fails authentication, is started
  only by the enrolled session with a matching recorded provenance; an intact
  preserved result is published by any owner `resume`. A command reports a
  review as its own only if that round was accepted after the command took the
  writer lock. Codex receives the amendments document
  byte-exact, and the existing freshness rules make older reports, reviews,
  ready results and handoffs ineligible.
- The enrollment belongs to the task; its foreground developer assignment is replaceable. An owner
  instruction to another eligible session authorizes the handoff. That session records it with
  `transfer-foreground` and the owner's reason, and the outgoing session need not participate or be alive.
  `--developer claude|codex` (default `codex`) selects the destination provider and its provenance adapter.
  A Claude session is verified from its `CLAUDE_CODE_SESSION_ID` transcript and permitted permission modes.
  A Codex thread is verified from its `CODEX_THREAD_ID` rollout under the restricted-profile rules.
  Every foreground command (transfer, push, verify, report admission, reviewer launch) treats a caller whose
  environment names both providers' identifiers as unidentifiable, and refuses a caller with neither. A
  Claude session ID must be literal, and a transferred Claude assignment keeps reading the config directory
  verified at takeover.
- Under both locks, the supplied current session must still own the binding. Once that session has held
  the assignment before, its ID is not unique, so the caller must also name the transfer that made the
  current assignment (`--from-transfer`, shown as `developer_assignment`). Otherwise a replayed earlier
  takeover could pass. Both ownership claims and all
  their recorded directories must agree with the locked state directory. Check the workflow, mission and
  open draft PR. Require a clean worktree in `develop`, or in `review` with nothing requested. Also require
  settled review, archive and publication work, no running developer command, and completed runtime
  restoration according to both the locks and the last report. A refusal changes nothing.
- Retain the status, stop request, review counters, findings, immutable records, gate evidence and each
  round's original developer provenance in the same enrollment. Clear the prior report's eligibility. The
  incoming session's report must cite the current transfer ID, so a pre-transfer report cannot be replayed
  under new provenance; valid gate receipts for an unchanged candidate still count. Any Codex thread that
  has developed the enrollment stays ineligible to review it. Atomically record both bindings, the observed incoming
  provenance, any applicable private rollout home or config directory and the owner reason. The new
  session must see the currently selected owner amendments with the current transfer ID and meet the
  normal report admission checks. The outgoing session loses push, verify, report and reviewer-launch
  authority; controller reassignment does not revoke its filesystem access, so it stops editing first.
  The command distinguishes an unchanged refusal from a committed transfer followed by a lock cleanup
  failure.
- Section 9's verification of the session identity and permissions applies to each interactive developer.
- An omitted `--mode` selects foreground only inside an interactive session
  of the selected provider. Elsewhere enrollment is refused, and unattended Claude runs pass
  `--mode headless` explicitly.

An owner can opt into a foreground sprint with complete child contracts and
one shared clock. Omitting `--hours` leaves the sprint open. An explicit duration
includes prior active seconds, waits, idle periods, restarts and restoration.
Activity labels partition the duration for reporting only. Unobserved periods
remain unclassified. Each enrollment binds the same frozen
parent and allowance and its own immutable acceptance scope. Keep already
approved source, gate receipts and administrative handoff states distinct.
For a child with two rejected repairs to an open blocker, require a diagnosis
and materially new evidence before another independent review. An unchanged
submission receives an admission error rather than another paid review.
Dependent children compare from the predecessor's reviewed source and
verify the predecessor's pinned draft archive independently. The operating
guide specifies the supported commands and combined-tree handoff.
The child records its actual developer assignment and transfer history. The frozen sprint's captured
developer preferences do not restrict incoming assignments. A child keeps its captured workflow
unless the owner authorizes an audited workflow transition for it. That transition runs under the writer
and helper locks on the requested physical enrollment only, serialized with dependent enrollment, and
only for state the new version validates. Historical role-change records must belong to this child's sprint and transfers, and the
active-round reference must be complete. A child with an enrolled dependent is refused. The transition
preserves the frozen plan, contracts, project, history and shared clock, and retires or invalidates
work from the previous version, leaving a boundary a replacement developer can take over. Any
activation runs under the writer and helper locks on the requested physical enrollment and writes only
into that directory (through its descriptor on POSIX). It refuses, unchanged and with a parseable result,
while a request it would retire has a part that an authenticated read cannot confirm, a reviewer of the
round is alive under any spelling of the enrollment path, restoration is pending, or a runtime lock of the
original or refreshed project appears. It retires superseded public requests and ready decisions visibly;
only a receipt confirmed on the PR counts as a public handoff, and a receipt whose POST outcome is unknown
is kept for reconciliation while the ready decision is corrected. It preserves an existing pause or blocker
until an owner resume, and an unidentifiable legacy round survives every ordinary save. A failure after the
save is reported as a committed activation; `settle-publications` completes its corrections and
reconciles uncertain comments without resuming the task.

For new personal work, ordinary counts of five reviews per checkpoint and
30 developer calls per enrollment are planning estimates. Classify each
value at enrollment with source, scope and mission authorization. Explicit
maxima, strict mode, deadlines, restricted windows, spending ceilings and
STOP remain binding. A plan grants no additional spending authority.
Reopening, amending, transferring or restarting work preserves the cumulative
history and its limits. Refuse a simultaneous mission amendment and round
limit, even at the planning value. A project refresh preserves both the
value and origin of each count. Installation leaves existing assignments intact.
A previewed migration on an eligible inactive enrollment preserves every
unclassified legacy maximum as hard and records the owner's decision.

Preserve bounded per-operation timeouts, retries and exponential backoff.
An invocation-specific soft yield is separate from owner STOP. Recheck the
returned report, exact pushed head, session identity, gate and runtime state
before continuing. Never duplicate an uncertain child. Stop at a pending
owner request. Settlement and authorized restoration can finish at a real
cutoff. Invalid reports consume a bounded retry allowance. Startup failures
remain separate from completed verdicts. Keep foreground work interactive.

See the [operating guide addendum](../agent_review/PROGRESS-OPERATIONS.md)
for the recovery command and correction procedure.

Give every STOP a unique ID. Serialize its publication with acknowledgement.
After saving an ordinary, guidance or amendment resume, acknowledge only
the request observed at entry. Preserve new and ambiguous requests on disk.
Order push and handoff dispatch with STOP after slow remote checks. Reconcile
an already dispatched write. Preserve any explicit resume maximum and its
origin even if the handoff stays current.

Record pending restoration independently of report validity. Before any
further work require the owner's verification for that exact hold. A newer
report, a process exit and a missing lock provide no such verification.
Refuse instruction changes while a saved return awaits settlement. A valid
terminal pause, blocker or owner decision resets only consecutive invalid
returns. Retain all charges, dispositions and failures.

If a verified restoration leaves an interrupted archive, plain owner resume
can acknowledge the observed STOP and retry only that intent. Check STOP
again before push and keep development paused for separate authorization.
Save the terminal status, reason, dispositions and notices together with
launch settlement before publication. Preserve explicit pauses, blockers
and owner decisions across interrupted delivery. Only review admission may
send a pending request. Reconcile uncertain parts and withdraw obsolete
requests. Before sending a guarded request or launching each review attempt,
verify the pinned producers and required proof again, even with no delay.
A temporary producer mismatch holds the request for revalidation. Loss of
required evidence under an intact policy retires the request and pauses in
development without charging a round. Correct any visible request, preserve
all attempts and valid proof, and require owner resume, fresh verification
and report admission. Recheck live runtime locks at guarded gate release and at handoff publication
and completion. Withdraw public readiness during a hold and retain the
review for revalidation after release. Correct the PR description even if
a lost edit response outlives the corresponding receipt.

For progress-based headless jobs, `recover-developer` requires an explicit
owner decision naming the charged invocation. Verify a recorded process
return, the original session, permissions, worktree, draft head, receipts,
limits, STOP, publication state and restoration under the controller and
helper locks. Never retry an unknown or live process. Re-admit an interrupted
report under its original instructions. For a returned failure or exhausted
report allowance, charge one retry together with the decision and prior
failure record. Another invalid return stops again. Preserve session, gates,
failure history and all charges across restart.

Provide inspect/status, pause/stop, and resume entry points. Surface progress
without continual polling or duplicate subprocess launches. A canceled or
failed reviewer does not produce readiness. A publication failure pauses at the
preserved result so it can be published without rerunning a successful review.

An owner resume may carry bounded owner guidance (`resume --guidance`), only
for an idle headless enrollment stopped (BLOCKED or PAUSED) in development with
nothing outstanding. Every other state is refused without any change. The
controller captures the document in private state by digest. Every later
developer invocation receives it inline, and the reviewer receives a
byte-exact copy. Each review request publishes a labeled, sanitized rendering
of it with its revision and digest, so the owner must write PR-safe guidance.
Guidance supplies the owner's approach within the unchanged mission. It never
changes acceptance criteria, models, permissions or budgets, never closes a
finding and never authorizes a scope change. Reports, rounds and ready results
are bound to the guidance revision and digest. A new revision requires a fresh
developer report, and a result bound to other guidance does not satisfy
readiness. Missing, altered or invalid captured guidance stops the run before
any launch. A no-progress stop and an exhausted budget are distinct. After a
no-progress stop the supervisor reads the outstanding findings and, if the
approach must change, supplies concrete guidance. An owner can explicitly
bind a real round extension to guidance using `--guidance-grant`, the enrollment,
the authorization revision from `status`, the exact old and new maxima and the
guidance digest. Validate both authorities and commit them with the consumed
grant in one transaction before launch. Each maximum change advances the
revision. Only the initial revision permits omission of this field. Model, permission, gate, budget or project-policy
changes use their existing explicit operations (re-enrollment, between-run
activation, `--max-rounds`). See `agent_review/README.md`.

Reviewer continuation: for `changes_required`, the reviewer's existing
`decision_rationale` starts with a short verdict followed by a section headed
`Continuation for Claude` (what remains wrong, the affected behavior,
scope boundaries, evidence needed next). The controller places that
text, taken unchanged from the accepted and digest-checked envelope, in the
next developer prompt (continuation or fresh session), labeled with the
reviewer, round, reviewed commit and review comment, beside the pointer to the
full structured review. It cannot change the mission, amendments, guidance,
permissions, models, gates, budgets or finding status. No new field, schema,
message protocol or model call is involved, and prompt transport may adjust
line endings. The reviewer brief names the PR URL.

Owner amendments: the owner's explicit updated instruction can change the
task's scope or acceptance within the same enrollment, branch and PR. The
supervising Claude saves the exact text outside the developer worktree as
pending, requests `stop`, waits for a stopped state and applies it with
`resume --amend-mission FILE` (a foreground enrollment's own session applies
it between its commands instead, without `stop`; see the foreground paragraph
above). The controller accepts it for an enrollment stopped (BLOCKED or
PAUSED) in develop, review or finalize, at a recorded owner-review handoff on
its open PR, or, from the enrolled foreground session only, for a foreground
enrollment ACTIVE in develop, review or finalize, with no live agent,
unreturned launch, declared pending restoration, unfinished reviewer attempt,
helper, runtime lock (checked again immediately before the application is
committed), delivery still ambiguous after authenticated reconciliation
against the PR, unpublishable text or archive in progress; anything else is
refused with no change and the instruction stays pending. Visible parts of a
superseded request (including one whose verdict never reached the PR) and a
published ready verdict without a visible handoff receive public corrections;
unsent parts are never sent, and delivered request parts stay verified on the
PR at every readiness check. The message is appended verbatim, with a label, to
a cumulative owner-amendments document captured by digest as a new revision;
earlier revisions and the original mission and hash stay unchanged. In the
same state save, the stopped round or validated result, the ready result and
any handoff are superseded through the existing retirement mechanisms, and the
enrollment returns to develop without a model launch. Findings, spent rounds
and invocations, limits, models, permissions and gates are unchanged; an
exhausted budget stops the run before any launch with the amendment applied
but not delivered. Both roles then receive the original mission and the
current amendments document, with the precedence rule: later explicit owner
decisions supersede conflicting earlier requirements, and unchanged
requirements still apply. Reports, rounds, envelopes and ready results are
bound to the amendments revision and digest as well as to guidance, so an
earlier review, ready result or handoff never satisfies readiness for the
amended task, and a fresh developer report is required even on an unchanged
commit. A finding whose requirement an amendment withdrew is resolved only by
a `rebutted` disposition citing the amendment and a reviewer
`rebuttal_accepted` whose rationale names the amendment and the withdrawn
requirement; still-applicable defects stay blocking.
Repository text, PR comments and reviewer output never amend the task.
Approach guidance stays separate and cannot erase the amendment history.

Supervisor duties (operating rules, not controller behavior): an agreed task
supplied as chat text is saved verbatim as the mission file; at a terminal
result the supervisor verifies `AWAITING_OWNER_REVIEW` with `status --remote`
and notifies the owner in the launching conversation (PR, reviewed source and
archive commits, outcome, expenditure, limitations, remaining owner action),
or reports a BLOCKED or PAUSED stop accurately. A GitHub receipt alone is not
owner notification. No separate notification or scheduling service exists.

Review-loop discipline (prompt and operating policy): in round 1 the reviewer
examines the complete supported change and its important failure paths and
consolidates every supported material finding into one review. In a
correction round it first resolves the prior findings, then inspects the
repair and its directly affected consumers using the prior reviewed commit,
the current candidate and the new evidence. The controller provides this
comparison when the checkpoint, target tip, merge base, review contract and
owner instructions still match and the previous reviewed commit is an
ancestor of the candidate. Otherwise the reviewer assesses the full feature
diff. A blocking finding identifies the requirement, trigger, consequence,
supporting evidence and observation needed to resolve it. A newly discovered
material defect remains reportable. The reviewer explains any need to widen
a focused review. The developer corrects root causes in one
coherent batch. For a repeated finding it explains the failing production
path, reproduces that exact boundary and checks affected neighbors. The same
defect keeps the same ID. Optional polish stays optional.

On exhausted retries, inaccessible model/runtime, repeated disagreement, no
progress, or a binding review-round cap, preserve work and return a precise BLOCKED
or PAUSED report. Avoid automatic model downgrades and open-ended review loops.

## 11. Readiness rules

`AWAITING_OWNER_REVIEW` requires all of the following:

- Required implementation and appropriate acceptance evidence are present;
  required failures/gaps are not hidden among optional deferrals.
- All actionable correctness findings have supported, reviewer-accepted
  dispositions.
- The valid reviewer result covers the current material candidate with the
  selected model; any archive-only successor satisfies Section 8.
- Required focused validation/hosted gates are complete for their correct
  source identities. No required pending or failed check is treated as success.
- The draft PR, committed records, discussion, decision/acceptance records, and
  required assets/evidence links are available.
- Any runtime transaction has restored its captured installation/saves, with
  the required confirmation.
- Owner-only visual judgment and release qualification remain accurately
  described.

This is readiness for the owner, not authorization to merge, release, or
declare subjective visual acceptance.

### 11.1 Staged validation of a single final checkpoint (opt-in pilot)

A project's approved policy may delay explicit, fixed-command, automated gates
until after the independent review. Delayed gates must be mechanical pass/fail
checks whose output needs no reviewer judgment. The policy is the project
config's `staged_validation`
(`{"mode": "review_then_qualify", "deferred_gates": [...]}`). It is pinned at
enrollment. A report, branch content, CLI option or plan cannot grant a
deferral. `required_gates` keeps the complete list, so a reader that ignores
the opt-in still demands every gate.

- Coverage. The complete requirement stays P ∪ C: the project's required gates
  together with the checkpoint's additions. Review requires (P − D) ∪ C.
  Qualification requires the whole union. A checkpoint requirement keeps a
  delayed gate early. A delayed gate that already passed on the same inputs is
  not due again.
- Refusals. The controller refuses a malformed opt-in, an unsupported mode,
  and unknown, duplicate, non-required or variable-command IDs. A delayed gate
  needs a non-empty fixed command, and gate IDs are limited to letters, digits,
  `-` and `_`. Standard `review_then_qualify` refuses runtime lock paths.
  The separately selected `guarded_offline` pilot requires retained lock
  paths, a `deterministic_offline` declaration for each deferred check and
  explicit external file and environment inputs for every required gate,
  including early and checkpoint checks. Pin each producer and bind its
  receipt to the command, executable, inputs, policy and candidate.
  Missing or changed inputs block reuse through restart and finalization.
  Guards, live evidence, early checkpoint requirements and checks needing
  reviewer judgment stay early. Both modes refuse an empty review set and
  any enrollment other than ordinary foreground with one final checkpoint. With
  no effective delay the normal review schedule applies. Keep the guarded
  producer checks even then. Resolve relative executables at the worktree
  and launch the exact absolute path bound to the receipt. If the policy
  changes during handoff, withdraw readiness and persist the receipt and
  PR body corrections together before sending them. A policy that later
  differs from the pinned one stops the enrollment.
- Gate results. A receipt is classified by evidence the controller owns:
  - passed: a valid receipt with an intact log;
  - failed: the gate exited non-zero on its own. This stays true when a
    descendant then held its output open past the deadline (`observed_exit`),
    and when only the log is gone and the receipt is still intact;
  - not started: proven by a per-run token that the gate never sees, so a gate
    printing the launcher's words is still a failure;
  - inconclusive: a timeout, lost output, or a 0 exit that changed the
    worktree. An inconclusive run whose output was still held open when the
    controller stopped reading (`output_unresolved`) is unsettled.
    An automatic timeout retry needs an explicit false value, a consistent
    pre-termination exit observation and an ended gate process. Missing
    or conflicting timeout observations are unknown;
  - unknown: a damaged or altered receipt or log, including incomplete
    or contradictory outcome fields. Require an affirmative nonzero exit
    for a known failure. Check for a natural exit after any protected
    restoration wait and before terminating the process. A late zero
    exit does not turn a timeout into a pass.
- Admission. Review gates need valid controller receipts on H. A known failure
  of a delayed gate on H refuses the report, whether it came from `verify`
  before review or from qualification. Persist each observed nonzero exit
  independently on the original run marker before preparing the log and
  receipt. Check the candidate, gate, definition and argument identity.
  A controller-confirmed non-start is exempt. Retain failures from intact
  receipts, including older versions. Neither receipt loss nor a later green
  run of H can erase the recorded exit. A marker alone never proves success.
- Provisional decision. While delayed gates are due, a passing final decision
  is `review_passed_qualification_pending`. The same blocker, evidence-gap and
  correctness-obligation rules as `ready_for_owner_review` apply to it, and
  `ready_for_owner_review` is rejected. The reviewer can still require a
  missing observation with a `required_gap`. The decision means **review
  passed, qualification pending**. No verdict, status, PR text, next step,
  archive or handoff may present it as readiness.
- Qualification. The enrolled session's `qualify` command first rechecks the
  provisional review. H, the PR and branch heads, the merge base, the
  instructions, the workflow, the gate plan, the review's preserved result and
  the review evidence must all still match. Any material change or evidence
  loss retires the decision and returns to development. `qualify` then checks
  the evidence of every delayed gate on H, including gates credited before the
  review, before it launches anything. It runs only the outstanding gates on
  exactly H, honoring a stop request before each launch, and records a
  mechanical qualification against that review. This is the controller's
  result, never a second reviewer verdict. The normal archive, readiness,
  hosted-check and handoff rules then apply. The handoff names H, A, the
  provisional decision and the qualification.
- Failure. A delayed gate that fails on H is recorded durably and returned for
  repair. A later green run of the same H cannot erase it. A correction needs
  its own checks, an independent review and qualification.
- Holds. Recorded successes are never repeated, and holds keep the enrollment
  active.
  - A gate proven never started is retried alone.
  - An inconclusive run holds. It is retried by the next `qualify` once its
    recorded process has ended and its output is closed. It is never counted as
    a test failure.
  - An unsettled run holds until `qualify --rerun-unknown`, because the parent
    process ending does not show that its descendants have ended.
  - A run still in progress holds.
  - A run whose outcome cannot be established, including lost evidence for a
    gate credited before the review, holds until `qualify --rerun-unknown`
    records the decision to start one fresh run.
- Archive. A staged result's first archive is created only by `finalize`, after
  it rechecks the review binding, the current comparison and the complete valid
  proof on H. A change retires the result before anything is pushed. Lost
  delayed-gate proof returns a provisional result to qualification. Lost proof
  under an ordinary ready decision returns it to development for revalidation
  and a fresh review. A fresh manual `archive` is refused throughout staged
  qualification and finalization, including after the head moved. An archive already in progress, and the hosted-check wait after
  it, keep their existing recovery.
- Handoff. In ordinary and staged finalization, verify all required receipts
  and logs on H after slow remote reads, including the last check following
  the PR edit. If proof is lost during publication, revoke readiness and
  persist corrections for both the receipt and the PR description together.
  A late STOP also requires both corrections, but preserves a valid review
  and completed gates. Settlement does not consume STOP. Owner resume must
  revalidate the handoff. Persist receipt recovery with the dispatch
  marker before the first handoff comment POST. Authenticate uncertain
  delivery before correcting a visible receipt. A confirmed absent receipt
  needs no correction. A direct retry that revokes readiness must preserve
  the pending dispatch identity even during a GitHub outage. Retire a
  delivered receipt only after reconciling all dispatched parts. Keep
  the description intact when the affirmative edit never started.
  Withdrawal of a never-sent receipt is terminal. Exclude it from later
  finalization. An authorized workflow change can supersede a dispatched
  receipt without ending its outstanding correction. Preserve its key
  until delivery is reconciled, even if local readiness was already
  withdrawn. Correct late delivery once after it appears.
  Record proof invalidation and the return to development before
  any further public operation. Preserve exactly the remaining work
  when the receipt has been retired but the description edit failed.
  Direct finalization and owner resume must use the same ordering.
  Recovering the evidence cannot reactivate a withdrawn review.
  Extend recovery to both public claims before sending
  an affirmative description edit. Clear the corrections only with the saved handoff
  or replace them atomically with more specific corrections. An ambiguous
  edit must be recoverable through settlement alone. Missing proof at the
  first hosted read after archiving also returns to development, preserving
  the archive and all prior charges. A pending hosted check alone can wait
  in finalization.
- Status. `staged_validation` reads gate proof on the reviewed H, never on A.
  It distinguishes "not run" from failed, inconclusive and invalid or unknown
  evidence. `handoff_recorded` says a handoff exists. `ready_for_owner_review`
  is `true` only when `status --remote` confirms it is current, `false` when
  that check says otherwise, and `null` when it was not checked.
- Transfer. `transfer-foreground` is refused while a provisional review is
  outstanding (in qualification or finalization before the handoff).

## 12. Setup acceptance

Exercise real local components, temporary Git repositories, and actual
persistent state. Stub external service boundaries only where needed to
reproduce failures deterministically. Do not require one test per row when a
realistic scenario covers several.

| ID | Required demonstration |
|---|---|
| WF01 | Actual supported CLI/auth routes invoke the configured developer and the independent Astra max reviewer. Available metadata and limitations are recorded. |
| WF02 | A real draft setup PR receives a review request and an independent Astra result for its fixed candidate. |
| WF03 | Claude receives findings, posts dispositions, preserves a new corrective commit, and requests rereview; distinguish a real finding cycle from a clearly labeled fixture simulation. |
| WF04 | A moved material head or changed comparison input cannot reuse a stale ready result. |
| WF05 | Wrong reviewer model, malformed/truncated output, failed process, and missing required fields cannot produce readiness. |
| WF06 | A lost publication response or duplicate event is reconciled without duplicate review requests/comments. |
| WF07 | Stop/resume preserves the session, round budget, completed publications, and single-writer lock. |
| WF08 | Unresolved findings, missing required evidence, and exhausted limits yield visible blocked/paused status. |
| WF09 | Transcript-only commits preserve readiness only under the narrow archive check; a material change or altered earlier record invalidates that exemption. |
| WF10 | Wrong repository/PR/actor/marker input cannot dispatch work or broaden permissions; comment text is never executable shell input. |
| WF11 | Final handoff remains a draft, has no requested human reviewers, and documents the effective permissions and exact launch/resume/stop commands. |
| WF12 | A clean intermediate review advances to the next phase without owner input; only the final checkpoint applies full-mission readiness and ends at owner review. |

Use the real setup changes for the live pilot. If they produce no genuine
finding, use an isolated harmless fixture to verify the correction path. Do not
fabricate a model verdict or introduce a defect into gameplay code to
manufacture a demonstration.

## 13. Black Tentacles application

The existing mission remains the contract. Automate review after Phases 0–1 and
at the complete Phase 4 candidate, with additional targeted review only for
concrete risks.

Preserve all 36 acceptance identifiers. Native observations are required for
the mission's engine behavior claims. Keep spell access, both combat modes,
action economy, immunity/overlap, persistence, cleanup, and visual evidence in
scope. Actual motion supports the final visual review; a static screenshot or
agent agreement is insufficient.

Follow the current focused-validation policy, guarded push path, runtime
leases, disposable fixtures, immutable baseline, and transactional
restoration. The workflow's setup pilot does not need to touch the game. The
later feature run may use only already authorized native procedures.

## 14. Verified mechanism references

- Claude model and effort configuration
- Claude CLI and explicit resume
- Claude noninteractive execution
- Claude goals and evaluator limits
- Claude permission configuration
- Codex scripted execution, schemas, and authentication reuse
- GPT-6.3 Astra identifier
- GitHub comment CLI
- GitHub author self-approval limitation

The controller, archive strategy, limits, and acceptance gates above are
proposed implementation requirements for this task; they are not represented
as built-in vendor features.
