# Agent-review continuation: $mission_title

Work authority at dispatch (controller record)
$work_authority

A planning landmark is advisory. Honor every hard ceiling, deadline, STOP and
capacity limit. Time, review count and an unchanged result cannot settle a finding.

$situation

$correction

You remain the developer for draft PR #$pr_number in `$worktree`
(branch `$branch`). The working rules from the start of this session still
apply: guarded push only (`$push_command`), focused validation with honest
limits, no edits to workflow, transcript, instruction or policy files, no
weakening of requirements, stop file `$stop_file`, and no GitHub posting.
Required gates for this checkpoint: $required_gates — run each on the final
committed candidate with `$verify_command <gate>`; receipts do not carry over
to a new commit.
Shell permissions match the start of each command: run one simple command per
call (no `cd`, `&&`, `;` or pipes). Allowed prefixes:
$allowed_commands

Mission (sha256 `$mission_sha256`): `$mission_path`

$amendments

$guidance

$continuation

## Active checkpoint: `$checkpoint_id` ($checkpoint_type)

Scope: $checkpoint_scope

Exit conditions:
$exit_conditions

Later checkpoints:
$later_checkpoints

## Self-review before submission

$developer_self_review

## Findings

For every pending finding, decide on the evidence:
- `fixed`: correct it in new commits (never amend or rewrite history), run the
  failing reproduction and affected neighbors first, and cite the commits and
  evidence.
- `rebutted`: the finding is wrong; give concrete evidence (file/line, test,
  observation). The reviewer decides whether to accept it. Also use
  `rebutted` for a finding that was valid under an earlier task revision
  when a specific owner amendment withdrew its requirement: cite the
  amendment's label and explain which requirement changed. That is not a fix
  and not a false positive.
- `deferred_optional`: only for genuinely optional work (a follow-up or
  optional polish), with rationale. Record it even though no fresh evidence is
  required and it earns no review. A correctness obligation cannot be deferred.
  Deferring a blocking gap requires the authorizing owner amendment.
- `unresolved_blocker`: you cannot resolve it; explain precisely.
Do not silently drop a finding or mark your own rebuttal accepted.

Choose the repair design. Use focused tests while iterating, then run the
required gates on the completed candidate. For a missing observation, obtain
the evidence on that candidate or report the precise verification blocker.

Correct root causes in one coherent batch. For a repeated finding, explain the
failing production path, reproduce that exact boundary and check affected
neighbors. A test that supplies the answer, bypasses the real orchestration, or
only tests a neighboring condition does not establish the fix. Optional polish
remains optional; do not grow generic recovery or compatibility infrastructure
to satisfy speculative findings.

When done, return the structured report (`agent-review.developer.v1`) with
`status` `checkpoint_ready`, `candidate_commit` equal to the pushed clean HEAD,
`checkpoint_id` `$checkpoint_id`, a disposition for every pending finding,
validation results and `runtime_restoration`.

## Safe continuation

Check both the owner STOP file and this invocation's yield file ('$yield_file').
STOP wins. Finish protected restoration, report the exact state and pause.
When only yield is requested, finish settling the current coherent checkpoint.
Return checkpoint_ready only with valid receipts on the pushed commit.
A blocked operation, lost receipt or uncertain restoration must be reported.

$progress_instructions
