"""Review scope: which reviewer findings may block readiness or impose a correction (protocol section 6, R1).

A finding that blocks readiness, or that would become a correctness obligation of the candidate (a non-blocking
`defect` that is not a follow-up), is admitted only on a basis the controller can check against the enrolled
contract:
- `acceptance_criterion`: acceptance IDs the candidate owns, listed in `acceptance_ids` and named in the basis
  reference, and no other criterion named there. For a sprint child the authority is its frozen assigned IDs; for a
  prose mission an ID must appear in the effective task as a criterion label (a list item, table cell, heading or
  "ID:" label), not as an incidental word;
- `mission_passage` (prose missions only): a verbatim passage of the effective task (mission, owner amendments, the
  checkpoint contract or the plan notes);
- `repository_rule`: a verbatim passage of a standing repository instruction file, read at the merge base, so a rule
  the candidate itself adds cannot be cited;
- `regression`: behavior the change broke, including an unchanged caller, at a named location, attributed by its
  complete repository path to a file the candidate or its repair changed, and supported by an observation.
`follow_up` records unrelated pre-existing defects and optional preferences; it never blocks and is not a correctness
obligation of this candidate, and neither blocks the `optional_polish` category. A violation makes the whole result
invalid: the controller never rewrites the reviewer's judgment, and the bounded attempt handling retries or stops with
every unresolved finding preserved. A restated open blocker keeps its established basis; it may carry a new basis
only if that basis is valid, and the unconditional rules (follow-ups and polish never block, only owned IDs block)
apply to it as well.

Pure functions over plain data; the controller supplies the authenticated texts and the changed paths.
"""
import re

SCOPE_BASIS_KINDS = ("acceptance_criterion", "mission_passage", "repository_rule", "regression", "follow_up")
MIN_QUOTED_CHARS = 20  # a cited passage must be specific, unless it is a complete short directive of the source
_ELLIPSIS = re.compile(r"\[\.\.\.\]|\[…\]|\.\.\.|…")
_MARKUP = re.compile(r"[*_`>#|]")
_SENTENCE = re.compile(r"(?<=[.!?;:])\s+")
_BLOCK_START = re.compile(r"^\s*(?:[-*+]\s|\d+[.)]\s|#{1,6}\s|\||>)")
# an identifier-shaped criterion for prose missions: a letter, then letters/digits/separators, with a digit
_ID = r"[A-Za-z][A-Za-z0-9._-]*?\d(?:[A-Za-z0-9._-]*[A-Za-z0-9])?"  # ends in a letter or digit
_ID_TOKEN = re.compile(rf"(?<![A-Za-z0-9_-])({_ID})(?![A-Za-z0-9_-])")


def passage_key(text):
    """Normalized form for matching a quotation: Markdown emphasis, code, quote and table marks, letter case and
    whitespace (including line wrapping) are ignored."""
    return " ".join(_MARKUP.sub(" ", text or "").split()).casefold()


def logical_units(source):
    """The source's logical paragraphs: soft-wrapped lines joined; a blank line, list item, heading, table row or
    quote starts a new unit."""
    units, current = [], []
    for line in (source or "").splitlines():
        if not line.strip() or _BLOCK_START.match(line):
            if current:
                units.append(" ".join(current))
            current = [line.strip()] if line.strip() else []
        else:
            current.append(line.strip())
    if current:
        units.append(" ".join(current))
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


def _token(identifier):
    return re.compile(rf"(?<![A-Za-z0-9_-]){re.escape(identifier)}(?![A-Za-z0-9_-])")


def names(text, identifier):
    """Whether text cites identifier as a whole token (punctuation such as "A1." or "(A1)" allowed)."""
    return _token(identifier).search(text or "") is not None


def is_criterion_label(identifier, sources):
    """Whether a prose task declares identifier as a criterion: a list item, table cell, heading or "ID:" label."""
    ident = re.escape(identifier)
    edge = r"(?:\*\*|`|\[)?"
    close = r"(?:\*\*|`|\])?"
    label = re.compile(rf"(?m)(?:^\s*(?:[-*+]\s+|\d+[.)]\s+|#{{1,6}}\s+)?{edge}{ident}{close}\s*(?:[:.)|—–-]\s)"
                       rf"|(?:\|\s*{edge}{ident}{close}\s*\|)"
                       rf"|(?<![A-Za-z0-9_-]){edge}{ident}{close}:)")
    return any(label.search(s) for s in sources if s)


def ids_in(text):
    return set(_ID_TOKEN.findall(text or ""))


def is_follow_up(finding):
    return (finding.get("scope_basis") or {}).get("kind") == "follow_up" and not finding.get("blocks_readiness")


def imposes_obligation(finding):
    """A finding the candidate must resolve: it blocks, or it is a defect that is not a follow-up."""
    return bool(finding["blocks_readiness"]) or (finding["category"] == "defect" and not is_follow_up(finding))


def polish_released(entry, finding):
    """An open ledger entry recorded as blocking optional polish (by an earlier workflow version) may be restated as a
    non-blocking follow-up: polish never blocks, and that restatement is the only valid one left for it. Only an entry
    whose own recorded category is optional_polish qualifies, so relabeling a real blocker cannot release it."""
    return entry.get("category") == "optional_polish" and finding["category"] == "optional_polish"


def _basis_problem(f, assigned, task_texts, rule_texts, changed_files):
    """Why a finding's basis cannot support a blocker or correctness obligation, or None."""
    fid, basis = f["id"], f["scope_basis"]
    kind = basis["kind"]
    missing = [k for k in ("reference", "evidence") if not basis[k].strip()]
    if missing:
        return f"{fid}: a blocking or obligating finding needs scope_basis " + " and ".join(missing)
    if kind == "mission_passage" and assigned is not None:
        return (f"{fid}: this candidate's criteria are enumerated; cite an assigned acceptance ID, a standing "
                "repository rule or a regression")
    if kind == "acceptance_criterion":
        ids = list(f["acceptance_ids"])
        if not ids:
            return f"{fid}: an acceptance_criterion basis must name the acceptance IDs it fails"
        reference = basis["reference"]
        unnamed = [i for i in ids if not names(reference, i)]
        if assigned is not None:
            others = sorted(i for i in ids_in(reference) | {a for a in assigned if names(reference, a)}
                            if i not in ids)
        else:
            malformed = [i for i in ids if not re.fullmatch(_ID, i)]
            if malformed:
                return f"{fid}: not acceptance identifiers: {', '.join(malformed)}"
            others = sorted(i for i in ids_in(reference) if i not in ids)
        if unnamed or others:
            return (f"{fid}: scope_basis.reference must name exactly the acceptance IDs in acceptance_ids "
                    f"({', '.join(ids)}); it " + "; ".join(
                        ([f"omits {', '.join(unnamed)}"] if unnamed else []) +
                        ([f"also names {', '.join(others)}"] if others else [])))
        if assigned is None:
            unknown = [i for i in ids if not is_criterion_label(i, task_texts)]
            if unknown:
                return (f"{fid}: not criteria of the effective task (an ID must be declared as a criterion label, "
                        f"not occur incidentally): {', '.join(unknown)}")
    elif kind == "mission_passage":
        if not quotes_from(basis["reference"], task_texts):
            return f"{fid}: scope_basis.reference must quote the governing passage of the effective task verbatim"
    elif kind == "repository_rule":
        if not quotes_from(basis["reference"], rule_texts):
            return (f"{fid}: scope_basis.reference must quote a standing rule from the repository's instruction "
                    "files (as of the merge base) verbatim")
    elif kind == "regression":
        if not (f["location"]["file"] or "").strip():
            return f"{fid}: a regression must name the affected location"
        cited = basis["reference"] + "\n" + basis["evidence"]
        if not any(_path_cited(path, cited) for path in changed_files):
            return (f"{fid}: a regression must name, by its complete repository path, a file the candidate or its "
                    "repair changed (in scope_basis.reference or evidence)")
    return None


def _path_cited(path, text):
    return re.search(rf"(?<![A-Za-z0-9_./\\-]){re.escape(path)}(?![A-Za-z0-9_/\\-])", text) is not None


def scope_problems(findings, ledger, assigned, task_texts, rule_texts, changed_files=()):
    """Reasons the reviewer's findings violate the review scope ([] when they comply).

    findings: the result's findings; ledger: the enrollment's findings ledger; assigned: the frozen acceptance IDs this
    candidate owns (a sprint child), or None for a prose mission; task_texts: the authenticated effective task;
    rule_texts: the repository instruction files at the merge base; changed_files: complete repository paths changed
    between the merge base and the candidate, and by the repair under review."""
    reasons = []
    for f in findings:
        fid, kind = f["id"], f["scope_basis"]["kind"]
        if f["category"] == "optional_polish" and f["blocks_readiness"]:
            reasons.append(f"{fid}: optional polish cannot block readiness; report it with blocks_readiness false "
                           "as a follow-up")
        if not imposes_obligation(f):
            continue
        if kind == "follow_up":
            reasons.append(f"{fid}: a follow_up cannot block readiness; give the blocking basis or set "
                           "blocks_readiness false")
            continue
        label = "" if f["blocks_readiness"] else " (a non-blocking defect is still a correctness obligation " \
                                                 "unless it is a follow_up)"
        if assigned is not None:
            stray = [i for i in f["acceptance_ids"] if i not in assigned]
            if stray:
                reasons.append(f"{fid}: cites acceptance IDs this candidate does not own ({', '.join(stray)}); its "
                               f"assigned IDs are {', '.join(assigned)}" + label)
                continue
        prior = ledger.get(fid) or {}
        established = (prior.get("finding") or {}).get("scope_basis") \
            if prior.get("status") == "open" and (prior.get("blocks_readiness") or prior.get("correctness_obligation")) \
            else None
        if established is not None and f["scope_basis"] == established and \
                f["acceptance_ids"] == prior["finding"].get("acceptance_ids"):
            continue  # an established obligation restated with its recorded basis
        problem = _basis_problem(f, assigned, task_texts, rule_texts, changed_files)
        if problem:
            note = " (a restatement keeps its established basis or must carry a valid new one)" \
                if prior.get("status") == "open" else ""
            reasons.append(problem + note + label)
    return reasons
