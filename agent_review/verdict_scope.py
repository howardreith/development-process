"""Review scope: which reviewer findings may block readiness or impose a correction (protocol section 6, R1).

A finding that blocks readiness, or that would become a correctness obligation of the candidate (a non-blocking
`defect` that is not a follow-up), is admitted only on a basis the controller can check against the enrolled
contract:
- `acceptance_criterion`: structured, never parsed out of prose. `acceptance_ids` names the criteria the finding
  fails and the basis `reference` lists exactly those IDs (comma- or space-separated, nothing else); the description
  belongs in `evidence`. The IDs must be enumerated by the contract: a sprint child's frozen assigned IDs, or the
  acceptance IDs a plan declares (plan or checkpoint `acceptance_ids`). A prose mission without declared IDs uses
  `mission_passage` instead;
- `mission_passage` (missions without enumerated IDs): a verbatim passage of the effective task (mission, owner
  amendments, the checkpoint contract or the plan notes);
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
_QUOTED = re.compile(r"`([^`]+)`|\"([^\"]+)\"|“([^”]+)”|'([^'\s][^']*?)'")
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
    for raw in (source or "").splitlines():
        line = raw.strip()
        is_quote = line.startswith(">")
        text = line.lstrip(">").strip() if is_quote else line
        if not text:
            close()
            in_quote = False
            continue
        if re.match(r"#{1,6}\s", text) or text.startswith("|"):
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


def plan_scope(plan, checkpoint_id):
    """(owned, enumerated) for an ordinary plan: a checkpoint owns its declared IDs (the final checkpoint also owns
    the plan-level IDs); every declared ID is enumerated. (None, None) when the plan declares none."""
    enumerated = declared_ids(plan.get("acceptance_ids"), "plan")
    owned = None
    for cp in plan["checkpoints"]:
        ids = declared_ids(cp.get("acceptance_ids"), f"checkpoint {cp.get('id')}")
        enumerated += ids
        if cp["id"] == checkpoint_id:
            owned = ids + (declared_ids(plan.get("acceptance_ids"), "plan") if cp["type"] == "final" else [])
    if not enumerated:
        return None, None
    return sorted(set(owned or ())), sorted(set(enumerated))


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
        if child or enumerated is not None:
            return (f"{fid}: this candidate's criteria are enumerated ({', '.join(owned) or 'none at this checkpoint'}"
                    "); cite an owned acceptance ID, a standing repository rule or a regression")
        if not quotes_from(basis["reference"], task_texts):
            return f"{fid}: scope_basis.reference must quote the governing passage of the effective task verbatim"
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
        foreign = [i for i in f["acceptance_ids"] if owned is None or i not in owned]
        if foreign and kind != "acceptance_criterion":
            reasons.append(f"{fid}: acceptance_ids must be empty or owned by this candidate ("
                           + (f"its IDs are {', '.join(owned)}" if owned else "the contract enumerates none")
                           + f"); it cites {', '.join(foreign)}" + label)
            continue
        established = (prior.get("finding") or {}).get("scope_basis") \
            if prior.get("status") == "open" and entry_obligation(prior) else None
        if established is not None and f["scope_basis"] == established and \
                f["acceptance_ids"] == prior["finding"].get("acceptance_ids"):
            continue  # an established obligation restated with its recorded basis
        problem = _basis_problem(f, enumerated, list(owned or ()), task_texts, rule_texts, changed_files, child)
        if problem:
            note = " (a restatement keeps its established basis or must carry a valid new one)" \
                if prior.get("status") == "open" else ""
            reasons.append(problem + note + label)
    return reasons
