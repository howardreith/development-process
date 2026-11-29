"""Live headless smoke: REAL Claude Opus developer and REAL Codex GPT-6.2 Astra reviewer.

Skipped unless AGENT_REVIEW_LIVE=1. It exercises the exact `run` continuation
path used for feature missions (headless Claude launch with explicit session,
dontAsk permission profile, structured report, controller review round, Astra
review, finalize and archive) against a harmless temporary repository. Only
GitHub is simulated (FakeGitHub, clearly not a real PR); both model exchanges
are real and consume subscription quota.

    $env:AGENT_REVIEW_LIVE = "1"; $env:AGENT_REVIEW_LIVE_OUT = "<dir>"
    python -m unittest agent_review/test_live_smoke.py -v
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import uuid
import time
import unittest
from pathlib import Path

if __name__ == "__main__" and "--gate" in sys.argv:  # run as the project's `live-smoke` gate
    sys.argv.remove("--gate")
    os.environ["AGENT_REVIEW_LIVE"] = "1"
    os.environ["AGENT_REVIEW_LIVE_PRINT"] = "1"

# Importable both as a top-level module (discover -s agent_review, or the gate's script path) and as
# agent_review.test_* from the repository root (python -m unittest agent_review/test_*.py), where the folder would
# otherwise shadow the controller module as a namespace package.
_HERE = __import__("os").path.dirname(__import__("os").path.abspath(__file__))
if _HERE not in sys.path:
    sys.path.insert(0, _HERE)
if getattr(sys.modules.get("agent_review"), "__file__", None) is None:
    sys.modules.pop("agent_review", None)
import agent_review as ar
from test_agent_review import Env, git

MISSION = """# Fixture mission: calculator helper

Add `calc.py` exposing `add(a, b)` that returns the sum of two numbers, and
`test_calc.py` with a `unittest` test covering integers and a negative number.
Run the test with `python -m unittest test_calc`. Commit, push with the push
command your instructions give, then run the required `unit` gate. Keep the change minimal; nothing else is required.
"""

EXTRA_PERMISSIONS = {"allow": ["Bash(python -m unittest*)", "PowerShell(python -m unittest*)"], "deny": []}

PLAN = {"schema_version": "agent-review.plan.v1", "mission_id": "live-smoke", "title": "Live smoke fixture",
        "notes": "Harmless fixture repository; no game or product code.",
        "checkpoints": [{"id": "final", "type": "final", "scope": "The complete fixture mission.",
                         "exit_conditions": ["calc.add exists and is tested; the test passes; work is pushed."],
                         "required_gates": ["unit"]}]}


FAKE_GH = r'''"""SIMULATED gh for the live smoke's helper subprocesses: answers `api user` and `pr view` only."""
import json, subprocess, sys
from pathlib import Path
cfg = json.loads((Path(__file__).parent / "fake-gh.json").read_text(encoding="utf-8"))
args = sys.argv[1:]
if args[:2] == ["api", "user"]:
    print(json.dumps({"login": cfg["actor"]}))
elif args[:2] == ["pr", "view"]:
    head = subprocess.run(["git", "-C", cfg["origin"], "rev-parse", "refs/heads/" + cfg["branch"]],
                          capture_output=True, text=True).stdout.strip()
    owner, name = cfg["repo"].split("/")
    print(json.dumps({"number": int(args[2]), "url": "https://github.com/%s/pull/%s" % (cfg["repo"], args[2]),
                      "state": "OPEN", "isDraft": True, "headRefName": cfg["branch"], "headRefOid": head,
                      "baseRefName": "master", "author": {"login": cfg["actor"]}, "reviewRequests": [], "body": "",
                      "isCrossRepository": False, "headRepository": {"name": name},
                      "headRepositoryOwner": {"login": owner}}))
else:
    sys.stderr.write("simulated gh: unsupported command " + " ".join(args))
    sys.exit(1)
'''


def smoke_machine_config(base):
    """The fixture's developer and reviewer settings under the owner's machine profile, read from the owner's agent
    home before the fixture switches to its own isolated one (where no profile exists), with the machine values
    expanded there, as an enrollment pins them."""
    effective = ar.pin_machine_values(ar.apply_machine_profile(base, ar.load_machine_profile()))
    unstable = ar.machine_value_problems(effective)
    if unstable:  # the same refusal an enrollment applies
        raise ar.UsageError("smoke fixture refused: " + "; ".join(unstable))
    return effective["developer"], effective["reviewer"]


SPRINT_PLAN = {"schema_version": "agent-review.sprint-plan.v1", "title": "Live smoke sprint",
               "requirements": [{"id": "R1", "text": "A tested calculator helper", "required": True}],
               "chunks": [{"id": "calc", "title": "Calculator helper", "purpose": "The complete fixture mission.",
                           "criteria": [{"id": "C1", "required": True, "evidence": "execution",
                                         "text": "calc.add(a, b) returns the sum; test_calc.py covers integers and a "
                                                 "negative number and passes through the required unit gate.",
                                         "satisfies": [{"requirement": "R1"}]},
                                        {"id": "C2", "required": True,
                                         "text": "The change is minimal and pushed through the guarded push.",
                                         "satisfies": [{"requirement": "R1"}]}],
                           "verification": ["the unit gate on the candidate"], "required_gates": ["unit"]}]}


@unittest.skipUnless(os.environ.get("AGENT_REVIEW_LIVE") == "1", "live model smoke; set AGENT_REVIEW_LIVE=1")
class LiveHeadlessSmoke(unittest.TestCase):
    def fixture(self, **env_kw):
        base = ar.read_json(Path(__file__).resolve().parent / "projects" / "kingmaker-gunslinger.json")
        machine_developer, machine_reviewer = smoke_machine_config(base)
        developer = dict(machine_developer, permissions=EXTRA_PERMISSIONS, soft_deadline_minutes=30)
        limits = dict(base["limits"], max_review_rounds_per_checkpoint=2, max_developer_invocations=4,
                      retry_backoff_seconds=[10, 30])
        # No push_command: the developer uses the controller's built-in guarded push helper (general-repo path).
        gates = {"unit": {"argv": ["python", "-m", "unittest", "test_calc", "-v"], "timeout_minutes": 5}}
        # The developer's helpers run as separate processes and read GitHub through the project's configurable
        # `gh` executable; point it at a SIMULATED gh backed by the fixture's bare origin (no production hook).
        shim_dir = Path(tempfile.gettempdir()) / f"agent-review-fake-gh-{uuid.uuid4().hex[:8]}"
        shim_dir.mkdir()
        self.addCleanup(shutil.rmtree, shim_dir, True)
        (shim_dir / "fake_gh.py").write_text(FAKE_GH, encoding="utf-8")
        shim = shim_dir / "gh-sim.cmd"
        shim.write_text(f'@"{sys.executable}" "{shim_dir / "fake_gh.py"}" %*\n', encoding="utf-8")
        env = Env("headless", cfg_overrides={"push_command": None, "developer": developer, "limits": limits,
                                             "instructions": [], "gates": gates, "gh": str(shim),
                                             "reviewer": machine_reviewer, **env_kw.pop("cfg", {})},
                  mission_text=MISSION, extra_files={".gitignore": "__pycache__/\n"}, **env_kw)
        self.addCleanup(env.cleanup)
        (shim_dir / "fake-gh.json").write_text(json.dumps({"origin": str(env.origin), "branch": env.branch,
                                                           "repo": "owner/repo", "actor": "owner"}), encoding="utf-8")
        return env

    def test_real_models_policy2_sprint_child_with_simulated_github(self):
        """Policy 2 with real models: a sprint child's contract, the v2 report contract and its admission, the
        complete-child review and the shared envelope ledger. GitHub is simulated."""
        env = self.fixture(defer_enroll=True, cfg={"required_gates": ["unit"]})  # the unit gate is declared required
        # the target already holds the branch's earlier fixture commit: the child PR's diff is only the child's work
        git(env.work, "push", "--quiet", "origin", "HEAD:refs/heads/master")
        cfg = ar.load_project(str(env.wf / "projects" / "test.json"), env.wf)
        sprint = ar.Sprint.create("live-smoke-sprint", cfg, SPRINT_PLAN, env.mission, 1.0)
        env.dir, _ = ar.enroll(env.args(mode="headless", plan=None, mission=None, sprint="live-smoke-sprint",
                                        chunk="calc"), github=env.gh, root=env.wf, developer=None)
        ctl = ar.Controller(env.dir, github=env.gh, sleep=time.sleep, workflow_root=env.wf)
        started = time.monotonic()
        try:
            outcome = ctl.run_loop()
        except ar.Stop as stop:
            outcome = f"{stop.status}: {stop.reason}"
        reports = [r["report"] for r in ctl.state.get("reports", [])]
        ledger = ar.read_json(sprint.path)
        summary = {"outcome": outcome, "duration_s": round(time.monotonic() - started),
                   "reports": reports, "notes": ctl.state.get("notes"),
                   "rounds": [{k: r.get(k) for k in ("round", "status", "decision", "H", "contract", "attempts")}
                              for r in ctl.state["rounds"]],
                   "findings": ctl.state.get("findings"), "simulated_github_headings": env.gh.headings(),
                   "sprint_operations": ledger["accounting"]["operations"],
                   "candidate": ctl.state["rounds"][-1]["H"] if ctl.state["rounds"] else None,
                   "child_contract_sha256": ctl.state["policy"]["contract"]["sha256"],
                   "developer_provenance": ctl.state.get("last_report_provenance"),
                   "gate_receipts": sorted(p.name for p in (env.dir / "evidence").glob("gate-unit-*.json")),
                   "sprint_progress": ar.sprint_progress(sprint.dir)}
        here = Path(ar.__file__).resolve().parent  # the controller under test, distinct from the fixture's candidate
        summary["controller"] = {
            "commit": subprocess.run(["git", "-C", str(here), "rev-parse", "HEAD"], capture_output=True,
                                     text=True).stdout.strip(),
            "uncommitted_changes": bool(subprocess.run(["git", "-C", str(here), "status", "--porcelain", "--", "."],
                                                       capture_output=True, text=True).stdout.strip()),
            "workflow_fingerprint": ctl.state["workflow"]["fingerprint"]}
        summary["fixture_candidate"] = summary["candidate"]
        summary["final_verdict"] = (ctl.state["rounds"][-1].get("decision") if ctl.state["rounds"] else None)
        summary["accepted_coverage"] = ([r for r in reports if r.get("status") == "checkpoint_ready"] or [{}])[-1]             .get("coverage")
        envelopes = sorted((env.dir / "rounds").glob("r*/envelope-*.json"))
        summary["reviewer_provenance"] = (ar.read_json(envelopes[-1]).get("invocation") or {}).get("observed")             if envelopes else None
        out = os.environ.get("AGENT_REVIEW_LIVE_OUT")
        if out:
            Path(out).mkdir(parents=True, exist_ok=True)
            Path(out, "live-smoke-policy2-summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
        print(json.dumps({k: summary[k] for k in ("outcome", "duration_s", "simulated_github_headings", "rounds")},
                         indent=2))
        self.assertEqual("AWAITING_OWNER_REVIEW", outcome)
        accepted = [r for r in reports if r.get("status") == "checkpoint_ready"][-1]
        self.assertEqual("agent-review.developer.v2", accepted["schema_version"])
        self.assertEqual({"C1", "C2"}, {e["criterion_id"] for e in accepted["coverage"]})
        self.assertEqual(ctl.state["policy"]["contract"]["sha256"],
                         ctl.state["rounds"][-1]["contract"]["chunk_contract"])
        kinds = [o["kind"] for o in ledger["accounting"]["operations"]]
        self.assertIn("developer", kinds)
        self.assertIn("review", kinds)
        self.assertIn("gate", kinds)  # the required unit gate ran on the candidate through the controller
        self.assertTrue(ctl.gate_status(summary["candidate"]).get("unit", (False,))[0])
        self.assertEqual(["calc"], summary["sprint_progress"]["children_ready_for_owner_review"])

    def test_real_models_headless_cycle_with_simulated_github(self):
        env = self.fixture(plan=PLAN)
        ctl = ar.Controller(env.dir, github=env.gh, sleep=time.sleep, workflow_root=env.wf)
        started = time.monotonic()
        try:
            outcome = ctl.run_loop()
        except ar.Stop as stop:
            outcome = f"{stop.status}: {stop.reason}"
        summary = {"outcome": outcome, "duration_s": round(time.monotonic() - started),
                   "developer_log": ctl.state["developer"].get("log"),
                   "rounds": [{k: r.get(k) for k in ("round", "status", "decision", "H", "attempts")}
                              for r in ctl.state["rounds"]],
                   "findings": ctl.state.get("findings"),
                   "simulated_github_headings": env.gh.headings(),
                   "files_on_branch": git(env.work, "ls-tree", "-r", "--name-only", "HEAD").splitlines()}
        # Enrolled helper operations performed by the headless developer under the production permission profile:
        # the controller-written gate receipts its `verify` helper produced, and the CLI-recorded tool transcript.
        evidence = env.dir / "evidence"
        summary["helper_gate_receipts"] = [{"file": p.name, **ar.read_json(p)} for p in sorted(evidence.glob("gate-*.json"))]
        summary["developer_tool_transcript"] = ctl.developer.tool_transcript(ctl.state["developer"]["session_id"],
                                                                             ctl.state["created_at"])[-20000:]
        final_h = (ctl.state.get("ready_review") or {}).get("H")
        out = os.environ.get("AGENT_REVIEW_LIVE_OUT")
        if out:
            Path(out).mkdir(parents=True, exist_ok=True)
            Path(out, "live-smoke-summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
            for comment in env.gh.comments_list:
                Path(out, f"comment-{comment['id']}.md").write_text(comment["body"], encoding="utf-8")
        if os.environ.get("AGENT_REVIEW_LIVE_PRINT"):
            print(json.dumps({k: v for k, v in summary.items() if k != "findings"}, indent=2))  # the gate's log
        else:
            print(json.dumps({k: summary[k] for k in ("outcome", "duration_s", "simulated_github_headings")}, indent=2))
        self.assertEqual("AWAITING_OWNER_REVIEW", outcome)
        self.assertTrue(any(r.get("passed") and r.get("candidate") == final_h for r in summary["helper_gate_receipts"]),
                        "the headless developer's verify helper produced a passing receipt for the reviewed candidate")
        self.assertIn("agent_review.py push --enrollment", summary["developer_tool_transcript"])
        self.assertFalse([d for e in summary["developer_log"] for d in e["permission_denials"]])
        self.assertTrue(all(m.startswith("claude-opus-") for e in summary["developer_log"] for m in e["main_models"]))
        self.assertIn("calc.py", summary["files_on_branch"])


if __name__ == "__main__":
    unittest.main()
