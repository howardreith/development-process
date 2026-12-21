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
from test_agent_review import Env, finding, fixed, git, receipt_path, report, run_cli  # noqa: E402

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
if (log.parent / ("fail-" + name)).exists():  # an external failing condition the test controls
    sys.exit("forced failure: the test's failing condition is present")
if name == "full" and sum(values) != record["sum"]:
    sys.exit("computed sum differs from the recorded sum")
if name == "second" and values != sorted(values):
    sys.exit("expected sorted samples")
print(name, head, "OK")
'''


class StagedFixture:
    """A foreground enrollment with one final checkpoint, real gate subprocesses and launch counting."""

    def make_env(self, staged=True, required=("quick", "full"), deferred=("full",), gates=("quick", "full"),
                 checkpoint_gates=None, max_rounds=6, cfg=None, sample=GOOD, extra_gates=None):
        tools = Path(tempfile.gettempdir()) / f"agent-review-gates-{uuid.uuid4().hex[:8]}"
        tools.mkdir()
        self.addCleanup(shutil.rmtree, tools, True)
        script = tools / "gate.py"
        script.write_text(GATE_SCRIPT, encoding="utf-8")
        log = tools / "launches.jsonl"
        overrides = {"gates": {g: {"argv": [sys.executable, str(script), g, str(log)], "timeout_minutes": 5}
                               for g in gates},
                     "required_gates": list(required), "runtime_lock_paths": []}
        if ((cfg or {}).get("staged_validation") or {}).get("mode") == "guarded_offline":
            for gate in overrides["gates"].values():
                gate["offline_inputs"] = {"files": [str(script)], "environment": ["PATH"]}
        overrides["gates"].update(extra_gates or {})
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


class ProvisionalFixture(StagedFixture):
    """Reach the provisional stage: one candidate, its quick gate, one review that passes provisionally."""

    def provisional(self, env, sample=None, decision=STAGED):
        head = self.candidate(env, 1, sample=sample)
        self.verify(env, "quick")
        env.reviewer.script = [{"decision": decision}]
        code, out = self.review(env)
        self.assertEqual(ar.EXIT_OK, code, out)
        state = self.state(env)
        self.assertEqual(("ACTIVE", "qualify"), (state["status"], state["phase"]))
        return head

    def status(self, env):
        code, out = self.cli(env, "status")
        self.assertEqual(ar.EXIT_OK, code, out)
        return out

    def resume(self, env, reason="owner checked the hold"):
        code, out = self.cli(env, "resume", "--reason", reason)
        self.assertEqual(ar.EXIT_OK, code, out)
        return out


class PolicyTests(StagedFixture, unittest.TestCase):
    """T1: the gate plan never reduces the complete requirement; invalid staging is refused."""

    CP = {"id": "final", "type": "final", "scope": "s", "exit_conditions": ["e"]}

    @staticmethod
    def cfg(required=("fast", "full"), deferred=None, gates=("fast", "full"), **extra):
        cfg = {"gates": {g: {"argv": ["python", f"{g}.py"]} for g in gates}, "runtime_lock_paths": []}
        if required is not None:
            cfg["required_gates"] = list(required)
        if deferred is not None:
            cfg["staged_validation"] = {"mode": "review_then_qualify", "deferred_gates": list(deferred)}
        cfg.update(extra)
        return cfg

    def plan(self, cfg, adds=()):
        return ar.staged_gate_plan(cfg, {**self.CP, **({"required_gates": list(adds)} if adds else {})})

    def test_the_documented_examples(self):
        legacy = self.plan(self.cfg())
        self.assertEqual({"required": ["fast", "full"], "review": ["fast", "full"], "deferred": []}, legacy)
        pilot = self.plan(self.cfg(deferred=["full"]))
        self.assertEqual({"required": ["fast", "full"], "review": ["fast"], "deferred": ["full"]}, pilot)
        early = self.plan(self.cfg(deferred=["full"], gates=("fast", "full", "witness")), adds=("full", "witness"))
        self.assertEqual({"required": ["fast", "full", "witness"], "review": ["fast", "full", "witness"],
                          "deferred": []}, early)
        partial = self.plan(self.cfg(required=("fast", "full", "integration"), deferred=["full", "integration"],
                                     gates=("fast", "full", "integration")), adds=("integration",))
        self.assertEqual({"required": ["fast", "full", "integration"], "review": ["fast", "integration"],
                          "deferred": ["full"]}, partial)

    def test_omitted_project_list_still_requires_every_declared_gate(self):
        plan = self.plan(self.cfg(required=None, deferred=["full"], gates=("a", "full", "z")))
        self.assertEqual(["a", "full", "z"], plan["required"])
        self.assertEqual(["full"], plan["deferred"])

    def test_no_required_id_ever_disappears(self):
        gates = ("a", "b", "c", "d")
        for deferred in (["a"], ["b", "c"], ["a", "b", "c"]):
            for adds in ((), ("a",), ("d",), ("a", "b", "c")):
                cfg = self.cfg(required=("a", "b", "c"), deferred=deferred, gates=gates)
                if not ({"a", "b", "c"} - set(deferred)) | set(adds):
                    with self.assertRaises(ar.UsageError):  # an empty review set is refused, never reduced
                        self.plan(cfg, adds)
                    continue
                plan = self.plan(cfg, adds)
                self.assertEqual(sorted({"a", "b", "c"} | set(adds)), plan["required"])
                self.assertEqual(set(plan["required"]), set(plan["review"]) | set(plan["deferred"]))
                self.assertFalse(set(plan["review"]) & set(plan["deferred"]))
                self.assertTrue(set(adds) <= set(plan["review"]), "a checkpoint requirement stays early")

    def test_malformed_and_ineligible_opt_ins_are_refused(self):
        cases = {
            "not an object": self.cfg(staged_validation=["full"]),
            "unknown setting": self.cfg(staged_validation={"mode": "review_then_qualify", "deferred_gates": ["full"],
                                                           "skip": True}),
            "unsupported mode": self.cfg(staged_validation={"mode": "after_handoff", "deferred_gates": ["full"]}),
            "empty list": self.cfg(deferred=[]),
            "duplicate": self.cfg(deferred=["full", "full"]),
            "undeclared": self.cfg(deferred=["slow"]),
            "not required": self.cfg(required=("fast",), deferred=["full"]),
            "variable command": self.cfg(deferred=["full"], gates=("fast", "full"))
            | {"gates": {"fast": {"argv": ["f"]}, "full": {"argv": ["g"], "extra_args_pattern": ".*"}}},
            "runtime project": self.cfg(deferred=["full"], runtime_lock_paths=["C:/lab/runtime.lock"]),
            "dotted ID": self.cfg(required=("fast", "slow.test"), deferred=["slow.test"], gates=("fast", "slow.test")),
            "empty command": self.cfg(deferred=["full"])
            | {"gates": {"fast": {"argv": ["f"]}, "full": {"argv": []}}},
            "blank argument": self.cfg(deferred=["full"])
            | {"gates": {"fast": {"argv": ["f"]}, "full": {"argv": ["python", " "]}}},
        }
        for label, cfg in cases.items():
            with self.subTest(label):
                self.assertTrue(ar.staged_policy_problems(cfg))
                with self.assertRaises(ar.UsageError):
                    self.plan(cfg)
        with self.assertRaises(ar.UsageError) as empty:  # nothing would be checked before review
            self.plan(self.cfg(required=("full",), deferred=["full"], gates=("full",)))
        self.assertIn("no gate to pass before the independent review", str(empty.exception))

    def test_project_load_refuses_a_malformed_opt_in(self):
        env = self.make_env(staged=False)
        bad = ar.read_json(env.wf / "projects" / "test.json")
        bad["staged_validation"] = {"mode": "review_then_qualify", "deferred_gates": ["missing"]}
        ar.atomic_write_json(env.wf / "projects" / "bad.json", bad)
        with self.assertRaises(ar.UsageError) as refused:
            ar.load_project("bad", env.wf)
        self.assertIn("does not declare", str(refused.exception))

    def test_unsupported_enrollments_are_refused_before_anything_is_created(self):
        env = self.make_env(staged=False)
        cfg = ar.read_json(env.wf / "projects" / "test.json")
        cfg["staged_validation"] = {"mode": "review_then_qualify", "deferred_gates": ["full"]}
        ar.atomic_write_json(env.wf / "projects" / "test.json", cfg)
        two = {"schema_version": "agent-review.plan.v1", "mission_id": "fixture", "checkpoints": [
            {"id": "one", "type": "intermediate", "scope": "s", "exit_conditions": ["e"]},
            {"id": "final", "type": "final", "scope": "s", "exit_conditions": ["e"]}]}
        ar.atomic_write_json(env.wf / "plans" / "two.json", two)
        state_root = env.root / "other-state"
        for label, args in (("headless", env.args(mode="headless", state_root=str(state_root))),
                            ("two checkpoints", env.args(plan=str(env.wf / "plans" / "two.json"),
                                                         state_root=str(state_root)))):
            with self.subTest(label), self.assertRaises(ar.UsageError) as refused:
                ar.enroll(args, github=env.gh, root=env.wf, developer=env.developer)
            self.assertIn("nothing was created", str(refused.exception))
        self.assertFalse(state_root.exists() and any(state_root.iterdir()))

    def test_an_early_override_of_every_delayed_gate_keeps_normal_behavior(self):
        env = self.make_env(staged=True, checkpoint_gates=["full"])
        self.assertNotIn("staged_validation", self.state(env))
        self.candidate(env, 1)
        self.verify(env, "quick")
        env.reviewer.script = [{"decision": "ready_for_owner_review"}]
        code, out = self.review(env)
        self.assertEqual(ar.EXIT_USAGE, code)
        self.assertIn("full", out["refused"])  # the override wins: full is due before review
        self.assertEqual([], env.reviewer.calls)

    def test_a_changed_policy_after_enrollment_stops_instead_of_reducing_coverage(self):
        env = self.make_env(staged=True)
        self.candidate(env, 1)
        self.verify(env, "quick")
        state = self.state(env)
        state["project"]["staged_validation"]["deferred_gates"] = ["full", "quick"]  # supervisor-level tampering
        ar.atomic_write_json(env.dir / "state.json", state)
        code, out = self.review(env)
        self.assertNotEqual(ar.EXIT_OK, code)
        self.assertEqual([], env.reviewer.calls)
        self.assertEqual("BLOCKED", self.state(env)["status"])


class AdmissionTests(ProvisionalFixture, unittest.TestCase):
    """T2: invalid submissions never reach the reviewer; valid pending work is disclosed and review proceeds."""

    def test_missing_stale_and_claimed_only_proof_are_refused_without_a_review(self):
        env = self.make_env()
        first = self.candidate(env, 1)
        code, out = self.review(env)  # no quick receipt at all
        self.assertEqual(ar.EXIT_USAGE, code)
        self.assertIn("quick", out["refused"])
        self.verify(env, "quick")
        self.candidate(env, 2)  # the receipt now belongs to the previous candidate
        code, out = self.review(env)
        self.assertEqual(ar.EXIT_USAGE, code)
        self.assertIn("quick", out["refused"])
        claimed = [{"command": g, "required": True, "result": "pass", "duration": "1s", "scope_and_limits": "claimed"}
                   for g in ("quick", "full")]
        code, out = self.review(env, validation=claimed)  # a report claiming success is not a receipt
        self.assertEqual(ar.EXIT_USAGE, code)
        self.assertEqual(0, len(env.reviewer.calls))
        self.assertEqual([first], self.launches(env, "quick"))

    def test_valid_quick_proof_with_the_suite_due_is_disclosed_and_reviewed(self):
        env = self.make_env()
        head = self.candidate(env, 1)
        self.verify(env, "quick")
        env.reviewer.script = [{"decision": STAGED}]
        code, out = self.review(env)
        self.assertEqual(ar.EXIT_OK, code, out)
        self.assertEqual(1, len(env.reviewer.calls))
        prompt = env.reviewer.calls[0]["prompt"]
        self.assertIn("have NOT run on H", prompt)
        self.assertIn(STAGED, prompt)
        request = next(c["body"] for c in env.gh.comments_list if "review request" in c["body"])
        self.assertIn("due after a provisional review, not run (no evidence yet): `full`", request)
        self.assertEqual([], self.launches(env, "full"))
        self.assertIn("qualify", out["review"]["next"])
        self.assertIn("not ready for owner review", out["review"]["next"])
        self.assertEqual(head, self.state(env)["provisional_review"]["H"])

    def test_a_known_failure_of_a_delayed_gate_cannot_be_scheduled_later(self):
        env = self.make_env()
        self.candidate(env, 1, sample=BAD_SUM)
        self.verify(env, "quick")
        self.verify(env, "full", expect=ar.EXIT_BLOCKED)  # the developer ran it voluntarily and it failed
        code, out = self.review(env)
        self.assertEqual(ar.EXIT_USAGE, code)
        self.assertIn("already failed", out["refused"])
        self.assertEqual([], env.reviewer.calls)

    def test_a_delayed_gate_that_already_passed_on_these_inputs_is_not_due_again(self):
        env = self.make_env()
        head = self.candidate(env, 1)
        self.verify(env, "quick")
        self.verify(env, "full")
        env.reviewer.script = [{"decision": STAGED}] * 3  # nothing is outstanding: a provisional decision is invalid
        code, _ = self.review(env)
        self.assertNotEqual(ar.EXIT_OK, code)
        env2 = self.make_env()
        head2 = self.candidate(env2, 1)
        self.verify(env2, "quick")
        self.verify(env2, "full")
        env2.reviewer.script = [{"decision": "ready_for_owner_review"}]
        code, out = self.review(env2)
        self.assertEqual(ar.EXIT_OK, code, out)
        self.assertEqual("finalize", self.state(env2)["phase"])
        code, out = self.cli(env2, "finalize")
        self.assertEqual((ar.EXIT_OK, "AWAITING_OWNER_REVIEW"), (code, out["result"]))
        self.assertEqual([head2], self.launches(env2, "full"), "no duplicate run")
        self.assertEqual([head], self.launches(env, "full"))


class DecisionTests(ProvisionalFixture, unittest.TestCase):
    """G2: the provisional decision is distinct, never an early ready verdict, and never available elsewhere."""

    def invalid(self, env, item, expect_reason, full_runs=0):
        env.reviewer.script = [item, item, item]  # every attempt of the round returns the same invalid result
        code, out = self.review(env)
        self.assertEqual(ar.EXIT_BLOCKED, code, out)
        self.assertIn(expect_reason, out["reason"] + json.dumps(self.state(env)["rounds"][-1]["attempts"]))
        state = self.state(env)
        self.assertIsNone(state.get("provisional_review"))
        self.assertIsNone(state.get("ready_review"))
        self.assertEqual(full_runs, len(self.launches(env, "full")))

    def test_an_early_ready_verdict_is_rejected_while_gates_are_delayed(self):
        env = self.make_env()
        self.candidate(env, 1)
        self.verify(env, "quick")
        self.invalid(env, {"decision": "ready_for_owner_review"}, "must be review_passed_qualification_pending")

    def test_the_provisional_decision_is_unavailable_without_staging(self):
        env = self.make_env(staged=False)
        self.candidate(env, 1)
        self.verify(env, "quick")
        self.verify(env, "full")
        self.invalid(env, {"decision": STAGED}, "available only when staged validation", full_runs=1)

    def test_a_provisional_pass_with_an_essential_missing_observation_is_rejected(self):
        env = self.make_env()
        self.candidate(env, 1)
        self.verify(env, "quick")
        gaps = {"inspected": ["notes.md"], "executed_verification": [], "source_inspection_only": [],
                "required_gaps": ["the loader trace for the changed entry"], "limitations": []}
        self.invalid(env, {"decision": STAGED, "override": {"evidence_assessment": gaps}}, "required evidence gaps")

    def test_a_provisional_pass_over_an_unresolved_blocker_is_rejected(self):
        env = self.make_env()
        head = self.candidate(env, 1)
        self.verify(env, "quick")
        env.reviewer.script = [{"decision": "changes_required", "findings": [finding("R1-F1")]}]
        self.assertEqual(ar.EXIT_OK, self.review(env)[0])
        head = self.candidate(env, 2)
        self.verify(env, "quick")
        rejected = {"decision": STAGED, "findings": [finding("R1-F1")], "assessments": [("R1-F1", "fix_rejected")]}
        env.reviewer.script = [rejected] * 3
        code, out = self.review(env, [fixed("R1-F1", head)])
        self.assertEqual(ar.EXIT_BLOCKED, code, out)
        self.assertIsNone(self.state(env).get("provisional_review"))
        self.assertEqual([], self.launches(env, "full"))

    def test_an_unresolved_blocker_disposition_or_pending_restoration_stops_before_review(self):
        env = self.make_env()
        self.candidate(env, 1)
        self.verify(env, "quick")
        path = env.root / "pending.json"
        path.write_text(json.dumps(report(env, "final", restoration="pending")), encoding="utf-8")
        code, out = self.cli(env, "review", "--report", str(path))
        self.assertEqual(ar.EXIT_PAUSED, code, out)
        self.assertIn("restoration", out["reason"])
        self.assertEqual([], env.reviewer.calls)
        self.assertEqual([], self.launches(env, "full"))


class ProvisionalStageTests(ProvisionalFixture, unittest.TestCase):
    """T4: the provisional stage is visible and cannot be turned into readiness by any other route."""

    def test_status_bypasses_and_reload(self):
        env = self.make_env()
        head = self.provisional(env)
        status = self.status(env)
        staged = status["staged_validation"]
        self.assertEqual("passed", staged["gates"]["quick"]["result"])
        self.assertTrue(staged["gates"]["full"]["result"].startswith("due now"))
        self.assertFalse(staged["ready_for_owner_review"])
        self.assertIn("qualify", staged["next_step"])
        self.assertEqual(head, staged["provisional_review"]["H"])
        published = "\n".join(c["body"] for c in env.gh.comments_list)
        self.assertIn("Review passed; qualification pending", published)
        self.assertNotIn("awaiting owner review", published)
        self.assertNotIn("awaiting owner review", env.gh.body)
        for argv, fragment in ((("finalize",), "follows a ready review"), (("archive",), "first archive"),
                               (("verify", "--gate", "full"), "helpers act only during development"),
                               (("review", "--report", str(env.root / "none.json")), "nothing to review")):
            with self.subTest(argv[0]):
                code, out = self.cli(env, *argv)
                self.assertEqual(ar.EXIT_USAGE, code, out)
                self.assertIn(fragment, out["refused"])
        state = self.state(env)  # reloaded from disk
        self.assertEqual(("ACTIVE", "qualify"), (state["status"], state["phase"]))
        self.assertIsNone(state.get("ready_review"))
        self.assertIsNone(state.get("handoff"))
        self.assertEqual(head, git(env.origin, "rev-parse", f"refs/heads/{env.branch}"), "no archive commit")
        self.assertEqual([], self.launches(env, "full"))
        self.assertIn("qualify", self.status(env)["staged_validation"]["next_step"])  # still discoverable

    def test_qualify_is_refused_to_another_session(self):
        env = self.make_env()
        self.provisional(env)
        with mock.patch.dict(os.environ, {"CLAUDE_CODE_SESSION_ID": "another-session"}):
            code, out = self.cli(env, "qualify")
        self.assertEqual(ar.EXIT_USAGE, code)
        self.assertIn("only the enrolled foreground session", out["refused"])
        self.assertEqual([], self.launches(env, "full"))


class QualificationFailureTests(ProvisionalFixture, unittest.TestCase):
    """T5: a failing delayed gate blocks the handoff; only a reviewed and qualified correction is handed off."""

    def test_failure_then_reviewed_correction(self):
        env = self.make_env()
        bad = self.provisional(env, sample=BAD_SUM)
        code, out = self.cli(env, "qualify")
        self.assertEqual(ar.EXIT_BLOCKED, code, out)
        state = self.state(env)
        self.assertEqual(("ACTIVE", "develop"), (state["status"], state["phase"]))
        self.assertEqual([bad], [f["H"] for f in state["qualification_failures"]])
        self.assertIsNone(state.get("provisional_review"))
        self.assertEqual([], self.handoffs(env))
        self.assertTrue(any("qualification failed" in c["body"] for c in env.gh.comments_list))
        self.assertEqual([bad], self.launches(env, "full"))
        code, out = self.review(env)  # the failed candidate is never resubmitted
        self.assertEqual(ar.EXIT_USAGE, code)
        self.assertIn("failed", out["refused"])
        good = self.candidate(env, 2, sample=GOOD)
        self.verify(env, "quick")
        env.reviewer.script = [{"decision": STAGED}]
        code, out = self.review(env)
        self.assertEqual(ar.EXIT_OK, code, out)
        self.assertIn("Correction after a failed qualification", env.reviewer.calls[-1]["prompt"])
        code, out = self.cli(env, "qualify")
        self.assertEqual((ar.EXIT_OK, "AWAITING_OWNER_REVIEW"), (code, out["result"]))
        self.assertEqual([bad, good], self.launches(env, "full"))
        self.assertEqual(2, len(env.reviewer.calls))
        self.assertEqual(1, len(self.handoffs(env)))
        self.assertEqual(good, self.state(env)["handoff"]["H"])

    def test_a_later_green_run_does_not_erase_a_known_failure(self):
        env = self.make_env()
        head = self.provisional(env)
        flag = env.launch_log.parent / "fail-full"
        flag.write_text("present\n", encoding="utf-8")
        self.assertEqual(ar.EXIT_BLOCKED, self.cli(env, "qualify")[0])
        flag.unlink()
        self.verify(env, "full")  # green now, on the same candidate
        code, out = self.review(env)
        self.assertEqual(ar.EXIT_USAGE, code)
        self.assertIn("does not erase it", out["refused"])
        self.assertEqual(1, len(env.reviewer.calls))
        self.assertEqual([], self.handoffs(env))
        self.assertEqual([head, head], self.launches(env, "full"))


class RestartTests(ProvisionalFixture, unittest.TestCase):
    """T6: retry only missing work when it demonstrably never started; unknown work holds; no duplicates."""

    def second_gate_env(self):
        """Two delayed gates. `second` is a launcher that does not exist yet: its first launch cannot start."""
        tools = Path(tempfile.gettempdir()) / f"agent-review-second-{uuid.uuid4().hex[:8]}"
        tools.mkdir()
        self.addCleanup(shutil.rmtree, tools, True)
        launcher = tools / ("second.cmd" if os.name == "nt" else "second")
        env = self.make_env(required=("quick", "full", "second"), deferred=("full", "second"),
                            extra_gates={"second": {"argv": [str(launcher)], "timeout_minutes": 5}})
        return env, launcher

    @staticmethod
    def write_launcher(env, launcher):
        if os.name == "nt":
            launcher.write_text(f'@"{sys.executable}" "{env.gate_script}" second "{env.launch_log}"\n',
                                encoding="utf-8")
        else:
            launcher.write_text(f'#!/bin/sh\nexec "{sys.executable}" "{env.gate_script}" second "{env.launch_log}"\n',
                                encoding="utf-8")
            launcher.chmod(0o755)

    def test_retry_only_the_gate_that_never_started(self):
        env, launcher = self.second_gate_env()
        head = self.provisional(env)
        code, out = self.cli(env, "qualify")
        self.assertEqual(ar.EXIT_PAUSED, code, out)
        self.assertIn("could not be started", out["result"])
        state = self.state(env)
        self.assertEqual(("ACTIVE", "qualify"), (state["status"], state["phase"]))
        self.assertEqual([head], self.launches(env, "full"))
        self.write_launcher(env, launcher)  # the infrastructure problem is resolved
        code, out = self.cli(env, "qualify")
        self.assertEqual((ar.EXIT_OK, "AWAITING_OWNER_REVIEW"), (code, out["result"]))
        self.assertEqual([head], self.launches(env, "full"), "the earlier success is kept, not repeated")
        self.assertEqual([head], self.launches(env, "second"))
        code, out = self.cli(env, "qualify")  # restart once every success is durable
        self.assertEqual(ar.EXIT_USAGE, code, out)
        self.assertEqual(([head], [head]), (self.launches(env, "full"), self.launches(env, "second")))
        self.assertEqual(1, len(self.handoffs(env)))
        self.assertEqual(1, len(env.reviewer.calls))

    def unanswered_marker(self, env, head, pid):
        """A run marker for `full` on head with no receipt, as an interrupted helper leaves it."""
        ctl = env.controller()
        path = receipt_path(ctl, head, "full").with_suffix(".pending")
        path.parent.mkdir(parents=True, exist_ok=True)
        argv = [a.replace("{repo_root}", ctl.state["repo_root"]) for a in ctl.cfg["gates"]["full"]["argv"]]
        ar.atomic_write_json(path, {"gate": "full", "argv": argv, "candidate": head, "started": ar.now_iso(),
                                    "run_id": uuid.uuid4().hex, "pid": pid, "gate_pid": pid})
        return path

    def test_a_running_or_unknown_run_holds_until_explicitly_resolved(self):
        env = self.make_env()
        head = self.provisional(env)
        live = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(120)"])
        self.addCleanup(live.wait)
        self.addCleanup(live.kill)
        marker = self.unanswered_marker(env, head, live.pid)
        code, out = self.cli(env, "qualify")
        self.assertEqual(ar.EXIT_PAUSED, code, out)
        self.assertIn("still in progress", out["result"])
        self.assertEqual([], self.launches(env, "full"), "no parallel launch")
        live.kill()
        live.wait()
        code, out = self.cli(env, "qualify")
        self.assertEqual(ar.EXIT_PAUSED, code, out)
        self.assertIn("cannot be established", out["result"])
        self.assertEqual([], self.launches(env, "full"))
        self.assertTrue(marker.is_file(), "the evidence is kept")
        code, out = self.cli(env, "qualify", "--rerun-unknown")
        self.assertEqual((ar.EXIT_OK, "AWAITING_OWNER_REVIEW"), (code, out["result"]))
        self.assertEqual([head], self.launches(env, "full"))
        reruns = self.state(env)["qualification_reruns"]
        self.assertEqual([("full", marker.name)], [(r["gate"], r["evidence"]) for r in reruns])
        self.assertTrue(marker.is_file())

    def test_an_interrupted_finalization_resumes_without_repeating_qualification(self):
        env = self.make_env()
        head = self.provisional(env)
        real = ar.Controller.finalize
        calls = []

        def interrupted(ctl):
            calls.append(1)
            if len(calls) == 1:
                raise KeyboardInterrupt("simulated interruption after the qualification was recorded")
            return real(ctl)
        with mock.patch.object(ar.Controller, "finalize", interrupted), self.assertRaises(KeyboardInterrupt):
            self.cli(env, "qualify")
        state = self.state(env)
        self.assertEqual(("ACTIVE", "finalize"), (state["status"], state["phase"]))
        self.assertEqual(head, state["qualification"]["H"])
        code, out = self.cli(env, "qualify")
        self.assertEqual((ar.EXIT_OK, "AWAITING_OWNER_REVIEW"), (code, out["result"]))
        self.assertEqual([head], self.launches(env, "full"))
        self.assertEqual(1, len(self.handoffs(env)))


class StalenessTests(ProvisionalFixture, unittest.TestCase):
    """T7: a moved head or comparison, lost review evidence or altered qualification evidence never leads to a stale
    handoff, and a stale review never authorizes another candidate."""

    def assert_invalidated(self, env, fragment):
        code, out = self.cli(env, "qualify")
        self.assertEqual(ar.EXIT_PAUSED, code, out)
        self.assertIn(fragment, out["reason"])
        state = self.state(env)
        self.assertEqual("develop", state["phase"])
        self.assertIsNone(state.get("provisional_review"))
        self.assertEqual(fragment in state["superseded_provisional"][-1]["why"], True)
        self.assertEqual([], self.launches(env, "full"))
        self.assertEqual([], self.handoffs(env))
        self.assertTrue(any("provisional review is not current" in c["body"] for c in env.gh.comments_list))
        return state

    def test_a_moved_head_invalidates_the_provisional_review(self):
        env = self.make_env()
        self.provisional(env)
        env.commit("notes.md", "# Notes\n\nunreviewed change\n", "unreviewed change")
        env.push()
        self.assert_invalidated(env, "not the reviewed")
        self.resume(env)
        code, out = self.cli(env, "qualify")  # the stale review cannot authorize the new head
        self.assertEqual(ar.EXIT_USAGE, code)
        self.assertEqual(1, len(env.reviewer.calls))

    def test_a_moved_merge_base_invalidates_the_provisional_review(self):
        env = self.make_env()
        self.provisional(env)
        git(env.origin, "update-ref", "refs/heads/master", env.base_root)  # the target no longer contains M
        self.assert_invalidated(env, "merge base moved")

    def test_lost_review_evidence_invalidates_the_provisional_review(self):
        env = self.make_env()
        head = self.provisional(env)
        ctl = env.controller()
        _, paths = ctl.gate_status(head)["quick"]
        log = paths[-1].with_name(ar.read_json(paths[-1])["log"])
        log.write_text("edited\n", encoding="utf-8")
        self.assert_invalidated(env, "required review evidence is no longer valid: quick")

    def test_altered_qualification_evidence_is_re_established_before_any_archive(self):
        env = self.make_env()
        head = self.provisional(env)
        real = ar.Controller.finalize
        calls = []

        def interrupted(ctl):
            calls.append(1)
            if len(calls) == 1:
                raise KeyboardInterrupt("simulated interruption after the qualification was recorded")
            return real(ctl)
        with mock.patch.object(ar.Controller, "finalize", interrupted), self.assertRaises(KeyboardInterrupt):
            self.cli(env, "qualify")
        ctl = env.controller()
        _, paths = ctl.gate_status(head)["full"]
        log = paths[-1].with_name(ar.read_json(paths[-1])["log"])
        log.write_text("edited\n", encoding="utf-8")
        code, out = self.cli(env, "qualify")
        self.assertEqual(ar.EXIT_PAUSED, code, out)
        self.assertIn("qualification proof", out["reason"])
        state = self.state(env)
        self.assertEqual("qualify", state["phase"])
        self.assertIsNone(state.get("ready_review"))
        self.assertEqual(head, git(env.origin, "rev-parse", f"refs/heads/{env.branch}"), "nothing was archived")
        self.assertEqual([], self.handoffs(env))
        self.resume(env)
        code, out = self.cli(env, "qualify")  # the altered receipt's outcome cannot be established: hold
        self.assertEqual(ar.EXIT_PAUSED, code, out)
        self.assertIn("cannot be established", out["result"])
        code, out = self.cli(env, "qualify", "--rerun-unknown")
        self.assertEqual((ar.EXIT_OK, "AWAITING_OWNER_REVIEW"), (code, out["result"]))
        self.assertEqual([head, head], self.launches(env, "full"))
        self.assertEqual(1, len(self.handoffs(env)))
        self.assertEqual(1, len(env.reviewer.calls))


class HostedCheckTests(ProvisionalFixture, unittest.TestCase):
    """T8: a withheld required hosted check stops the handoff even when every mechanical gate is green; once it is
    available the unchanged candidate finishes through the supported path with no extra review or gate run."""

    def test_withheld_required_check(self):
        env = self.make_env()
        head = self.provisional(env)
        env.gh.required = [{"context": "ci", "app_id": None}]
        code, out = self.cli(env, "qualify")
        self.assertEqual(ar.EXIT_BLOCKED, code, out)
        self.assertIn("required check ci", out["reason"])
        self.assertEqual([], self.handoffs(env))
        self.assertEqual([head], self.launches(env, "full"))
        env.gh.check_results[head] = [{"name": "ci", "status": "completed", "conclusion": "success", "app_id": 1}]
        code, out = self.cli(env, "resume", "--reason", "the required check has completed")
        self.assertEqual(ar.EXIT_OK, code, out)
        self.assertEqual("AWAITING_OWNER_REVIEW", self.state(env)["status"])
        self.assertEqual(1, len(self.handoffs(env)))
        self.assertEqual([head], self.launches(env, "full"))
        self.assertEqual(1, len(env.reviewer.calls))


class ResultMeaningTests(ProvisionalFixture, unittest.TestCase):
    """PRO-01: a completed failure of a delayed gate is sticky through either entry point; a run without a test
    result holds and is retried only once its process has ended; only the controller can establish a non-start."""

    def test_a_failure_found_before_review_survives_a_green_rerun_and_reload(self):
        env = self.make_env()
        head = self.candidate(env, 1)
        self.verify(env, "quick")
        flag = env.launch_log.parent / "fail-full"
        flag.write_text("present\n", encoding="utf-8")
        self.verify(env, "full", expect=ar.EXIT_BLOCKED)
        code, out = self.review(env)
        self.assertEqual(ar.EXIT_USAGE, code)
        flag.unlink()
        self.verify(env, "full")  # green on the unchanged candidate
        code, out = self.review(env)
        self.assertEqual(ar.EXIT_USAGE, code, out)
        self.assertIn("does not erase it", out["refused"])
        self.assertEqual([], env.reviewer.calls)
        self.assertEqual([], self.handoffs(env))
        status = self.status(env)["staged_validation"]  # a fresh controller, from disk
        self.assertTrue(status["gates"]["full"]["result"].startswith("failed"))
        self.assertEqual([head, head], self.launches(env, "full"))

    def slow_env(self):
        return self.make_env(extra_gates={"full": {
            "argv": [sys.executable, str(self.slow_script()), str(self.slow_flag), "full"], "timeout_minutes": 0.1}})

    def slow_script(self):
        tools = Path(tempfile.gettempdir()) / f"agent-review-slow-{uuid.uuid4().hex[:8]}"
        tools.mkdir()
        self.addCleanup(shutil.rmtree, tools, True)
        self.slow_flag = tools / "slow"
        script = tools / "slow.py"
        script.write_text("import sys, time\nfrom pathlib import Path\n"
                          "print('started', flush=True)\n"
                          "if Path(sys.argv[1]).exists():\n    time.sleep(60)\n", encoding="utf-8")
        return script

    def test_a_timeout_holds_and_is_retried_once_its_process_has_ended(self):
        env = self.slow_env()
        self.slow_flag.write_text("slow\n", encoding="utf-8")
        self.provisional(env)
        code, out = self.cli(env, "qualify")
        self.assertEqual(ar.EXIT_PAUSED, code, out)
        self.assertIn("produced no test result", out["result"])
        state = self.state(env)
        self.assertEqual(("ACTIVE", "qualify"), (state["status"], state["phase"]))
        self.assertFalse(state.get("qualification_failures"))
        self.assertIsNotNone(state["provisional_review"])
        self.slow_flag.unlink()  # the infrastructure condition is gone
        code, out = self.cli(env, "qualify")
        self.assertEqual((ar.EXIT_OK, "AWAITING_OWNER_REVIEW"), (code, out["result"]))
        self.assertEqual(1, len(env.reviewer.calls))
        self.assertEqual(1, len(self.handoffs(env)))

    def test_a_gate_imitating_the_launcher_is_a_test_failure(self):
        imitation = ("import sys\nsys.stderr.write('agent-review: the gate could not be started: imitation\\n'"
                     " 'agent-review: the gate could not be started [0123456789abcdef0123456789abcdef]: imitation\\n')"
                     "\nsys.exit(127)\n")  # both the earlier launcher wording and the current one, with a guessed token
        env = self.make_env(extra_gates={"full": {"argv": [sys.executable, "-c", imitation], "timeout_minutes": 5}})
        head = self.provisional(env)
        code, out = self.cli(env, "qualify")
        self.assertEqual(ar.EXIT_BLOCKED, code, out)
        self.assertEqual([head], [f["H"] for f in self.state(env)["qualification_failures"]])
        self.assertEqual([], self.handoffs(env))


class BoundaryTests(ProvisionalFixture, unittest.TestCase):
    """PRO-02: every delayed gate's evidence is checked before more work is spent, and a stop is honored before the
    next command."""

    def two(self):
        return self.make_env(required=("quick", "full", "second"), deferred=("full", "second"),
                             gates=("quick", "full", "second"))

    @staticmethod
    def lose_log(env, head, gate="full"):
        ctl = env.controller()
        _, paths = ctl.gate_status(head)[gate]
        paths[-1].with_name(ar.read_json(paths[-1])["log"]).write_text("edited\n", encoding="utf-8")

    def test_lost_early_credit_is_settled_before_the_remaining_work(self):
        env = self.two()
        head = self.candidate(env, 1)
        self.verify(env, "quick")
        self.verify(env, "full")  # credited before the review: only `second` is due
        env.reviewer.script = [{"decision": STAGED}]
        self.assertEqual(ar.EXIT_OK, self.review(env)[0])
        self.assertEqual(["second"], self.state(env)["provisional_review"]["due"])
        self.lose_log(env, head)
        code, out = self.cli(env, "qualify")
        self.assertEqual(ar.EXIT_PAUSED, code, out)
        self.assertIn("delayed gate full", out["result"])
        self.assertEqual([], self.launches(env, "second"), "nothing else is spent while credited evidence is lost")
        code, out = self.cli(env, "qualify", "--rerun-unknown")
        self.assertEqual((ar.EXIT_OK, "AWAITING_OWNER_REVIEW"), (code, out["result"]))
        self.assertEqual([head, head], self.launches(env, "full"))
        self.assertEqual([head], self.launches(env, "second"))
        self.assertEqual(1, len(env.reviewer.calls))

    def test_a_stop_during_the_first_gate_is_honored_before_the_second(self):
        env = self.two()
        result = env.launch_log.parent / "stop-result"
        cmd = [sys.executable, str(env.wf / "agent_review.py"), "stop", "--enrollment", self.eid(env),
               "--reason", "pause before the second command"]
        with env.gate_script.open("a", encoding="utf-8") as script:  # the owner's real stop, during the first gate
            script.write("\nif name == 'full' and not Path(%r).exists():\n"
                         "    p = subprocess.run(%r, capture_output=True, text=True)\n"
                         "    Path(%r).write_text(p.stdout + p.stderr, encoding='utf-8')\n"
                         "    p.check_returncode()\n" % (str(result), cmd, str(result)))
        head = self.provisional(env)
        code, out = self.cli(env, "qualify")
        self.assertEqual(ar.EXIT_PAUSED, code, out)
        self.assertIn('"stop_requested": true', result.read_text(encoding="utf-8"))
        self.assertEqual(([head], []), (self.launches(env, "full"), self.launches(env, "second")))
        self.resume(env)
        code, out = self.cli(env, "qualify")
        self.assertEqual((ar.EXIT_OK, "AWAITING_OWNER_REVIEW"), (code, out["result"]))
        self.assertEqual(([head], [head]), (self.launches(env, "full"), self.launches(env, "second")))
        self.assertEqual(1, len(env.reviewer.calls))


class FirstArchiveTests(ProvisionalFixture, unittest.TestCase):
    """PRO-03: the first archive of a qualified candidate is created only after its inputs and proof are checked."""

    def before_archive(self):
        env = self.make_env()
        head = self.provisional(env)
        real, calls = ar.Controller.finalize, []

        def interrupted(ctl):
            calls.append(1)
            if len(calls) == 1:
                raise KeyboardInterrupt("simulated interruption after the qualification was recorded")
            return real(ctl)
        with mock.patch.object(ar.Controller, "finalize", interrupted), self.assertRaises(KeyboardInterrupt):
            self.cli(env, "qualify")
        self.assertEqual("finalize", self.state(env)["phase"])
        return env, head

    def branch(self, env):
        return git(env.origin, "rev-parse", f"refs/heads/{env.branch}")

    def test_a_moved_comparison_is_found_before_the_archive(self):
        env, head = self.before_archive()
        git(env.origin, "update-ref", "refs/heads/master", env.base_root)
        code, out = self.cli(env, "finalize")
        self.assertEqual(ar.EXIT_PAUSED, code, out)
        self.assertIn("merge base moved", out["reason"])
        self.assertEqual(head, self.branch(env), "no archive was pushed")
        self.assertEqual([], self.handoffs(env))
        self.assertEqual("develop", self.state(env)["phase"])

    def test_lost_review_evidence_is_found_before_the_archive(self):
        env, head = self.before_archive()
        BoundaryTests.lose_log(env, head, "quick")
        code, out = self.cli(env, "qualify")
        self.assertEqual(ar.EXIT_PAUSED, code, out)
        self.assertIn("required review evidence is no longer valid", out["reason"])
        self.assertEqual(head, self.branch(env))
        self.assertEqual([], self.handoffs(env))

    def test_manual_archive_is_refused_before_the_first_archive(self):
        env, head = self.before_archive()
        BoundaryTests.lose_log(env, head)
        code, out = self.cli(env, "archive")
        self.assertEqual(ar.EXIT_USAGE, code, out)
        self.assertIn("first archive", out["refused"])
        self.assertEqual(head, self.branch(env))


class ReadinessReportTests(ProvisionalFixture, unittest.TestCase):
    """PRO-04: status distinguishes a recorded handoff from confirmed current readiness and reads proof on H."""

    def test_a_stale_handoff_is_not_reported_ready(self):
        env = self.make_env()
        head = self.provisional(env)
        self.assertEqual(ar.EXIT_OK, self.cli(env, "qualify")[0])
        self.assertIs(True, self.cli(env, "status", "--remote")[1]["staged_validation"]["ready_for_owner_review"])
        BoundaryTests.lose_log(env, head)
        code, out = self.cli(env, "status", "--remote")
        self.assertEqual(ar.EXIT_OK, code)
        self.assertIs(False, out["handoff_current"])
        staged = out["staged_validation"]
        self.assertIs(False, staged["ready_for_owner_review"])
        self.assertTrue(staged["handoff_recorded"])
        self.assertIn("not current", staged["next_step"])
        self.assertEqual("evidence invalid or unknown", staged["gates"]["full"]["result"])
        unchecked = self.status(env)["staged_validation"]  # without --remote nothing confirms it
        self.assertIsNone(unchecked["ready_for_owner_review"])
        self.assertIn("status --remote", unchecked["next_step"])

    def test_gate_proof_is_read_on_the_reviewed_source_after_the_archive(self):
        env = self.make_env()
        head = self.candidate(env, 1)
        self.verify(env, "quick")
        self.verify(env, "full")
        env.reviewer.script = [{"decision": "ready_for_owner_review"}]
        self.assertEqual(ar.EXIT_OK, self.review(env)[0])
        self.assertEqual(ar.EXIT_OK, self.cli(env, "finalize")[0])
        self.assertNotEqual(head, git(env.origin, "rev-parse", f"refs/heads/{env.branch}"), "archive A exists")
        code, out = self.cli(env, "status", "--remote")
        self.assertEqual(ar.EXIT_OK, code)
        self.assertIs(True, out["handoff_current"])
        staged = out["staged_validation"]
        self.assertEqual((head, "reviewed source H"), (staged["candidate"], staged["candidate_is"]))
        self.assertEqual({"passed"}, {staged["gates"][g]["result"] for g in ("quick", "full")})
        self.assertIs(True, staged["ready_for_owner_review"])


# A delayed gate that, while its flag file exists, starts a worker that inherits its output and keeps it open past
# the capture deadline, then exits with the requested status. Without the flag it passes at once.
HOLDING_GATE = r'''
import subprocess, sys
from pathlib import Path
flag, status, folder = Path(sys.argv[1]), int(sys.argv[2]), sys.argv[3]
if flag.exists():
    # inherits stdout and stderr; it outlives the capture deadline and the controller's grace after it
    child = subprocess.Popen([sys.executable, "-c",
                              "import time, pathlib\n"
                              "if not pathlib.Path('controlled').exists(): time.sleep(15)\n"
                              "else:\n"
                              "    end = time.monotonic() + 60\n"
                              "    while not pathlib.Path('release').exists() and time.monotonic() < end: time.sleep(.1)"],
                             cwd=folder)
    (Path(folder) / "child.pid").write_text(str(child.pid))
    print("parent exits", status, flush=True)
    sys.exit(status)
print("passed", flush=True)
'''


class OpenOutputTests(ProvisionalFixture, unittest.TestCase):
    """PRO-01 (round 2): a gate's own exit status survives an output stream that a descendant keeps open, a run with
    such a stream is never relaunched without an explicit decision, and an intact receipt proves a failure without
    its log."""

    def holding_env(self, status):
        tools = Path(tempfile.gettempdir()) / f"agent-review-holding-{uuid.uuid4().hex[:8]}"
        tools.mkdir()
        self.addCleanup(self.remove_later, tools)
        (tools / "gate.py").write_text(HOLDING_GATE, encoding="utf-8")
        self.flag = tools / "hold"
        self.flag.write_text("hold\n", encoding="utf-8")
        return self.make_env(extra_gates={"full": {
            "argv": [sys.executable, str(tools / "gate.py"), str(self.flag), str(status), str(tools)],
            "timeout_minutes": 0.05}})

    @staticmethod
    def remove_later(folder):
        for _ in range(60):  # the worker may still hold its folder for a few seconds
            shutil.rmtree(folder, ignore_errors=True)
            if not folder.exists():
                return
            time.sleep(0.5)

    def receipts(self, env, head):
        ctl = env.controller()
        return [data for path, data, _ in ctl.current_runs(head, "full") if path.suffix == ".json"]

    def test_a_failing_exit_survives_an_output_stream_held_open(self):
        env = self.holding_env(1)
        head = self.provisional(env)
        code, out = self.cli(env, "qualify")
        self.assertEqual(ar.EXIT_BLOCKED, code, out)
        self.assertIn("QUALIFICATION_FAILED", out["result"])
        (receipt,) = self.receipts(env, head)
        self.assertEqual((None, 1, True), (receipt["exit_code"], receipt["observed_exit"], receipt["output_unresolved"]))
        self.assertEqual([head], [f["H"] for f in self.state(env)["qualification_failures"]])
        code, out = self.cli(env, "qualify")  # nothing is relaunched: the work is back in development
        self.assertEqual(ar.EXIT_USAGE, code, out)
        self.assertEqual(1, len(self.receipts(env, head)))
        self.assertEqual([], self.handoffs(env))
        # Damaging the timeout metadata cannot undo the independently recorded exit.
        path, = (env.dir / "evidence").glob("gate-full-*.json")
        receipt["inconclusive"] = "timeout"
        ar.atomic_write_json(path, receipt)
        ctl = env.controller()
        self.assertEqual("unknown", ctl.receipt_kind(path, ar.read_json(path), head))
        self.assertTrue(ctl.known_failures(head, ["full"])[0][1].endswith(".pending"))

    def test_an_open_stream_after_a_zero_exit_holds_until_an_explicit_rerun(self):
        env = self.holding_env(0)
        head = self.provisional(env)
        for _ in range(2):  # a plain qualify never relaunches while the worker may still run
            code, out = self.cli(env, "qualify")
            self.assertEqual(ar.EXIT_PAUSED, code, out)
            self.assertIn("still held open", out["result"])
            self.assertEqual(1, len(self.receipts(env, head)))
        self.assertFalse(self.state(env).get("qualification_failures"))
        self.assertEqual([], self.handoffs(env))
        self.assertTrue(self.status(env)["staged_validation"]["gates"]["full"]["result"].startswith("inconclusive"))
        self.flag.unlink()
        code, out = self.cli(env, "qualify", "--rerun-unknown")  # the recorded explicit decision
        self.assertEqual((ar.EXIT_OK, "AWAITING_OWNER_REVIEW"), (code, out["result"]))
        self.assertEqual(["full"], [r["gate"] for r in self.state(env)["qualification_reruns"]])
        self.assertEqual(2, len(self.receipts(env, head)))
        self.assertEqual(1, len(env.reviewer.calls))

    def damaged_timeout(self, *, contradiction):
        env = self.holding_env(0)
        head = self.provisional(env)
        folder = self.flag.parent
        (folder / "controlled").touch()
        pid = None
        try:
            code, out = self.cli(env, "qualify")
            self.assertEqual(ar.EXIT_PAUSED, code, out)
            self.assertIn("still held open", out["result"])
            pid = int((folder / "child.pid").read_text())
            self.flag.unlink()  # a second launch would pass immediately
            path, = (env.dir / "evidence").glob("gate-full-*.json")
            receipt = ar.read_json(path)
            self.assertEqual((None, 0, True), (receipt["exit_code"], receipt["observed_exit"],
                                               receipt["output_unresolved"]))
            for field, value in (("output_unresolved", 0), ("output_unresolved", None),
                                 ("observed_exit", False), ("exit_code", 0), ("launch_problem", "not started")):
                ar.atomic_write_json(path, {**receipt, field: value})
                self.assertEqual("unknown", env.controller().gate_run_state(head, "full")[0], field)
            if contradiction:
                receipt["observed_exit"] = 1
            else:
                receipt.pop("output_unresolved")
            ar.atomic_write_json(path, receipt)
            self.assertTrue(ar.pid_alive(pid))
            code, out = self.cli(env, "qualify")
            self.assertEqual(ar.EXIT_PAUSED, code, out)
            self.assertIn("cannot be established", out["result"])
            self.assertEqual("evidence invalid or unknown", self.status(env)["staged_validation"]["gates"]["full"]["result"])
            self.assertFalse(env.controller().known_failures(head, ["full"]))
            self.assertEqual(1, len(self.receipts(env, head)))
            self.assertFalse(self.handoffs(env))
        finally:
            (folder / "release").touch()
            deadline = time.monotonic() + 20
            while ar.pid_alive(pid) and time.monotonic() < deadline:
                time.sleep(0.1)
        self.assertFalse(ar.pid_alive(pid))
        self.assertEqual(ar.EXIT_PAUSED, self.cli(env, "qualify")[0])
        self.assertEqual(1, len(self.receipts(env, head)))
        code, out = self.cli(env, "qualify", "--rerun-unknown")
        self.assertEqual((ar.EXIT_OK, "AWAITING_OWNER_REVIEW"), (code, out["result"]))
        self.assertEqual([path.name], [r["evidence"] for r in self.state(env)["qualification_reruns"]])
        self.assertEqual(2, len(self.receipts(env, head)))
        self.assertEqual(1, len(env.reviewer.calls))

    def test_damaged_timeout_missing_output_observation(self):
        self.damaged_timeout(contradiction=False)

    def test_damaged_timeout_contradicts_inconclusive(self):
        self.damaged_timeout(contradiction=True)

    def test_a_failure_whose_log_is_gone_still_blocks_the_candidate(self):
        env = self.make_env()
        head = self.candidate(env, 1)
        self.verify(env, "quick")
        flag = env.launch_log.parent / "fail-full"
        flag.write_text("present\n", encoding="utf-8")
        self.verify(env, "full", expect=ar.EXIT_BLOCKED)
        (failed,) = self.receipts(env, head)
        (env.dir / "evidence" / failed["log"]).unlink()  # only the text log is removed; the receipt stays intact
        flag.unlink()
        self.verify(env, "full")
        code, out = self.review(env)
        self.assertEqual(ar.EXIT_USAGE, code, out)
        self.assertIn("does not erase it", out["refused"])
        self.assertEqual([], env.reviewer.calls)
        self.assertEqual([], self.handoffs(env))


class StagedArchiveRecoveryTests(ProvisionalFixture, unittest.TestCase):
    """PRO-03 (round 2): no fresh manual archive in staged qualification or finalization, even on a moved head; an
    ordinary ready decision whose early proof is lost returns to development instead of looping in finalize."""

    before_archive = FirstArchiveTests.before_archive
    branch = FirstArchiveTests.branch

    def test_manual_archive_is_refused_on_a_moved_head(self):
        env, head = self.before_archive()
        moved = self.candidate(env, 2)
        code, out = self.cli(env, "archive")
        self.assertEqual(ar.EXIT_USAGE, code, out)
        self.assertEqual(moved, self.branch(env), "no transcript was pushed onto the unreviewed head")
        code, out = self.cli(env, "finalize")
        self.assertEqual(ar.EXIT_PAUSED, code, out)
        self.assertEqual(moved, self.branch(env))
        self.assertEqual("develop", self.state(env)["phase"])
        self.assertEqual([], self.handoffs(env))

    def test_lost_early_proof_under_an_ordinary_ready_decision_returns_to_development(self):
        env = self.make_env()
        head = self.candidate(env, 1)
        self.verify(env, "quick")
        self.verify(env, "full")
        env.reviewer.script = [{"decision": "ready_for_owner_review"}]
        self.assertEqual(ar.EXIT_OK, self.review(env)[0])
        BoundaryTests.lose_log(env, head, "quick")
        code, out = self.cli(env, "finalize")
        self.assertEqual(ar.EXIT_PAUSED, code, out)
        state = self.state(env)
        self.assertEqual(("develop", None), (state["phase"], state.get("ready_review")))
        self.assertEqual(head, self.branch(env), "nothing was archived")
        self.resume(env)
        self.verify(env, "quick")  # the missing proof is revalidated; the valid full receipt is kept
        env.reviewer.script = [{"decision": "ready_for_owner_review"}]
        self.assertEqual(ar.EXIT_OK, self.review(env)[0])
        code, out = self.cli(env, "finalize")
        self.assertEqual((ar.EXIT_OK, "AWAITING_OWNER_REVIEW"), (code, out["result"]))
        self.assertEqual([head], self.launches(env, "full"))
        self.assertEqual(2, len(env.reviewer.calls))
        self.assertEqual(1, len(self.handoffs(env)))


if __name__ == "__main__":
    unittest.main()
