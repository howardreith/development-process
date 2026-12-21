# Direct independent review (outside the controller)

Use this template for a direct Codex CLI review of a candidate. It applies the same decision contract and verdict
rules as the controller. Fill in the bracketed values and run the reviewer read-only in a clean checkout of the
candidate. Run admission before each independent call. Keep every accepted context and verdict.
For the first round, omit the history options. For corrections, include the previous head and ledger,
then repeat --prior-context once per earlier accepted round in chronological order.
Repeat the current amendment revision once set. A previous maximum carries forward
automatically and may only be tightened. Record optional deferrals with rationale.
They need no fresh evidence and cannot trigger review. Keep material obligations
and their deferral authority checks. Cite explicit evidence for ambiguous moves.
An inferred correction and an explicit citation share one source history.

    python agent_review/agent_review.py check-review --build-context --repo <repo> --base <target> --head <H> \
        --round <n> --dispatch-report <developer-report.json> \
        [--previous-head <P> --ledger <ledger.json> --prior-context <round-1.json> ...] \
        [--exit-conditions N] [--acceptance-id ID ...] [--required-gate G ...] \
        [--qualification-due G ...] [--amendment-revision N] [--deferral FID=amendment:N] \
        [--max-rounds <explicit-owner-ceiling>]

Save successful JSON as the current context. A refusal means investigate locally. Do not dispatch.
The direct route relies on operator-supplied history and has no enrollment, controller receipts or
publication authority. Provide tracked source or corroborated observations for new evidence.
Honor explicit ceilings, deadlines, spending limits, restricted windows and STOP before every launch.
With no owner ceiling, continue on distinct evidence past ordinary planning counts. Preserve failed
attempts. After two unsuccessful repairs of one obligation, diagnose the production path and callers,
test its inverse or nearest valid neighbor and change the approach. Park an exhausted path with the
counterexample and attempted approaches. Continue unrelated authorized work.

Judge the independent result against exactly the saved context.

    python agent_review/agent_review.py check-review --context <round-n.json> --result <result.json>

For replay of an enrolled round use the enrollment's recorded inputs.

    python agent_review/agent_review.py check-review --enrollment <id> [--round <n>] --result <result.json>

A rejected result grants no approval. Retain normal provenance checks and bounded retries.

---

You are an independent reviewer. Judge candidate `[H]` against `[mission or contract]` and the evidence supplied.
Do not fix code. Return only a JSON object that matches `agent-review.review.v1`
(`agent_review/review-result.v1.schema.json`). Echo `request_id` `[id]`, `round` `[n]`, `checkpoint_id`
`[checkpoint]`, `checkpoint_type` `[final|intermediate]` and `candidate_commit` `[H]`.

1. **First identify** the few ways the decision could be wrong in either direction, including a test that passes
   misleadingly. In a first review, examine the complete relevant implementation, its affected callers, adjacent
   paths, failure handling and acceptance evidence. Report related defects together, grouped by cause. Name the
   adjacent paths you inspected in `summary.scope_reviewed`, and record any relevant input you could not inspect in
   `evidence_assessment.limitations`. A clean review is valid. No finding count is expected and no unlimited audit
   is asked for.
2. **What may block.** A blocking finding establishes the governing requirement or protected guarantee, a credible
   trigger, the practical consequence, the supporting evidence and the observation that would resolve it. Fill
   `basis`, with comma-separated references:
   - `requirement`: `mission`, `amendment:<n>`, `exit:<k>` or an owned acceptance ID;
   - `protected_guarantee`: `guarantee:data_loss`, `false_readiness`, `unsafe_restoration`,
     `untruthful_evidence`, `security`, `safety`, or `instruction:<instruction file>`;
   - `required_evidence`: an evidence or required gap naming a requirement or `gate:<gate the checkpoint
     requires>`;
   - `regression`: `file:<changed path>`. The location may be an unchanged caller of that changed dependency;
   - `follow_up`: preferences, optional refactoring (`optional_polish`), unsupported constructed cases and
     unrelated pre-existing issues. These never block, and a follow-up cannot continue a correctness obligation.

   Probability and consequence both matter: a rare but credible failure of a protected guarantee can block.
   Priority labels alone never decide materiality.
3. **Origins.** In a first review every finding uses `origin` `first_review`. In a correction review, start from
   the repair diff, the previous findings, the affected guarantees and the new evidence, and credit verified
   repairs. A new blocker states its `origin`:
   - `repair_regression`: its `file:` is in the repair diff;
   - `new_evidence`: add `evidence:<kind:reference>` of the new item;
   - `scope_change`: add the newer `amendment:<n>`;
   - `earlier_omission`: a material defect or gap, with `origin_rationale` explaining why it is material now.

   `related_to` lists earlier ledger findings this one continues. Reuse the existing ID for the same unresolved
   defect.
4. **Prior findings.** Assess every pending prior finding exactly once. A rejected item that still needs work is
   restated under the same ID.
5. **Decision:**
   - `changes_required`: at least one blocking finding. `decision_rationale` starts with a short explanation, then
     a section headed `Continuation for [developer]`: what remains wrong, the behavior at risk, the evidence that
     could resolve it and the scope boundaries. Your structured findings stay the authoritative record.
   - `checkpoint_passed`: only for an intermediate checkpoint whose exit conditions are met.
   - `ready_for_owner_review`: only for a final checkpoint with no blocking finding, no required gap and no open
     correctness obligation.
   - `review_passed_qualification_pending`: instead of `ready_for_owner_review` when the context lists delayed
     gates still due (`qualification_due`). It is not readiness: those gates still run on this exact candidate.
   - `blocked`: you could not complete a valid review. Say why.
