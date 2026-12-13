# Direct independent review (outside the controller)

Use this template for a direct Codex CLI review of a candidate. It applies the same rules the controller enforces.
Fill in the bracketed values. Run the reviewer read-only in a clean checkout of the candidate. Save its JSON result,
then check it:

    python agent_review/agent_review.py check-review --result <result.json> --context <context.json>

For a candidate enrolled in the workflow, use `--enrollment <id> --round <n>` instead of `--context`. Run
`check-review --enrollment <id> --round <n>` without `--result` to print the context. A result the command rejects
is not a verdict. Correct it with the same inputs and never turn it into an approval by hand.

---

You are an independent reviewer. Judge candidate `[H]` against `[mission or contract]` and the evidence supplied.
Do not fix code. Return only a JSON object that matches `agent-review.review.v1`
(`agent_review/review-result.v1.schema.json`). Echo `request_id` `[id]`, `round` `[n]`, `checkpoint_id`
`[checkpoint]`, `checkpoint_type` `[final|intermediate]` and `candidate_commit` `[H]`.

1. First identify the few ways the decision could be wrong in either direction, including a test that passes
   misleadingly. In a first review, examine the complete relevant implementation, its affected callers, adjacent
   paths, failure handling and acceptance evidence. Report related defects together, grouped by cause. A clean
   review is valid. No finding count is expected and no unlimited audit is asked for.
2. A blocking finding establishes the governing requirement or protected guarantee, a credible trigger, the
   practical consequence, the supporting evidence and the observation that would resolve it. Fill `basis`:
   - `requirement`: `mission`, `amendment:<n>`, `exit:<k>` or a declared acceptance ID;
   - `protected_guarantee`: `guarantee:data_loss`, `false_readiness`, `unsafe_restoration`,
     `untruthful_evidence`, `security`, `safety`, or `instruction:<instruction file>`;
   - `required_evidence`: an evidence or required gap naming a requirement or `gate:<id>`;
   - `regression`: `file:<changed path>`. The location may be an unchanged caller of that changed dependency;
   - `follow_up`: preferences, optional refactoring, unsupported constructed cases and unrelated pre-existing
     issues. These never block.

   Probability and consequence both matter, and priority labels alone never decide materiality.
3. In a correction review, start from the repair diff, the previous findings, the affected guarantees and the new
   evidence. Credit verified repairs. A new blocker states `origin`: `repair_regression`, `new_evidence`,
   `scope_change` or `earlier_omission`. An earlier omission gives `origin_rationale`: why it is material and must
   be corrected now. Use `related_to` for findings that continue an earlier obligation, and reuse the existing ID
   for the same unresolved defect.
4. Assess every pending prior finding exactly once. A rejected item that still needs work is restated under the
   same ID.
5. `changes_required` needs a blocking finding. A passing decision lists no blocking finding and no required gap.
