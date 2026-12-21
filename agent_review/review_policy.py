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
import json
import posixpath
import re
import tokenize
from collections import Counter
from difflib import SequenceMatcher
from itertools import groupby
from typing import NamedTuple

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
    basis = finding.get("basis") if isinstance(finding, dict) else None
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


def unresolved_correctness(entry):
    if not entry_obligation(entry):
        return False
    last = (entry.get("assessments") or [{}])[-1]
    return entry["status"] != "resolved" or last.get("assessment") not in ("fix_verified", "rebuttal_accepted")


TOKEN_PREFIXES = ("file:", "evidence:", "gate:", "guarantee:", "instruction:", "amendment:", "exit:")


def tokens(reference, known=()):
    """The references a basis cites, separated by commas or line breaks. A piece after a comma that does not begin a
    reference (a known prefix, `mission` or a known ID) belongs to the previous one, so a path may contain spaces and
    commas."""
    out = []
    for line in (reference or "").splitlines():
        parts = []
        for piece in line.split(","):
            word = piece.strip()
            starts = word.startswith(TOKEN_PREFIXES) or word == "mission" or word in known
            if parts and not starts and parts[-1].startswith(("file:", "instruction:", "evidence:")):
                parts[-1] += "," + piece
            elif word:
                parts.append(word)
        out.extend(parts)
    return out


def _changed(token, files):
    return token.startswith("file:") and token[5:] in set(files)


CONTEXT_KEYS = ("request", "pending_findings", "ledger", "qualification_due", "correction", "requirement_refs",
                "owned_ids", "declared_ids", "instruction_files", "required_gates", "changed_files", "repair_files",
                "new_evidence", "amendment_revision", "previous_amendment_revision", "deferral_authority")
REQUEST_KEYS = ("request_id", "round", "checkpoint_id", "checkpoint_type", "candidate_commit")


def ledger_problems(ledger):
    if not isinstance(ledger, dict):
        return ["the context's ledger must be an object"]
    problems = []
    for fid, entry in ledger.items():
        if not isinstance(entry, dict) or entry.get("status") not in ("open", "resolved") or not isinstance(
                entry.get("blocks_readiness"), bool) or entry.get("category") not in (
                    "defect", "required_gap", "evidence_gap", "optional_polish", "question"):
            problems.append(f"{fid}: a ledger entry needs its status, category and blocks_readiness")
            continue
        history = entry.get("dispositions", [])
        if not isinstance(history, list) or any(not isinstance(item, dict) or
                not isinstance(item.get("disposition"), str) or item["disposition"] not in COMPATIBLE_ASSESSMENTS
                for item in history):
            problems.append(f"{fid}: malformed disposition history")
        assessments = entry.get("assessments", [])
        if not isinstance(assessments, list) or any(not isinstance(a, dict) or
                not isinstance(a.get("assessment"), str) or
                a["assessment"] not in POSITIVE_ASSESSMENTS | REJECTING_ASSESSMENTS for a in assessments):
            problems.append(f"{fid}: malformed reviewer assessment history")
        finding = entry.get("finding") or {}
        if not isinstance(finding, dict):
            problems.append(f"{fid}: malformed ledger finding")
            continue
        links = [entry.get("related_to", []), basis_of(finding).get("related_to", [])]
        if any(not isinstance(ids, list) or any(not isinstance(parent, str) for parent in ids) for ids in links):
            problems.append(f"{fid}: malformed ledger parent links")
            continue
        parents = links[0] + links[1]
        for parent in set(parents):
            if not isinstance(ledger.get(parent), dict):
                problems.append(f"{fid}: the ledger lacks its parent {parent}")
            elif entry_obligation(ledger[parent]) and not entry_obligation(entry):
                problems.append(f"{fid}: the ledger omits the correctness obligation inherited from {parent}")
    return problems


def context_problems(ctx):
    """Why a review context cannot be used to judge a verdict (empty: usable). Every key is required, so an omitted
    ledger, pending list or delayed-gate list is never mistaken for an empty one."""
    if not isinstance(ctx, dict):
        return ["the context must be a JSON object"]
    problems = [f"the context lacks {k}" for k in CONTEXT_KEYS if k not in ctx]
    request = ctx.get("request")
    if not isinstance(request, dict) or any(k not in request for k in REQUEST_KEYS):
        problems.append("the context's request needs " + ", ".join(REQUEST_KEYS))
    elif request.get("checkpoint_type") not in DECISIONS_BY_TYPE:
        problems.append("the context's checkpoint_type must be intermediate or final")
    for key in ("pending_findings", "qualification_due", "requirement_refs", "owned_ids", "declared_ids",
                "instruction_files", "required_gates", "changed_files", "repair_files", "new_evidence"):
        if key in ctx and not (isinstance(ctx[key], list) and all(isinstance(x, str) for x in ctx[key])):
            problems.append(f"the context's {key} must be a list of strings")
    if "deferral_authority" in ctx and not isinstance(ctx["deferral_authority"], dict):
        problems.append("the context's deferral_authority must be an object")
    ledger = ctx.get("ledger")
    if "ledger" in ctx:
        problems.extend(ledger_problems(ledger))
    if isinstance(ledger, dict):
        pending = ctx.get("pending_findings")
        missing = [fid for fid in pending if isinstance(fid, str) and fid not in ledger] if isinstance(pending, list) else []
        if missing:
            problems.append(f"the context's pending findings {missing} have no ledger entry")
    return problems


def parse_review_result(raw, object_pairs_hook=None):
    """(result or None, reasons) for a reviewer's raw output bytes: both review routes report an empty or malformed
    result the same way."""
    if not (raw or b"").strip():
        return None, ["no final structured message"]
    try:
        return json.loads(raw.decode("utf-8"), object_pairs_hook=object_pairs_hook), []
    except ValueError as exc:
        return None, [f"malformed JSON: {exc}"]


def basis_problems(f, ctx, projected, new_blocker):
    """Check materiality, previously validated citations and the origin of a newly blocking finding."""
    fid, basis, problems = f["id"], basis_of(f), []
    ledger = ctx.get("ledger") or {}
    if f["category"] in ("optional_polish", "question") and f["blocks_readiness"]:
        problems.append(f"{fid}: {f['category']} cannot block readiness")
    if basis.get("kind") not in BASIS_KINDS:
        return problems + [f"{fid}: basis.kind must be one of {', '.join(BASIS_KINDS)}"]
    if f["category"] == "optional_polish" and basis["kind"] != "follow_up":
        problems.append(f"{fid}: optional_polish is follow-up work: its basis.kind must be follow_up")
    if basis.get("origin") not in ORIGINS:
        problems.append(f"{fid}: basis.origin must be one of {', '.join(ORIGINS)}")
    elif not ctx.get("correction") and basis["origin"] != "first_review":
        problems.append(f"{fid}: a first review's findings use origin first_review")
    related = basis.get("related_to")
    if not isinstance(related, list) or not all(isinstance(r, str) for r in related):
        problems.append(f"{fid}: basis.related_to must be a list of finding IDs")
        related = []
    for rid in related:
        if rid == fid or rid not in ledger:
            problems.append(f"{fid}: related_to names {rid!r}, which is not an earlier finding in the ledger")
    owned = set(ctx.get("owned_ids") or ())
    if (owned or ctx.get("declared_ids")) and any(a not in owned for a in f.get("acceptance_ids") or []):
        problems.append(f"{fid}: acceptance_ids {sorted(set(f['acceptance_ids']) - owned)} are not owned by this "
                        f"checkpoint (owned: {sorted(owned)})")
    carried = [rid for rid in related if rid in ledger and (
        entry_obligation(projected[rid]) or ledger[rid]["blocks_readiness"] or projected[rid]["blocks_readiness"])]
    if is_follow_up(f):
        if f["blocks_readiness"]:
            problems.append(f"{fid}: a follow_up never blocks readiness")
        if entry_obligation(projected[fid]):
            problems.append(f"{fid}: a correctness obligation cannot be relabelled as a follow_up")
        for rid in carried:
            problems.append(f"{fid}: a follow_up cannot continue {rid}, a correctness obligation; the continuing "
                            "failure keeps its obligation")
        return problems
    if carried and not imposes_obligation(f):
        problems.append(f"{fid}: it continues {', '.join(carried)}, a correctness obligation, which it keeps: it must "
                        "block readiness or be a defect")
    if not imposes_obligation(f):
        return problems
    for field, value in (("trigger", f["trigger"]), ("requested_evidence", f["requested_evidence"]),
                         ("basis.reference", basis.get("reference")), ("basis.consequence", basis.get("consequence")),
                         ("basis.evidence", basis.get("evidence"))):
        if not isinstance(value, str) or not value.strip():
            problems.append(f"{fid}: a blocking finding needs {field} (requirement, trigger, consequence, evidence "
                            "and the observation that resolves it)")
    every = tokens(basis.get("reference"), set(ctx.get("requirement_refs") or ()))
    cited = [t for t in every if t.startswith("evidence:")]
    refs = [t for t in every if not t.startswith("evidence:")]
    fresh = {f"evidence:{e}" for e in ctx.get("new_evidence") or ()}
    prior = (ledger.get(fid) or {}).get("finding") or {}
    previous_basis = basis_of(prior) if imposes_obligation(prior) else {}
    previous_refs = tokens(previous_basis.get("reference"), ctx.get("requirement_refs") or ())
    for t in cited:
        if t not in fresh and t not in previous_refs:
            problems.append(f"{fid}: {t} is not new evidence of this round (new: {sorted(fresh) or 'none'})")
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
        gates = set(ctx.get("required_gates") or ())
        if not refs or any(t not in requirements and not (t.startswith("gate:") and t[5:] in gates) for t in refs):
            problems.append(f"{fid}: a required_evidence basis must reference a requirement or gate:<gate this "
                            f"checkpoint requires> (required: {sorted(gates) or 'none'})")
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
    """A new blocker in a correction review: its origin must be one the controller can check, bound to what
    supports it."""
    fid, basis = f["id"], basis_of(f)
    origin, refs = basis.get("origin"), tokens(basis.get("reference"), set(ctx.get("requirement_refs") or ()))
    if origin == "first_review":
        return [f"{fid}: a new blocker in a correction review must state its origin (repair_regression, "
                "new_evidence, scope_change or earlier_omission)"]
    if origin == "repair_regression":
        if basis.get("kind") != "regression" or not any(_changed(t, ctx.get("repair_files") or ()) for t in refs):
            return [f"{fid}: a repair_regression is a regression basis naming a file of the repair diff"]
    elif origin == "new_evidence":
        fresh = {f"evidence:{e}" for e in ctx.get("new_evidence") or ()}
        if not fresh & set(refs):
            return [f"{fid}: a new_evidence origin cites the new evidence it rests on as evidence:<kind:reference> "
                    f"(new in this round: {sorted(fresh) or 'none'})"]
    elif origin == "scope_change":
        previous = int(ctx.get("previous_amendment_revision") or 0)
        newer = [t for t in refs if re.fullmatch(r"amendment:\d+", t) and previous < int(t[10:])
                 <= int(ctx.get("amendment_revision") or 0)]
        if not newer:
            return [f"{fid}: a scope_change origin cites an owner amendment newer than the previous review "
                    f"(amendment:<n>, n > {previous})"]
    elif origin == "earlier_omission":
        problems = []
        if f["category"] not in MATERIAL_CATEGORIES or basis.get("kind") == "regression":
            problems.append(f"{fid}: an earlier omission can block only as a defect, required_gap or evidence_gap "
                            "against a requirement, protected guarantee or required evidence (a regression of the "
                            "repair is a repair_regression)")
        if not (basis.get("origin_rationale") or "").strip():
            problems.append(f"{fid}: an earlier omission must explain why it is material and must be corrected now")
        return problems
    return []


def semantic_problems(result, ctx):
    """Every reason the schema-valid `result` is not a valid verdict in context `ctx` (empty: valid). ctx keys:
    CONTEXT_KEYS (see context_problems): the round's request identity and its frozen pre-verdict inputs."""
    problems = context_problems(ctx)
    if problems:
        return problems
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
    projected = verdict_ledger(ledger, result)
    ctx = {**ctx, "result_ids": ids}
    for f in result["findings"]:
        new = f["id"] not in ledger
        if new and not re.fullmatch(rf"R{req['round']}-F[1-9]\d*", f["id"]):
            reasons.append(f"new finding ID {f['id']!r} does not use the form R{req['round']}-F<n>")
        for field in ("title", "trigger", "expected", "actual", "blocking_rationale", "requested_correction",
                      "requested_evidence"):
            if not f[field].strip():
                reasons.append(f"{f['id']}: {field} is blank")
        previously_blocking = (ledger.get(f["id"]) or {}).get("blocks_readiness")
        reasons += basis_problems(f, ctx, projected, new_blocker=f["blocks_readiness"] and not previously_blocking)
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
    for a in result["prior_finding_assessments"]:
        entry = ledger.get(a["finding_id"])
        if not entry:
            continue
        last = (entry.get("dispositions") or [{}])[-1].get("disposition")
        if a["assessment"] not in COMPATIBLE_ASSESSMENTS[last]:
            reasons.append(f"{a['finding_id']}: assessment {a['assessment']} does not answer disposition {last}")
        authority = (ctx.get("deferral_authority") or {}).get(a["finding_id"])
        authorized = isinstance(authority, str) and re.fullmatch(r"amendment:\d+", authority) \
            and 1 <= int(authority[10:]) <= int(ctx.get("amendment_revision") or 0)
        if a["assessment"] == "deferral_accepted" and (
                entry_obligation(projected[a["finding_id"]]) or (entry["blocks_readiness"] and not authorized)):
            reasons.append(f"{a['finding_id']}: a blocking or actionable correctness finding cannot be resolved "
                           "by deferral (a blocking finding that is not a correctness obligation only under a cited "
                           "owner amendment)")
        if a["assessment"] in REJECTING_ASSESSMENTS and a["finding_id"] not in ids:
            reasons.append(f"{a['finding_id']}: rejected/open prior finding must be restated in findings")
    open_after = {fid for fid, entry in projected.items() if entry["status"] == "open"}
    blocking_after = [fid for fid in open_after if projected[fid]["blocks_readiness"]]
    if passing and blocking_after:
        reasons.append("blocking findings would remain open after this passing decision: "
                       + ", ".join(sorted(blocking_after)))
    if decision in ("ready_for_owner_review", STAGED_DECISION):
        obligation = {fid for fid, e in projected.items() if entry_obligation(e)}
        obligation.update(f["id"] for f in blocking)
        defects = sorted(fid for fid in open_after if fid in obligation)  # a restated category cannot remove it
        if defects:  # protocol section 11
            reasons.append("ready_for_owner_review with actionable correctness findings lacking an accepted "
                           "disposition: " + ", ".join(defects))
    return reasons


# -- obligation groups and diagnosis --------------------------------------------------------------------------

def verdict_ledger(previous, result):
    """Project the complete verdict without mutating the prior ledger. Validation and persistence use the same state."""
    ledger = {fid: dict(entry) for fid, entry in previous.items()}
    number = result["round"]
    for a in result["prior_finding_assessments"]:
        entry = ledger.get(a["finding_id"])
        if entry is not None:  # semantic validation reports unknown assessments
            entry["assessments"] = [*entry.get("assessments", []), {"round": number, **a}]
            entry["status"] = "resolved" if a["assessment"] in POSITIVE_ASSESSMENTS else "open"
    for f in result["findings"]:
        entry = ledger.setdefault(f["id"], {"first_round": number, "rounds_open": 0})
        was_blocking = entry.get("blocks_readiness") and entry.get("status") == "open"
        entry["correctness_obligation"] = entry_obligation(entry) or (f["category"] == "defect" and not is_follow_up(f))
        parents = set(entry.get("related_to") or []) | set(basis_of(entry.get("finding")).get("related_to") or [])
        parents.update(basis_of(f).get("related_to") or [])
        entry.update({k: f[k] for k in ("title", "priority", "category")}, finding=f, finding_round=number,
                     related_to=sorted(parents), status="open", last_round=number,
                     blocks_readiness=f["blocks_readiness"] or bool(was_blocking))
    children = {}
    frontier = [fid for fid, entry in ledger.items() if entry_obligation(entry)]
    for fid, entry in ledger.items():
        for parent in set(entry.get("related_to") or []) | set(basis_of(entry.get("finding")).get("related_to") or []):
            children.setdefault(parent, []).append(fid)
    while frontier:
        for child in children.get(frontier.pop(), ()):
            if not entry_obligation(ledger[child]):
                ledger[child]["correctness_obligation"] = True
                frontier.append(child)
    for entry in ledger.values():
        if unresolved_correctness(entry):
            entry["status"] = "open"
    return ledger


def material_member(entry):
    return bool(entry and (entry.get("blocks_readiness") or entry_obligation(entry)
                           or imposes_obligation(entry.get("finding") or {})))


def repair_history(ledger, owned_ids=(), rounds=(), *, group_examples=False):
    """Fold accepted verdicts in order. Established material links survive a later restatement of a basis."""
    parent = {fid: fid for fid in ledger}
    accepted = [r for r in rounds if r.get("status") == "accepted"]
    by_number = {r["round"]: r for r in accepted}
    by_ref = {}
    ever_material = set()
    assessments = {}

    def order(fid):
        return ledger[fid].get("first_round") or 0, fid

    def root(fid):
        while parent[fid] != fid:
            parent[fid] = parent[parent[fid]]
            fid = parent[fid]
        return fid

    def join(x, y):
        a, b = sorted((root(x), root(y)), key=order)
        parent[b] = a

    def record_links(snapshot):
        members = {fid for fid, entry in snapshot.items() if fid in parent and material_member(entry)}
        ever_material.update(members)
        for fid in members:
            entry = snapshot[fid]
            finding = entry.get("finding") or {}
            if group_examples:
                location = finding.get("location") or {}
                trigger, expected = (_norm(finding.get(k) or "") for k in ("trigger", "expected"))
                if location.get("file") and trigger and expected:
                    example = ("example", location["file"], trigger, expected)
                    join(fid, by_ref.setdefault(example, fid))
            links = set(entry.get("related_to") or ()) | set(basis_of(finding).get("related_to") or ())
            for other in links:
                if other in ever_material:
                    join(fid, other)
            rnd = by_number.get(entry.get("finding_round"), {})
            inputs = rnd.get("policy_inputs") or {}
            owned = inputs.get("owned_ids", owned_ids)
            for ref in tokens(basis_of(finding).get("reference"), owned):
                if ref in owned or ref.startswith("gate:"):
                    key = ref
                elif ref.startswith("exit:") and ref in inputs.get("requirement_refs", []):
                    key = (rnd["checkpoint_id"], ref)
                else:
                    continue
                join(fid, by_ref.setdefault(key, fid))
        return members

    # The next accepted round froze the ledger resulting from this verdict, before receiving its own verdict.
    # For legacy rounds without a frozen ledger, use the retained history available for that round.
    after = ledger
    snapshots = []
    for rnd in reversed(accepted):
        before = (rnd.get("policy_inputs") or {}).get("ledger")
        snapshots.append((rnd, before, after))
        if before is not None:
            after = before
    for rnd, before, after in reversed(snapshots):
        number = rnd["round"]
        active = {fid: e for fid, e in after.items() if (e.get("first_round") or 0) <= number}
        members = record_links(active)
        opened = {fid for fid in members if active[fid].get("status") == "open" and (
            active[fid].get("first_round") == number or (before is not None and
                (not material_member(before.get(fid)) or before[fid].get("status") != "open")))}
        prior_material = {fid for fid in members if material_member(before.get(fid))} if before is not None else members
        assessed = {fid: a["assessment"] for fid in prior_material for a in active[fid].get("assessments", [])
                    if a["round"] == number}
        assessments[number] = (assessed, opened)

    current = record_links(ledger)
    # A later accepted verdict can establish that two earlier examples were the same failure. Which
    # material edits were assessed and which material findings actually opened remains fixed per verdict.
    failures = {}
    for number, (assessed, opened) in assessments.items():
        continued = {root(fid) for fid in opened}
        failures[number] = {fid for fid, outcome in assessed.items() if outcome in REJECTING_ASSESSMENTS or
                            (outcome == "fix_verified" and root(fid) in continued)}
    representatives = {}
    for fid in sorted(current, key=order):
        representatives.setdefault(root(fid), fid)
    return {fid: representatives[root(fid)] for fid in ever_material if root(fid) in representatives}, failures


def obligation_groups(ledger, owned_ids=(), rounds=()):
    return repair_history(ledger, owned_ids, rounds)[0]


# -- dispatch: does a report justify another review? -------------------------------------------------------------

def _norm(text):
    return " ".join((text or "").split()).casefold()


def evidence_delta_problems(delta, ctx):
    """Why a report's `evidence_delta` items are malformed (empty: well formed). ctx: source_text (a callable giving a
    tracked file's lines at the candidate, or None when the path is not a tracked file), requirement_refs, gates
    and finding_ids (the ledger's IDs)."""
    problems = []
    if ambiguous_observations(delta):
        problems.append("evidence_delta needs a distinguishable observation citation for each measurement and binding")
    known = set(ctx.get("finding_ids") or ())
    for n, item in enumerate(delta or [], 1):
        kind, ref = item.get("kind"), (item.get("reference") or "").strip()
        if kind not in EVIDENCE_KINDS:
            problems.append(f"evidence_delta {n}: kind must be one of {', '.join(EVIDENCE_KINDS)}")
            continue
        if not ref or not (item.get("shows") or "").strip():
            problems.append(f"evidence_delta {n}: reference and shows (what it establishes) are required")
            continue
        unknown = [f for f in item.get("finding_ids") or [] if f not in known]
        if unknown:
            problems.append(f"evidence_delta {n}: finding_ids {unknown} are not findings of this enrollment")
        if kind == "gate" and ref.partition(" -- ")[0].strip() not in set(ctx.get("gates") or ()):
            problems.append(f"evidence_delta {n}: gate {ref!r} is not a declared gate")
        elif kind == "contract" and ref not in set(ctx.get("requirement_refs") or ()):
            problems.append(f"evidence_delta {n}: contract reference {ref!r} is not one of "
                            f"{sorted(ctx.get('requirement_refs') or ())}")
        elif kind == "source":
            m = re.fullmatch(r"(.*?):(\d+)(?:-(\d+))?", ref)
            path = m.group(1) if m else ref
            lines = ctx["source_text"](path)
            if lines is None:
                problems.append(f"evidence_delta {n}: source {path!r} is not a tracked file of the candidate")
            elif m and not (1 <= int(m.group(2)) <= int(m.group(3) or m.group(2)) <= len(lines)):
                problems.append(f"evidence_delta {n}: source {ref!r} cites lines outside {path} (1-{len(lines)})")
    return problems


def source_path(reference):
    return posixpath.normpath(reference)


class SourceRange(NamedTuple):
    path: str
    document: tuple  # ordered nonblank Git blob lines
    positions: range  # offsets into document, so blank padding changes no citation

    @property
    def evidence_positions(self):
        # The empty tracked file is one witness. Reading an uncited file or selecting only blank
        # padding inside a populated file supplies no such witness.
        return self.positions if self.document else (None,)

    def contains(self, other):
        return (self.path == other.path and self.document == other.document
                and self.positions.start <= other.positions.start and other.positions.stop <= self.positions.stop)


def _position_ranges(positions):
    for _, group in groupby(enumerate(sorted(positions)), key=lambda pair: pair[1] - pair[0]):
        run = [i for _, i in group]
        yield range(run[0], run[-1] + 1)


def _map_positions(path, document, positions, old, cited, alignment):
    """Current -> historical offsets, retaining adjacency inside cited ranges and order between ranges."""
    if old is None:
        return None
    if old == document:
        return {i: i for i in positions}
    if not document or len(positions) == len(document):
        return None  # a complete script also witnesses the absence of a leading guard or a final operation
    _, matched, _ = alignment(path, old, document, positions, cited)
    mapped = {}
    previous = -1
    for run in _position_ranges(positions):
        offset = matched.get(run[0])
        if offset is None or offset <= previous or any(matched.get(i) != offset + i - run[0] for i in run):
            return None
        mapped.update(zip(run, range(offset, offset + len(run))))
        previous = offset + len(run) - 1
    return mapped


def _ordered_diff(old, new):
    """Resolve equal boundaries first. Only the remaining middle needs a sequence comparison."""
    first, a, b = 0, len(old), len(new)
    while first < min(a, b) and old[first] == new[first]:
        first += 1
    while first < min(a, b) and old[a - 1] == new[b - 1]:
        a -= 1
        b -= 1
    if first:
        yield "equal", 0, first, 0, first
    middle = SequenceMatcher(None, old[first:a], new[first:b], autojunk=False)
    for tag, x, y, u, v in middle.get_opcodes():
        yield tag, first + x, first + y, first + u, first + v
    if a < len(old):
        yield "equal", a, len(old), b, len(new)


class SourceCoverage:
    """A prior citation counts only if the entire proposed trace existed in its Git revision."""
    def __init__(self, read):
        self.read = read
        self.revisions = {}
        self.alignments = {}

    def alignment(self, path, old, document, positions, cited):
        language = _source_language(path)
        def partial_spans(lines, selected):
            if lines and len(selected) < len(lines):
                return tuple(_position_ranges(selected))
            return ()
        spans, history = partial_spans(document, positions), partial_spans(old, cited)
        key = (language, old, document, spans, history)
        if key not in self.alignments:
            mapped, moves = _matched_occurrences(old, document, language, spans, history)
            self.alignments[key] = tuple(_ordered_diff(old, document)), mapped, moves
        return self.alignments[key]

    def remember(self, head, traces):
        for trace in filter(None, traces):
            files = self.revisions.setdefault(head, {})
            _, cited = files.setdefault(trace.path, (trace.document, set()))
            cited.update(trace.evidence_positions)

    def compare(self, *traces):
        """Return unseen occurrences and whether the submission demonstrates an independent source edit."""
        requested = {}
        for trace in filter(None, traces):
            if trace.evidence_positions:
                requested.setdefault((trace.path, trace.document), set()).update(trace.evidence_positions)
        unseen = {(path, i) for (path, _), positions in requested.items() for i in positions}
        compatible = []
        for head, files in self.revisions.items():
            if not unseen:
                break
            covered = set()
            for (path, document), positions in requested.items():
                if path not in files:
                    witness = self.read(head, path)
                    files[path] = (witness.document if witness is not None else None, set())
                old, cited = files[path]
                mapped = _map_positions(path, document, positions, old, cited, self.alignment)
                if mapped is None:
                    break
                covered.update((path, i) for i, j in mapped.items() if j in cited)
            else:  # every file and every range coexisted in this revision
                compatible.append(files)
                unseen.difference_update(covered)
        independent_edit = False
        # Compare order and corroboration over the submitted positions in each file.
        # A content or deletion witness must still lie in a contiguous submitted span.
        for (path, document), positions in requested.items():
            missing = {i for i in positions if (path, i) in unseen}
            if not missing:
                continue
            versions = self.cited_versions(path)
            if not versions:
                independent_edit = True
                continue
            known = positions - missing
            joins = self.reviewed_joins(path, document, compatible, positions)
            spans = [SourceRange(path, document, s) for s in (_position_ranges(positions) if document else (range(0),))]
            ordered = sorted(positions) if document else ()
            padding = set()
            for old, cited in versions.items():
                if old == document:
                    continue
                diff, mapped, moves = self.alignment(path, old, document, positions, cited)
                if any(not missing.isdisjoint(_text_edits(span, old, cited, diff, mapped)) for span in spans):
                    independent_edit = True
                    break
                anchors = set(mapped.values()) if len(ordered) == len(document) else cited
                novel, credited = _arrangement_edits(ordered, mapped, moves, anchors, known, joins)
                if novel:
                    independent_edit = True
                    break
                if credited:
                    padding.update(i for i in missing if mapped.get(i) in cited)
            else:
                # All cited versions were checked for independent content and boundary changes.
                unseen.difference_update((path, i) for i in padding)
        return unseen, independent_edit

    def reviewed_joins(self, path, document, compatible, positions):
        """A reviewed edge can establish a move even when a later citation shows only its other end."""
        joins = set()
        for files in compatible:
            old, cited = files[path]
            if not cited or not old:
                continue
            if old == document:
                joins.update(i for i in cited if i + 1 in cited)
            else:
                _, mapped, _ = self.alignment(path, old, document, positions, cited)
                joins.update(i for i, j in mapped.items()
                             if j in cited and j + 1 in cited and mapped.get(i + 1) == j + 1)
        return joins

    def cited_versions(self, path):
        versions = {}
        for files in self.revisions.values():
            old, cited = files.get(path, (None, ()))
            if cited:
                versions.setdefault(old, set()).update(cited)
        return versions

    def uncited_positions(self, *traces):
        return self.compare(*traces)[0]

    def new_source(self, trace, support=None):
        if not trace or not trace.evidence_positions:
            return False
        remaining, edited = self.compare(trace, support)
        return bool(remaining) if support is not None else edited


def _text_edits(trace, old, cited, diff, mapped):
    """Occurrences that establish added/replaced text, a deletion join, or an altered file boundary."""
    start, stop = trace.positions.start, trace.positions.stop
    whole = len(trace.positions) == len(trace.document)
    if not trace.document and old:
        yield None  # the complete, now-empty tracked file is itself the new evidence
        return
    surviving = set(mapped.values())
    if whole and mapped:
        # A moved block at the beginning or end cannot replace a lost boundary
        # operation, even when new explanatory text occurs in the same diff hunk.
        first, last = min(mapped), max(mapped)
        first_old, last_old = min(surviving), max(surviving)
        prefix_lost = _boundary_loss(trace.path, old[:first_old], trace.document[:first])
        suffix_lost = _boundary_loss(trace.path, old[last_old + 1:], trace.document[last + 1:])
        if prefix_lost or suffix_lost:
            yield from trace.evidence_positions
            return
    for tag, a, b, c, d in diff:
        if tag == "equal":
            continue
        if a < b:
            cited_edit = not cited.isdisjoint(range(a, b))
        else:
            left, right = a - 1 in cited, a in cited
            cited_edit = ((a == 0 or left) and (a == len(old) or right)
                          or (left and c - 1 in trace.positions) or (right and d in trace.positions))
        if not whole and not cited_edit:
            continue
        added = [i for i in range(c, d) if i not in mapped]
        yield from added
        # A replacement may simultaneously place existing text and remove old text.
        # A complete script witnesses the absence. A bounded trace must span the join.
        removed = sum(j not in surviving for j in range(a, b))
        lost = removed > len(added)
        if whole and start < c <= d < stop and removed:
            # An unchanged comment-only prefix or suffix is still a script boundary.
            if ((diff[0][0] == "equal" and diff[0][4] == c and not _operation_rows(trace.path, trace.document[:c]))
                    or (diff[-1][0] == "equal" and diff[-1][3] == d and not _operation_rows(trace.path, trace.document[d:]))):
                lost = _boundary_loss(trace.path, [old[j] for j in range(a, b) if j not in surviving],
                                      [trace.document[i] for i in added])
        if start < c <= d < stop and lost:
            yield from (range(max(0, c - 1), min(len(trace.document), d + 1)) if trace.document else (None,))
        elif whole and not mapped and removed > len(added) and _boundary_loss(trace.path, old, trace.document):
            yield from trace.evidence_positions
    # An intact enclosing block can move and defeat a file-wide diff's hunk boundaries.
    # The submitted range still establishes new text next to a previously cited occurrence.
    for i in trace.positions:
        if i not in mapped and any(j in trace.positions and mapped.get(j) in cited for j in (i - 1, i + 1)):
            yield i


_CODE_TOKENS = r'''@"(?:""|[^"])*"|"(?:\\.|[^"\\\n])*"|'(?:\\.|[^'\\\n])*'|\w+|\s+|[^\w\s]'''
_BRACE_TOKENS = re.compile(r"//[^\n]*|/\*[\s\S]*?(?:\*/|\Z)|" + _CODE_TOKENS)
_HASH_TOKENS = re.compile(r"#[^\n]*|" + _CODE_TOKENS)
_CSHARP_TOKENS = re.compile(r"#[^\n]*|" + _BRACE_TOKENS.pattern)


def _source_language(path):
    suffix = posixpath.splitext(path.lower())[1]
    if suffix in (".py", ".pyw", ".pyi"):
        return "python"
    if suffix in (".cs", ".c", ".cc", ".cpp", ".h", ".hpp", ".java", ".js", ".ts", ".go", ".rs"):
        return "brace"
    return "other"


def _operation_rows(path, lines):
    """Collect lexical tokens per source line. The Python tokenizer distinguishes division, strings and comments."""
    rows = {}
    language = _source_language(path)
    if language == "python":
        try:
            source = iter(line + "\n" for line in lines)
            for token in tokenize.generate_tokens(lambda: next(source, "")):
                if token.type in (tokenize.NAME, tokenize.OP, tokenize.NUMBER, tokenize.STRING):
                    value = "<literal>" if token.type in (tokenize.NUMBER, tokenize.STRING) else token.string
                    rows.setdefault(token.start[0], []).append(value)
            return rows.values()
        except (SyntaxError, tokenize.TokenError):
            rows.clear()  # a partial statement can cross the cited boundary; retain its physical token targets
    scanner = _CSHARP_TOKENS if language == "brace" else _HASH_TOKENS
    row = 0
    for match in scanner.finditer("\n".join(lines)):
        token = match.group()
        if language == "brace" and token.startswith("#"):
            directive = token.lstrip("# ").split()
            if directive and directive[0] not in ("region", "endregion"):
                rows.setdefault(row, []).append("#" + directive[0])
        elif not (token.isspace() or token.startswith(("#", "//", "/*"))):
            rows.setdefault(row, []).append(token)
        row += token.count("\n")
    return rows.values()


def _boundary_loss(path, before, after):
    """Compare statement targets and explicit transfers at the file boundary, ignoring comments and literal contents."""
    if not before:
        return False
    def operations(lines):
        for tokens in _operation_rows(path, lines):
            # Preserve assignment targets (including qualified names), independent of a new scalar value.
            end = next((i for i, t in enumerate(tokens) if t in ("=", "(", ":")), None)
            if end is None or tokens[0] in ("if", "elif", "while", "for", "switch"):
                yield (tokens[0],)
            else:
                yield tuple(tokens[:end + 1])
            for i, token in enumerate(tokens):
                if token in ("raise", "throw", "return", "exit", "break", "continue"):
                    yield ("transfer", token)
                if token == "(" and i and tokens[i - 1].isidentifier():
                    yield ("call", tokens[i - 1])
    return bool(Counter(operations(before)) - Counter(operations(after)))


class _ClassHeader(NamedTuple):
    name: str
    declaration: tuple


class _FunctionHeader(NamedTuple):
    name: str
    parameters: tuple
    declaration: tuple


def _python_statements(document):
    """Use the whole logical declaration as a context hint, independent of physical wrapping."""
    continuations, headers, decorators = set(), {}, []
    tokens, first = [], None
    try:
        lines = iter(line + "\n" for line in document)
        for token in tokenize.generate_tokens(lambda: next(lines, "")):
            if token.type == tokenize.NEWLINE:
                if first is not None:
                    continuations.update(range(first, token.start[0]))
                    # A trailing comma is commonly added when a declaration is wrapped.
                    signature = tuple(t for i, t in enumerate(tokens)
                                      if t != "," or tokens[i + 1:i + 2] != [")"])
                    if tokens[0] == "@":
                        decorators.append(signature)
                    else:
                        header = (*decorators, signature)
                        if signature[:1] == ("class",) and len(signature) > 1:
                            header = _ClassHeader(signature[1], header)
                        elif ((signature[:1] == ("def",) and len(signature) > 1)
                              or (signature[:2] == ("async", "def") and len(signature) > 2)):
                            end = signature.index("->") if "->" in signature else len(signature) - 1
                            name = signature[signature.index("def") + 1]
                            header = _FunctionHeader(name, (*decorators, signature[:end]), header)
                        headers[first - 1] = header
                        decorators.clear()
                    tokens.clear()
                first = None
            elif token.type not in (tokenize.INDENT, tokenize.DEDENT, tokenize.NL, tokenize.COMMENT, tokenize.ENDMARKER):
                if first is None:
                    first = token.start[0]
                tokens.append(token.string)
    except (SyntaxError, tokenize.TokenError):
        pass  # retain completed statements; the remaining source still has physical line context
    return continuations, headers


def _brace_header(tokens):
    """Extract the type name outside attributes and method parameter lists."""
    brackets = 0
    for keyword, name in zip(tokens, tokens[1:]):
        if keyword == "[":
            brackets += 1
        elif keyword == "]" and brackets:
            brackets -= 1
        if brackets:
            continue
        if keyword in ("(", "where"):
            break
        if keyword in ("class", "struct", "interface", "enum", "record") and name.isidentifier():
            if name not in ("class", "struct"):
                return _ClassHeader(name, tokens)
    return tokens


def _brace_groups(document):
    """Brace ownership is independent of indentation, including on preprocessor and comment lines."""
    stack, statement = [], []
    contexts = [()] * len(document)
    bracket_depth = row = 0
    for match in _CSHARP_TOKENS.finditer("\n".join(document)):
        token = match.group()
        if not (token.isspace() or token.startswith(("//", "/*", "#"))):
            if token in ("[", "("):
                bracket_depth += 1
            elif token in ("]", ")"):
                bracket_depth = max(0, bracket_depth - 1)
            if bracket_depth == 0 and token in ("{", "}", ";"):
                if token == "{":
                    stack.append(_brace_header(tuple(statement)))
                elif token == "}" and stack:
                    stack.pop()
                statement.clear()
            else:
                statement.append(token)
        for _ in range(token.count("\n")):
            row += 1
            contexts[row] = tuple(stack)
    groups = {}
    for i, context in enumerate(contexts):
        groups.setdefault(context, []).append(i)
    return groups


def _enclosing_lines(document, language):
    """Group offsets by their lexical enclosures and count declarations within each named owner."""
    if language == "brace":
        return _brace_groups(document), {}
    groups, stack, declarations = {}, [], Counter()
    python_source = language == "python"
    continued, headers = _python_statements(document) if python_source else (set(), {})
    for i, line in enumerate(document):
        if i in continued:
            groups.setdefault(tuple(parent for _, parent in stack), []).append(i)
            continue
        content = line.lstrip()
        indent = len(line[:len(line) - len(content)].expandtabs())
        if python_source and content.startswith("#"):
            groups.setdefault(tuple(parent for level, parent in stack if level < indent), []).append(i)
            continue
        while stack and stack[-1][0] >= indent:
            stack.pop()
        context = tuple(parent for _, parent in stack)
        groups.setdefault(context, []).append(i)
        key = headers.get(i, line)
        if isinstance(key, _FunctionHeader):
            declarations[_qualified_names((*context, key))] += 1
        stack.append((indent, key))
    return groups, declarations


def _qualified_names(context):
    return tuple((type(part), part.name) for part in context if isinstance(part, (_ClassHeader, _FunctionHeader)))


def _owner_context(context, ambiguous):
    owners = []
    for i, part in enumerate(context):
        if isinstance(part, _ClassHeader):
            part = ("class", part.name)
        elif isinstance(part, _FunctionHeader):
            name = _qualified_names(context[:i + 1])
            part = ("function", part.parameters if name in ambiguous else part.name)
        owners.append(part)
    return tuple(owners)


def _unique_shared_runs(earlier, later):
    """Yield (old offset, new offset, shortest unique length, longest match) in both token sequences.

    A block occurring exactly once in each file has exactly two adjacent suffixes in their combined
    suffix array. Its common prefix must be longer than the common prefix with either outside neighbor.
    Prefix doubling builds the suffix order without materializing suffix strings. The subsequent
    longest-common-prefix pass reuses the preceding suffix's match length (Kasai's algorithm).
    """
    split = len(earlier)
    values = [*earlier, -1, *later]
    count = len(values)
    order = list(range(count))
    ranks = values
    width = 1
    while width < count:
        keys = [(rank, ranks[i + width] if i + width < count else -2) for i, rank in enumerate(ranks)]
        order.sort(key=keys.__getitem__)
        ranks = [0] * count
        for i in range(1, count):
            left, right = order[i - 1:i + 1]
            ranks[right] = ranks[left] + (keys[left] != keys[right])
        if ranks[order[-1]] == count - 1:
            break
        width *= 2
    prefix = [0] * (count + 1)
    matched = 0
    for start, rank in enumerate(ranks):
        if not rank:
            matched = 0
            continue
        other = order[rank - 1]
        while (start + matched < count and other + matched < count
               and values[start + matched] == values[other + matched]):
            matched += 1
        prefix[rank] = matched
        matched = max(0, matched - 1)
    for rank in range(1, count):
        a, b = sorted(order[rank - 1:rank + 1])
        minimum = max(2, prefix[rank - 1] + 1, prefix[rank + 1] + 1)
        if a < split < b and minimum <= prefix[rank]:
            yield a, b - split - 1, minimum, prefix[rank]


def _cited_block_pairs(old, document, previous, current, ambiguous, spans, history):
    """Bind unique contiguous evidence from either revision. Competing claims cannot anchor the same occurrence."""
    if not spans or not any(len(s) > 1 for s in (*spans, *history)):
        return {}
    vocabulary = {}
    def occurrences(lines, groups):
        keys = [0] * len(lines)
        for context, offsets in groups.items():
            owner = _owner_context(context, ambiguous)
            for i in offsets:
                keys[i] = vocabulary.setdefault((owner, lines[i]), len(vocabulary))
        return keys

    def ends(size, ranges):
        result = [0] * size
        for span in ranges:
            for i in span:
                result[i] = span.stop
        return result

    old_ends, new_ends = ends(len(old), history), ends(len(document), spans)
    requested = [0]
    for end in new_ends:
        requested.append(requested[-1] + bool(end))
    claims = []
    earlier, later = occurrences(old, previous), occurrences(document, current)
    for j, i, minimum, longest in _unique_shared_runs(earlier, later):
        current_length = min(longest, new_ends[i] - i)
        past_length = min(longest, old_ends[j] - j)
        if past_length >= minimum and requested[i + past_length] != requested[i]:
            current_length = max(current_length, past_length)
        if current_length >= minimum:
            claims.append((i, i + current_length, j - i))

    # Merge agreeing overlaps before expanding offsets. Many unique substrings may describe one intact run.
    merged = []
    for start, stop, shift in sorted(claims):
        if merged and start < merged[-1][1]:
            first, end, offset = merged[-1]
            if shift != offset:
                return {}
            merged[-1] = (first, max(end, stop), offset)
        else:
            merged.append((start, stop, shift))
    historical = sorted((a + shift, b + shift) for a, b, shift in merged)
    if any(left[1] > right[0] for left, right in zip(historical, historical[1:])):
        return {}
    return {i: i + shift for a, b, shift in merged for i in range(a, b)}


def _matched_occurrences(old, document, language, spans, history):
    """Bind identifiable cited blocks, then match remaining occurrences within their enclosing declarations."""
    mapped, used, stationary = {}, set(), set()
    previous, old_declarations = _enclosing_lines(old, language)
    current, new_declarations = _enclosing_lines(document, language)
    ambiguous = {key for declarations in (old_declarations, new_declarations)
                 for key, count in declarations.items() if count > 1}
    pins = _cited_block_pairs(old, document, previous, current, ambiguous, spans, history)
    pinned_old = set(pins.values())

    def match(before, after, same_context=False):
        if not before or not after:
            return
        # An integer denotes the identified old occurrence. Other lines compare by their text.
        old_keys = {j: j if j in pinned_old else old[j] for j in before}
        new_keys = {i: pins.get(i, document[i]) for i in after}
        blocks = _ordered_diff([old_keys[j] for j in before], [new_keys[i] for i in after])
        for tag, a, b, c, d in blocks:
            if tag != "equal":
                continue
            for j, i in zip(before[a:b], after[c:d]):
                mapped[i] = j
                used.add(j)
                if same_context:
                    stationary.add(i)
        by_line = {}
        for j in reversed(before):
            if j not in used:
                by_line.setdefault(old_keys[j], []).append(j)
        for i in after:
            if i not in mapped and by_line.get(new_keys[i]):
                mapped[i] = by_line[new_keys[i]].pop()
                used.add(mapped[i])

    for context, offsets in current.items():
        match(previous.get(context), offsets, same_context=True)
    # A declaration can survive a change to its outer type. Prefer the longest
    # remaining shared enclosing context before considering file-wide matches.
    def suffixes(groups, depth, claimed):
        result = {}
        for context, offsets in groups.items():
            if len(context) >= depth:
                remaining = [i for i in offsets if i not in claimed]
                if remaining:
                    # Keep the named owner when a base list or decoration changes.
                    # The complete declaration already had first choice above.
                    key = _owner_context(context, ambiguous)[-depth:]
                    result.setdefault(key, []).extend(remaining)
        return result

    for depth in range(min(max(map(len, previous), default=0), max(map(len, current), default=0)), 0, -1):
        before = suffixes(previous, depth, used)
        for context, offsets in suffixes(current, depth, mapped).items():
            match(sorted(before.get(context, ())), sorted(offsets), same_context=True)
    match([j for j in range(len(old)) if j not in used], [i for i in range(len(document)) if i not in mapped])
    # Either boundary of the same relocated run demonstrates one move.
    moves = {}
    displaced = sorted(mapped.keys() - stationary)
    for _, run in groupby(enumerate(displaced), key=lambda pair: (pair[1] - pair[0], mapped[pair[1]] - pair[1])):
        offsets = [i for _, i in run]
        moves.update(dict.fromkeys(offsets, ("move", mapped[offsets[0]])))
    return mapped, moves


def _arrangement_edits(positions, mapped, moves, cited, known, reviewed_joins):
    """Compare the changes demonstrated in this citation with those already shown in compatible revisions."""
    def edit_keys(left, right):
        return {moves[i] for i in (left, right) if i in moves} or {("join", mapped[left], mapped[right])}

    shown, eligible, reviewed = set(), set(), set()
    # Every occurrence in an already reviewed intact run carries its move, wherever the new citation starts.
    intact = sorted(i for i in reviewed_joins if i in mapped and mapped.get(i + 1) == mapped[i] + 1)
    witnessed = set(known)
    for i in intact:
        if i in witnessed:
            witnessed.add(i + 1)
    for i in reversed(intact):
        if i + 1 in witnessed:
            witnessed.add(i)
    for left in reviewed_joins:
        right = left + 1
        if left in mapped and right in mapped and mapped[right] != mapped[left] + 1:
            keys = edit_keys(left, right)
            reviewed.update(keys)
            if left in witnessed or right in witnessed:
                shown.update(keys)
    previous_end, previous_cited, last_anchor = None, False, None
    ordered = [i for i in positions if i in mapped]
    for _, run in groupby(enumerate(ordered), key=lambda pair: (pair[1] - pair[0], mapped[pair[1]] - pair[1])):
        block = [i for _, i in run]
        first = block[0]
        anchors = [i for i in block if mapped[i] in cited]
        if previous_end is not None and previous_end + 1 == first:
            keys = edit_keys(previous_end, first)
            shown.update(keys)
            if previous_cited or anchors:
                eligible.update(keys)
            if previous_end in known and first in known:
                reviewed.update(keys)
        # Inserted or uncited operations between two anchors do not erase the order
        # of those anchors. Both must have been cited for this nonadjacent comparison.
        if anchors:
            if last_anchor is not None and mapped[last_anchor] > mapped[anchors[0]]:
                keys = edit_keys(last_anchor, anchors[0])
                shown.update(keys)
                eligible.update(keys)
                if last_anchor in known and anchors[0] in known:
                    reviewed.update(keys)
            last_anchor = anchors[-1]
        previous_end, previous_cited = block[-1], bool(anchors)
    return eligible - reviewed, bool(shown) and shown <= reviewed


def evidence_identity(item, gate_key=None):
    """Use the repository path, contract reference, gate argument identity or normalized observed result."""
    kind, ref = item.get("kind"), (item.get("reference") or "").strip()
    if kind == "source":
        return "source", source_path(re.sub(r":\d+(?:-\d+)?$", "", ref))
    if kind == "gate":
        return "gate", gate_key(ref) if gate_key else ref
    if kind == "observation":
        return "observation", _norm(item.get("shows"))
    return kind, ref


def report_references(report):
    return [*report.get("evidence_refs", []), *(d["evidence"] for d in report.get("dispositions", []))]


def earlier_identities(items, refs, gate_key=None):
    """Identities of everything submitted before: earlier evidence items, and earlier evidence_refs strings read as a
    source file, a contract reference or an observation."""
    seen = {evidence_identity(i, gate_key) for i in items}
    seen.update(("label", evidence_label(i)) for i in items if i["kind"] == "observation")
    seen.update(evidence_identity({"kind": "source", "reference": i["support"]}) for i in items if "support" in i)
    for ref in refs:
        text = str(ref).strip()
        seen |= {evidence_identity({"kind": "source", "reference": text}), ("contract", text),
                 ("observation", _norm(text))}
    return seen


def novel_evidence(delta, seen, gate_runs, previous_runs, same_candidate, gate_key, coverage):
    """The items of `delta` that are materially new, by structured identity:
    - a completed gate outcome differs from the last review of the checkpoint;
    - a new source file or contract reference suffices;
    - a new supporting trace can corroborate an already cited source or a distinct observation on the same head."""
    new = []
    for item in delta or []:
        kind, ident = evidence_identity(item, gate_key)
        if kind == "gate":
            if ident in gate_runs and previous_runs.get(ident) != gate_runs[ident]:
                new.append(item)
            continue
        primary_new = (kind, ident) not in seen
        primary, support = item.get("primary_trace"), item.get("support_key")
        trace_new = coverage.new_source(primary, support) if primary else bool(coverage.uncited_positions(support))
        if kind == "observation":
            if not primary_new or ("label", evidence_label(item)) in seen:
                continue
            if (same_candidate or "support" in item) and not trace_new:
                continue
        if primary_new or trace_new:
            new.append(item)
    return new


def new_gate_runs(gate_runs, previous_runs):
    return [f"gate:{key}={outcome}" for key, outcome in sorted(gate_runs.items())
            if previous_runs.get(key) != outcome]


def new_requirement_bindings(delta, earlier, owned, checkpoint_new):
    """A known owned requirement can first answer another finding without becoming a new verdict origin."""
    published_now = {item["reference"].strip() for item in checkpoint_new if item["kind"] == "contract"}
    candidates = [item for item in delta if item["kind"] == "contract"
                  and item["reference"].strip() in owned and item["reference"].strip() not in published_now]
    bindings = {item["reference"].strip(): set() for item in candidates}
    if not bindings:
        return []
    for report in earlier:
        for item in report.get("evidence_delta") or []:
            ref = item["reference"].strip()
            if item["kind"] == "contract" and ref in bindings:
                bindings[ref].update(item["finding_ids"])
        for disposition in report.get("dispositions") or []:
            ref = disposition["evidence"].strip()
            if ref in bindings:
                bindings[ref].add(disposition["finding_id"])
    new = []
    for item in candidates:
        prior = bindings[item["reference"].strip()]
        ids = set(item["finding_ids"]) - prior
        if ids:
            new.append(dict(item, finding_ids=sorted(ids), prior_requirement_findings=sorted(prior)))
    return new


def evidence_label(item, gate_key=None, runs=None):
    kind, ref = item.get("kind"), (item.get("reference") or "").strip()
    if kind == "gate":
        key = gate_key(ref)
        return f"gate:{key}={(runs or {}).get(key, 'absent')}"
    if item.get("support"):
        return f"{kind}:{ref} (support {item['support']})"
    return f"{kind}:{ref}"


def ambiguous_observations(items):
    labels = Counter(evidence_label(i) for i in items or [] if i.get("kind") == "observation")
    return {label for label, count in labels.items() if count > 1}


def uncovered_dispositions(dispositions, new_items):
    """Missing proof for fixes, rebuttals and material deferrals after filtering optional follow-ups."""
    covered = {fid for item in new_items for fid in item.get("finding_ids") or []}
    return sorted({d["finding_id"] for d in dispositions
                   if d.get("disposition") in ("fixed", "rebutted", "deferred_optional")} - covered)


def approach_key(text):
    """Historical commit spelling, case and punctuation do not define a new repair method."""
    return tuple(re.findall(r"\w+", re.sub(r"\b[0-9a-f]{7,64}\b", "", text.casefold())))


def changed_examples(ledger, dispositions, changed_paths, head, history, read):
    """Follow a cited row from the finding through accepted revisions. Only a unique,
    one-for-one replacement in this correction earns implicit evidence."""
    def signature(path, row):
        scanner = _CSHARP_TOKENS if _source_language(path) == "brace" else _HASH_TOKENS
        return tuple(m.group() for m in scanner.finditer(row)
                     if not m.group().isspace() and not m.group().startswith(("#", "//", "/*")))

    documents = {}

    def rows(commit, path):
        if (commit, path) not in documents:
            documents[commit, path] = [signature(path, row) for row in read(commit, path) or []]
        return documents[commit, path]

    inferred = {}
    for item in dispositions:
        fid = item["finding_id"]
        entry = ledger.get(fid, {})
        location = (entry.get("finding") or {}).get("location") or {}
        path, line = location.get("file"), location.get("line")
        if item["disposition"] != "fixed" or path not in changed_paths or type(line) is not int or line < 1:
            continue
        # A restatement gives coordinates on its own reviewed commit. The complete
        # history below remains authoritative for rejecting recycled source content.
        origin = entry.get("finding_round")
        anchors = [i for i, (n, _) in enumerate(history) if n == origin]
        if type(origin) is not int or len(anchors) != 1:
            continue  # ambiguous legacy location: require explicit evidence
        revisions = [commit for _, commit in history[anchors[0]:]] + [head]
        index = line - 1
        for before, after in zip(revisions, revisions[1:]):
            old, current = rows(before, path), rows(after, path)
            if index >= len(old) or not old[index] or old.count(old[index]) != 1:
                break
            tag, a, b, u, v = next(op for op in _ordered_diff(old, current) if op[1] <= index < op[2])
            if tag == "equal":
                index = u + index - a
                continue
            if tag != "replace" or b - a != 1 or v - u != 1 or old[index] in current:
                break
            index = u
            value = current[index]
            if (after == head and value and value[0] != "*" and current.count(value) == 1
                    and not any(value in rows(commit, path) for _, commit in history)):
                inferred[fid] = f"{path}:{index + 1}"
    return inferred
