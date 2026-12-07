"""Review scope: which reviewer findings may block readiness (protocol section 6, acceptance R1).

A finding blocks only on a basis the controller can check against the enrolled contract:
- `acceptance_criterion`: acceptance IDs the candidate owns, named both in `acceptance_ids` and in the basis
  reference (a sprint child's assigned IDs; for a prose mission, identifier-shaped IDs that appear in the effective
  task);
- `mission_passage` (prose missions only): a verbatim passage of the effective task (mission, owner amendments, the
  checkpoint contract or the plan notes);
- `repository_rule`: a verbatim passage of a standing repository instruction file, read at the merge base, so a rule
  the candidate itself adds cannot be cited;
- `regression`: behavior the change broke, including an unchanged caller, at a named location, attributed to a file
  the candidate changed and supported by an observation.
`follow_up` records unrelated pre-existing defects and optional preferences; it never blocks and is not a correctness
obligation of this candidate, and neither blocks the `optional_polish` category. A violation makes the whole result
invalid: the controller never rewrites the reviewer's judgment, and the bounded attempt handling retries or stops with
every unresolved finding preserved. A restated open blocker keeps its established basis; it may carry a new basis
only if that basis is valid, and the unconditional rules (follow-ups and polish never block, only owned IDs block)
apply to it as well.

Pure functions over plain data; the controller supplies the texts and the changed files.
"""
import re

SCOPE_BASIS_KINDS = ("acceptance_criterion", "mission_passage", "repository_rule", "regression", "follow_up")
MIN_QUOTED_CHARS = 20  # a cited passage must be specific, unless it is a complete short directive of the source
_ELLIPSIS = re.compile(r"\[\.\.\.\]|\[…\]|\.\.\.|…")
_MARKUP = re.compile(r"[*_`>#|]")
_SENTENCE = re.compile(r"(?<=[.!?;:])\s+|\n+")
# an acceptance identifier: a letter, then letters/digits/separators, containing at least one digit (A1, BT01,
# UNASSIGNED-999); ordinary words are not identifiers
_ID = r"[A-Za-z][A-Za-z0-9._-]*?\d[A-Za-z0-9._-]*"
_ID_TOKEN = re.compile(rf"(?<![\w.-])({_ID})(?![\w-])")


def passage_key(text):
    """Normalized form for matching a quotation: Markdown emphasis, code, quote and table marks, letter case and
    whitespace (including line wrapping) are ignored."""
    return " ".join(_MARKUP.sub(" ", text or "").split()).casefold()


def _directives(source):
    """The source's complete lines and sentences, normalized (a short directive may be quoted whole)."""
    out = set()
    for line in (source or "").splitlines():
        out.add(passage_key(line).strip(" -.;:"))
        out.update(passage_key(part).strip(" -.;:") for part in _SENTENCE.split(line))
    return {d for d in out if d}


def quotes_from(reference, sources):
    """True when `reference` is a verbatim passage of one of `sources`: its fragments (split at "..." or "…") occur
    in that source in the given order without overlapping. Together they must be at least MIN_QUOTED_CHARS long,
    unless the quotation is one complete line or sentence of the source (a short explicit directive)."""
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


def mentions_id(acceptance_id, sources):
    pattern = re.compile(rf"(?<![\w-]){re.escape(acceptance_id)}(?![\w-])")
    return any(pattern.search(s) for s in sources if s)


def ids_in(text):
    return set(_ID_TOKEN.findall(text or ""))


def is_follow_up(finding):
    return (finding.get("scope_basis") or {}).get("kind") == "follow_up" and not finding.get("blocks_readiness")


def polish_released(entry, finding):
    """An open ledger entry recorded as blocking optional polish (by an earlier workflow version) may be restated as a
    non-blocking follow-up: polish never blocks, and that restatement is the only valid one left for it. Only an entry
    whose own recorded category is optional_polish qualifies, so relabeling a real blocker cannot release it."""
    return entry.get("category") == "optional_polish" and finding["category"] == "optional_polish"


def _basis_problem(f, assigned, task_texts, rule_texts, changed_files):
    """Why a blocking finding's basis is not admissible, or None."""
    fid, basis = f["id"], f["scope_basis"]
    kind = basis["kind"]
    missing = [k for k in ("reference", "evidence") if not basis[k].strip()]
    if missing:
        return f"{fid}: a blocking finding needs scope_basis " + " and ".join(missing)
    if kind == "mission_passage" and assigned is not None:
        return (f"{fid}: this candidate's criteria are enumerated; block on an assigned acceptance ID, a standing "
                "repository rule or a regression")
    if kind == "acceptance_criterion":
        ids = list(f["acceptance_ids"])
        if not ids:
            return f"{fid}: an acceptance_criterion basis must name the acceptance IDs it fails"
        malformed = [i for i in ids if not re.fullmatch(_ID, i)]
        if malformed:
            return f"{fid}: not acceptance identifiers: {', '.join(malformed)}"
        named = ids_in(basis["reference"])
        if not set(ids) <= named or (assigned is not None and named - set(assigned)):
            return (f"{fid}: scope_basis.reference must name the same acceptance IDs as acceptance_ids "
                    f"({', '.join(ids)}); it names {', '.join(sorted(named)) or 'none'}")
        if assigned is None:
            unknown = [i for i in ids if not mentions_id(i, task_texts)]
            if unknown:
                return f"{fid}: acceptance IDs not found in the effective task: {', '.join(unknown)}"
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
        if not any(path in basis["reference"] or path in basis["evidence"] for path in changed_files):
            return (f"{fid}: a regression must name the changed file it is attributed to (scope_basis.reference or "
                    "evidence cites a path the candidate changed)")
    return None


def scope_problems(findings, ledger, assigned, task_texts, rule_texts, changed_files=()):
    """Reasons the reviewer's findings violate the review scope ([] when they comply).

    findings: the result's findings; ledger: the enrollment's findings ledger; assigned: the enumerated acceptance IDs
    this candidate owns (a sprint child), or None for a prose mission; task_texts: the effective task; rule_texts:
    the repository instruction files at the merge base; changed_files: paths changed between the merge base and the
    candidate."""
    reasons = []
    for f in findings:
        fid, kind = f["id"], f["scope_basis"]["kind"]
        if f["category"] == "optional_polish" and f["blocks_readiness"]:
            reasons.append(f"{fid}: optional polish cannot block readiness; report it with blocks_readiness false "
                           "as a follow-up")
        if not f["blocks_readiness"]:
            continue
        if kind == "follow_up":
            reasons.append(f"{fid}: a follow_up cannot block readiness; give the blocking basis or set "
                           "blocks_readiness false")
            continue
        if assigned is not None:
            stray = [i for i in f["acceptance_ids"] if i not in assigned]
            if stray:
                reasons.append(f"{fid}: blocks on acceptance IDs this candidate does not own ({', '.join(stray)}); "
                               f"its assigned IDs are {', '.join(assigned)}")
                continue
        prior = ledger.get(fid) or {}
        established = (prior.get("finding") or {}).get("scope_basis") \
            if prior.get("status") == "open" and prior.get("blocks_readiness") else None
        if established is not None and f["scope_basis"] == established and \
                f["acceptance_ids"] == prior["finding"].get("acceptance_ids"):
            continue  # an established blocker restated with its recorded basis
        problem = _basis_problem(f, assigned, task_texts, rule_texts, changed_files)
        if problem:
            reasons.append(problem + (" (a restatement keeps its established basis or must carry a valid new one)"
                                      if established is not None or prior.get("status") == "open" else ""))
    return reasons
