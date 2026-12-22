"""Regression cases from the second PR 46 review. Real Git, gate processes and controller state.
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
import test_pr46 as fixtures
from test_continuation import FINAL, LANDMARKS, ar
from test_agent_review import Env, finding, fixed, report
from test_review_convergence import ConvergenceFixture
from test_staged_validation import STAGED, StagedFixture


class RecoveryCases(unittest.TestCase):
    def setUp(self):
        self.job = fixtures.Recovery()
        self.job.setUp()
        self.addCleanup(self.job.doCleanups)
        self.env = self.job.env

    def require_restoration_hold(self, worker):
        # The first return explicitly says restoration is pending. No live lock exists.
        # A second scripted response would allow handoff if the controller dispatches.
        self.env.developer.script = [worker, lambda e: report(e, "final")]
        code, result = self.job.cli("run")
        self.assertEqual((1, 0),
                         (len(self.env.developer.calls), len(self.env.reviewer.calls)),
                         result.get("status"))
        self.assertIn(code, (ar.EXIT_PAUSED, ar.EXIT_BLOCKED))
        self.job.cli("resume", "--reason", "inspect the job again")
        self.job.recover(1)
        self.assertEqual((1, 0), (len(self.env.developer.calls), len(self.env.reviewer.calls)))
        self.assertFalse(self.env.controller().state.get("handoff"))

    def test_control_valid_pending_restoration_stays_parked(self):
        self.require_restoration_hold(lambda e: report(e, "final", restoration="pending"))

    def test_pending_restoration_survives_wrong_checkpoint(self):
        self.require_restoration_hold(lambda e: report(e, "wrong", restoration="pending"))

    def test_pending_restoration_survives_malformed_report(self):
        self.require_restoration_hold(lambda e: {"runtime_restoration": "pending"})

    def test_valid_pause_after_repair_does_not_strand_the_job(self):
        self.env.developer.script = [lambda e: {}] * 3 + [
            lambda e: report(e, "final", status="paused"), lambda e: report(e, "final")]
        self.assertEqual(ar.EXIT_BLOCKED, self.job.cli("run")[0])
        self.assertEqual(ar.EXIT_PAUSED, self.job.recover(3)[0])
        self.assertEqual(4, len(self.env.developer.calls))
        code, result = self.job.cli("resume", "--reason", "owner resolved the valid pause")
        self.assertEqual(ar.EXIT_OK, code, result.get("reason"))
        self.assertEqual((5, 1), (len(self.env.developer.calls), len(self.env.reviewer.calls)))
        self.assertEqual(3, len(self.env.controller().state["developer"]["report_failures"]))

    def check_pending_instruction_change(self, option):
        self.env.developer.script = [lambda e: report(e, "final"), lambda e: report(e, "final")]
        with self.env.controller().helper_lock("busy-helper"):
            self.assertNotEqual(ar.EXIT_OK, self.job.cli("run")[0])
        prior = self.env.controller().state["developer"]["launch"]
        self.assertTrue(prior["returned"])
        self.assertFalse(prior.get("settled"))
        self.assertEqual(ar.EXIT_PAUSED, self.job.cli("resume", "--reason", "inspect the job")[0])
        document = self.env.root / "decision.md"
        document.write_text("Check the inverse case before the next handoff.", encoding="utf-8")
        before = self.env.controller().state
        code, result = self.job.cli("resume", option, str(document), "--reason", "changed instruction")
        # A refusal before changing bindings preserves recovery. An explicit
        # supersession may instead settle the interrupted launch and do fresh work.
        if code == ar.EXIT_USAGE:
            self.assertEqual(before, self.env.controller().state)
            self.assertEqual(ar.EXIT_OK, self.job.recover(1)[0])
            self.assertEqual(1, len(self.env.developer.calls))
        elif code != ar.EXIT_OK:
            code, result = self.job.recover(1)
            self.assertEqual(ar.EXIT_OK, code, result.get("refused") or result.get("reason"))
        self.assertEqual(1, len(self.env.reviewer.calls))

    def test_guidance_does_not_strand_a_returned_report(self):
        self.check_pending_instruction_change("--guidance")

    def test_amendment_does_not_strand_a_returned_report(self):
        self.check_pending_instruction_change("--amend-mission")

    def test_reconcile_exact_hold_only_with_matching_snapshots_and_no_live_operation(self):
        self.require_restoration_hold(lambda e: {"runtime_restoration": "pending"})
        hold = self.env.controller().status()["restoration_hold"]["id"]
        before, after = self.env.root / "baseline", self.env.root / "observed"
        before.write_bytes(b"original")
        after.write_bytes(b"still modified")

        def confirm(token=hold, observation=after):
            return self.job.cli("confirm-restoration", "--hold", token, "--before", str(before),
                                "--after", str(observation), "--reason", "checked the owning fixture")

        self.assertEqual(ar.EXIT_USAGE, confirm()[0])
        after.write_bytes(before.read_bytes())
        self.assertEqual(ar.EXIT_USAGE, confirm("different")[0])
        self.assertEqual(ar.EXIT_USAGE, confirm(observation=before)[0])
        lock = self.env.root / "runtime.lock"
        lock.touch()
        self.assertEqual(ar.EXIT_USAGE, confirm()[0])
        lock.unlink()
        self.assertEqual(ar.EXIT_OK, self.job.cli("stop")[0])
        code, result = confirm()
        self.assertEqual(ar.EXIT_OK, code, result)
        self.assertTrue((self.env.dir / "STOP").exists())
        self.assertEqual(ar.EXIT_USAGE, confirm()[0])
        self.assertEqual(1, len(self.env.developer.calls))
        self.assertEqual(0, len(self.env.reviewer.calls))
        code, result = self.job.cli("resume", "--reason", "continue after restoration")
        self.assertEqual(ar.EXIT_OK, code, result)
        state = self.env.controller().state
        self.assertEqual(hold, state["restorations"][0]["id"])
        self.assertEqual(1, len(state["developer"]["report_failures"]))
        self.assertEqual((2, 1), (len(self.env.developer.calls), len(self.env.reviewer.calls)))

    def test_bad_foreground_report_cannot_be_replaced_with_clean_one(self):
        t = tc.Progress()
        self.addCleanup(t.doCleanups)
        env = t.fixture()
        path = env.root / "warning.json"
        path.write_text(json.dumps({"runtime_restoration": "pending"}), encoding="utf8")
        code, out = t.cli(env, "review", "--report", str(path))
        self.assertEqual(ar.EXIT_PAUSED, code, out)
        hold = out["restoration_hold"]
        self.assertEqual(ar.EXIT_PAUSED, t.cli(env, "resume", "--reason", "recheck")[0])
        self.assertNotEqual(ar.EXIT_OK, t.review(env)[0])
        self.assertEqual(hold, env.controller().status()["restoration_hold"])
        self.assertFalse(env.reviewer.calls)


class StopAndLimits(unittest.TestCase):
    def setUp(self):
        self.t = tc.Progress()
        self.addCleanup(self.t.doCleanups)
        self.env = self.t.fixture()
        self.env.reviewer.script.append({"decision": "ready_for_owner_review"})
        code, result = self.t.review(self.env)
        self.assertEqual(tc.ar.EXIT_OK, code, result)
        self.assertEqual("finalize", self.t.state(self.env)["phase"])

    def test_finalization_honors_stop_before_first_handoff(self):
        env = self.env
        observed = []
        original = env.gh.required_checks

        def checks(*args, **kwargs):
            if not observed:
                stop = tc.ar.build_parser().parse_args(
                    ["stop", "--enrollment", self.t.eid(env), "--reason", "stop before handoff"])
                with contextlib.redirect_stdout(io.StringIO()) as output:
                    code = tc.ar.dispatch(stop, env.wf)
                observed.append((code, json.loads(output.getvalue())["stop_requested"],
                                 len([p for p in env.gh.headings() if "awaiting owner review" in p])))
            return original(*args, **kwargs)

        env.gh.required_checks = checks
        code, out = self.t.cli(env, "finalize")
        self.assertEqual([(tc.ar.EXIT_OK, True, 0)], observed)
        self.assertTrue((env.dir / "STOP").is_file())
        self.assertEqual((tc.ar.EXIT_PAUSED, 0), (code, len([p for p in env.gh.headings()
                        if "awaiting owner review" in p])), out.get("status"))
        self.assertFalse(self.t.state(env).get("handoff"))
        code, out = self.t.cli(env, "resume", "--reason", "confirmed resume")
        self.assertEqual(tc.ar.EXIT_OK, code, out)
        self.assertEqual("AWAITING_OWNER_REVIEW", out["status"])
        self.assertEqual(1, len(env.reviewer.calls))
        self.assertEqual(1, len([p for p in env.gh.headings() if "awaiting owner review" in p]))

    def test_maximum_on_an_unchanged_handoff_is_not_silently_lost(self):
        env = self.env
        code, out = self.t.cli(env, "finalize")
        self.assertEqual(tc.ar.EXIT_OK, code, out)
        self.assertEqual("AWAITING_OWNER_REVIEW", out["status"])
        before = self.t.state(env)
        code, out = self.t.cli(env, "resume", "--max-rounds", "2", "--reason", "owner imposes a limit")
        self.assertEqual(tc.ar.EXIT_OK, code, out)
        self.assertEqual(before["handoff"], self.t.state(env)["handoff"])
        terms = self.t.state(env)["continuation"]
        self.assertEqual("resume --max-rounds", terms[ar.ROUND_CAP]["source"])
        self.assertEqual("owner imposes a limit", terms["history"][-1]["reason"])
        amendment = env.root / "amendment.md"
        amendment.write_text("Change escape behavior for a held actor.", encoding="utf-8")
        code, out = self.t.cli(env, "resume", "--amend-mission", str(amendment),
                               "--reason", "owner changes scope")
        self.assertEqual(tc.ar.EXIT_OK, code, out)
        env.developer.show(json.dumps(out))
        cite = out["effective_task"]["amendments"]["report_citation"]
        self.t.change(env, text="changed behavior\n")
        env.reviewer.script.append({"decision": "changes_required", "findings": [tc.finding("R2-F1")]})
        code, out = self.t.review(env, cite=cite)
        if code != tc.ar.EXIT_BLOCKED:
            self.assertEqual(tc.ar.EXIT_OK, code, out)
            head = self.t.change(env, text="corrected behavior\n")
            env.reviewer.script.append({"decision": "ready_for_owner_review",
                                        "assessments": [("R2-F1", "fix_verified")]})
            code, out = self.t.review(env, [tc.fixed("R2-F1", head)], cite=cite)
        self.assertEqual(2, len(env.reviewer.calls), "review three ran under an explicit maximum of two")
        self.assertEqual(2, env.controller().status()["round_limit"])


    def test_current_handoff_maximum_still_allows_passing_last_round(self):
        env = self.env
        self.assertEqual(ar.EXIT_OK, self.t.cli(env, "finalize")[0])
        self.assertEqual(ar.EXIT_OK, self.t.cli(env, "resume", "--max-rounds", "2", "--reason", "limit")[0])
        amendment = env.root / "amendment.md"
        amendment.write_text("Also correct a boundary case.", encoding="utf8")
        code, out = self.t.cli(env, "resume", "--amend-mission", str(amendment), "--reason", "scope")
        self.assertEqual(ar.EXIT_OK, code, out)
        env.developer.show(json.dumps(out))
        self.t.change(env, text="new behavior\n")
        env.reviewer.script.append({"decision": "ready_for_owner_review"})
        cite = out["effective_task"]["amendments"]["report_citation"]
        self.assertEqual(ar.EXIT_OK, self.t.review(env, cite=cite)[0])
        code, out = self.t.cli(env, "finalize")
        self.assertEqual(ar.EXIT_OK, code, out)
        self.assertEqual("AWAITING_OWNER_REVIEW", out["status"])
        self.assertEqual(2, len(env.reviewer.calls))


class StopAndPush(unittest.TestCase):
    def test_control_clean_push_advances_the_disposable_origin(self):
        t = tc.Progress()
        self.addCleanup(t.doCleanups)
        env = t.fixture(push_command=None)
        old_head = env.gh.pr(7)["headRefOid"]
        new_head = env.commit("feature.txt", "local change\n", "pending push")
        self.assertNotEqual(old_head, new_head)
        code, out = t.cli(env, "push")
        self.assertEqual(tc.ar.EXIT_OK, code, out)
        self.assertEqual(new_head, env.gh.pr(7)["headRefOid"])

    def test_stop_after_git_preflight_begins_blocks_pending_push(self):
        t = tc.Progress()
        self.addCleanup(t.doCleanups)
        env = t.fixture(push_command=None)
        original_pr = env.gh.pr
        old_head = original_pr(7)["headRefOid"]
        new_head = env.commit("feature.txt", "local change\n", "pending push")
        observed = []

        def pr(*args, **kwargs):
            data = original_pr(*args, **kwargs)
            if not observed:
                stop = tc.ar.build_parser().parse_args(
                    ["stop", "--enrollment", t.eid(env), "--reason", "stop before pushing"])
                with contextlib.redirect_stdout(io.StringIO()) as output:
                    code = tc.ar.dispatch(stop, env.wf)
                observed.append((code, json.loads(output.getvalue())["stop_requested"],
                                 data["headRefOid"] == old_head))
            return data

        env.gh.pr = pr
        code, out = t.cli(env, "push")
        self.assertEqual([(tc.ar.EXIT_OK, True, True)], observed)
        self.assertTrue((env.dir / "STOP").is_file())
        self.assertNotEqual(old_head, new_head)
        self.assertEqual((True, old_head), (code != tc.ar.EXIT_OK, original_pr(7)["headRefOid"]), out)


class GateProof(StagedFixture, unittest.TestCase):
    def setUp(self):
        root = self.root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.quick = root / 'quick.py'
        self.gates = {}
        for gate in ['quick', 'full']:
            script = root / (gate + '.py')
            script.write_text("print('pass')", encoding="utf8")
            self.gates[gate] = {"argv": [sys.executable, str(script)], "qualification": "deterministic_offline",
                                "offline_inputs": {"files": [str(script)], "environment": ["PATH"]}}
        self.config = {"runtime_lock_paths": [str(root / "lab.lock")], "planning_landmarks": LANDMARKS,
                       "staged_validation": {"mode": "guarded_offline", "deferred_gates": ["full"]}}

    def fixture(self, all_early=False):
        return self.make_env(max_rounds=None, cfg=self.config, extra_gates=self.gates,
                             checkpoint_gates=['full'] if all_early else None)

    def staged_review(self, env):
        self.verify(env, "quick")
        env.reviewer.script.append({"decision": STAGED})
        code, out = self.review(env)
        self.assertEqual(ar.EXIT_OK, code, out)

    def test_control_all_early_unchanged_inputs_allow_one_handoff(self):
        env = self.fixture(all_early=True)
        self.verify(env, "quick")
        self.verify(env, "full")
        env.reviewer.script.append({"decision": "ready_for_owner_review"})
        code, out = self.review(env)
        self.assertEqual(ar.EXIT_OK, code, out)
        code, out = self.cli(env, "finalize")
        self.assertEqual(ar.EXIT_OK, code, out)
        self.assertEqual(1, len(self.handoffs(env)))

    def test_all_early_producers_stay_bound(self):
        env = self.fixture(all_early=True)
        self.verify(env, "quick")
        self.verify(env, "full")
        self.quick.write_text("raise SystemExit(1)", encoding="utf8")
        env.reviewer.script.append({'decision': 'ready_for_owner_review'})
        code, out = self.review(env)
        if code == ar.EXIT_OK:
            code, out = self.cli(env, "finalize")
        self.assertEqual(0, len(self.handoffs(env)), f"stale quick led to {out.get('result')}")

    def test_input_drift_during_status_update_retires_handoff(self):
        env = self.fixture()
        self.staged_review(env)
        original = env.gh.edit_body

        def edit(number, body_file):
            original(number, body_file)
            if 'awaiting owner review' in env.gh.body:
                self.quick.write_text("raise SystemExit(1)", encoding="utf8")

        env.gh.edit_body = edit
        code, out = self.cli(env, 'qualify')
        self.assertNotEqual(ar.EXIT_OK, code, out)
        self.assertIn('SystemExit', self.quick.read_text(encoding='utf8'))
        restarted = env.controller().state
        self.assertIsNone(restarted.get("ready_review"))
        self.assertIsNone(restarted.get("handoff"))
        self.assertFalse(restarted.get("public_ops"))
        self.assertTrue(any(p["state"] == "superseded" for k, p in restarted["publications"].items()
                            if ar.VERDICT_KEY_RE.fullmatch(k) and k.startswith("final-status-")))
        self.assertEqual((False, True), ('awaiting owner review' in env.gh.body,
                                         any('correction' in s for s in env.gh.headings())),
                         "The body and the receipt must both reflect lost readiness.")

    def test_correction_survives_interruption_after_publication(self):
        env = self.fixture()
        self.staged_review(env)
        original = env.gh.edit_body

        def interrupt(number, body_file):
            original(number, body_file)
            if "awaiting owner review" in env.gh.body:
                self.quick.write_text("raise SystemExit(1)", encoding="utf8")
                raise KeyboardInterrupt

        env.gh.edit_body = interrupt
        with self.assertRaises(KeyboardInterrupt):
            self.cli(env, "qualify")
        self.assertIn("awaiting owner review", env.gh.body)

        def unavailable(number, body_file):
            raise OSError("simulated PR outage during correction")

        env.gh.edit_body = unavailable
        self.assertNotEqual(ar.EXIT_OK, self.cli(env, "finalize")[0])
        state = env.controller().state
        self.assertIsNone(state["ready_review"])
        self.assertTrue(state["public_ops"])
        env.gh.edit_body = original
        code, out = self.cli(env, "settle-publications")
        self.assertEqual(ar.EXIT_OK, code, out)
        self.assertNotIn("awaiting owner review", env.gh.body)
        self.assertEqual(1, sum("correction" in h for h in env.gh.headings()))
        self.assertEqual(1, len(env.reviewer.calls))
        self.assertFalse(env.controller().state.get("public_ops"))

    @unittest.skipIf(os.name == 'nt', 'POSIX relative executable fixture')
    def test_gate_executable_is_checked_in_its_launch_directory(self):
        cwd = self.root / 'controller'
        cwd.mkdir()
        self.enterContext(contextlib.chdir(cwd))
        self.gates['quick'].update(argv=['../quick'], offline_inputs={'files': [], 'environment': ['PATH']})
        def executable(path, code):
            path.write_text(f'#!/bin/sh\nexit {code}\n', encoding='utf8')
            path.chmod(0o755)
        # Both files exist before enrollment. Only the worktree-relative executable can pass.
        executable(self.root / 'quick', 1)
        cfg = dict(self.config, gates=self.gates, required_gates=['quick', 'full'])
        env = Env('foreground', cfg_overrides=cfg, plan=FINAL, auto_enroll=False)
        self.addCleanup(env.cleanup)
        actual = env.work.parent / 'quick'
        executable(actual, 0)
        env.dir, _ = ar.enroll(env.args(), github=env.gh, root=env.wf, developer=env.developer)
        self.staged_review(env)
        executable(actual, 1)
        code, out = self.cli(env, 'qualify')
        self.assertEqual(0, len(self.handoffs(env)), f"stale quick led to {out.get('result')}")


class RestatedLocation(ConvergenceFixture, unittest.TestCase):
    def setUp(self):
        env = self.env = Env("foreground", max_rounds=None, plan=FINAL,
                             cfg_overrides={"planning_landmarks": LANDMARKS})
        self.addCleanup(env.cleanup)
        self.change(env, text="value = 0\nother = 5\n")
        self.first_round(env)
        head = self.change(env, text="DEBUG = False\nvalue = 1\nother = 5\n")
        self.reject()
        delta = [{"kind": "source", "reference": "feature.txt:2", "finding_ids": ["R1-F1"],
                  "shows": "value now equals one"}]
        code, out = self.review(env, [fixed("R1-F1", head)], delta)
        self.assertEqual(ar.EXIT_OK, code, out)
        self.assertEqual(2, len(env.reviewer.calls))
        location = self.state(env)["findings"]["R1-F1"]["finding"]["location"]
        self.assertEqual({"file": "feature.txt", "line": 2}, location)

    def reject(self):
        updated = dict(finding("R1-F1"), location={"file": "feature.txt", "line": 2})
        self.env.reviewer.script.append({"decision": "changes_required", "findings": [updated],
                                         "assessments": [("R1-F1", "fix_rejected")]})

    def test_unrelated_edit_below_restated_finding_cannot_earn_review(self):
        head = self.change(self.env, text="DEBUG = False\nvalue = 1\nother = 6\n")
        self.reject()
        code, out = self.review(self.env, [fixed("R1-F1", head)])
        self.assertEqual(2, len(self.env.reviewer.calls), "the line below the finding earned another review")
        self.assertEqual(ar.EXIT_USAGE, code, out)

    def test_replacement_at_restated_line_earns_review(self):
        head = self.change(self.env, text="DEBUG = False\nvalue = 2\nother = 5\n")
        self.env.reviewer.script.append({"decision": "ready_for_owner_review",
                                         "assessments": [("R1-F1", "fix_verified")]})
        code, out = self.review(self.env, [fixed("R1-F1", head)])
        self.assertEqual(ar.EXIT_OK, code, out)
        self.assertEqual(3, len(self.env.reviewer.calls))

    def test_recycling_pre_restatement_value_requires_explicit_evidence(self):
        head = self.change(self.env, text="DEBUG = False\nvalue = 0\nother = 5\n")
        code, out = self.review(self.env, [fixed("R1-F1", head)])
        self.assertEqual(ar.EXIT_USAGE, code, out)
        self.assertEqual(2, len(self.env.reviewer.calls))
