"""Review scope: which reviewer findings may block readiness (protocol section 6, acceptance R1).

A finding blocks only on a basis the controller can check against the enrolled contract:
- `acceptance_criterion`: an acceptance ID the candidate owns (a sprint child's assigned IDs; for a prose mission, an
  ID that appears in the effective task);
- `mission_passage` (prose missions only): a verbatim passage of the effective task (mission, owner amendments, the
  checkpoint contract or the plan notes);
- `repository_rule`: a verbatim passage of a standing repository instruction file, read at the merge base, so a rule
  the candidate itself adds cannot be cited;
- `regression`: behavior the change broke, including an unchanged caller, at a named location.
`follow_up` records unrelated pre-existing defects and optional preferences; it never blocks, and neither does the
`optional_polish` category. A violation makes the whole result invalid: the controller never rewrites the reviewer's
judgment, and the bounded attempt handling retries or stops with every unresolved finding preserved.

Pure functions over plain data; the controller supplies the texts.
"""
import re

SCOPE_BASIS_KINDS = ("acceptance_criterion", "mission_passage", "repository_rule", "regression", "follow_up")
MIN_QUOTED_CHARS = 20  # a cited passage must be specific, not a word that appears anywhere
_ELLIPSIS = re.compile(r"\[\.\.\.\]|\[…\]|\.\.\.|…")
_MARKUP = re.compile(r"[*_`>#|]")


def passage_key(text):
    """Normalized form for matching a quotation: Markdown emphasis, code, quote and table marks, letter case and
    whitespace (including line wrapping) are ignored."""
    return " ".join(_MARKUP.sub(" ", text or "").split()).casefold()


def quotes_from(reference, sources):
    """True when `reference` is a verbatim passage of one of `sources`. Elided parts ("...", "…") may be omitted;
    every remaining fragment must appear in that same source, together at least MIN_QUOTED_CHARS long."""
    text = (reference or "").strip().strip("\"'“”‘’")
    fragments = [key for key in (passage_key(part) for part in _ELLIPSIS.split(text)) if key]
    if sum(len(f) for f in fragments) < MIN_QUOTED_CHARS:
        return False
    return any(all(f in key for f in fragments) for key in (passage_key(s) for s in sources if s))


def mentions_id(acceptance_id, sources):
    pattern = re.compile(rf"(?<![\w-]){re.escape(acceptance_id)}(?![\w-])")
    return any(pattern.search(s) for s in sources if s)


def polish_released(entry, finding):
    """An open ledger entry recorded as blocking optional polish (by an earlier workflow version) may be restated as a
    non-blocking follow-up: polish never blocks, and that restatement is the only valid one left for it. Only an entry
    whose own recorded category is optional_polish qualifies, so relabeling a real blocker cannot release it."""
    return entry.get("category") == "optional_polish" and finding["category"] == "optional_polish"


def scope_problems(findings, ledger, assigned, task_texts, rule_texts):
    """Reasons the reviewer's findings violate the review scope ([] when they comply).

    findings: the result's findings; ledger: the enrollment's findings ledger (an open blocking entry keeps its
    stable ID, history and basis when restated); assigned: the enumerated acceptance IDs this candidate owns (a sprint
    child), or None for a prose mission; task_texts: the effective task; rule_texts: the repository instruction files
    at the merge base."""
    reasons = []
    for f in findings:
        fid, basis = f["id"], f["scope_basis"]
        if f["category"] == "optional_polish" and f["blocks_readiness"]:
            reasons.append(f"{fid}: optional polish cannot block readiness; report it with blocks_readiness false "
                           "as a follow-up")
        if not f["blocks_readiness"]:
            continue
        prior = ledger.get(fid) or {}
        if prior.get("status") == "open" and prior.get("blocks_readiness"):
            continue  # an established blocker restated under its stable ID
        kind = basis["kind"]
        if kind == "follow_up":
            reasons.append(f"{fid}: a follow_up cannot block readiness; give the blocking basis or set "
                           "blocks_readiness false")
            continue
        missing = [k for k in ("reference", "evidence") if not basis[k].strip()]
        if missing:
            reasons.append(f"{fid}: a new blocking finding needs scope_basis " + " and ".join(missing))
            continue
        if assigned is not None:
            stray = [i for i in f["acceptance_ids"] if i not in assigned]
            if stray:
                reasons.append(f"{fid}: blocks on acceptance IDs this candidate does not own ({', '.join(stray)}); "
                               f"its assigned IDs are {', '.join(assigned)}")
                continue
            if kind == "mission_passage":
                reasons.append(f"{fid}: this candidate's criteria are enumerated; block on an assigned acceptance ID, "
                               "a standing repository rule or a regression")
                continue
        if kind == "acceptance_criterion":
            if not f["acceptance_ids"]:
                reasons.append(f"{fid}: an acceptance_criterion basis must name the acceptance IDs it fails")
            elif assigned is None:
                unknown = [i for i in f["acceptance_ids"] if not mentions_id(i, task_texts)]
                if unknown:
                    reasons.append(f"{fid}: acceptance IDs not found in the effective task: {', '.join(unknown)}")
        elif kind == "mission_passage":
            if not quotes_from(basis["reference"], task_texts):
                reasons.append(f"{fid}: scope_basis.reference must quote the governing passage of the effective task "
                               "verbatim")
        elif kind == "repository_rule":
            if not quotes_from(basis["reference"], rule_texts):
                reasons.append(f"{fid}: scope_basis.reference must quote a standing rule from the repository's "
                               "instruction files (as of the merge base) verbatim")
        elif kind == "regression" and not (f["location"]["file"] or "").strip():
            reasons.append(f"{fid}: a regression must name the affected location")
    return reasons
