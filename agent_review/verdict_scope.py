"""Review scope: which reviewer findings may block readiness or impose a correction (protocol section 6, R1).

A finding that blocks readiness, or that would become a correctness obligation of the candidate (a non-blocking
`defect` that is not a follow-up), is admitted only on a basis the controller can check against the enrolled
contract:
- `acceptance_criterion`: structured. `acceptance_ids` names the criteria the finding fails and the basis `reference`
  lists exactly those IDs (comma- or space-separated, nothing else); the description belongs in `evidence`. The IDs
  must be owned by the candidate: a sprint child's frozen assigned IDs, or a checkpoint's declared IDs (the final
  checkpoint also owns the plan-level IDs and the mission's explicit declarations, see mission_ids);
- `mission_passage` (not for a sprint child): a verbatim passage of the sources passage_sources gives for the
  checkpoint (the whole effective task at the final checkpoint);
- `repository_rule`: a verbatim passage of a standing repository instruction file, read at the merge base, so a rule
  the candidate itself adds cannot be cited;
- `regression`: behavior the change broke, including an unchanged caller, at a named location, attributed to a file
  the candidate (or an eligible repair) changed, cited as a complete path (a whole quoted span or a whole token), and
  supported by an observation.
`follow_up` records unrelated pre-existing defects and optional preferences; it never blocks and is not a correctness
obligation of this candidate, and neither blocks the `optional_polish` category. A finding ID that is, or was, a
correctness obligation of the candidate cannot be restated or reused as a follow-up. A violation makes the whole
result invalid: the controller never rewrites the reviewer's judgment, and the bounded attempt handling retries or
stops with every unresolved finding preserved.

Pure functions over plain data; the controller supplies the authenticated texts, enumerated IDs and changed paths.
"""
import re

SCOPE_BASIS_KINDS = ("acceptance_criterion", "mission_passage", "repository_rule", "regression", "follow_up")
MIN_QUOTED_CHARS = 20  # a cited passage must be specific, unless it is a complete short directive of the source
_ELLIPSIS = re.compile(r"\[\.\.\.\]|\[…\]|\.\.\.|…")
_MARKUP = re.compile(r"[*_`>#|]")
_SENTENCE = re.compile(r"(?<=[.!?])\s+")  # a colon or semicolon keeps its sentence: "Never: skip CI." is one
_QUOTED = re.compile(r"`([^`]+)`|\"([^\"]+)\"|“([^”]+)”|(?<!\w)'([^'\s](?:[^'\n]*?[^'\s])?)'(?!\w)")
_LEAD = "([{<“\"'`"  # prose punctuation before a path (a leading dot belongs to the name: .settings.json)
_TRAIL = ".,;:!?)]}>”\"'`"


def passage_key(text):
    """Normalized form for matching a quotation: Markdown emphasis, code, quote and table marks, letter case and
    whitespace (including line wrapping) are ignored."""
    return " ".join(_MARKUP.sub(" ", text or "").split()).casefold()


def logical_units(source):
    """The source's logical paragraphs, as Markdown reads them. Soft-wrapped lines join. A quoted paragraph (">")
    continues through later quoted lines and through unmarked lines (a lazy continuation) until a blank line or a
    block. A heading or table row is a unit of its own; a list item starts a new unit."""
    units, current, in_quote = [], [], False

    def close():
        if current:
            units.append(" ".join(current))
        current.clear()
    fence = None
    for raw in (source or "").splitlines():
        line = raw.strip()
        is_quote = line.startswith(">")
        text = line.lstrip(">").strip() if is_quote else line
        if fence:  # inside a fenced block: its lines are one unit, closed by the matching fence
            if text.startswith(fence):
                close()
                fence = None
            else:
                current.append(text)
            continue
        if text.startswith(("```", "~~~")):
            close()
            fence, in_quote = text[:3], False
            continue
        if not text:
            close()
            in_quote = False
            continue
        if re.match(r"#{1,6}\s", text) or text.startswith("|") or re.fullmatch(r"([-*_])(\s*\1){2,}", text):
            close()
            units.append(text)
            in_quote = False
            continue
        starts_item = re.match(r"(?:[-*+]\s|\d+[.)]\s)", text)
        if starts_item or (is_quote and not in_quote):
            close()
        if starts_item and not is_quote:
            in_quote = False  # an unquoted block ends the quoted paragraph
        current.append(text)
        in_quote = in_quote or is_quote
    close()
    return units


def _directives(source):
    """Complete logical units and sentences, normalized (a short directive may be quoted whole)."""
    out = set()
    for unit in logical_units(source):
        out.add(passage_key(unit).strip(" -.;:"))
        out.update(passage_key(part).strip(" -.;:") for part in _SENTENCE.split(unit))
    return {d for d in out if d}


def quotes_from(reference, sources):
    """True when `reference` is a verbatim passage of one of `sources`: its fragments (split at "..." or "…") occur
    in that source in the given order without overlapping. Together they must be at least MIN_QUOTED_CHARS long,
    unless the quotation is one complete logical sentence or paragraph of the source (a short explicit directive)."""
    text = (reference or "").strip().strip("\"'“”‘’")
    fragments = [key for key in (passage_key(part) for part in _ELLIPSIS.split(text)) if key]
    if not fragments:
        return False
    whole = " ".join(fragments).strip(" -.;:")
    for source in sources:
        if not source:
            continue
        key, position = passage_key(source), 0
        for fragment in fragments:
            found = key.find(fragment, position)
            if found < 0:
                break
            position = found + len(fragment)
        else:
            if sum(len(f) for f in fragments) >= MIN_QUOTED_CHARS or (
                    len(fragments) == 1 and whole in _directives(source)):
                return True
    return False


ACCEPTANCE_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]*")


def declared_ids(value, where):
    """A plan's or checkpoint's `acceptance_ids`: a list of unique acceptance IDs, or ValueError."""
    if value is None:
        return []
    if not isinstance(value, list) or not all(isinstance(i, str) and ACCEPTANCE_ID.fullmatch(i) for i in value) \
            or len(set(value)) != len(value):
        raise ValueError(f"{where}: acceptance_ids must be a list of unique acceptance IDs")
    return list(value)


_LABEL = re.compile(r"([A-Z][A-Z0-9]*[0-9][A-Z0-9]*(?:[.-][A-Z0-9]+)*)(?:[:.)]?\s*$|[:.)]\s|\s+[-—–]\s)")


def mission_ids(text):
    """Acceptance IDs the mission explicitly declares. A declaration is a label of capital letters and digits (EX7,
    A1.2) that opens a block, either a heading, a list item or a paragraph's first line, and stands alone on its line
    or is followed by ':', '.', ')' or a dash: `### EX7`, `- EX7: ...`, `- **EX7**` with the requirement on the next
    line. An ID inside a sentence, a table row or a fenced block declares nothing (UTF8 in prose, node2:8080)."""
    ids, block_start, fence = [], True, None
    for raw in (text or "").splitlines():
        line = raw.strip()
        if fence:
            fence = None if line.startswith(fence) else fence
            block_start = fence is None
            continue
        if line.startswith(("```", "~~~")):
            fence = line[:3]
            continue
        body = line.lstrip(">").strip()
        if not body:
            block_start = True
            continue
        opener = re.match(r"#{1,6}\s+|(?:[-*+]|\d+[.)])\s+", body)
        if opener or block_start:
            label = _LABEL.match(re.sub(r"[*_`]", "", body[opener.end():] if opener else body))
            if label and label.group(1) not in ids:
                ids.append(label.group(1))
        block_start = bool(opener and opener.group().startswith("#"))  # the line after a heading opens a block
    return ids


def plan_scope(plan, checkpoint_id, mission_text=""):
    """(owned, enumerated) for an ordinary plan: a checkpoint owns its declared IDs; the final checkpoint also owns
    the plan-level IDs and the mission's own declarations that no checkpoint claims. (None, None) when nothing is
    enumerated."""
    plan_ids = declared_ids(plan.get("acceptance_ids"), "plan")
    per_checkpoint = {cp["id"]: declared_ids(cp.get("acceptance_ids"), f"checkpoint {cp.get('id')}")
                      for cp in plan["checkpoints"]}
    claimed = {i for ids in per_checkpoint.values() for i in ids}
    unclaimed = [i for i in plan_ids + mission_ids(mission_text) if i not in claimed]
    enumerated = sorted(claimed | set(unclaimed))
    if not enumerated:
        return None, None
    cp = next((c for c in plan["checkpoints"] if c["id"] == checkpoint_id), {})
    owned = per_checkpoint.get(checkpoint_id, []) + (unclaimed if cp.get("type") == "final" else [])
    return sorted(set(owned)), enumerated


def passage_sources(checkpoint, enumerated, mission_text, notes, amendments):
    """The texts a mission_passage may quote. The final checkpoint answers for the whole effective task. Where the
    contract enumerates acceptance IDs, an intermediate checkpoint answers for its own contract (scope, exit
    conditions) and the owner's amendments, so a later checkpoint's requirement cannot block it; in an all-prose plan
    nothing marks which passage belongs to which checkpoint, and the whole task applies (later checkpoints are listed
    to the reviewer as not yet due)."""
    texts = [amendments, checkpoint.get("scope", ""), *checkpoint.get("exit_conditions", [])]
    if checkpoint.get("type") == "final" or enumerated is None:
        texts += [mission_text, notes]
    return texts


def criterion_list(reference):
    """The IDs a structured criterion reference lists (comma- or space-separated)."""
    return [token for token in re.split(r"[,\s]+", (reference or "").strip()) if token]


def cited_paths(text):
    """Complete paths a text cites: each quoted span (`...`, "...", '...') whole, then each remaining
    whitespace-separated token with surrounding punctuation removed."""
    spans = []

    def keep(match):
        spans.append(next(g for g in match.groups() if g is not None).strip())
        return " "
    rest = _QUOTED.sub(keep, text or "")
    tokens = (token.lstrip(_LEAD).rstrip(_TRAIL) for token in rest.split())
    return set(spans) | {token for token in tokens if token}


def is_follow_up(finding):
    return (finding.get("scope_basis") or {}).get("kind") == "follow_up" and not finding.get("blocks_readiness")


def imposes_obligation(finding):
    """A finding the candidate must resolve: it blocks, or it is a defect that is not a follow-up."""
    return bool(finding["blocks_readiness"]) or (finding["category"] == "defect" and not is_follow_up(finding))


def entry_obligation(entry):
    """Whether a ledger entry is (or was) a correctness obligation of the candidate, by the same rule the ledger
    persists: it blocks, it carries the obligation flag, or it is a defect recorded without a follow-up basis
    (records older than scope bases included)."""
    return bool(entry.get("blocks_readiness") or entry.get("correctness_obligation") or
                (entry.get("category") == "defect" and not is_follow_up(entry.get("finding") or {})))


def polish_released(entry, finding):
    """An open ledger entry recorded as blocking optional polish (by an earlier workflow version) may be restated as a
    non-blocking follow-up: polish never blocks, and that restatement is the only valid one left for it. Only an entry
    whose own recorded category is optional_polish qualifies, so relabeling a real blocker cannot release it."""
    return (entry.get("category") == "optional_polish" and finding["category"] == "optional_polish"
            and not entry.get("correctness_obligation"))


def _basis_problem(f, enumerated, owned, task_texts, rule_texts, changed_files, child=False):
    """Why a finding's basis cannot support a blocker or correctness obligation, or None. enumerated: every
    acceptance ID the contract enumerates (None: none); owned: the IDs this candidate owns."""
    fid, basis = f["id"], f["scope_basis"]
    kind = basis["kind"]
    missing = [k for k in ("reference", "evidence") if not basis[k].strip()]
    if missing:
        return f"{fid}: a blocking or obligating finding needs scope_basis " + " and ".join(missing)
    if kind == "acceptance_criterion":
        ids = list(f["acceptance_ids"])
        if not ids:
            return f"{fid}: an acceptance_criterion basis must name the acceptance IDs it fails"
        if enumerated is None:
            return (f"{fid}: this contract enumerates no acceptance IDs; quote the governing passage "
                    "(mission_passage) instead")
        listed = criterion_list(basis["reference"])
        if sorted(listed) != sorted(ids) or len(set(listed)) != len(listed):
            return (f"{fid}: scope_basis.reference must list exactly the acceptance IDs in acceptance_ids "
                    f"({', '.join(ids)}), separated by commas or spaces, with the description in evidence; it lists "
                    f"{', '.join(listed) or 'nothing'}")
        unknown = [i for i in ids if i not in enumerated]
        if unknown:
            return f"{fid}: acceptance IDs the contract does not enumerate: {', '.join(unknown)}"
        stray = [i for i in ids if i not in owned]
        if stray:
            return (f"{fid}: cites acceptance IDs this candidate does not own ({', '.join(stray)}); its assigned IDs "
                    f"are {', '.join(owned)}")
    elif kind == "mission_passage":
        if child:
            return (f"{fid}: this candidate's criteria are its assigned acceptance IDs ({', '.join(owned)}); cite one "
                    "of them, a standing repository rule or a regression")
        if not quotes_from(basis["reference"], task_texts):
            where = "the effective task" if enumerated is None else \
                "this checkpoint's effective task (at an intermediate checkpoint of a plan with acceptance IDs: its " \
                "own contract or the owner's amendments)"
            return f"{fid}: scope_basis.reference must quote the governing passage of {where} verbatim"
    elif kind == "repository_rule":
        if not quotes_from(basis["reference"], rule_texts):
            return (f"{fid}: scope_basis.reference must quote a standing rule from the repository's instruction "
                    "files (as of the merge base) verbatim")
    elif kind == "regression":
        if not (f["location"]["file"] or "").strip():
            return f"{fid}: a regression must name the affected location"
        cited = cited_paths(basis["reference"]) | cited_paths(basis["evidence"])
        if not cited & set(changed_files):
            return (f"{fid}: a regression must cite, as a complete path, a file the candidate or its eligible repair "
                    "changed (in scope_basis.reference or evidence)")
    return None


def scope_problems(findings, ledger, owned, task_texts, rule_texts, changed_files=(), enumerated=None,
                   child=False):
    """Reasons the reviewer's findings violate the review scope ([] when they comply).

    findings: the result's findings; ledger: the enrollment's findings ledger; owned: the acceptance IDs this
    candidate owns (a sprint child's frozen IDs, or every ID a plan declares), or None when the contract enumerates
    none; enumerated: every acceptance ID the contract enumerates (a sprint's plan; defaults to owned); task_texts:
    the authenticated effective task; rule_texts: the repository instruction files at the merge base; changed_files:
    complete repository paths changed between the merge base and the candidate, and by an eligible repair; child:
    a sprint child, whose criteria are only its assigned IDs (a mission passage cannot stand in for them)."""
    enumerated = None if owned is None else sorted(set(enumerated or ()) | set(owned))
    reasons = []
    for f in findings:
        fid, kind = f["id"], f["scope_basis"]["kind"]
        if f["category"] == "optional_polish" and f["blocks_readiness"]:
            reasons.append(f"{fid}: optional polish cannot block readiness; report it with blocks_readiness false "
                           "as a follow-up")
        prior = ledger.get(fid) or {}
        if not imposes_obligation(f):
            if prior and entry_obligation(prior) and not polish_released(prior, f):
                reasons.append(f"{fid}: this ID is (or was) a finding the candidate must resolve; it cannot be "
                               "restated or reused as a follow-up or a non-obligating finding (use a new ID for an "
                               "unrelated follow-up)")
            continue
        if kind == "follow_up":
            reasons.append(f"{fid}: a follow_up cannot block readiness; give the blocking basis or set "
                           "blocks_readiness false")
            continue
        label = "" if f["blocks_readiness"] else " (a non-blocking defect is still a correctness obligation " \
                                                 "unless it is a follow_up)"
        established = (prior.get("finding") or {}).get("scope_basis") \
            if prior.get("status") == "open" and entry_obligation(prior) else None
        restated = established is not None and f["scope_basis"] == established and \
            f["acceptance_ids"] == prior["finding"].get("acceptance_ids")
        foreign = [i for i in f["acceptance_ids"] if owned is None or i not in owned]
        carried = restated and not f["blocks_readiness"]  # an open obligation kept as it was recorded
        if foreign and not carried and (kind != "acceptance_criterion" or restated):
            reasons.append(f"{fid}: acceptance_ids must be empty or owned by this candidate ("
                           + (f"its IDs are {', '.join(owned)}" if owned else "the contract enumerates none")
                           + f"); it cites {', '.join(foreign)}"
                           + (" (blocking here needs a basis valid for this checkpoint)" if restated else "") + label)
            continue
        if restated:
            continue  # an established obligation restated with its recorded basis, within this candidate's IDs
        problem = _basis_problem(f, enumerated, list(owned or ()), task_texts, rule_texts, changed_files, child)
        if problem:
            note = " (a restatement keeps its established basis or must carry a valid new one)" \
                if prior.get("status") == "open" else ""
            reasons.append(problem + note + label)
    return reasons
