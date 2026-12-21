"""Real interpreter exits at the durable return boundary. Simulated model and GitHub only."""
import os
import subprocess
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_agent_review import Env, FakeDeveloper, FakeGitHub, FakeReviewer, report, run_cli
from test_continuation import CapacityDeveloper, FINAL, LANDMARKS, ar


def child(root, enrollment_dir, branch, kind):
    # Use only a newly created disposable parent fixture with its own claims.
    root = Path(root).resolve(strict=True)
    folder = Path(enrollment_dir).resolve(strict=True)
    if (not root.name.startswith("agent-review-test-") or not folder.is_relative_to(root)
            or Path(os.environ["AGENT_REVIEW_HOME"]).resolve() != root / "home"
            or Path(os.environ["AGENT_REVIEW_HOST_DIR"]).resolve() != root / "host"):
        raise ValueError("disposable fixture only")
    fixture = SimpleNamespace(work=root / "work", origin=root / "origin.git", wf=root / "wf", branch=branch)
    fixture.gh, fixture.reviewer = FakeGitHub(fixture), FakeReviewer()

    if kind in ("verify-quick", "verify-full", "fail-full"):
        # A damaged receipt leaves its marker unanswered. Let the actual helper exit so
        # the parent can distinguish bad metadata from a still-running gate.
        fixture.developer = FakeDeveloper(fixture)
        code, out = run_cli(fixture, ["verify", "--enrollment", ar.read_json(folder / "state.json")["enrollment_id"],
                                      "--gate", kind.split("-")[1]])
        if code != (ar.EXIT_BLOCKED if kind == "fail-full" else ar.EXIT_OK):
            raise AssertionError(out)
        return

    if kind == "pause":
        fixture.developer = FakeDeveloper(fixture)
        fixture.developer.script = [lambda e: {}] * 3 + [lambda e: report(e, "final", status="paused")]
        target = ["--enrollment", ar.read_json(folder / "state.json")["enrollment_id"]]
        assert run_cli(fixture, ["run", *target])[0] == ar.EXIT_BLOCKED
        ar.atomic_write_json(folder / "simulated-comments.json", fixture.gh.comments_list)

        def exit_at_settlement(frame, event, arg):
            # Observe only completed writes. Let the controller perform the real atomic replacement.
            if event == "return" and frame.f_code is ar.atomic_write_json.__code__:
                dev = ar.read_json(folder / "state.json")["developer"]
                if dev["invocations"] == 4 and dev["launch"].get("settled"):
                    os._exit(74)

        sys.setprofile(exit_at_settlement)
        run_cli(fixture, ["recover-developer", *target, "--invocation", "3", "--reason", "reporting repaired"])
        raise AssertionError("recovered pause was never settled")

    class Result(dict):
        # The simulated model's returned object ends only this child interpreter
        # when it is next read after persistence, without cleanup or exception handling.
        def get(self, key, default=None):
            launch = ar.read_json(folder / "state.json")["developer"]["launch"]
            if launch["returned"] and not launch.get("settled"):
                os._exit(73)
            return super().get(key, default)

    class Model(CapacityDeveloper if kind == "capacity" else FakeDeveloper):
        def run(self, *args, **kwargs):
            raw = super().run(*args, **kwargs)
            if kind == "unknown":
                os._exit(72)
            return Result(raw)

    fixture.developer = Model(fixture)
    fixture.developer.script = [lambda e: report(e, "final")]
    run_cli(fixture, ["run", "--enrollment", ar.read_json(folder / "state.json")["enrollment_id"]])
    raise AssertionError("the child did not reach its exit boundary")


class AbruptExit(unittest.TestCase):
    def exercise(self, kind):
        env = Env("headless", plan=FINAL, cfg_overrides={"planning_landmarks": LANDMARKS})
        self.addCleanup(env.cleanup)
        proc = subprocess.run([sys.executable, "-B", __file__, "--child", str(env.root), str(env.dir),
                               env.branch, kind], timeout=90)
        self.assertEqual(72 if kind == "unknown" else 73, proc.returncode)
        state = env.controller().state
        previous = state["developer"]
        self.assertEqual(kind != "unknown", previous["launch"]["returned"])
        self.assertFalse(previous["launch"].get("settled"))
        self.assertEqual(1, previous["invocations"])
        env.developer.sessions.add(previous["session_id"])
        env.developer.script = [lambda e: report(e, "final")]
        env.reviewer.script = [{"decision": "ready_for_owner_review"}]
        decision = ["recover-developer", "--enrollment", state["enrollment_id"],
                    "--invocation", "1", "--reason", "simulated service recovered and return inspected"]
        code, out = run_cli(env, decision)
        self.assertEqual(ar.EXIT_USAGE if kind == "unknown" else ar.EXIT_OK, code, out)
        after = env.controller().state
        if kind != "unknown":
            self.assertEqual("AWAITING_OWNER_REVIEW", after["status"])
        self.assertEqual(ar.EXIT_USAGE, run_cli(env, decision)[0])
        self.assertEqual(previous["session_id"], after["developer"]["session_id"])
        self.assertEqual(1 + int(kind == "capacity"), after["developer"]["invocations"])
        self.assertEqual(int(kind == "capacity"), len(env.developer.calls))
        self.assertEqual(int(kind != "unknown"), len(env.reviewer.calls))

    def test_recovered_pause_survives_exit_at_first_settled_save(self):
        env = Env("headless", plan=FINAL, cfg_overrides={"planning_landmarks": LANDMARKS})
        self.addCleanup(env.cleanup)
        proc = subprocess.run([sys.executable, "-B", __file__, "--child", str(env.root), str(env.dir),
                               env.branch, "pause"], timeout=90)
        self.assertEqual(74, proc.returncode)
        state = env.controller().state
        dev = state["developer"]
        self.assertEqual("PAUSED", state["status"])
        self.assertIn("developer paused", state["status_reason"])
        self.assertEqual((4, 0, 3), (dev["invocations"], dev["invalid_reports"], len(dev["report_failures"])))
        self.assertTrue(dev["launch"]["settled"])
        env.gh.comments_list = ar.read_json(env.dir / "simulated-comments.json")
        env.gh.next_id = max(c["id"] for c in env.gh.comments_list)
        env.developer.sessions.add(dev["session_id"])
        env.developer.script = [lambda e: report(e, "final")]
        env.reviewer.script = [{"decision": "ready_for_owner_review"}]
        target = ["--enrollment", state["enrollment_id"]]
        self.assertEqual(ar.EXIT_USAGE, run_cli(env, ["run", *target])[0])
        self.assertEqual(ar.EXIT_OK, run_cli(env, ["settle-publications", *target])[0])
        self.assertFalse(env.developer.calls or env.reviewer.calls)
        code, out = run_cli(env, ["resume", *target, "--reason", "owner resolved the pause"])
        self.assertEqual(ar.EXIT_OK, code, out)
        self.assertEqual(5, env.controller().state["developer"]["invocations"])
        self.assertEqual((1, 1), (len(env.developer.calls), len(env.reviewer.calls)))

    def test_report_settles_without_developer_retry(self):
        self.exercise("report")

    def test_capacity_recovery_charges_one_retry(self):
        self.exercise("capacity")

    def test_no_return_means_no_relaunch(self):
        self.exercise("unknown")


if __name__ == "__main__":
    if sys.argv[1:2] == ["--child"]:
        child(*sys.argv[2:])
    else:
        unittest.main(verbosity=2)
