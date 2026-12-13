"""Review policy: when a reviewer result is a valid verdict, and when a developer report justifies another review.

Pure functions over plain data (protocol sections 5, 6 and 11). The controller's review rounds and the read-only
`check-review` command (direct CLI reviews) apply the same rules through `semantic_problems`. Nothing here judges or
parses finding prose: the decisions use structured fields, the prior findings ledger, changed-file lists and the
references the controller supplies in the context.

Materiality. A finding that blocks readiness, or a `defect` that is not a follow-up (a correctness obligation the
candidate must resolve), needs a `basis`:
- `requirement`: `reference` names the governing requirement: `mission` (the authenticated mission), `amendment:<n>`,
  `exit:<k>` (the checkpoint's exit conditions) or an acceptance ID the enrollment declares;
- `protected_guarantee`: `guarantee:<name>` (data loss, false readiness, unsafe restoration, untruthful evidence,
  security, safety) or `instruction:<path>` (a configured repository instruction file);
- `required_evidence` (an evidence or required gap): a requirement reference or `gate:<id>` (a declared gate);
- `regression`: `file:<path>`, a file the change modified. The affected place (`location`) may be an unchanged
  caller of that changed dependency;
- `follow_up`: preferences, optional refactoring, unsupported constructed cases and unrelated pre-existing issues.
  It never blocks and never becomes an obligation; an existing obligation cannot be relabelled as one.
It also needs a credible trigger, a practical consequence, supporting evidence and the observation that resolves it.
Priority labels play no part. A rare failure of a protected guarantee can block.

Correction rounds. A new blocking finding states its origin: a regression in the repair (`file:` names a file of
the repair diff), newly available evidence, an authorized scope change (a newer amendment revision) or a material
earlier omission (with the reason it must be corrected now). `related_to` links a finding to the findings it
continues, so repeated failed repairs of one obligation stay visible under changing IDs.

Dispatch. A report on the same substantive candidate as a rejected one needs a specific evidence delta that is new
by deterministic comparison; reworded, repeated or regenerated evidence earns no review.
"""
import re

DECISIONS_BY_TYPE = {
    "intermediate": {"changes_required", "checkpoint_passed", "blocked"},
    "final": {"changes_required", "ready_for_owner_review", "review_passed_qualification_pending", "blocked"},
}
STAGED_DECISION = "review_passed_qualification_pending"
PASSING = ("checkpoint_passed", "ready_for_owner_review", STAGED_DECISION)
POSITIVE_ASSESSMENTS = {"fix_verified", "rebuttal_accepted", "deferral_accepted"}
REJECTING_ASSESSMENTS = {"fix_rejected", "rebuttal_rejected", "deferral_rejected", "still_open"}
COMPATIBLE_ASSESSMENTS = {
    "fixed": {"fix_verified", "fix_rejected", "still_open"},
    "rebutted": {"rebuttal_accepted", "rebuttal_rejected", "still_open"},
    "deferred_optional": {"deferral_accepted", "deferral_rejected", "still_open"},
    "unresolved_blocker": {"still_open"},
    None: {"still_open"},
}
BASIS_KINDS = ("requirement", "protected_guarantee", "required_evidence", "regression", "follow_up")
ORIGINS = ("first_review", "repair_regression", "new_evidence", "scope_change", "earlier_omission")
GUARANTEES = ("data_loss", "false_readiness", "unsafe_restoration", "untruthful_evidence", "security", "safety")
MATERIAL_CATEGORIES = ("defect", "required_gap", "evidence_gap")
EVIDENCE_KINDS = ("gate", "source", "contract", "observation")
BASIS_FIELDS = ("kind", "reference", "consequence", "evidence", "origin", "origin_rationale", "related_to")


def basis_of(finding):
    basis = (finding or {}).get("basis")
    return basis if isinstance(basis, dict) else {}


def is_follow_up(finding):
    return basis_of(finding).get("kind") == "follow_up"


def imposes_obligation(finding):
    """The candidate must resolve it: it blocks readiness, or it is a defect that is not a follow-up."""
    return bool(finding.get("blocks_readiness")) or (finding.get("category") == "defect" and not is_follow_up(finding))


def entry_obligation(entry):
    """A ledger entry's correctness obligation. Recorded at acceptance; entries written before bases existed are
    obligations by category."""
    if entry.get("correctness_obligation"):
        return True
    finding = entry.get("finding") or {}
    return entry.get("category") == "defect" and not is_follow_up(finding)


def tokens(reference):
    return [t.strip() for t in re.split(r"[,\s]+", reference or "") if t.strip()]


def _changed(token, files):
    return token.startswith("file:") and token[5:] in set(files)


def basis_problems(f, ctx, new_blocker):
    """Why one finding's basis is not acceptable (empty: acceptable)."""
    fid, basis, problems = f["id"], basis_of(f), []
    if f["category"] in ("optional_polish", "question") and f["blocks_readiness"]:
        problems.append(f"{fid}: {f['category']} cannot block readiness")
    if basis.get("kind") not in BASIS_KINDS:
        return problems + [f"{fid}: basis.kind must be one of {', '.join(BASIS_KINDS)}"]
    if basis.get("origin") not in ORIGINS:
        problems.append(f"{fid}: basis.origin must be one of {', '.join(ORIGINS)}")
    related = basis.get("related_to")
    if not isinstance(related, list) or not all(isinstance(r, str) for r in related):
        problems.append(f"{fid}: basis.related_to must be a list of finding IDs")
    else:
        known = set(ctx.get("ledger") or {}) | set(ctx.get("result_ids") or ())
        for rid in related:
            if rid == fid or rid not in known:
                problems.append(f"{fid}: related_to names {rid!r}, which is not another finding of this review "
                                "or its ledger")
    if is_follow_up(f):
        if f["blocks_readiness"]:
            problems.append(f"{fid}: a follow_up never blocks readiness")
        if entry_obligation((ctx.get("ledger") or {}).get(fid) or {}):
            problems.append(f"{fid}: a correctness obligation cannot be relabelled as a follow_up")
        return problems
    if not imposes_obligation(f):
        return problems
    for field, value in (("trigger", f["trigger"]), ("requested_evidence", f["requested_evidence"]),
                         ("basis.reference", basis.get("reference")), ("basis.consequence", basis.get("consequence")),
                         ("basis.evidence", basis.get("evidence"))):
        if not isinstance(value, str) or not value.strip():
            problems.append(f"{fid}: a blocking finding needs {field} (requirement, trigger, consequence, evidence "
                            "and the observation that resolves it)")
    refs = tokens(basis.get("reference"))
    requirements = set(ctx.get("requirement_refs") or ())
    kind = basis["kind"]
    if kind == "requirement":
        bad = [t for t in refs if t not in requirements]
        if bad or not refs:
            problems.append(f"{fid}: a requirement basis must reference {sorted(requirements)} (got {bad or 'none'})")
    elif kind == "protected_guarantee":
        good = [t for t in refs if (t.startswith("guarantee:") and t[10:] in GUARANTEES)
                or (t.startswith("instruction:") and t[12:] in set(ctx.get("instruction_files") or ()))]
        if not good:
            problems.append(f"{fid}: a protected_guarantee basis must reference guarantee:<"
                            + "|".join(GUARANTEES) + "> or instruction:<configured instruction file>")
    elif kind == "required_evidence":
        if f["category"] not in ("evidence_gap", "required_gap"):
            problems.append(f"{fid}: a required_evidence basis belongs to an evidence_gap or required_gap")
        gates = set(ctx.get("gates") or ())
        if not refs or any(t not in requirements and not (t.startswith("gate:") and t[5:] in gates) for t in refs):
            problems.append(f"{fid}: a required_evidence basis must reference a requirement or gate:<declared gate>")
    elif kind == "regression":
        changed = list(ctx.get("changed_files") or ()) + list(ctx.get("repair_files") or ())
        if not f["location"].get("file"):
            problems.append(f"{fid}: a regression names its affected location")
        if not any(_changed(t, changed) for t in refs):
            problems.append(f"{fid}: a regression basis must name the changed file it comes from (file:<path> of "
                            "the reviewed change), even when the affected caller is unchanged")
    if new_blocker and ctx.get("correction"):
        problems += origin_problems(f, ctx)
    return problems


def origin_problems(f, ctx):
    """A new blocker in a correction review: its origin must be one the controller can check."""
    fid, basis = f["id"], basis_of(f)
    origin = basis.get("origin")
    if origin == "first_review":
        return [f"{fid}: a new blocker in a correction review must state its origin (repair_regression, "
                "new_evidence, scope_change or earlier_omission)"]
    if origin == "repair_regression":
        if basis.get("kind") != "regression" or not any(_changed(t, ctx.get("repair_files") or ())
                                                        for t in tokens(basis.get("reference"))):
            return [f"{fid}: a repair_regression is a regression basis naming a file of the repair diff"]
    elif origin == "new_evidence":
        if not ctx.get("new_evidence"):
            return [f"{fid}: new_evidence origin, but this round brought no new evidence"]
    elif origin == "scope_change":
        if (ctx.get("amendment_revision") or 0) <= (ctx.get("previous_amendment_revision") or 0):
            return [f"{fid}: scope_change origin, but the owner amendments did not change since the previous review"]
    elif origin == "earlier_omission":
        problems = []
        if f["category"] not in MATERIAL_CATEGORIES:
            problems.append(f"{fid}: an earlier omission can block only as a defect, required_gap or evidence_gap")
        if not (basis.get("origin_rationale") or "").strip():
            problems.append(f"{fid}: an earlier omission must explain why it is material and must be corrected now")
        return problems
    return []


def semantic_problems(result, ctx):
    """Every reason the schema-valid `result` is not a valid verdict in context `ctx` (empty: valid). ctx keys:
    request (request_id, round, checkpoint_id, checkpoint_type, candidate_commit), pending_findings, ledger,
    qualification_due, correction, requirement_refs, instruction_files, gates, changed_files, repair_files,
    new_evidence, amendment_revision and previous_amendment_revision."""
    reasons, req = [], ctx["request"]
    ledger = ctx.get("ledger") or {}
    for key in ("request_id", "round", "checkpoint_id", "checkpoint_type", "candidate_commit"):
        if result[key] != req[key]:
            reasons.append(f"echoed {key} {result[key]!r} does not match controller value {req[key]!r}")
    decision = result["decision"]
    passing = decision in PASSING
    if decision not in DECISIONS_BY_TYPE[req["checkpoint_type"]]:
        reasons.append(f"decision {decision} is not valid for a {req['checkpoint_type']} checkpoint")
    due = ctx.get("qualification_due") or []
    if decision == STAGED_DECISION and not due:
        reasons.append(f"{STAGED_DECISION} is available only when staged validation has delayed gates outstanding "
                       "for this candidate; none are")
    if decision == "ready_for_owner_review" and due:  # never an early ready verdict, never rewritten into one
        reasons.append("delayed gates " + ", ".join(due) + " have not run on this candidate: a passing final "
                       f"decision must be {STAGED_DECISION}")
    blocking = [f for f in result["findings"] if f["blocks_readiness"]]
    if passing and blocking:
        reasons.append("a passing decision lists findings that block readiness")
    if passing and result["evidence_assessment"]["required_gaps"]:
        reasons.append("a passing decision lists required evidence gaps")
    if decision == "changes_required" and not blocking:
        reasons.append("changes_required without any finding that blocks readiness")
    for label, text in (("decision_rationale", result["decision_rationale"]),
                        ("summary.delivered_behavior", result["summary"]["delivered_behavior"]),
                        ("summary.scope_reviewed", result["summary"]["scope_reviewed"])):
        if not text.strip():
            reasons.append(f"{label} is blank")
    evidence = result["evidence_assessment"]
    for key, items in evidence.items():
        if any(not item.strip() for item in items):
            reasons.append(f"evidence_assessment.{key} contains a blank entry")
    if passing and not [i for i in evidence["inspected"] if i.strip()]:
        reasons.append("a passing decision names no inspected evidence")
    for a in result["prior_finding_assessments"]:
        if not a["rationale"].strip():
            reasons.append(f"{a['finding_id']}: assessment rationale is blank")
    ids = [f["id"] for f in result["findings"]]
    ctx = {**ctx, "result_ids": ids}
    for f in result["findings"]:
        new = f["id"] not in ledger
        if new and not re.fullmatch(rf"R{req['round']}-F[1-9]\d*", f["id"]):
            reasons.append(f"new finding ID {f['id']!r} does not use the form R{req['round']}-F<n>")
        for field in ("title", "trigger", "expected", "actual", "blocking_rationale", "requested_correction",
                      "requested_evidence"):
            if not f[field].strip():
                reasons.append(f"{f['id']}: {field} is blank")
        reasons += basis_problems(f, ctx, new_blocker=new and f["blocks_readiness"])
    if len(ids) != len(set(ids)):
        reasons.append("duplicate finding IDs")
    for f in result["findings"]:
        if f["category"] == "required_gap" and not f["blocks_readiness"]:
            reasons.append(f"{f['id']}: a required_gap must block readiness (contradictory classification)")
        prior = ledger.get(f["id"])
        if prior and prior.get("status") == "open" and prior.get("blocks_readiness") and not f["blocks_readiness"]:
            reasons.append(f"{f['id']}: an open blocking finding cannot be restated as non-blocking")
    pending = set(ctx.get("pending_findings") or ())
    assessed = [a["finding_id"] for a in result["prior_finding_assessments"]]
    if len(assessed) != len(set(assessed)):
        reasons.append("duplicate prior-finding assessments")
    if pending - set(assessed):
        reasons.append("prior findings not assessed: " + ", ".join(sorted(pending - set(assessed))))
    if set(assessed) - pending:
        reasons.append("assessments for findings that were not pending: " + ", ".join(sorted(set(assessed) - pending)))
    open_after = {fid for fid, e in ledger.items() if e["status"] == "open"} | set(ids)
    for a in result["prior_finding_assessments"]:
        entry = ledger.get(a["finding_id"])
        if not entry:
            continue
        last = (entry.get("dispositions") or [{}])[-1].get("disposition")
        if a["assessment"] not in COMPATIBLE_ASSESSMENTS[last]:
            reasons.append(f"{a['finding_id']}: assessment {a['assessment']} does not answer disposition {last}")
        if a["assessment"] == "deferral_accepted" and (entry["blocks_readiness"] or entry_obligation(entry)):
            reasons.append(f"{a['finding_id']}: a blocking or actionable correctness finding cannot be resolved "
                           "by deferral")
        if a["assessment"] in REJECTING_ASSESSMENTS and a["finding_id"] not in ids:
            reasons.append(f"{a['finding_id']}: rejected/open prior finding must be restated in findings")
        if a["assessment"] in POSITIVE_ASSESSMENTS and a["finding_id"] not in ids:
            open_after.discard(a["finding_id"])
    blocking_after = [fid for fid in open_after
                      if (ledger.get(fid) or {}).get("blocks_readiness") or fid in {f["id"] for f in blocking}]
    if passing and blocking_after:
        reasons.append("blocking findings would remain open after this passing decision: "
                       + ", ".join(sorted(blocking_after)))
    if decision in ("ready_for_owner_review", STAGED_DECISION):
        obligation = {fid for fid, e in ledger.items() if entry_obligation(e)}
        obligation |= {f["id"] for f in result["findings"] if imposes_obligation(f)}
        defects = sorted(fid for fid in open_after if fid in obligation)  # a restated category cannot remove it
        if defects:  # protocol section 11
            reasons.append("ready_for_owner_review with actionable correctness findings lacking an accepted "
                           "disposition: " + ", ".join(defects))
    return reasons


# -- obligation groups and diagnosis --------------------------------------------------------------------------

def obligation_groups(ledger):
    """{finding ID: group representative}: findings linked through `related_to` share one behavioral obligation
    (the representative is the group's earliest ID by first round, then ID)."""
    parent = {fid: fid for fid in ledger}

    def root(fid):
        while parent[fid] != fid:
            parent[fid] = parent[parent[fid]]
            fid = parent[fid]
        return fid
    for fid, entry in ledger.items():
        for other in entry.get("related_to") or []:
            if other in parent:
                a, b = root(fid), root(other)
                if a != b:
                    parent[max(a, b, key=lambda x: _order(ledger, x))] = min(a, b, key=lambda x: _order(ledger, x))
    return {fid: root(fid) for fid in ledger}


def _order(ledger, fid):
    return (ledger[fid].get("first_round") or 0, fid)


# -- dispatch: does a report justify another review? -------------------------------------------------------------

def _norm(text):
    return " ".join((text or "").split()).casefold()


def delta_key(item):
    """The deterministic identity of an evidence item: its kind and normalized reference."""
    return item.get("kind"), _norm(item.get("reference"))


def evidence_delta_problems(delta, ctx):
    """Why a report's `evidence_delta` items are malformed (empty: well formed). ctx: tracked_paths (a callable that
    says whether a repository path is tracked at the candidate), requirement_refs, gates."""
    problems = []
    for n, item in enumerate(delta or [], 1):
        kind, ref = item.get("kind"), (item.get("reference") or "").strip()
        if kind not in EVIDENCE_KINDS:
            problems.append(f"evidence_delta {n}: kind must be one of {', '.join(EVIDENCE_KINDS)}")
            continue
        if not ref or not (item.get("shows") or "").strip():
            problems.append(f"evidence_delta {n}: reference and shows (what it establishes) are required")
            continue
        if kind == "gate" and ref not in set(ctx.get("gates") or ()):
            problems.append(f"evidence_delta {n}: gate {ref!r} is not a declared gate")
        elif kind == "contract" and ref not in set(ctx.get("requirement_refs") or ()):
            problems.append(f"evidence_delta {n}: contract reference {ref!r} is not one of "
                            f"{sorted(ctx.get('requirement_refs') or ())}")
        elif kind == "source":
            path = ref.rsplit(":", 1)[0] if re.search(r":\d+(-\d+)?$", ref) else ref
            if not ctx["tracked_paths"](path):
                problems.append(f"evidence_delta {n}: source {path!r} is not a tracked file of the candidate")
    return problems


def novel_evidence(delta, earlier_items, gate_outcomes, earlier_gate_outcomes):
    """The items of `delta` that are materially new on the same candidate, by deterministic comparison:
    - a gate item is new only when the gate's controller-recorded outcome on the candidate differs from every outcome
      an earlier review saw (a regenerated receipt with the same outcome is not new);
    - any other item is new only when neither its reference nor what it says it shows was cited before (a new line
      number, timestamp or wording for the same claim is not new)."""
    seen_keys = {delta_key(i) for i in earlier_items}
    seen_shows = {_norm(i.get("shows")) for i in earlier_items}
    new = []
    for item in delta or []:
        if item.get("kind") == "gate":
            ref = (item.get("reference") or "").strip()
            if ref in gate_outcomes and all(earlier.get(ref) != gate_outcomes[ref] for earlier in earlier_gate_outcomes):
                new.append(item)
            continue
        if delta_key(item) not in seen_keys and _norm(item.get("shows")) not in seen_shows:
            new.append(item)
    return new
