"""Behavior tests for staged validation of a single final checkpoint (opt-in pilot).

The project may approve delaying explicit, fixed-command gates until after the independent review. The review then
gives a distinct provisional decision, and the controller runs the delayed gates on exactly the reviewed candidate
before the normal archive and owner handoff.

Real cooperating components: temporary Git repositories with a bare origin, the controller's state, locks, gate
subprocesses, receipts, archive commits and readiness checks, driven through the CLI dispatch (`run_cli`). Only the
external model (Codex reviewer, Claude session provenance) and GitHub boundaries are the labeled simulations from
test_agent_review. The gate commands below are real processes. Each one appends its launch to a log outside the
worktree before it checks the tracked sample, so the tests count actual launches rather than reported claims.

Run: python -m unittest agent_review/test_staged_validation.py -v
"""
import contextlib
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
import uuid
from pathlib import Path
from unittest import mock

_HERE = os.path.dirname(os.path.abspath(__file__))
if _HERE not in sys.path:
    sys.path.insert(0, _HERE)
if getattr(sys.modules.get("agent_review"), "__file__", None) is None:
    sys.modules.pop("agent_review", None)
import agent_review as ar  # noqa: E402
from test_agent_review import Env, finding, fixed, git, report, run_cli  # noqa: E402

STAGED = "review_passed_qualification_pending"
GOOD = '{"values": [1, 2, 3], "sum": 6}\n'
BAD_SUM = '{"values": [1, 2, 3], "sum": 7}\n'

# A deterministic gate. It records its launch (gate name and the HEAD it ran on) first, so a run that fails or is cut
# short still counts. Then it checks the tracked sample: `quick` checks shape, `full` also checks the recorded sum and
# `second` checks ordering. No network, model or game is involved.
GATE_SCRIPT = r'''
import json, subprocess, sys
from pathlib import Path
name, log = sys.argv[1], Path(sys.argv[2])
head = subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip()
with log.open("a", encoding="utf-8") as stream:
    stream.write(json.dumps({"gate": name, "head": head}) + "\n")
record = json.loads(Path("sample.json").read_text(encoding="utf-8"))
values = record["values"]
if not isinstance(values, list) or not values or not all(type(v) is int for v in values):
    sys.exit("expected nonempty integer samples")
if name == "full" and sum(values) != record["sum"]:
    sys.exit("computed sum differs from the recorded sum")
if name == "second" and values != sorted(values):
    sys.exit("expected sorted samples")
print(name, head, "OK")
'''


class StagedFixture:
    """A foreground enrollment with one final checkpoint, real gate subprocesses and launch counting."""

    def make_env(self, staged=True, required=("quick", "full"), deferred=("full",), gates=("quick", "full"),
                 checkpoint_gates=None, max_rounds=6, cfg=None, sample=GOOD):
        tools = Path(tempfile.gettempdir()) / f"agent-review-gates-{uuid.uuid4().hex[:8]}"
        tools.mkdir()
        self.addCleanup(shutil.rmtree, tools, True)
        script = tools / "gate.py"
        script.write_text(GATE_SCRIPT, encoding="utf-8")
        log = tools / "launches.jsonl"
        overrides = {"gates": {g: {"argv": [sys.executable, str(script), g, str(log)], "timeout_minutes": 5}
                               for g in gates},
                     "required_gates": list(required), "runtime_lock_paths": []}
        if staged:
            overrides["staged_validation"] = {"mode": "review_then_qualify", "deferred_gates": list(deferred)}
        overrides.update(cfg or {})
        final = {"id": "final", "type": "final", "scope": "s", "exit_conditions": ["e"]}
        if checkpoint_gates is not None:
            final["required_gates"] = list(checkpoint_gates)
        plan = {"schema_version": "agent-review.plan.v1", "mission_id": "fixture", "title": "Fixture mission",
                "checkpoints": [final]}
        env = Env("foreground", plan=plan, cfg_overrides=overrides, max_rounds=max_rounds,
                  extra_files={"sample.json": sample})
        self.addCleanup(env.cleanup)
        env.launch_log, env.gate_script = log, script
        return env

    # -- guarded entry points (the real CLI dispatch with the simulated boundaries) -----------------------------
    @staticmethod
    def eid(env):
        return ar.read_json(env.dir / "state.json")["enrollment_id"]

    def cli(self, env, *argv):
        return run_cli(env, [argv[0], "--enrollment", self.eid(env), *argv[1:]])

    @staticmethod
    def push(env):
        """The fixture project's own push wrapper (a plain fast-forward push of the branch)."""
        env.push()

    def verify(self, env, gate, expect=ar.EXIT_OK):
        code, out = self.cli(env, "verify", "--gate", gate)
        self.assertEqual(expect, code, out)
        return out

    def review(self, env, dispositions=(), validation=None):
        path = env.root / f"report-{uuid.uuid4().hex[:6]}.json"
        path.write_text(json.dumps(report(env, "final", dispositions, validation=validation)), encoding="utf-8")
        return self.cli(env, "review", "--report", str(path))

    def candidate(self, env, n, sample=None):
        """Commit candidate n: the notes list gains entry n (and optionally the sample changes), then push."""
        entries = "".join(f"- entry {i}\n" for i in range(1, n + 1))
        env.commit("notes.md", f"# Notes\n\n{entries}", f"notes: entry {n}")
        if sample is not None:
            env.commit("sample.json", sample, f"sample for candidate {n}")
        self.push(env)
        return git(env.work, "rev-parse", "HEAD")

    # -- observations -------------------------------------------------------------------------------------------
    @staticmethod
    def launches(env, gate=None):
        if not env.launch_log.is_file():
            return []
        rows = [json.loads(line) for line in env.launch_log.read_text(encoding="utf-8").splitlines() if line]
        return [r["head"] for r in rows if gate is None or r["gate"] == gate]

    @staticmethod
    def state(env):
        return ar.read_json(env.dir / "state.json")

    @staticmethod
    def handoffs(env):
        return [c for c in env.gh.comments_list if "awaiting owner review — source" in c["body"]]

    @staticmethod
    def round_item(n, decision="changes_required"):
        """The simulated reviewer's response for round n of a six-candidate sequence: rounds 1-5 find the next missing
        entry (and verify the previous fix); the last round passes."""
        item = {"decision": decision}
        if decision == "changes_required":
            item["findings"] = [finding(f"R{n}-F1")]
        if n > 1:
            item["assessments"] = [(f"R{n - 1}-F1", "fix_verified")]
        return item


class SixCandidateComparisonTests(StagedFixture, unittest.TestCase):
    """T3: the same six substantive decisions under the existing policy and under staged validation."""

    def drive(self, env, staged):
        heads = []
        env.reviewer.script = [self.round_item(n) for n in range(1, 6)]
        env.reviewer.script.append(self.round_item(6, STAGED if staged else "ready_for_owner_review"))
        for n in range(1, 7):
            heads.append(self.candidate(env, n))
            self.verify(env, "quick")
            if not staged:
                self.verify(env, "full")
            dispositions = [fixed(f"R{n - 1}-F1", heads[-1])] if n > 1 else []
            code, out = self.review(env, dispositions)
            self.assertEqual(ar.EXIT_OK, code, out)
        return heads

    def test_staged_runs_the_slow_gate_once_on_the_accepted_candidate(self):
        env = self.make_env(staged=True)
        heads = self.drive(env, staged=True)
        self.assertEqual(6, len(env.reviewer.calls))
        self.assertEqual(heads, self.launches(env, "quick"))
        self.assertEqual([], self.launches(env, "full"), "no slow run before the sixth decision")
        state = self.state(env)
        self.assertEqual(("ACTIVE", "qualify"), (state["status"], state["phase"]))
        self.assertIsNone(state.get("ready_review"))
        self.assertEqual([], self.handoffs(env))
        code, out = self.cli(env, "qualify")
        self.assertEqual(ar.EXIT_OK, code, out)
        self.assertEqual([heads[-1]], self.launches(env, "full"), "exactly one slow run, on H6")
        state = self.state(env)
        self.assertEqual("AWAITING_OWNER_REVIEW", state["status"])
        self.assertEqual(heads[-1], state["handoff"]["H"])
        self.assertEqual(1, len(self.handoffs(env)))
        self.assertEqual(6, len(env.reviewer.calls), "no seventh review")
        self.assertIn("mechanical qualification", self.handoffs(env)[0]["body"])

    def test_control_runs_the_slow_gate_for_every_candidate(self):
        env = self.make_env(staged=False)
        heads = self.drive(env, staged=False)
        self.assertEqual(6, len(env.reviewer.calls))
        self.assertEqual(heads, self.launches(env, "quick"))
        self.assertEqual(heads, self.launches(env, "full"))
        code, out = self.cli(env, "finalize")
        self.assertEqual(ar.EXIT_OK, code, out)
        state = self.state(env)
        self.assertEqual(("AWAITING_OWNER_REVIEW", heads[-1]), (state["status"], state["handoff"]["H"]))
        self.assertEqual(1, len(self.handoffs(env)))
        self.assertEqual(6, len(env.reviewer.calls))
        self.assertEqual(6, len(self.launches(env, "full")))


if __name__ == "__main__":
    unittest.main()
