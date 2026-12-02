"""Elapsed-time qualification for an expired five-child sprint.

Run explicitly with `python -m unittest discover -s agent_review/qualification -p "test_sprint_continuation.py" -v`.
This exercises real wall-clock expiration in addition to the standard unit gate.
"""

import argparse
import contextlib
import io
import importlib.util
import json
import os
import shutil
import subprocess
import sys
import threading
import time
import unittest
import zipfile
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
        legacy_source = "8530cb73d7bd6f0831cec1ab876b3de2f1073f72"
        checkout = Path(__file__).resolve().parents[2]
        snapshot = subprocess.check_output(["git", "-C", str(checkout), "archive", "--format=zip",
                                            legacy_source, "agent_review"])
        with zipfile.ZipFile(io.BytesIO(snapshot)) as archive:
            for entry in archive.infolist():
                if not entry.is_dir() and not Path(entry.filename).name.startswith("test_"):
                    result = old / Path(entry.filename).relative_to("agent_review")
                    result.parent.mkdir(parents=True, exist_ok=True)
                    result.write_bytes(archive.read(entry))
        spec = importlib.util.spec_from_file_location("previous_reviewed_controller", old / "agent_review.py")
        self.legacy = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(self.legacy)
        self.legacy_source = legacy_source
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
        for name in "acbde":
            branch = f"codex/child-{name}"
            work = env.root / f"child-{name}"
            git(env.work, "worktree", "add", "-b", branch, str(work), "master")
            (work / f"{name}.txt").write_text(name, encoding="utf-8")
            if name == "a":
                ar.atomic_write_json(work / "docs/evidence/old-staging.json", {
                    "historicalSessions": [{"sessionId": "20261201T061336Z-fixture",
                        "hostChecks": {"transactionSucceeded": True}}],
                    "exactOriginalSharedCopyRestoration": "not-established", "verifiedOriginalHostRestoration": True,
                })
            if name == "c":
                ar.atomic_write_json(work / "docs/evidence/related.json", {"sessionId": "20261201T061601Z-related"})
            git(work, "add", ".")
            git(work, "commit", "-qm", f"Child {name}")
            git(work, "push", "origin", branch)
            contract = env.root / f"{name}.md"
            contract.write_text(f"Complete child {name.upper()}.", encoding="utf-8")
            contracts.append({"id": name, "branch": branch, "contract": contract.name,
                              "acceptance_ids": (["A1", "A10"] if name == "a" else [name.upper() + "1"])})
            if name == "b":
                contracts[-1]["after"] = "c"
            self.children[name] = argparse.Namespace(origin=env.origin, branch=branch, work=work)
        ar.atomic_write_json(contracts_path, {"parent": env.mission.name, "children": contracts})
        args = argparse.Namespace(id=self.sprint_id, project=env.args().project, repo=env.work,
                                  contracts=contracts_path, hours=1, prior_active_seconds=3480)
        self.original = self.legacy.create_foreground_sprint(args, old)
        caller = os.environ["CLAUDE_CODE_SESSION_ID"]
        for number, (name, child) in enumerate(self.children.items(), 7):
            child.gh = FakeGitHub(child)
            child.developer = FakeDeveloper(child)
            child.reviewer = FakeReviewer()
            child.number = number
            child.session = caller if name == "a" else f"fixture-session-{name}"
            os.environ["CLAUDE_CODE_SESSION_ID"] = child.session
            if name == "b":
                self.connect_dependency(child, self.children["c"])
            child.dir, state = self.legacy.enroll(env.args(plan="single", worktree=str(child.work), mission=None, pr=number,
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
                child.reviewer.script = [{"decision": "changes_required", "findings": [
                    {**finding("R1-F6"), "acceptance_ids": ["A1"]}]}]
                self.assertEqual("changes_required", self.submit(ctl, self.data(name)))
                pending = self.data(name, [{
                    "finding_id": "R1-F6", "disposition": "unresolved_blocker", "commits": [],
                    "evidence": "The retained historical staging evidence cannot establish exact restoration.",
                }])
                pending.update(status="needs_owner_decision", runtime_restoration="pending",
                               owner_decision_needed="Accept the historical restoration evidence gap for R1-F6/A1.")
                pending["evidence_refs"] = [
                    f"https://github.com/owner/repo/blob/{pending['candidate_commit']}/docs/evidence/old-staging.json"]
                with contextlib.redirect_stdout(io.StringIO()):
                    code = self.legacy.guarded(ctl, "review",
                        lambda: ctl.admit_report(pending, "historical restoration uncertainty"))
                self.assertEqual(self.legacy.EXIT_PAUSED, code)
                self.pending = pending
        os.environ["CLAUDE_CODE_SESSION_ID"] = caller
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
                          allowance_seconds=21600, prior_active_seconds=21510, prior_work_evidence={
                              "earliest_start": "2026-12-01T05:00:00Z", "latest_end": "2026-12-01T10:58:30Z",
                              "source": "fixture interval evidence", "source_sha256": "a" * 64},
                          historical_exception={"enrollment": self.children["a"].enrollment,
                              "report_sha256": ar.canonical_digest(self.pending), "finding": "R1-F6",
                              "criterion": "A1", "episodes": ["20261201T061336Z", "20261201T061601Z"],
                              "disposition": "not-established", "evidence": [
                                  self.episode("a", self.pending["candidate_commit"], "old-staging", "20261201T061336Z"),
                                  self.episode("c", self.controller("c", old).state["handoff"]["H"],
                                               "related", "20261201T061601Z")]})
        self.args = argparse.Namespace(id=self.sprint_id, terms=self.terms_path, authority=self.authority,
                                       authority_binding=self.authority_binding(self.terms))
        self.github = {child.enrollment: child.gh for child in self.children.values()}

    def connect_dependency(self, child, predecessor):
        handoff = self.controller("c", self.env.wf).state["handoff"]
        git(child.work, "merge", "--no-edit", handoff["H"])
        git(child.work, "push", "origin", child.branch)
        base_pr = child.gh.pr
        child.gh.pr = lambda number: (predecessor.gh.pr(number) if number == predecessor.number
                                      else {**base_pr(number), "baseRefName": predecessor.branch})
        base_comments, base_comment = child.gh.comments, child.gh.comment
        child.gh.comments = lambda number: (predecessor.gh.comments(number) if number == predecessor.number
                                             else base_comments(number))
        child.gh.comment = lambda comment_id: base_comment(comment_id) or predecessor.gh.comment(comment_id)

    def episode(self, name, source, stem, stamp):
        path = f"docs/evidence/{stem}.json"
        git_repo = ar.Git(self.children[name].work)
        return {"chunk": name, "path": path, "source": source, "sha256": git_repo.blob_sha256(source, path),
                "episodes": [stamp]}

    def authority_binding(self, terms):
        return ar.canonical_digest({"terms": terms, "owner_message": self.authority.read_text(encoding="utf-8")})

    def controller(self, name, workflow=None):
        child = self.children[name]
        implementation = self.legacy if workflow == self.env.wf else ar
        return implementation.Controller(child.dir, github=child.gh, reviewer=child.reviewer, developer=child.developer,
                             sleep=lambda _: None, workflow_root=workflow or self.installed)

    def data(self, name, dispositions=()):
        return {**report(self.children[name], "final", dispositions), "self_review": "Checked the entire child.",
                "criterion_evidence": {key: "Verified fixture result."
                    for key in (["A1", "A10"] if name == "a" else [name.upper() + "1"])}}

    def submit(self, ctl, data):
        self.assertIsNone(ctl.admit_report(data, "simulated foreground report"))
        return ctl.review_round()

    def admission(self, terms, *, derived_authority=False):
        ar.atomic_write_json(self.terms_path, terms)
        args = argparse.Namespace(**vars(self.args))
        if derived_authority:
            args.authority_binding = self.authority_binding(terms)
        return ar.continue_foreground_sprint(args, self.installed, lambda state: self.github[state["enrollment_id"]])

    def state_bytes(self):
        return {name: (child.dir / "state.json").read_bytes() for name, child in self.children.items()}

    def consent_seen(self, name, data):
        ctl = self.controller(name)
        task = ctl.effective_task()
        self.children[name].developer.show(json.dumps({"effective_task": task}))
        return {**data, "evidence_refs": data["evidence_refs"] + [task["amendments"]["report_citation"]]}

    def review(self, controller, data):
        path = self.env.root / "foreground-report.json"
        ar.atomic_write_json(path, data)
        with contextlib.redirect_stdout(io.StringIO()) as out:
            exit_code = ar.review_command(controller, path)
        return exit_code, json.loads(out.getvalue())

    def resume(self, controller, reason, **options):
        with contextlib.redirect_stdout(io.StringIO()):
            return ar.resume_command(controller, reason, **options)

    def stop(self, name, reason="cooperative fixture stop", acknowledge=False):
        child = self.children[name]
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(self.legacy.EXIT_OK, self.legacy.main(
                ["stop", "--enrollment", child.enrollment, "--reason", reason], root=self.env.wf))
            if acknowledge:
                ctl = self.controller(name, self.env.wf)
                self.assertEqual(self.legacy.EXIT_PAUSED, self.legacy.guarded(
                    ctl, "archive", lambda: self.fail("The acknowledged stop should prevent execution"), honor_stop=True))

    def assert_refusal(self, terms, error, before, *, derived=False):
        with self.assertRaisesRegex(ar.UsageError, error):
            self.admission(terms, derived_authority=derived)
        self.assertEqual(before, self.state_bytes())
        self.assertIsNone(ar.load_sprint_continuation(self.sprint_id, self.original["sprint_sha256"])[0])

    def test_existing_handoffs_shared_admission_refusals_recovery_and_review(self):
        self.assertEqual(self.original["workflow"], self.legacy.workflow_fingerprint(self.env.wf))
        self.assertNotEqual(self.new_fp, self.original["workflow"])
        remaining = ar.foreground_sprint_status(self.sprint_id)["remaining_seconds"]
        time.sleep(remaining + .05)
        self.assertEqual(0, ar.foreground_sprint_status(self.sprint_id)["remaining_seconds"])
        before = self.state_bytes()
        self.assert_refusal(self.terms, "b must be continued from its original foreground session", before)
        self.stop("a", acknowledge=True)
        self.stop("b", acknowledge=True)
        before = self.state_bytes()
        wrong_exception = {**self.terms["historical_exception"], "report_sha256": "f" * 64}
        wrong_episode = {**self.terms["historical_exception"], "episodes": ["20261201T061336Z"]}
        for delta, error, derived in (
            ({"sprint_id": "another-sprint"}, "original contract", False),
            ({"sprint_sha256": "f" * 64}, "original contract", False),
            ({"authority_sha256": "f" * 64}, "authority hash", False),
            ({"prior_active_seconds": 0}, "captured owner authority binding", False),
            ({"allowance_seconds": 21601}, "requested allowance", True),
            ({"to_workflow": self.original["workflow"]}, "immutable reviewed installation", False),
            ({"children": {**self.terms["children"], "d": self.children["d"].enrollment}}, "the two existing", True),
            ({"historical_exception": wrong_episode}, "episode identities", True),
            ({"historical_exception": wrong_exception}, "existing report", True),
            ({"historical_exception": None}, "restoration still pending", True),
        ):
            with self.subTest(delta=delta):
                self.assert_refusal({**self.terms, **delta}, error, before, derived=derived)

        # A prefix match alone cannot authorize A1. Naming the exact but wrong A10
        # also fails because the original finding identified only A1.
        owner_text = self.authority.read_text(encoding="utf-8")
        self.authority.write_text(owner_text.replace("R1-F6/A1", "R1-F6/A10"), encoding="utf-8")
        alternate = {**self.terms, "authority_sha256": ar.sha256_file(self.authority)}
        self.assert_refusal(alternate, "finding, criterion or episode", before, derived=True)
        alternate["historical_exception"] = {**self.terms["historical_exception"], "criterion": "A10"}
        self.assert_refusal(alternate, "existing report", before, derived=True)
        self.authority.write_text(owner_text, encoding="utf-8")
        wrong_evidence = [dict(item) for item in self.terms["historical_exception"]["evidence"]]
        wrong_evidence[0]["episodes"], wrong_evidence[1]["episodes"] = wrong_evidence[1]["episodes"], wrong_evidence[0]["episodes"]
        self.assert_refusal({**self.terms, "historical_exception": {**self.terms["historical_exception"],
            "evidence": wrong_evidence}}, "different or duplicate episodes", before, derived=True)
        a_state = self.children["a"].dir / "state.json"
        changed_state = ar.read_json(a_state)
        second_failure = {**self.pending, "validation": [{
            "command": "current runtime restoration", "required": True, "result": "fail",
            "duration": "fixture", "scope_and_limits": "Unexcepted current restoration.",
        }]}
        changed_state["last_report"] = changed_state["reports"][-1]["report"] = second_failure
        ar.atomic_write_json(a_state, changed_state)
        try:
            self.assert_refusal({**self.terms, "historical_exception": {**self.terms["historical_exception"],
                "report_sha256": ar.canonical_digest(second_failure)}}, "sole restoration blocker",
                self.state_bytes(), derived=True)
        finally:
            a_state.write_bytes(before["a"])

        c = self.children["c"]
        c.gh.pr_overrides["headRefOid"] = "0" * 40
        self.assert_refusal(self.terms, "frozen handoff", before)
        c.gh.pr_overrides.clear()
        b = self.controller("b", self.env.wf)
        with b.helper_lock("ordinary verify already holding this lease"):
            self.assert_refusal(self.terms, "locked by pid", before)

        runtime_lock = self.env.root / "runtime.lock"
        runtime_lock.touch()
        with self.assertRaisesRegex(ar.UsageError, "live runtime"):
            self.admission(self.terms)
        runtime_lock.unlink()
        # A peer starts after all per-child checks, in the final selected-PR check.
        last_gh = self.children["e"].gh
        original_view = last_gh.pr
        first_gh = self.children["a"].gh
        first_view = first_gh.pr
        sibling_checked = False
        final_checks = 0

        def record_last_sibling(number):
            nonlocal sibling_checked
            sibling_checked = True
            return original_view(number)

        def acquire_during_final_pr_check(number):
            nonlocal final_checks
            if sibling_checked:
                final_checks += 1
                if final_checks == 2:
                    runtime_lock.touch()
            return first_view(number)

        last_gh.pr = record_last_sibling
        first_gh.pr = acquire_during_final_pr_check
        self.assert_refusal(self.terms, "appeared before continuation commit", before)
        first_gh.pr = first_view
        last_gh.pr = original_view
        runtime_lock.unlink(missing_ok=True)

        a = self.controller("a", self.env.wf)
        prior_stop = ar.stop_snapshot(a.stop_path)
        stop_bytes = a.stop_path.read_bytes()
        stop_stat = a.stop_path.stat()
        a_work = self.children["a"].work
        a_head = a.git.head()
        git(a_work, "commit", "--allow-empty", "-qm", "late local head")
        late_head = a.git.head()
        git(a_work, "update-ref", "HEAD", a_head, late_head)
        for late, error in (("stop", "new stop"), ("head", "source moved")):
            def change_after_child_check(number):
                if late == "stop" and ar.stop_snapshot(a.stop_path) == prior_stop:
                    self.stop("a", "new operator stop")
                if late == "head" and a.git.head() == a_head:
                    git(a_work, "update-ref", "HEAD", late_head, a_head)
                return original_view(number)
            last_gh.pr = change_after_child_check
            self.assert_refusal(self.terms, error, before)
            if late == "stop":
                a.stop_path.write_bytes(stop_bytes)
                os.utime(a.stop_path, ns=(stop_stat.st_atime_ns, stop_stat.st_mtime_ns))
            else:
                git(a_work, "update-ref", "HEAD", a_head, late_head)
        last_gh.pr = original_view

        # A real filesystem obstruction interrupts the second child projection after
        # the first and the grant are committed. The stopped transaction is replayable.
        b = self.controller("b", self.env.wf)
        composed = ar.compose_developer_settings(b.cfg, self.installed, b.state["enrollment_id"], b.state["repo_root"])
        token = ar.sha256_text(json.dumps(composed, indent=2) + "\n")[:16]
        obstruction = b.dir / f"developer-settings-{token}.json"
        obstruction.mkdir()
        entered, release = threading.Event(), threading.Event()
        failures = []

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
        os.environ["CLAUDE_CODE_SESSION_ID"] = self.children["b"].session
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(self.legacy.EXIT_BLOCKED, self.legacy.resume_command(
                self.controller("b", self.env.wf), "ordinary recovery during interrupted continuation"))
        self.assertNotEqual(before["b"], self.state_bytes()["b"])
        obstruction.rmdir()
        b_work = self.children["b"].work
        b_head = git(b_work, "rev-parse", "HEAD")
        git(b_work, "commit", "--allow-empty", "-qm", "unapplied material change")
        b_moved = git(b_work, "rev-parse", "HEAD")
        try:
            with self.assertRaisesRegex(ar.UsageError, "heads differ"):
                self.admission(self.terms)
        finally:
            git(b_work, "update-ref", "HEAD", b_head, b_moved)
        final = self.admission(self.terms)["continuation"]
        self.assertEqual((first["sha256"], first["admitted_at"], first["deadline"]),
                         (final["sha256"], final["admitted_at"], final["deadline"]))
        self.assertEqual(90, int((ar.parse_iso(final["deadline"]) - ar.parse_iso(final["admitted_at"])).total_seconds()))
        self.assertGreaterEqual(final["elapsed_seconds"], 21510)
        applied = self.state_bytes()
        self.assertEqual(final["sha256"], self.admission(self.terms)["continuation"]["sha256"])
        self.assertEqual(applied, self.state_bytes())
        with self.assertRaisesRegex(ar.UsageError, "another continuation authority"):
            self.admission({**self.terms, "prior_active_seconds": 21511,
                "prior_work_evidence": {**self.terms["prior_work_evidence"], "latest_end": "2026-12-01T10:58:31Z"}},
                derived_authority=True)
        self.assertEqual(applied, self.state_bytes())
        for name in "cde":
            self.assertEqual(before[name], applied[name])
            frozen = self.controller(name, self.env.wf)
            self.assertIsNone(frozen.handoff_superseded())
            self.assertEqual(frozen.state["handoff"]["A"], git(self.children[name].work, "rev-parse", "HEAD"))
        self.assertEqual(self.original_bytes, ar.foreground_sprint_path(self.sprint_id).read_bytes())
        a = self.controller("a")
        self.assertIsNone(a.effective_stop_request())
        self.assertEqual(self.children["a"].session, a.state["foreground_session"])
        os.environ["CLAUDE_CODE_SESSION_ID"] = self.children["a"].session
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
        self.assertEqual(ar.EXIT_PAUSED, self.review(a, {**amended, "runtime_restoration": "pending",
            "summary": amended["summary"] + " A new current runtime restoration failure."})[0])
        self.assertEqual(ar.EXIT_OK, self.resume(a, "inspect the unexcepted current restoration"))
        neutral = {key: value for key, value in amended.items() if key != "historical_restoration_exception"}
        self.assertEqual(ar.EXIT_PAUSED, self.review(a, {**neutral, "status": "paused",
            "runtime_restoration": "not_applicable"})[0])
        self.assertEqual(ar.EXIT_OK, self.resume(a, "return from an unrelated pause"))
        before_calls = len(self.children["a"].reviewer.calls)
        with self.assertRaisesRegex(ar.UsageError, "current restoration is pending"):
            self.review(a, amended)
        self.assertEqual(before_calls, len(self.children["a"].reviewer.calls))
        self.assertEqual(ar.EXIT_PAUSED, self.review(a, {**amended, "status": "paused",
            "runtime_restoration": "restored_confirmed"})[0])
        self.assertEqual(ar.EXIT_OK, self.resume(a, "current restoration is explicitly confirmed"))
        self.children["a"].reviewer.script = [{"decision": "ready_for_owner_review",
            "assessments": [("R1-F6", "rebuttal_accepted", "OWNER AMENDMENT 1 withdrew exact historical restoration for these episodes.")]}]
        self.assertEqual("ready_for_owner_review", self.review(a, amended)[1]["result"])
        self.assertEqual("AWAITING_OWNER_REVIEW", a.finalize())

        b = self.controller("b")
        self.assertEqual(self.children["b"].session, b.state["foreground_session"])
        with self.assertRaisesRegex(ar.UsageError, "foreground"):
            b.verify_foreground_developer()
        os.environ["CLAUDE_CODE_SESSION_ID"] = self.children["b"].session
        ordinary = self.env.root / "ordinary-owner-amendment.md"
        ordinary.write_text("Owner directs the fixture's ordinary follow-up.", encoding="utf-8")
        self.assertEqual(ar.EXIT_OK, self.resume(b, "ordinary later amendment", amendment_file=ordinary))
        b.run_gate("unit")
        self.children["b"].reviewer.script = [{"decision": "ready_for_owner_review"}]
        self.children["b"].reviewer.during_run = lambda: time.sleep(
            ar.foreground_sprint_status(self.sprint_id)["continuation"]["remaining_seconds"] + .05)
        self.assertEqual("ready_for_owner_review", self.submit(b, self.consent_seen("b", self.data("b"))))
        self.assertTrue(any("Applied by the owner with `resume --amend-mission`" in comment["body"]
                            for comment in self.children["b"].gh.comments_list))
        self.assertEqual(0, ar.foreground_sprint_status(self.sprint_id)["continuation"]["remaining_seconds"])
        with self.assertRaisesRegex(ar.Stop, "shared work allowance"):
            b.require_sprint_time()
        self.assertEqual("AWAITING_OWNER_REVIEW", b.finalize())
        d = self.children["d"]
        d.gh.body = "Fixture removes the current status section."
        os.environ["CLAUDE_CODE_SESSION_ID"] = d.session
        with contextlib.redirect_stdout(io.StringIO()):
            self.legacy.resume_command(self.controller("d", self.env.wf), "legacy frozen sibling reopened")
        rows = ar.foreground_sprint_status(self.sprint_id)["children"]
        later = next(row["continuation"] for row in rows if row["id"] == "d")
        self.assertFalse(later["recorded_handoff_matches_admission"])
        self.assertEqual(final["admitted_at"], later["frozen_at"])
        print(json.dumps({"producing_source": self.legacy_source, "producing_workflow": self.original["workflow"],
                          "consuming_fixture_workflow": self.new_fp, "legacy_archive_blobs_preserved": True,
                          "historical_only_fresh_review": True, "recovered_grant": final["sha256"]}, sort_keys=True))
