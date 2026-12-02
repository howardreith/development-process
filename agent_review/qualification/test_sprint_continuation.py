"""Elapsed-time qualification for an expired five-child sprint.

Run explicitly with `python -m unittest discover -s agent_review/qualification -p "test_sprint_continuation.py" -v`.
This exercises real wall-clock expiration in addition to the standard unit gate.
"""

import argparse
import contextlib
import io
import json
import shutil
import sys
import threading
import time
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from test_agent_review import Env, FakeDeveloper, FakeGitHub, FakeReviewer, ar, finding, git, report


class ExistingSprintContinuationTests(unittest.TestCase):
    def setUp(self):
        self.env = Env(auto_enroll=False, cfg_overrides={
            "required_gates": ["unit"], "gates": {"unit": {"argv": [sys.executable, "-c", "print('fixture gate')"]}},
        })
        env = self.env
        self.addCleanup(env.cleanup)
        self.children = {}
        self.sprint_id = "existing-sprint"
        old = env.wf
        next_workflow = env.root / "reviewed-workflow"
        shutil.copytree(old, next_workflow)
        with (next_workflow / "prompts" / "reviewer.md").open("a", encoding="utf-8") as stream:
            stream.write("\nIndependent review of fixture continuation.\n")
        git(next_workflow, "init", "--quiet")
        git(next_workflow, "config", "user.name", "Fixture")
        git(next_workflow, "config", "user.email", "fixture@example.invalid")
        git(next_workflow, "add", ".")
        git(next_workflow, "commit", "-qm", "Reviewed fixture workflow")
        self.new_fp = ar.install(env.root / "installed", next_workflow)
        self.installed = Path(ar.read_json(env.root / "installed" / "current.json")["path"])
        self.reviewed_source = git(next_workflow, "rev-parse", "HEAD")
        contracts_path = env.root / "contracts.json"
        contracts = []
        for name in "abcde":
            branch = f"codex/child-{name}"
            work = env.root / f"child-{name}"
            git(env.work, "worktree", "add", "-b", branch, str(work), "master")
            (work / f"{name}.txt").write_text(name, encoding="utf-8")
            git(work, "add", ".")
            git(work, "commit", "-qm", f"Child {name}")
            git(work, "push", "origin", branch)
            contract = env.root / f"{name}.md"
            contract.write_text(f"Complete child {name.upper()}.", encoding="utf-8")
            contracts.append({"id": name, "branch": branch, "contract": contract.name,
                              "acceptance_ids": [name.upper() + "1"]})
            self.children[name] = argparse.Namespace(origin=env.origin, branch=branch, work=work)
        ar.atomic_write_json(contracts_path, {"parent": env.mission.name, "children": contracts})
        args = argparse.Namespace(id=self.sprint_id, project=env.args().project, repo=env.work,
                                  contracts=contracts_path, hours=1, prior_active_seconds=3480)
        self.original = ar.create_foreground_sprint(args, old)
        for number, (name, child) in enumerate(self.children.items(), 7):
            child.gh = FakeGitHub(child)
            child.developer = FakeDeveloper(child)
            child.reviewer = FakeReviewer()
            child.dir, state = ar.enroll(env.args(plan="single", worktree=str(child.work), mission=None, pr=number,
                                                 sprint=self.sprint_id, chunk=name),
                                         github=child.gh, root=old, developer=child.developer)
            child.enrollment = state["enrollment_id"]
            ctl = self.controller(name, old)
            ctl.run_gate("unit")
            if name in "cde":
                child.reviewer.script = [{"decision": "ready_for_owner_review"}]
                self.assertEqual("ready_for_owner_review", self.submit(ctl, self.data(name)))
                self.assertEqual("AWAITING_OWNER_REVIEW", ctl.finalize())
            elif name == "a":
                child.reviewer.script = [{"decision": "changes_required", "findings": [finding("R1-F6")]}]
                self.assertEqual("changes_required", self.submit(ctl, self.data(name)))
                pending = self.data(name, [{
                    "finding_id": "R1-F6", "disposition": "unresolved_blocker", "commits": [],
                    "evidence": "The retained historical staging evidence cannot establish exact restoration.",
                }])
                pending.update(status="needs_owner_decision", runtime_restoration="pending",
                               owner_decision_needed="Accept the historical restoration evidence gap for R1-F6/A1.")
                with contextlib.redirect_stdout(io.StringIO()):
                    code = ar.guarded(ctl, "review", lambda: ctl.admit_report(pending, "historical restoration uncertainty"))
                self.assertEqual(ar.EXIT_PAUSED, code)
                self.pending = pending
        self.original_bytes = ar.foreground_sprint_path(self.sprint_id).read_bytes()
        self.authority = env.root / "owner.md"
        self.authority.write_text("Owner accepts the historical R1-F6/A1 gap for 20261201T061336Z and "
                                  "20261201T061601Z. Exactly 21600 seconds with a prior-work debit.", encoding="utf-8")
        self.terms_path = env.root / "terms.json"
        self.terms = dict(schema_version=ar.SPRINT_CONTINUATION_SCHEMA, sprint_id=self.sprint_id,
                          sprint_sha256=self.original["sprint_sha256"], authority_sha256=ar.sha256_file(self.authority),
                          from_workflow=self.original["workflow"], to_workflow=self.new_fp,
                          reviewed_source=self.reviewed_source,
                          children={name: self.children[name].enrollment for name in "ab"},
                          allowance_seconds=21600, prior_active_seconds=21510, prior_work_evidence="fixture evidence",
                          historical_exception={"enrollment": self.children["a"].enrollment,
                              "report_sha256": ar.canonical_digest(self.pending), "finding": "R1-F6",
                              "criterion": "A1", "episodes": ["20261201T061336Z", "20261201T061601Z"],
                              "disposition": "not-established"})
        self.args = argparse.Namespace(id=self.sprint_id, terms=self.terms_path, authority=self.authority)
        self.github = {child.enrollment: child.gh for child in self.children.values()}

    def controller(self, name, workflow=None):
        child = self.children[name]
        return ar.Controller(child.dir, github=child.gh, reviewer=child.reviewer, developer=child.developer,
                             sleep=lambda _: None, workflow_root=workflow or self.installed)

    def data(self, name, dispositions=()):
        return {**report(self.children[name], "final", dispositions), "self_review": "Checked the entire child.",
                "criterion_evidence": {name.upper() + "1": "Verified fixture result."}}

    def submit(self, ctl, data):
        self.assertIsNone(ctl.admit_report(data, "simulated foreground report"))
        return ctl.review_round()

    def admission(self, terms):
        ar.atomic_write_json(self.terms_path, terms)
        return ar.continue_foreground_sprint(self.args, self.installed, lambda state: self.github[state["enrollment_id"]])

    def state_bytes(self):
        return {name: (child.dir / "state.json").read_bytes() for name, child in self.children.items()}

    def consent_seen(self, name, data):
        ctl = self.controller(name)
        task = ctl.effective_task()
        self.children[name].developer.show(json.dumps({"effective_task": task}))
        return {**data, "evidence_refs": data["evidence_refs"] + [task["amendments"]["report_citation"]]}

    def test_existing_handoffs_shared_admission_refusals_recovery_and_review(self):
        remaining = ar.foreground_sprint_status(self.sprint_id)["remaining_seconds"]
        time.sleep(remaining + .05)
        self.assertEqual(0, ar.foreground_sprint_status(self.sprint_id)["remaining_seconds"])
        before = self.state_bytes()
        wrong_exception = {**self.terms["historical_exception"], "report_sha256": "f" * 64}
        wrong_episode = {**self.terms["historical_exception"], "episodes": ["20261201T061336Z"]}
        for delta, error in (
            ({"sprint_id": "another-sprint"}, "original contract"),
            ({"sprint_sha256": "f" * 64}, "original contract"),
            ({"authority_sha256": "f" * 64}, "authority hash"),
            ({"allowance_seconds": 21601}, "requested allowance"),
            ({"to_workflow": self.original["workflow"]}, "immutable reviewed installation"),
            ({"historical_exception": wrong_episode}, "episode identities"),
            ({"historical_exception": wrong_exception}, "existing report"),
            ({"historical_exception": None}, "restoration still pending"),
        ):
            with self.subTest(delta=delta), self.assertRaisesRegex(ar.UsageError, error):
                self.admission({**self.terms, **delta})
            self.assertEqual(before, self.state_bytes())
            self.assertIsNone(ar.load_sprint_continuation(self.sprint_id, self.original["sprint_sha256"])[0])

        runtime_lock = self.env.root / "runtime.lock"
        runtime_lock.touch()
        with self.assertRaisesRegex(ar.UsageError, "live runtime"):
            self.admission(self.terms)
        runtime_lock.unlink()
        # Peer runtime ownership arrives while the last frozen sibling is being checked.
        last_gh = self.children["e"].gh
        original_view = last_gh.pr

        def acquire_during_pr_read(number):
            runtime_lock.touch()
            return original_view(number)

        last_gh.pr = acquire_during_pr_read
        with self.assertRaisesRegex(ar.UsageError, "runtime transaction lock"):
            self.admission(self.terms)
        last_gh.pr = original_view
        runtime_lock.unlink(missing_ok=True)
        self.assertEqual(before, self.state_bytes())
        self.assertIsNone(ar.load_sprint_continuation(self.sprint_id, self.original["sprint_sha256"])[0])

        # A real filesystem obstruction interrupts the second child projection after
        # the first and the grant are committed. The stopped transaction is replayable.
        b = self.controller("b", self.env.wf)
        composed = ar.compose_developer_settings(b.cfg, self.installed, b.state["enrollment_id"], b.state["repo_root"])
        token = ar.sha256_text(json.dumps(composed, indent=2) + "\n")[:16]
        obstruction = b.dir / f"developer-settings-{token}.json"
        obstruction.mkdir()
        entered, release = threading.Event(), threading.Event()
        failures = []
        first_gh = self.children["a"].gh
        first_view = first_gh.pr

        def hold_admission(number):
            entered.set()
            if not release.wait(15):
                raise RuntimeError("concurrent fixture never released its boundary")
            return first_view(number)

        def admit_first():
            try:
                self.admission(self.terms)
            except Exception as exc:
                failures.append(exc)

        first_gh.pr = hold_admission
        worker = threading.Thread(target=admit_first)
        worker.start()
        try:
            self.assertTrue(entered.wait(15))
            with self.assertRaisesRegex(ar.UsageError, "locked by pid"):
                ar.continue_foreground_sprint(self.args, self.installed, lambda state: self.github[state["enrollment_id"]])
        finally:
            release.set()
            worker.join(30)
            first_gh.pr = first_view
        self.assertFalse(worker.is_alive())
        self.assertEqual(1, len(failures))
        self.assertIsInstance(failures[0], ar.UsageError)
        self.assertEqual(before["b"], self.state_bytes()["b"])
        first = ar.foreground_sprint_status(self.sprint_id)["continuation"]
        obstruction.rmdir()
        final = self.admission(self.terms)["continuation"]
        self.assertEqual((first["sha256"], first["admitted_at"], first["deadline"]),
                         (final["sha256"], final["admitted_at"], final["deadline"]))
        self.assertEqual(90, int((ar.parse_iso(final["deadline"]) - ar.parse_iso(final["admitted_at"])).total_seconds()))
        self.assertGreaterEqual(final["elapsed_seconds"], 21510)
        applied = self.state_bytes()
        self.assertEqual(final["sha256"], self.admission(self.terms)["continuation"]["sha256"])
        self.assertEqual(applied, self.state_bytes())
        with self.assertRaisesRegex(ar.UsageError, "another continuation authority"):
            self.admission({**self.terms, "prior_active_seconds": 21511})
        self.assertEqual(applied, self.state_bytes())
        for name in "cde":
            self.assertEqual(before[name], applied[name])
            frozen = self.controller(name, self.env.wf)
            self.assertIsNone(frozen.handoff_superseded())
            self.assertEqual(frozen.state["handoff"]["A"], git(self.children[name].work, "rev-parse", "HEAD"))
        self.assertEqual(self.original_bytes, ar.foreground_sprint_path(self.sprint_id).read_bytes())
        a = self.controller("a")
        self.assertEqual(self.pending, a.state["last_report"])
        self.assertEqual("open", a.state["findings"]["R1-F6"]["status"])

        amended = self.data("a", [{"finding_id": "R1-F6", "disposition": "rebutted", "commits": [],
                                  "evidence": "OWNER AMENDMENT 1 accepts this exact historical gap."}])
        amended.update(runtime_restoration="historical_exception",
                       historical_restoration_exception=final["historical_restoration_exception_sha256"])
        self.assertIn("not been verifiably displayed", a.admit_report(amended, "old report"))
        amended = self.consent_seen("a", amended)
        work = self.children["a"].work
        (work / "disposition.md").write_text("Owner-accepted historical limitation.\n", encoding="utf-8")
        git(work, "add", "disposition.md")
        git(work, "commit", "-qm", "Record amended historical disposition")
        git(work, "push", "origin", "HEAD:refs/heads/" + self.children["a"].branch)
        amended["candidate_commit"] = a.git.head()
        self.assertIn("controller-run gates", a.admit_report(amended, "old gate"))
        a.run_gate("unit")
        runtime_lock.touch()
        try:
            self.assertIn("runtime transaction lock", a.admit_report(amended, "active lock"))
        finally:
            runtime_lock.unlink()
        with self.assertRaisesRegex(ar.Stop, "restoration still pending"):
            a.admit_report({**amended, "runtime_restoration": "pending", "summary": amended["summary"]
                           + " A new current runtime restoration failure."}, "new failure")
        self.assertIn("current restoration is pending", a.admit_report(amended, "historical exception cannot clear it"))
        self.children["a"].reviewer.script = [{"decision": "ready_for_owner_review",
            "assessments": [("R1-F6", "rebuttal_accepted", "OWNER AMENDMENT 1 withdrew exact historical restoration for these episodes.")]}]
        self.assertEqual("ready_for_owner_review", self.submit(a, {**amended, "runtime_restoration": "restored_confirmed"}))
        self.assertEqual("AWAITING_OWNER_REVIEW", a.finalize())

        b = self.controller("b")
        b.run_gate("unit")
        self.children["b"].reviewer.script = [{"decision": "ready_for_owner_review"}]
        self.children["b"].reviewer.during_run = lambda: time.sleep(
            ar.foreground_sprint_status(self.sprint_id)["continuation"]["remaining_seconds"] + .05)
        self.assertEqual("ready_for_owner_review", self.submit(b, self.consent_seen("b", self.data("b"))))
        self.assertEqual(0, ar.foreground_sprint_status(self.sprint_id)["continuation"]["remaining_seconds"])
        with self.assertRaisesRegex(ar.Stop, "shared work allowance"):
            b.require_sprint_time()
        self.assertEqual("AWAITING_OWNER_REVIEW", b.finalize())
