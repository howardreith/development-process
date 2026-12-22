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
from test_continuation import CapacityDeveloper, FINAL, LANDMARKS, ar
from test_agent_review import Env, FakeDeveloper, finding, fixed, report, run_cli
from test_review_convergence import ConvergenceFixture, deferred, follow_up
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

    def recover(self, invocation):
        return self.cli("recover-developer", "--invocation", str(invocation),
                        "--reason", "owner confirmed the service and report generator are repaired")

    def capacity_stop(self, action=None):
        env = self.env
        env.developer = CapacityDeveloper(env)
        env.developer.script = [action or (lambda e: report(e, "final"))]
        self.assertEqual(ar.EXIT_BLOCKED, self.cli("run")[0])
        sessions = env.developer.sessions
        env.developer = FakeDeveloper(env)  # simulated service is healthy, same session
        env.developer.sessions = sessions
        env.developer.script = [lambda e: report(e, "final")]

    def test_known_capacity_return_can_recover_once_with_original_session(self):
        self.capacity_stop()
        self.assertEqual(ar.EXIT_PAUSED, self.cli("resume", "--reason", "check plain resume")[0])
        self.assertEqual(ar.EXIT_USAGE, self.recover(2)[0])
        before = self.env.controller().state["developer"]
        code, out = self.recover(1)
        self.assertEqual(ar.EXIT_OK, code, out)
        after = self.env.controller().state["developer"]
        self.assertEqual(before["session_id"], after["session_id"])
        self.assertEqual(before["log"], after["log"][:1])
        self.assertEqual("capacity", after["recoveries"][0]["action"])
        self.assertEqual(2, after["invocations"])
        self.assertEqual(ar.EXIT_USAGE, self.recover(1)[0])
        self.assertTrue(self.env.developer.calls[0]["resume"])
        self.assertEqual((1, 1), (len(self.env.developer.calls), len(self.env.reviewer.calls)))

    def test_exhausted_report_allowance_requires_repair_and_preserves_failures(self):
        env = self.env
        env.developer.script = [lambda e: {}] * 3 + [lambda e: report(e, "final")]
        self.assertEqual(ar.EXIT_BLOCKED, self.cli("run")[0])
        self.assertEqual(ar.EXIT_BLOCKED, self.cli("resume", "--reason", "check ordinary resume")[0])
        before = env.controller().state["developer"]
        self.assertEqual(3, len(before["report_failures"]))
        code, out = self.recover(3)
        self.assertEqual(ar.EXIT_OK, code, out)
        dev = env.controller().state["developer"]
        self.assertEqual(4, dev["invocations"])
        self.assertEqual(before["report_failures"], dev["report_failures"])
        self.assertEqual(3, dev["recoveries"][0]["invalid_reports"])
        self.assertEqual(1, len(env.reviewer.calls))

    def test_one_failed_repair_does_not_refresh_automatic_retries(self):
        self.capacity_stop()
        self.env.developer.script = [lambda e: {}]
        self.assertEqual(ar.EXIT_BLOCKED, self.recover(1)[0])
        self.assertEqual(ar.EXIT_BLOCKED, self.cli("resume", "--reason", "inspect again")[0])
        self.assertEqual(ar.EXIT_USAGE, self.recover(1)[0])
        self.assertEqual(2, self.env.controller().state["developer"]["invocations"])

    def test_restart_between_return_and_settlement_reuses_the_durable_report(self):
        env = self.env
        env.developer.script = [lambda e: report(e, "final")]
        # Another real helper owns the admission lock when the process returns. Reopen
        # the on-disk job from the same boundary as a controller exit before settlement.
        with env.controller().helper_lock("busy-helper"):
            self.assertNotEqual(ar.EXIT_OK, self.cli("run")[0])
        launch = env.controller().state["developer"]["launch"]
        self.assertTrue(launch["returned"])
        self.assertFalse(launch.get("settled"))
        code, out = self.recover(1)
        self.assertEqual(ar.EXIT_OK, code, out)
        self.assertEqual((1, 1), (len(env.developer.calls), len(env.reviewer.calls)))
        self.assertEqual("settled", env.controller().state["developer"]["recoveries"][0]["action"])

    def test_unconfirmed_session_dirty_tree_and_stop_each_hold_recovery(self):
        self.capacity_stop()
        env = self.env
        session = env.developer.sessions.pop()
        self.assertEqual(ar.EXIT_USAGE, self.recover(1)[0])
        env.developer.sessions.add(session)
        dirty = env.work / "dirty.txt"
        dirty.write_text("still working", encoding="utf8")
        self.assertEqual(ar.EXIT_PAUSED, self.recover(1)[0])
        dirty.unlink()
        self.assertEqual(ar.EXIT_OK, self.cli("stop")[0])
        self.assertEqual(ar.EXIT_PAUSED, self.recover(1)[0])
        self.assertTrue((env.dir / "STOP").exists())
        self.assertFalse(env.developer.calls)

    def test_unrecorded_return_cannot_be_relaunched(self):
        def interrupted(e):
            raise KeyboardInterrupt
        self.env.developer.script = [interrupted]
        with self.assertRaises(KeyboardInterrupt):
            self.cli("run")
        self.assertEqual(ar.EXIT_USAGE, self.recover(1)[0])
        self.assertEqual(1, len(self.env.developer.calls))

    def test_live_process_cannot_be_relaunched(self):
        def worker(e):
            return report(e, "final")
        worker.start_pid = os.getpid()
        self.capacity_stop(worker)
        self.assertEqual(ar.EXIT_USAGE, self.recover(1)[0])
        self.assertFalse(self.env.developer.calls)

    def test_unresolved_restoration_holds_even_without_lock(self):
        self.capacity_stop(lambda e: report(e, "final", restoration="pending"))
        self.assertEqual(ar.EXIT_USAGE, self.recover(1)[0])
        self.assertFalse(self.env.developer.calls)


class LimitRegressions(unittest.TestCase):
    def setUp(self):
        self.t = tc.Progress()
        self.addCleanup(self.t.doCleanups)
        self.env = self.t.fixture()

    def correction(self, n):
        head = self.t.change(self.env, text=f"verified case {n}\n")
        return [tc.fixed(f"R{n - 1}-F1", head)]

    def submit(self, n, dispositions, cite=None, ready=False):
        self.env.reviewer.script.append({
            "decision": "ready_for_owner_review" if ready else "changes_required",
            "findings": [] if ready else [dict(tc.finding(f"R{n}-F1"), trigger=f"independent scenario {n}")],
            "assessments": [(f"R{n - 1}-F1", "fix_verified")] if n > 1 else [],
        })
        return self.t.review(self.env, dispositions, cite=cite)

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

    def test_omitting_the_prior_amendment_is_not_a_new_reason_to_review(self):
        env = self.env
        submission = env.root / "submission.json"
        ledger = env.root / "ledger.json"
        previous = env.root / "round-one.json"
        report = tc.report(env, "final")
        head = report["candidate_commit"]
        tc.ar.atomic_write_json(submission, report)
        common = ["check-review", "--build-context", "--repo", str(env.work),
                  "--base", "master", "--dispatch-report", str(submission), "--head", head]
        code, ctx = tc.run_cli(env, common + ["--round", "1", "--amendment-revision", "1"])
        self.assertEqual(tc.ar.EXIT_OK, code, ctx)
        self.assertEqual(1, ctx["amendment_revision"])
        tc.ar.atomic_write_json(previous, ctx)
        self.t.first_round(env)
        tc.ar.atomic_write_json(ledger, self.t.state(env)["findings"])
        tc.ar.atomic_write_json(submission, tc.report(env, "final", [tc.fixed("R1-F1", head)]))
        next_round = common + ["--round", "2", "--prior-context", str(previous),
                               "--ledger", str(ledger), "--previous-head", head]
        code, out = tc.run_cli(env, next_round + ["--amendment-revision", "1"])
        self.assertEqual(tc.ar.EXIT_USAGE, code, out)
        self.assertIn("no new evidence", out["refused"])
        code, out = tc.run_cli(env, next_round)
        self.assertEqual(tc.ar.EXIT_USAGE, code, "omitting the amendment admitted the same rejected candidate")
        code, out = tc.run_cli(env, next_round + ["--amendment-revision", "2"])
        self.assertEqual(ar.EXIT_OK, code, out)
        self.assertEqual((1, 2), (out["previous_amendment_revision"], out["amendment_revision"]))
        self.assertEqual(1, len(env.reviewer.calls))

    def test_direct_history_preserves_a_tightened_limit_without_repeating_it(self):
        env = self.env
        submission, ledger = env.root / "submission.json", env.root / "ledger.json"
        common = ["check-review", "--build-context", "--repo", str(env.work),
                  "--base", "master", "--dispatch-report", str(submission)]
        previous = None
        for n, maximum in enumerate((10, 5, None), 1):
            fixes = self.correction(n) if previous else []
            report = tc.report(env, "final", fixes)
            tc.ar.atomic_write_json(submission, report)
            args = common + ["--head", report["candidate_commit"], "--round", str(n)]
            if previous:
                tc.ar.atomic_write_json(ledger, self.t.state(env)["findings"])
                args += ["--previous-head", previous, "--ledger", str(ledger)]
            if maximum:
                args += ["--max-rounds", str(maximum)]
            code, ctx = tc.run_cli(env, args)
            self.assertEqual(tc.ar.EXIT_OK, code, ctx)
            self.assertEqual(maximum or 5, ctx["max_rounds"])
            if n == 3:
                self.assertEqual(ar.EXIT_USAGE, run_cli(env, args + ["--max-rounds", "6"])[0])
                self.assertEqual(2, len(env.reviewer.calls))
            if n < 3:
                previous = report["candidate_commit"]
                path = env.root / f"context-{n}.json"
                tc.ar.atomic_write_json(path, ctx)
                common += ["--prior-context", str(path)]
                code, out = self.submit(n, fixes)
                self.assertEqual(tc.ar.EXIT_OK, code, out)


class EvidenceRegression(ConvergenceFixture, unittest.TestCase):
    def setUp(self):
        self.env = Env("foreground", max_rounds=None, plan=tc.FINAL,
                       cfg_overrides={"planning_landmarks": tc.LANDMARKS})
        self.addCleanup(self.env.cleanup)
        self.change(self.env, text="value = 0\n")

    def reject_repair(self):
        self.env.reviewer.script.append({
            "decision": "changes_required", "findings": [finding("R1-F1")],
            "assessments": [("R1-F1", "fix_rejected")]})

    def test_an_optional_follow_up_does_not_block_a_valid_fix(self):
        env = self.env
        self.first_round(env, finding("R1-F1"), follow_up("R1-F2"))
        head = self.change(env, text="value = 1\n")
        env.reviewer.script.append({
            "decision": "ready_for_owner_review",
            "assessments": [("R1-F1", "fix_verified"), ("R1-F2", "deferral_accepted")]})
        code, out = self.review(env, [fixed("R1-F1", head), deferred("R1-F2")])
        self.assertEqual(tc.ar.EXIT_OK, code, out.get("refused"))
        self.assertEqual(2, len(env.reviewer.calls))

    def test_citing_the_same_rejected_line_on_the_same_commit_adds_no_evidence(self):
        env = self.env
        self.first_round(env)
        head = self.change(env, text="value = 1\n")
        self.reject_repair()
        code, out = self.review(env, [fixed("R1-F1", head)])
        self.assertEqual(tc.ar.EXIT_OK, code, out)
        self.assertEqual(2, len(env.reviewer.calls))
        self.reject_repair()
        same_line = {"kind": "source", "reference": "feature.txt:1",
                     "finding_ids": ["R1-F1"], "shows": "value is one"}
        code, out = self.review(env, [fixed("R1-F1", head)], [same_line])
        self.assertEqual(2, len(env.reviewer.calls), "same rejected fix dispatched a third review")
        self.assertEqual(tc.ar.EXIT_USAGE, code, out)
        self.assertIn("no new evidence", out["refused"])

    def test_direct_replay_records_implicit_sites_and_allows_an_independent_trace(self):
        env = self.env
        self.change(env, "caller.py", "assert read_value() == 1\n")
        submission, ledger = env.root / "submission.json", env.root / "ledger.json"
        common = ["check-review", "--build-context", "--repo", str(env.work),
                  "--base", "master", "--dispatch-report", str(submission)]
        history = []

        def admit(n, dispositions, evidence=None):
            data = report(env, "final", dispositions, evidence_delta=evidence)
            ar.atomic_write_json(submission, data)
            args = common + ["--round", str(n), "--head", data["candidate_commit"]]
            if history:
                ar.atomic_write_json(ledger, self.state(env)["findings"])
                args += ["--previous-head", history[-1], "--ledger", str(ledger)]
            return run_cli(env, args)

        def remember(n, outcome):
            code, ctx = outcome
            self.assertEqual(ar.EXIT_OK, code, ctx)
            path = env.root / f"direct-{n}.json"
            ar.atomic_write_json(path, ctx)
            common.extend(["--prior-context", str(path)])
            history.append(ctx["request"]["candidate_commit"])

        remember(1, admit(1, []))
        self.first_round(env, finding("R1-F1"), follow_up("R1-F2"))
        head = self.change(env, text="value = 1\n")
        corrections = [fixed("R1-F1", head), deferred("R1-F2")]
        self.assertEqual(ar.EXIT_USAGE, admit(2, [deferred("R1-F1"), deferred("R1-F2")])[0])
        remember(2, admit(2, corrections))
        env.reviewer.script.append({"decision": "changes_required", "findings": [finding("R1-F1")],
                                    "assessments": [("R1-F1", "fix_rejected"), ("R1-F2", "deferral_accepted")]})
        self.assertEqual(ar.EXIT_OK, self.review(env, corrections)[0])
        item = {"kind": "source", "reference": "feature.txt:1", "finding_ids": ["R1-F1"], "shows": "read value"}
        self.assertEqual(ar.EXIT_USAGE, admit(3, corrections[:1], [item])[0])
        supported = [dict(item, support="caller.py:1")]
        code, ctx = admit(3, corrections[:1], supported)
        self.assertEqual(ar.EXIT_OK, code, ctx)
        self.assertEqual(2, len(env.reviewer.calls))
        env.reviewer.script.append({"decision": "ready_for_owner_review",
                                    "assessments": [("R1-F1", "fix_verified")]})
        self.assertEqual(ar.EXIT_OK, self.review(env, corrections[:1], supported)[0])

    def test_optional_only_proof_cannot_earn_a_review_for_the_unchanged_defect(self):
        env = self.env
        self.first_round(env, finding("R1-F1"), follow_up("R1-F2"))
        head = self.change(env, "style.txt", "new polish\n")
        delta = [{"kind": "source", "reference": "style.txt:1", "finding_ids": ["R1-F2"], "shows": "polish"}]
        code, out = self.review(env, [fixed("R1-F1", head), deferred("R1-F2")], delta)
        self.assertEqual(ar.EXIT_USAGE, code, out)
        self.assertIn("R1-F1", out["refused"])
        self.assertEqual(1, len(env.reviewer.calls))

    def test_unrelated_insertion_above_the_cited_line_is_not_a_repair(self):
        env = self.env
        self.first_round(env)
        head = self.change(env, text="DEBUG = False\nvalue = 0\n")
        self.reject_repair()
        code, out = self.review(env, [fixed("R1-F1", head)])
        self.assertEqual(1, len(env.reviewer.calls), "unmodified finding dispatched a second review")
        self.assertEqual(tc.ar.EXIT_USAGE, code, out)
        self.assertIn("no new evidence", out["refused"])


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
            self.assertEqual(ar.EXIT_OK, code, out)
            code, out = self.cli(env, "qualify")
            self.assertEqual(ar.EXIT_BLOCKED, code, out)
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
