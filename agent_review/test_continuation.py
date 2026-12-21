"""Real repositories, controller state, receipts and archives. Only model and GitHub responses are simulated."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
if getattr(sys.modules.get("agent_review"), "__file__", None) is None:
    sys.modules.pop("agent_review", None)
import agent_review as ar
from test_agent_review import Env, FakeDeveloper, diagnosis, finding, fixed, report, run_cli
from test_review_convergence import ConvergenceFixture
from test_staged_validation import StagedFixture, STAGED


LANDMARKS = ar.read_json(ar.HERE / "projects" / "development-process.json")["planning_landmarks"]
FINAL = {"schema_version": "agent-review.plan.v1", "mission_id": "fixture", "title": "Fixture",
         "checkpoints": [{"id": "final", "type": "final", "scope": "test", "exit_conditions": ["works"]}]}


class YieldingDeveloper(FakeDeveloper):
    """SIMULATED model boundary. The controller itself writes its own yield request."""
    def run(self, *args, **kwargs):
        kwargs["on_soft_deadline"]()
        return {**super().run(*args, **kwargs), "deadline_exceeded": True}


class CapacityDeveloper(FakeDeveloper):
    """SIMULATED model returns a quota error even though the outer CLI exits normally."""
    def run(self, prompt, session_id, resume, cwd, log_path, stderr_path, *args, **kwargs):
        out = super().run(prompt, session_id, resume, cwd, log_path, stderr_path, *args, **kwargs)
        Path(stderr_path).write_text("usage limit reached", encoding="utf8")
        return out


class Progress(ConvergenceFixture, unittest.TestCase):
    def fixture(self, mode="foreground", maximum=None, **overrides):
        env = Env(mode, max_rounds=maximum, plan=FINAL, cfg_overrides={
            "planning_landmarks": LANDMARKS, **overrides})
        self.addCleanup(env.cleanup)
        return env

    def test_productive_sixteen_and_strict_five(self):
        for cap in (None, 5):
            with self.subTest(cap=cap):
                env = self.fixture(maximum=cap)
                for n in range(1, (cap or 16) + 1):
                    dispositions = []
                    if n > 1:
                        head = self.change(env, text=f"verified case {n}\n")
                        dispositions.append(fixed(f"R{n-1}-F1", head))
                    problem = dict(finding(f"R{n}-F1"), trigger=f"independent scenario {n}")
                    env.reviewer.script.append({
                        "decision": "changes_required" if n < 16 else "ready_for_owner_review",
                        "findings": [problem] if n < 16 else [],
                        "assessments": [(f"R{n-1}-F1", "fix_verified")] if n > 1 else []})
                    code, out = self.review(env, dispositions)
                    self.assertEqual(ar.EXIT_BLOCKED if n == cap else ar.EXIT_OK, code, out)
                self.assertEqual(cap or 16, len(env.reviewer.calls))
                self.assertEqual(cap, env.controller().status()["round_limit"])
                if cap:
                    self.assertTrue(env.controller().budget_exhausted())
                    self.assertEqual(ar.EXIT_USAGE, self.cli(env, "resume", "--reason", "no grant")[0])
                else:
                    self.assertEqual(ar.EXIT_OK, self.cli(env, "finalize")[0])
                    self.assertTrue(env.controller().status(remote=True)["handoff_current"])
                    amendment = env.root / "new-rule.md"
                    amendment.write_text("Change escape behavior for a held actor.", encoding="utf8")
                    code, out = self.cli(env, "resume", "--amend-mission", str(amendment),
                                         "--reason", "simulated change to the governing requirement")
                    self.assertEqual(ar.EXIT_OK, code, out)
                    reopened = self.state(env)
                    self.assertEqual("develop", reopened["phase"])
                    self.assertEqual(16, reopened["rounds_completed"]["final"])
                    self.assertIsNone(reopened["handoff"])
                    self.assertEqual(1, len(reopened["superseded_handoffs"]))
                    self.assertFalse(env.controller().budget_exhausted())

    def test_rejection_unrelated_commit_cycle_then_distinct_diagnosis(self):
        env = self.fixture()
        self.first_round(env)
        fid = "R1-F1"
        for n in (2, 3):
            env.reviewer.script.append({"decision": "changes_required", "findings": [finding(fid)],
                                        "assessments": [(fid, "fix_rejected")]})
            fix = self.change(env, text=f"implementation {n}\n")
            code, out = self.review(env, [fixed(fid, fix)])
            self.assertEqual(ar.EXIT_OK, code, out)
        for name, value in [("notes.txt", "unrelated"), ("feature.txt", "implementation 2\n")]:
            fix = self.change(env, name, value)
            code, out = self.review(env, [fixed(fid, fix[:10])])
            self.assertEqual(ar.EXIT_USAGE, code, out)
            self.assertIn("no new evidence", out["refused"])
            self.assertEqual(3, len(env.reviewer.calls))
        head = self.change(env, text="implementation 2\n  # comment")
        self.assertEqual(ar.EXIT_USAGE, self.review(env, [fixed(fid, head)])[0])
        self.assertEqual([fid], env.controller().status()["repair_diagnoses_required"])
        fix = self.change(env, "test.txt", "counterexample and valid neighbor")
        env.reviewer.script.append({"decision": "ready_for_owner_review", "assessments": [(fid, "fix_verified")]})
        item = {"kind": "source", "reference": "test.txt:1", "finding_ids": [fid], "shows": "adjacent cases"}
        code, out = self.review(env, [fixed(fid, fix)], [item], [diagnosis(fid, "neighbor")])
        self.assertEqual(ar.EXIT_OK, code, out)

    def test_call_31_returns_and_yields_without_consuming_a_racing_stop(self):
        for stop in (False, True):
            with self.subTest(stop=stop):
                env = self.fixture("headless")
                ctl = env.controller()
                ctl.state["developer"]["invocations"] = 30
                ctl.save()
                env.developer = YieldingDeveloper(env)

                def action(e):
                    if stop:
                        ar.write_text(e.dir / "STOP", "owner stop")
                    return report(e, "final")

                env.developer.script = [action]
                env.reviewer.script = [{"decision": "ready_for_owner_review"}]
                if stop:
                    with self.assertRaisesRegex(ar.Stop, "owner stop"):
                        env.controller().run_loop()
                    with self.assertRaisesRegex(ar.Stop, "owner stop"):
                        env.controller().run_loop()
                    self.assertEqual([], env.reviewer.calls)
                else:
                    self.assertEqual("AWAITING_OWNER_REVIEW", env.controller().run_loop())
                self.assertTrue((env.dir / "developer" / "yield-031").is_file())
                self.assertEqual(1, len(env.developer.calls))
                self.assertTrue(self.state(env)["developer"]["launch"]["settled"])

    def test_direct_preflight_uses_the_same_history(self):
        env = self.fixture()
        submission = env.root / "submission.json"
        first = report(env, "final")
        ar.atomic_write_json(submission, first)
        common = ["check-review", "--build-context", "--repo", str(env.work), "--base", "master",
                  "--dispatch-report", str(submission)]
        code, ctx = run_cli(env, common + ["--head", first["candidate_commit"]])
        self.assertEqual(ar.EXIT_OK, code, ctx)
        self.assertEqual("direct", ctx["route"])
        self.first_round(env)
        history, ledger = env.root / "earlier.json", env.root / "ledger.json"
        ar.atomic_write_json(history, ctx)
        ar.atomic_write_json(ledger, self.state(env)["findings"])
        common += ["--round", "2", "--prior-context", str(history), "--ledger", str(ledger),
                   "--previous-head", first["candidate_commit"]]
        for name, accepted in (("unrelated.md", False), ("feature.txt", True)):
            head = self.change(env, name)
            ar.atomic_write_json(submission, report(env, "final", [fixed("R1-F1", head)]))
            code, out = run_cli(env, common + ["--head", head])
            self.assertEqual(ar.EXIT_OK if accepted else ar.EXIT_USAGE, code, out)
            if not accepted:
                self.assertIn("no new evidence", out["refused"])
        self.assertEqual(ar.EXIT_USAGE, run_cli(env, common + ["--head", head, "--max-rounds", "1"])[0])
        ar.atomic_write_json(history, {**ctx, "max_rounds": 1})
        for override in ([], ["--max-rounds", "7"]):
            self.assertEqual(ar.EXIT_USAGE, run_cli(env, common + ["--head", head, *override])[0])

    def test_quota_and_unsettled_launch_do_not_retry_on_restart(self):
        env = self.fixture("headless")
        env.developer = CapacityDeveloper(env)
        env.developer.script = [lambda e: report(e, "final")]
        with self.assertRaisesRegex(ar.Stop, "capacity"):
            env.controller().run_loop()
        with self.assertRaisesRegex(ar.Stop, "settled"):
            env.controller().run_loop()
        self.assertEqual(1, len(env.developer.calls))
        self.assertEqual([], env.reviewer.calls)

    def test_explicit_invocation_limit_and_expired_deadline_block_dispatch(self):
        env = self.fixture("headless")
        ctl = env.controller()
        ctl.state["continuation"][ar.CALL_CAP].update(kind="hard", source="--max-invocations")
        ctl.state["developer"]["invocations"] = 30
        ctl.save()
        with self.assertRaisesRegex(ar.Stop, "invocation budget"):
            env.controller().run_loop()
        ctl.state["continuation"]["deadline_utc"] = "2000-01-01T00:00:00Z"
        ctl.save()
        with self.assertRaisesRegex(ar.Stop, "owner deadline"):
            env.controller().run_loop()
        self.assertEqual([], env.developer.calls)

    def test_legacy_migration_checks_exact_inactive_record_and_keeps_caps(self):
        env = Env(plan=FINAL)
        self.addCleanup(env.cleanup)
        ctl = env.controller()
        del ctl.state["continuation"]
        ctl.save()
        self.assertTrue(self.cli(env, "migrate-continuation")[1]["holds"])
        ctl.state.update(status="PAUSED", rounds_completed={"final": 5})
        ctl.save()
        state = ctl.state_path.read_bytes()
        code, preview = self.cli(env, "migrate-continuation")
        self.assertEqual(ar.EXIT_OK, code, preview)
        self.assertEqual(state, ctl.state_path.read_bytes())
        cmd = ["migrate-continuation", "--reason", "simulated approval", "--apply"]
        self.assertEqual(ar.EXIT_USAGE, self.cli(env, *cmd, "stale")[0])
        self.assertEqual(state, ctl.state_path.read_bytes())
        code, result = self.cli(env, *cmd, preview["preview"])
        self.assertEqual(ar.EXIT_OK, code, result)
        self.assertTrue(env.controller().budget_exhausted())
        self.assertEqual("hard", result["continuation"][ar.CALL_CAP]["kind"])
        self.assertEqual(ar.EXIT_USAGE, self.cli(env, *cmd, preview["preview"])[0])

    def test_bad_reports_park_across_restart(self):
        env = self.fixture("headless")
        env.developer.script = [lambda e: {}] * 3
        for _ in range(2):
            with self.assertRaisesRegex(ar.Stop, "report retries exhausted"):
                env.controller().run_loop()
        self.assertEqual((3, 0), (len(env.developer.calls), len(env.reviewer.calls)))
        self.assertEqual(3, env.controller().status()["invalid_reports"])

    def test_headless_repair_requires_diagnosis_before_a_fourth_review(self):
        env = self.fixture("headless")
        fid = "R1-F1"

        def correction(e):
            fix = self.change(e, text=f"case {len(e.developer.calls)}")
            return report(e, "final", [fixed(fid, fix)])

        def diagnosed(e):
            self.assertIn("repair_diagnoses", e.developer.calls[-1]["prompt"])
            fix = self.change(e, "caller.txt", "the failed case and a passing neighbor")
            return {**report(e, "final", [fixed(fid, fix)], evidence_delta=[
                {"kind": "source", "reference": "caller.txt:1", "finding_ids": [fid], "shows": "neighbors"}]),
                    "repair_diagnoses": [diagnosis(fid, "caller and boundary")]}

        env.developer.script = [lambda e: report(e, "final"), correction, correction, correction, diagnosed]
        rejection = {"decision": "changes_required", "findings": [finding(fid)],
                     "assessments": [(fid, "fix_rejected")]}
        env.reviewer.script = [{"decision": "changes_required", "findings": [finding(fid)]},
                               rejection, rejection,
                               {"decision": "ready_for_owner_review", "assessments": [(fid, "fix_verified")]}]
        self.assertEqual("AWAITING_OWNER_REVIEW", env.controller().run_loop())
        self.assertEqual((5, 4), (len(env.developer.calls), len(env.reviewer.calls)))
        self.assertIn("repair_diagnoses", self.state(env)["developer"]["report_failures"][0]["error"])

    def test_joint_grant_bound_to_enrollment_and_digest(self):
        env = self.fixture("headless", maximum=5)
        ctl = env.controller()
        ctl.state.update(status="BLOCKED", rounds_completed={"final": 5})
        ctl.save()
        old = ctl.state_path.read_bytes()
        guidance, grant = env.root / "guide.md", env.root / "grant.json"
        guidance.write_text("Reproduce the inverse first.", encoding="utf8")
        terms = {"enrollment": self.eid(env), "guidance_sha256": ar.sha256_file(guidance),
                 "previous_max_rounds": 5, "max_rounds": 7}
        cmd = ["resume", "--guidance", str(guidance), "--guidance-grant", str(grant),
               "--max-rounds", "7", "--reason", "simulated owner authorization"]
        for key in ("enrollment", "guidance_sha256", "max_rounds", "previous_max_rounds"):
            ar.atomic_write_json(grant, {**terms, key: "wrong"})
            self.assertEqual(ar.EXIT_USAGE, self.cli(env, *cmd)[0])
            self.assertEqual(old, ctl.state_path.read_bytes())
        ar.atomic_write_json(grant, terms)
        env.developer.script = [lambda e: report(e, "final", status="paused")]
        code, out = self.cli(env, *cmd)
        self.assertEqual(ar.EXIT_PAUSED, code, out)
        self.assertIn("Reproduce the inverse first.", env.developer.calls[0]["prompt"])
        self.assertEqual(7, self.state(env)["limits"][ar.ROUND_CAP])
        self.assertEqual(ar.EXIT_USAGE, self.cli(env, *cmd)[0])
        self.assertEqual(1, len(self.state(env)["continuation"]["history"]))
        self.assertEqual(1, len(env.developer.calls))


class GuardedOffline(StagedFixture, unittest.TestCase):
    def setup_project(self):
        import tempfile
        root = self.enterContext(tempfile.TemporaryDirectory())
        lock = Path(root) / "lab.lock"
        harness = Path(root) / "observer.py"
        harness.write_text("print('mechanical check')", encoding="utf8")
        spec = {"argv": [sys.executable, str(harness)], "qualification": "deterministic_offline",
                "offline_inputs": {"files": [str(harness)], "environment": ["PATH"]}}
        env = self.make_env(max_rounds=None, cfg={"runtime_lock_paths": [str(lock)],
            "planning_landmarks": LANDMARKS,
            "staged_validation": {"mode": "guarded_offline", "deferred_gates": ["full"]}},
            extra_gates={"full": spec})
        return env, lock, harness

    def test_six_gated_candidates_then_once_on_the_accepted_head(self):
        env, lock, _ = self.setup_project()
        for n in range(1, 7):
            head = env.commit("feature.txt", f"case {n}", f"verify case {n}")
            env.push()
            self.verify(env, "quick")
            item = self.round_item(n, STAGED if n == 6 else "changes_required")
            if n < 6:
                item["findings"][0]["trigger"] = f"independent case {n}"
            env.reviewer.script.append(item)
            code, out = self.review(env, [fixed(f"R{n-1}-F1", head)] if n > 1 else [])
            self.assertEqual(ar.EXIT_OK, code, out)
        lock.touch()
        self.assertEqual(ar.EXIT_PAUSED, self.cli(env, "qualify")[0])
        self.assertTrue(lock.exists())
        self.assertFalse(env.controller().gate_receipts(head, "full"))
        lock.unlink()
        code, out = self.cli(env, "qualify")
        self.assertEqual(ar.EXIT_OK, code, out)
        self.assertEqual(6, len(env.reviewer.calls))
        self.assertEqual(6, len(self.launches(env, "quick")))
        self.assertEqual(1, sum(not data.get("pending") for _, data, _ in
                                env.controller().gate_receipts(head, "full")))
        self.assertEqual(1, len(self.handoffs(env)))

    def test_changed_observer_and_unclassified_gate(self):
        env, _, harness = self.setup_project()
        self.verify(env, "quick")
        env.reviewer.script.append({"decision": STAGED})
        self.assertEqual(ar.EXIT_OK, self.review(env)[0])
        harness.write_text("raise SystemExit(1)", encoding="utf8")
        code, out = self.cli(env, "qualify")
        self.assertEqual(ar.EXIT_BLOCKED, code, out)
        self.assertFalse(self.handoffs(env))
        cfg = env.controller().cfg
        del cfg["gates"]["full"]["qualification"]
        with self.assertRaisesRegex(ar.UsageError, "deterministic_offline"):
            ar.staged_gate_plan(cfg, FINAL["checkpoints"][0])
