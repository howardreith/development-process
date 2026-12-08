"""Review scope: which reviewer findings may block readiness or impose a correction (protocol section 6, R1).

A finding that blocks readiness, or that would become a correctness obligation of the candidate (a non-blocking
`defect` that is not a follow-up), is admitted only on a basis the controller can check against the enrolled
contract:
- `acceptance_criterion`: structured. `acceptance_ids` names the criteria the finding fails and the basis `reference`
  lists exactly those IDs (comma- or space-separated, nothing else); the description belongs in `evidence`. The IDs
  come only from structured contract data (owner amendment 1) and must be owned by the candidate: a sprint child's
  frozen assigned IDs, an intermediate checkpoint's `acceptance_ids`, or at the final checkpoint every ID the plan
  declares. Prose declares nothing;
- `mission_passage` (not for a sprint child): a verbatim passage of the sources passage_sources gives for the
  checkpoint (the whole effective task at the final checkpoint; only its own contract at an intermediate checkpoint of
  a plan with acceptance IDs);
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
_QUOTED = re.compile(r"`([^`]+)`|\"([^\"]+)\"|“([^”]+)”|(?<!\w)'([^'\s](?:(?:[^'\n]|(?<=\w)'(?=\w))*?[^'\s])?)'(?!\w)")
_LEAD = "([{<“\"'`"  # prose punctuation before a path (a leading dot belongs to the name: .settings.json)
_TRAIL = ".,;:!?)]}>”\"'`"


def passage_key(text):
    """Normalized form for matching a quotation: Markdown emphasis, code, quote and table marks, letter case and
    whitespace (including line wrapping) are ignored."""
    return " ".join(_MARKUP.sub(" ", text or "").split()).casefold()


_DELIMITER_ROW = re.compile(r"\|?\s*:?-+:?\s*(?:\|\s*:?-+:?\s*)*\|?")


def table_cells(row):
    """A table row's cells: outer pipes are optional and an escaped pipe (\\|) stays inside its cell."""
    row = row.strip()
    row = row[1:] if row.startswith("|") else row
    row = row[:-1] if row.endswith("|") and not row.endswith("\\|") else row
    return [cell.strip().replace("\\|", "|") for cell in re.split(r"(?<!\\)\|", row)]


def _quote_split(raw):
    """(depth, rest): how many blockquote markers open the line (each after at most three spaces), and the rest."""
    depth, rest = 0, raw
    while True:
        marker = re.match(r" {0,3}> ?", rest)
        if not marker:
            return depth, rest
        depth, rest = depth + 1, rest[marker.end():]


def _unquote(line):
    return _quote_split(line)[1].strip()


def _strip_markers(raw, depth):
    """The line inside `depth` blockquote containers (exactly that many markers removed)."""
    for _ in range(depth):
        raw = raw[re.match(r" {0,3}> ?", raw).end():]
    return raw


def _blocks(source):
    """The source's Markdown blocks, in order: dicts with kind (heading, table, rule, item, para, fence), text (its
    soft-wrapped lines joined), first (its first line), title (a heading's text without its marks), level (a
    heading's), start and end (its line range in the source, end exclusive), and for a GFM table row its table and row
    number (0 the header, 1 the delimiter row). A leading byte-order mark is ignored. Blockquote markers are removed.
    A quoted paragraph continues through later quoted lines and through unmarked lines (a lazy continuation) until a
    blank line or any block start. A fenced block opens with three or more backticks or tildes indented at most three
    spaces and closes at a fence of the same character, at least as long, indented at most three spaces, inside the
    same blockquote depth (a deeper `> ~~~` or a four-space-indented fence is content), or when its blockquote ends;
    its lines are one unit and nothing in it is a heading, item, table or declaration. Headings are ATX (closing
    hashes removed) or setext (a paragraph underlined with = or -). A GFM table is a header row followed by a
    delimiter row with as many cells (outer pipes optional); its rows continue until a blank line or a line without a
    pipe, and a heading or other block start ends it."""
    lines = (source or "").removeprefix("\ufeff").splitlines()
    blocks, current, in_quote, fence, table = [], None, False, None, None

    def close():
        nonlocal current
        if current is not None:
            current["text"] = " ".join(line for line in current.pop("lines") if line)
            blocks.append(current)
        current = None

    def start(kind, text, index, level=0, **extra):
        nonlocal current
        close()
        current = {"kind": kind, "lines": [text], "first": text, "level": level, "start": index, "end": index + 1,
                   **extra}
    for index, raw in enumerate(lines):
        depth, rest = _quote_split(raw)
        is_quote, text = depth > 0, rest.strip()
        if fence:
            char, length, fence_depth = fence
            if depth < fence_depth:  # its blockquote ended, and the fenced block with it
                fence = None
                close()
            else:
                inner = _strip_markers(raw, fence_depth)
                current["end"] = index + 1
                if re.fullmatch(r" {0,3}" + re.escape(char) + "{%d,}\\s*" % length, inner):
                    fence = None
                    close()
                else:
                    current["lines"].append(inner.strip())
                continue
        opening = re.match(r" {0,3}(`{3,}|~{3,})", rest)
        if opening:
            start("fence", "", index)
            fence, in_quote, table = (opening.group(1)[0], len(opening.group(1)), depth), False, None
            continue
        if not text:
            close()
            in_quote, table = False, None
            continue
        heading = re.match(r"(#{1,6})(?:\s+|$)", text)
        if heading:
            title = re.sub(r"(?:^|\s+)#+\s*$", "", text[heading.end():]).strip()
            start("heading", text, index, len(heading.group(1)), title=title)
            close()
            in_quote, table = False, None
            continue
        if current is not None and current["kind"] == "para" and table is None and re.fullmatch(r"=+|-+", text):
            current.update(kind="heading", level=1 if text[0] == "=" else 2, end=index + 1,
                           title=" ".join(line for line in current["lines"] if line))
            close()
            in_quote = False
            continue
        if re.fullmatch(r"([-*_])(\s*\1){2,}", text):
            start("rule", text, index)
            close()
            in_quote, table = False, None
            continue
        if table is not None and "|" in text:
            table["row"] += 1
            start("table", text, index, table=table["id"], row=table["row"])
            close()
            continue
        following = _unquote(lines[index + 1]) if index + 1 < len(lines) else ""
        if "|" in text and "-" in following and _DELIMITER_ROW.fullmatch(following) and \
                len(table_cells(text)) == len(table_cells(following)):
            table = {"id": index, "row": 0}
            start("table", text, index, table=index, row=0)
            close()
            in_quote = False
            continue
        table = None
        if text.startswith("|"):
            start("table", text, index)
            close()
            in_quote = False
            continue
        item = re.match(r"(?:[-*+]|\d+[.)])\s", text)
        if item or (is_quote and not in_quote) or current is None:
            start("item" if item else "para", text, index)
        else:
            current["lines"].append(text)
            current["end"] = index + 1
        if item and not is_quote:
            in_quote = False  # an unquoted block ends the quoted paragraph
        in_quote = in_quote or is_quote
    close()
    return blocks


def logical_units(source):
    """The source's logical paragraphs, as Markdown reads them (see _blocks): soft-wrapped lines join; a heading,
    table row or fenced block is a unit of its own; any block start ends a quoted paragraph."""
    return [b["text"] for b in _blocks(source) if b["text"]]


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


def plan_ids(plan):
    """Every acceptance ID the plan declares (plan level and checkpoints), validated."""
    ids = declared_ids(plan.get("acceptance_ids"), "plan")
    for cp in plan["checkpoints"]:
        ids += declared_ids(cp.get("acceptance_ids"), f"checkpoint {cp.get('id')}")
    return sorted(set(ids))


def plan_scope(plan, checkpoint_id):
    """(owned, enumerated) for an ordinary plan, from structured contract data only (owner amendment 1): enumerated
    are the plan's and every checkpoint's `acceptance_ids`; an intermediate checkpoint owns its declared IDs and the
    final checkpoint, which answers for the whole mission, owns every enumerated ID. Mission and amendment prose
    declares nothing. (None, None) when nothing is enumerated."""
    enumerated = plan_ids(plan)
    if not enumerated:
        return None, None
    cp = next((c for c in plan["checkpoints"] if c["id"] == checkpoint_id), {})
    own = declared_ids(cp.get("acceptance_ids"), f"checkpoint {checkpoint_id}")
    return sorted(set(enumerated if cp.get("type") == "final" else own)), enumerated


def passage_sources(checkpoint, enumerated, mission_text, notes, messages=()):
    """The texts a mission_passage may quote, always original text. The final checkpoint answers for the whole
    effective task: its contract, the mission, the plan notes and each owner amendment message as the owner wrote it
    (no controller framing). Markdown structure is never interpreted to assign prose to checkpoints (owner amendment
    1): where the plan enumerates acceptance IDs, an intermediate checkpoint answers for its own contract (scope and
    exit conditions) only. In a plan without acceptance IDs the whole task applies at every checkpoint (later
    checkpoints are listed to the reviewer as not yet due)."""
    texts = [checkpoint.get("scope", ""), *checkpoint.get("exit_conditions", [])]
    if checkpoint.get("type") == "final" or enumerated is None:
        texts += [mission_text, notes, *messages]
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
                "own contract, its scope and exit conditions)"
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
        if kind == "mission_passage" and f["acceptance_ids"]:  # whatever the finding's weight (owner amendment 1)
            reasons.append(f"{fid}: a mission_passage cites prose, which declares no acceptance IDs (owner amendment "
                           "1): give it empty acceptance_ids, or cite an owned ID with an acceptance_criterion basis")
            continue
        if not imposes_obligation(f):
            if prior and entry_obligation(prior) and not polish_released(prior, f):
                reasons.append(f"{fid}: this ID is (or was) a finding the candidate must resolve; it cannot be "
                               "restated or reused as a follow-up or a non-obligating finding (use a new ID for an "
                               "unrelated follow-up)")
            elif [i for i in f["acceptance_ids"] if owned is None or i not in owned]:
                # every finding, new or restated (a legacy record included), lists only this candidate's own
                # structured IDs (owner amendment 1)
                unknown = [i for i in f["acceptance_ids"] if enumerated is None or i not in enumerated]
                unowned = [i for i in f["acceptance_ids"] if i not in unknown and (owned is None or i not in owned)]
                if unknown:
                    reasons.append(f"{fid}: acceptance IDs the contract does not enumerate: {', '.join(unknown)} "
                                   "(every finding's acceptance_ids come from structured contract data, owner "
                                   "amendment 1; give a non-blocking finding empty acceptance_ids or an owned ID)")
                else:
                    reasons.append(f"{fid}: cites acceptance IDs this candidate does not own ({', '.join(unowned)}); "
                                   "a finding's acceptance_ids list only this candidate's own IDs")
            elif kind in ("acceptance_criterion", "mission_passage"):  # a published citation must exist as cited
                problem = _basis_problem(f, enumerated, list(owned or ()), task_texts, rule_texts, changed_files,
                                         child)
                if problem:
                    reasons.append(problem + " (a non-blocking finding that cites the contract must cite it "
                                             "accurately)")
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
        if restated and (carried or prior.get("blocks_readiness")):
            continue  # an established obligation restated with its recorded basis, within this candidate's IDs
        # a new finding, a changed basis, or a promotion to blocking: its basis must hold for this checkpoint
        problem = _basis_problem(f, enumerated, list(owned or ()), task_texts, rule_texts, changed_files, child)
        if problem:
            note = " (a restatement keeps its established basis or must carry a valid new one)" \
                if prior.get("status") == "open" else ""
            reasons.append(problem + note + label)
    return reasons
