"""Regression cases from the PR 46 review. Real Git, gate processes and controller state.
The only simulated boundaries are the model and GitHub responses.
"""
import contextlib
import io
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_continuation as tc
from test_continuation import FINAL, LANDMARKS, ar
from test_agent_review import Env, report, run_cli
from test_staged_validation import STAGED, StagedFixture


class Recovery(unittest.TestCase):
    def setUp(self):
        self.env = Env("headless", plan=FINAL, cfg_overrides={"planning_landmarks": LANDMARKS})
        self.addCleanup(self.env.cleanup)
        self.enrollment = self.env.controller().state["enrollment_id"]
        self.env.reviewer.script = [{"decision": "ready_for_owner_review"}]

    def cli(self, command, *args):
        return run_cli(self.env, [command, "--enrollment", self.enrollment, *args])

    def test_clean_pause_can_resume_to_one_handoff(self):
        env = self.env
        env.developer.script = [lambda e: report(e, "final", status="paused"),
                                lambda e: report(e, "final")]
        self.assertEqual(ar.EXIT_PAUSED, self.cli("run")[0])
        code, result = self.cli("resume", "--reason", "continue earlier work")
        self.assertEqual(ar.EXIT_OK, code, result)
        self.assertEqual("AWAITING_OWNER_REVIEW", env.controller().state["status"])
        self.assertEqual((2, 1), (len(env.developer.calls), len(env.reviewer.calls)))

    def test_stop_during_resume_validation_survives(self):
        self.racing_stop()

    def test_identical_stop_during_guidance_survives(self):
        self.racing_stop("--guidance")

    def test_identical_stop_during_amendment_survives(self):
        self.racing_stop("--amend-mission")

    def racing_stop(self, option=None):
        env = self.env
        env.developer.script = [lambda e: report(e, "final", status="paused"),
                                lambda e: report(e, "final")]
        self.assertEqual(ar.EXIT_PAUSED, self.cli("run")[0])
        options = []
        if option:
            path = env.root / "decision.md"
            path.write_text("Check this scenario during the next pass.", encoding="utf-8")
            options = [option, str(path)]
            self.assertEqual(ar.EXIT_OK, self.cli("stop", "--reason", "new owner request")[0])
            old = ar.read_json(env.dir / "STOP")["id"]
        original_pr = env.gh.pr
        acknowledged = []

        def read_pr(*args, **kwargs):
            if not acknowledged:
                # Run the actual stop command during resume's first GitHub read.
                # The outer run_cli already installed the simulated boundaries.
                stop = ar.build_parser().parse_args(
                    ["stop", "--enrollment", self.enrollment, "--reason", "new owner request"])
                with contextlib.redirect_stdout(io.StringIO()) as output:
                    code = ar.dispatch(stop, env.wf)
                acknowledged.append((code, json.loads(output.getvalue())["stop_requested"],
                                     (env.dir / "STOP").exists()))
            return original_pr(*args, **kwargs)

        env.gh.pr = read_pr
        code, result = self.cli("resume", "--reason", "continue earlier work", *options)
        env.gh.pr = original_pr
        self.assertEqual([(ar.EXIT_OK, True, True)], acknowledged)
        self.assertEqual((ar.EXIT_PAUSED, True, 1, 0),
                         (code, (env.dir / "STOP").exists(), len(env.developer.calls),
                          len(env.reviewer.calls)), result.get("status"))
        if option:
            self.assertNotEqual(old, ar.read_json(env.dir / "STOP")["id"])
        self.assertEqual(ar.EXIT_USAGE, self.cli("run")[0])  # paused enrollments require owner resume
        self.assertTrue((env.dir / "STOP").exists())
        self.assertEqual(1, len(env.developer.calls))
        code, out = self.cli("resume", "--reason", "owner cleared newest request")
        self.assertEqual(ar.EXIT_OK, code, out)
        self.assertEqual((2, 1), (len(env.developer.calls), len(env.reviewer.calls)))


class LimitRegressions(unittest.TestCase):
    def setUp(self):
        self.t = tc.Progress()
        self.addCleanup(self.t.doCleanups)
        self.env = self.t.fixture()

    def test_amendment_cannot_silently_drop_maximum_equal_to_landmark(self):
        env = self.env
        self.t.first_round(env)
        before = self.t.state(env)
        amendment = env.root / "amendment.md"
        amendment.write_text("Change escape behavior for a held actor.", encoding="utf-8")
        code, out = self.t.cli(env, "resume", "--amend-mission", str(amendment),
                               "--max-rounds", "5", "--reason", "owner decision")
        self.assertEqual(tc.ar.EXIT_USAGE, code, out)
        self.assertEqual(before, self.t.state(env))

    def test_refreshed_project_cannot_claim_a_hard_limit_and_run_unbounded(self):
        env = self.env
        self.t.first_round(env)
        before = self.t.state(env)
        path = env.wf / "projects" / "test.json"
        original = tc.ar.read_json(path)
        for key in (ar.ROUND_CAP, ar.CALL_CAP):
            for value in (1, LANDMARKS[key]):
                with self.subTest(key=key, value=value):
                    cfg = json.loads(json.dumps(original))
                    cfg["limits"].update(cfg.pop("planning_landmarks"))
                    cfg["limits"][key] = value
                    ar.atomic_write_json(path, cfg)
                    code, out = self.t.cli(env, "activate", "--refresh-project", str(path))
                    self.assertEqual(ar.EXIT_USAGE, code, out)
                    self.assertEqual(before, self.t.state(env))
        self.assertEqual(1, len(env.reviewer.calls))


class ReceiptRegression(StagedFixture, unittest.TestCase):
    def test_unchanged_declared_inputs_allow_one_handoff(self):
        self.qualify_candidate(change_input=False)

    def test_changing_a_declared_early_gate_input_invalidates_qualification(self):
        self.qualify_candidate(change_input=True)

    def test_early_environment_drift_and_missing_file_hold_on_restart(self):
        self.qualify_candidate(change_input="environment")

    def qualify_candidate(self, change_input):
        root = Path(self.enterContext(tempfile.TemporaryDirectory()))

        def gate(script):
            script.write_text("print('pass')", encoding="utf8")
            return {"argv": [sys.executable, str(script)], "qualification": "deterministic_offline",
                    "offline_inputs": {"files": [str(script)], "environment": ["PATH"]}}

        quick = root / "quick.py"
        cfg = {"runtime_lock_paths": [str(root / "lab.lock")], "planning_landmarks": tc.LANDMARKS,
               "staged_validation": {"mode": "guarded_offline", "deferred_gates": ["full"]}}
        env = self.make_env(max_rounds=None, cfg=cfg,
                            extra_gates={"quick": gate(quick), "full": gate(root / "full.py")})
        self.verify(env, "quick")
        env.reviewer.script.append({"decision": STAGED})
        code, out = self.review(env)
        self.assertEqual(tc.ar.EXIT_OK, code, out)
        if change_input == "environment":
            saved = os.environ["PATH"]
            self.addCleanup(os.environ.__setitem__, "PATH", saved)
            os.environ["PATH"] += os.pathsep + str(root)
            self.assertNotEqual(ar.EXIT_OK, self.cli(env, "qualify")[0])
            self.assertFalse(self.handoffs(env))
            os.environ["PATH"] = saved
            quick.unlink()
            code, out = self.cli(env, "resume", "--reason", "check missing early producer")
            self.assertNotEqual(ar.EXIT_OK, code, out)
            self.assertFalse(self.handoffs(env))
            return
        if change_input:
            quick.write_text("raise SystemExit(1)", encoding="utf8")
        code, out = self.cli(env, "qualify")
        if change_input:
            self.assertEqual(0, len(self.handoffs(env)), f"stale early gate led to {out.get('result')}")
            self.assertNotEqual(tc.ar.EXIT_OK, code, out)
        else:
            self.assertEqual(tc.ar.EXIT_OK, code, out)
            self.assertEqual(1, len(self.handoffs(env)))
