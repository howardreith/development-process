"""Required scenarios: bind a necessary behavior to controller-run gate evidence (acceptance E1, E2).

A plan checkpoint (`required_scenarios`), a plan's mission-wide list (`required_scenarios` at the top level, due at
the final checkpoint) or a sprint child (`scenarios` in the contracts file) can name a scenario:

    {"id": "save-load", "gate": "smoke", "args": ["--scenario", "save_load"],
     "observations": ["^save/load round trip: ok$"], "acceptance_ids": ["E1"]}

It is satisfied only by the newest controller-written receipt, on the candidate, of that declared gate under its
current definition, run with exactly those extra arguments: the receipt must pass and its controller-captured log
must contain a line matching every observation (a regular expression, searched line by line). A prose claim, a
passing run with other arguments (an unrelated smoke), a failed, interrupted or damaged run, a receipt for another
commit or a replaced gate definition, and a run whose log lacks an observation (the scenario was skipped or not
exercised) are all unsatisfied. One run can satisfy several scenarios. A project or plan that declares no scenario
behaves as before.

A satisfied scenario resolves to a stable reference: the receipt and log file names and digests, the run, and for
each observation its physical line number in the saved log and the digest of that line's bytes. Lines are the saved
file's own: split only at "\n" (a form feed or other separator inside a line never starts a new one), with a trailing
"\r" ignored for matching. Pure functions; the controller supplies receipts.
"""
import hashlib
import re

SCENARIO_ID = r"[a-z0-9][a-z0-9._-]{0,63}"
SPEC_FIELDS = {"id", "gate", "args", "observations"}
OPTIONAL_FIELDS = {"acceptance_ids"}


def validate_specs(specs, gates, where):
    """Return the specs unchanged, or raise ValueError naming the first problem. gates: the project's gates."""
    if specs is None:
        return []
    if not isinstance(specs, list):
        raise ValueError(f"{where}: scenarios must be a list")
    seen = set()
    for spec in specs:
        if not isinstance(spec, dict) or not SPEC_FIELDS <= spec.keys() <= SPEC_FIELDS | OPTIONAL_FIELDS:
            raise ValueError(f"{where}: each scenario needs id, gate, args and observations (optionally "
                             "acceptance_ids)")
        sid = spec["id"]
        if not isinstance(sid, str) or not re.fullmatch(SCENARIO_ID, sid) or sid in seen:
            raise ValueError(f"{where}: invalid or duplicate scenario ID {sid!r}")
        seen.add(sid)
        gate = (gates or {}).get(spec["gate"]) if isinstance(spec["gate"], str) else None
        if not gate:
            raise ValueError(f"{where}: scenario {sid} names gate {spec['gate']!r}, which the project does not declare")
        args = spec["args"]
        if not isinstance(args, list) or not all(isinstance(a, str) and a and a != "--" for a in args):
            raise ValueError(f"{where}: scenario {sid} args must be a list of nonempty arguments")
        if args and not (gate.get("extra_args_pattern") and re.fullmatch(gate["extra_args_pattern"], " ".join(args))):
            raise ValueError(f"{where}: scenario {sid} args are not permitted by gate {spec['gate']}'s "
                             "extra_args_pattern")
        observations = spec["observations"]
        if not isinstance(observations, list) or not observations or \
                not all(isinstance(o, str) and o.strip() for o in observations):
            raise ValueError(f"{where}: scenario {sid} needs at least one observation pattern")
        for pattern in observations:
            try:
                re.compile(pattern)
            except re.error as exc:
                raise ValueError(f"{where}: scenario {sid} observation {pattern!r} is not a valid pattern: {exc}")
        ids = spec.get("acceptance_ids", [])
        if not isinstance(ids, list) or not all(isinstance(i, str) and i for i in ids):
            raise ValueError(f"{where}: scenario {sid} acceptance_ids must be a list of IDs")
    return specs


def command(spec):
    return " ".join([spec["gate"], *spec["args"]])


def physical_lines(data):
    """The saved log's lines as bytes, split only at b"\n" (the terminator is not part of a line)."""
    lines = data.split(b"\n")
    return lines[:-1] if lines and lines[-1] == b"" else lines


def line_text(raw):
    text = raw.decode("utf-8", errors="replace")
    return text[:-1] if text.endswith("\r") else text


def observe(spec, log_bytes):
    """([{pattern, line, text_sha256}], None), or (None, the first pattern no line matches)."""
    lines = physical_lines(log_bytes)
    found = []
    for pattern in spec["observations"]:
        rx = re.compile(pattern)
        hit = next((n for n, raw in enumerate(lines, 1) if rx.search(line_text(raw))), None)
        if hit is None:
            return None, pattern
        found.append({"pattern": pattern, "line": hit, "text_sha256": hashlib.sha256(lines[hit - 1]).hexdigest()})
    return found, None


def observation_problem(ref, log_bytes):
    """None when every observation of a reference is at its recorded line, with that line's digest and a match."""
    lines = physical_lines(log_bytes)
    for obs in ref.get("observations") or []:
        n = obs.get("line")
        if not isinstance(n, int) or not 1 <= n <= len(lines):
            return f"its log has no line {n} for {obs.get('pattern')!r}"
        raw = lines[n - 1]
        if hashlib.sha256(raw).hexdigest() != obs.get("text_sha256") or \
                not re.search(obs.get("pattern") or "(?!)", line_text(raw)):
            return f"its log line {n} no longer shows {obs.get('pattern')!r}"
    return None


def resolve(spec, runs, receipt_problems, read_log, identity=lambda path, data: {}):
    """(reference, None) when the scenario is satisfied, else (None, problem).

    runs: [(path, data, stamp)] of this gate on the candidate, under its current definition, with exactly the
    scenario's argument list, in any order (run markers of unfinished runs included as data {"pending": True}).
    receipt_problems(path, data) -> [str]; read_log(path, data) -> bytes (the saved log); identity(path, data) ->
    the receipt's own identity fields for the reference (digest, run)."""
    if not runs:
        return None, (f"no controller-run receipt of `{command(spec)}` on this candidate under the gate's current "
                      "definition (runs on other commits, of a replaced definition, under other gate settings (command, "
                      "argument policy or deadline) or with other arguments do not count)")
    path, data, _ = max(runs, key=lambda run: run[2])
    if data.get("pending"):
        return None, f"the latest run of `{command(spec)}` has not completed (still running or interrupted)"
    problems = ["its receipt is damaged"] if data.get("damaged") else receipt_problems(path, data)
    if problems:
        return None, f"the latest run of `{command(spec)}` is not valid evidence: " + "; ".join(problems)
    found, missing = observe(spec, read_log(path, data))
    if missing is not None:
        return None, (f"the latest run of `{command(spec)}` passed but its log does not show {missing!r}: the "
                      "scenario was skipped or not exercised")
    return {"scenario": spec["id"], "gate": spec["gate"], "args": list(spec["args"]),
            "acceptance_ids": list(spec.get("acceptance_ids", [])), "receipt": path.name,
            **identity(path, data), "log": data["log"], "log_sha256": data["log_sha256"],
            "observations": found}, None
