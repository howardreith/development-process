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
import types
import time
import unittest
import zipfile
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from test_agent_review import Env, FakeDeveloper, FakeGitHub, FakeReviewer, ar, finding, fixed, git, report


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
        project = old / "projects/test.json"
        config = ar.read_json(project)
        config["runtime_lock_paths"].append(str(env.root / "runtime-z.lock"))
        ar.atomic_write_json(project, config)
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
                for stem, stamp in (("old-staging", "20261201T061336Z"), ("other-staging", "20261201T065533Z"),
                                    ("validation-staging", "20261201T070000Z"),
                                    ("owner-staging", "20261201T071500Z")):
                    ar.atomic_write_json(work / f"docs/evidence/{stem}.json", {
                        "historicalSessions": [{"sessionId": stamp + "-fixture",
                            "hostChecks": {"transactionSucceeded": True}}],
                        "exactOriginalSharedCopyRestoration": "not-established", "verifiedOriginalHostRestoration": True,
                    })
                ar.atomic_write_json(work / "docs/evidence/unrelated.json", {"unrelated": True})
                ar.atomic_write_json(work / "docs/evidence/restored-control.json", {
                    "exactOriginalSharedCopyRestoration": "restored-confirmed",
                    "verifiedOriginalHostRestoration": True,
                    "historicalSessions": [{"sessionId": "20261201T071105Z-separate"}],
                })
                ar.atomic_write_json(work / "docs/evidence/failed-host.json", {
                    "exactOriginalSharedCopyRestoration": "restored-confirmed",
                    "verifiedOriginalHostRestoration": False,
                })
            if name == "c":
                ar.atomic_write_json(work / "docs/evidence/related.json", {"sessionId": "20261201T061601Z-related"})
                ar.atomic_write_json(work / "docs/evidence/related-adverse.json", {"sessionId": "20261201T061601Z-related",
                                      "hostChecks": {"transactionSucceeded": False}})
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
                                  contracts=contracts_path, hours=1, prior_active_seconds=3420)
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
                legacy_amendment = env.root / "legacy-amendment.md"
                legacy_amendment.write_text("An ordinary amendment retained from before continuation.", encoding="utf-8")
                with contextlib.redirect_stdout(io.StringIO()):
                    self.assertEqual(self.legacy.EXIT_OK, self.legacy.resume_command(
                        ctl, "ordinary legacy amendment", amendment_file=legacy_amendment))
                old_task = ctl.effective_task()
                child.developer.show(json.dumps({"effective_task": old_task}))
                self.legacy_amendment_sha = old_task["amendments"]["sha256"]
                self.legacy_amendment_file = ctl.guidance_path(self.legacy_amendment_sha, "amendments")
                self.legacy_amendment_bytes = self.legacy_amendment_file.read_bytes()
                pending = self.data(name, [{
                    "finding_id": "R1-F6", "disposition": "unresolved_blocker", "commits": [],
                    "evidence": "The retained historical staging evidence cannot establish exact restoration.",
                }])
                pending.update(status="needs_owner_decision", runtime_restoration="pending",
                               owner_decision_needed="Accept the historical restoration evidence gap for R1-F6/A1. "
                               f"https://github.com/owner/repo/blob/{pending['candidate_commit']}/docs/evidence/owner-staging.json")
                pending["evidence_refs"] = [
                    *(f"https://github.com/owner/repo/blob/{pending['candidate_commit']}/docs/evidence/{stem}.json"
                      for stem in ("old-staging", "unrelated", "restored-control")),
                    old_task["amendments"]["report_citation"],
                ]
                pending["criterion_evidence"]["A1"] += (
                    f" See https://github.com/owner/repo/blob/{pending['candidate_commit']}/docs/evidence/other-staging.json#L1-L8.")
                pending["validation"] = [
                    dict(command=command, required=True, result=result, duration=result, scope_and_limits=scope)
                    for command, result, scope in [
                        ("Exact pre-session disposition", "fail",
                         "Historical staging for 20261201T065533Z remains not established. "
                         f"https://github.com/owner/repo/blob/{pending['candidate_commit']}/docs/evidence/validation-staging.json?plain=1#L1-L8"),
                        ("dotnet restore", "fail", "The package registry is unavailable."),
                        ("dotnet restore --locked-mode", "not_run", "Unfinished package dependency retry."),
                    ]
                ]
                self.assertEqual(self.legacy.EXIT_PAUSED, self.legacy_review(ctl, pending))
                self.pending = pending
            elif name == "b":
                older = self.data("b")
                older["runtime_restoration"] = "restored_confirmed"
                child.reviewer.script = [{"decision": "changes_required", "findings": [finding("R1-F1")]}]
                self.assertEqual("changes_required", self.submit(ctl, older))
                git(child.work, "commit", "--allow-empty", "-qm", "Second legacy B candidate")
                git(child.work, "push", "origin", "HEAD:refs/heads/" + child.branch)
                second = {**self.data("b", [fixed("R1-F1", ctl.git.head())]), "runtime_restoration": "restored_confirmed"}
                ctl.run_gate("unit")
                child.reviewer.script = [{"decision": "changes_required", "findings": [finding("R2-F1")],
                                          "assessments": [("R1-F1", "fix_verified")]}]
                self.assertEqual("changes_required", self.submit(ctl, second))
                initial = self.data("b")
                operations = [{**initial, "status": "paused", "runtime_restoration": "pending",
                               "summary": "Legacy current fixture restoration remains pending."},
                              {**initial, "status": "paused", "runtime_restoration": "pending",
                               "candidate_commit": None, "summary": "A different legacy operation has no candidate."}]
                operations.append(operations[0].copy())
                submissions = []
                for pending_operation in operations:
                    self.assertEqual(self.legacy.EXIT_PAUSED, self.legacy_review(ctl, pending_operation))
                    submissions.append(len(ctl.state["reports"]))
                    self.assertEqual(self.legacy.EXIT_OK, self.legacy_resume(ctl, "inspect recorded legacy operation"))
                self.assertEqual(self.legacy.EXIT_PAUSED, self.legacy_review(ctl, {
                    **initial, "status": "paused", "runtime_restoration": "not_applicable",
                    "summary": "Pause to inspect the two independently pending operations.",
                }))
                self.assertEqual(self.legacy.EXIT_OK, self.legacy_resume(ctl, "inspect legacy current restoration"))
                self.assertEqual(self.legacy.EXIT_PAUSED, self.legacy_review(ctl, {
                    **initial, "status": "paused", "runtime_restoration": "not_applicable",
                    "summary": "An unrelated legacy pause.",
                }))
                self.assertEqual(self.legacy.EXIT_OK, self.legacy_resume(ctl, "try an older legacy report"))
                with self.assertRaisesRegex(self.legacy.UsageError, "not the worktree HEAD"):
                    self.legacy_review(ctl, older)
                with contextlib.redirect_stdout(io.StringIO()):
                    # End the old operation through its normal report path once more.
                    self.assertEqual(self.legacy.EXIT_PAUSED, self.legacy_review(ctl, {
                        **initial, "status": "paused", "runtime_restoration": "not_applicable",
                        "summary": "An unrelated pause after a refused old confirmation.",
                    }))
                self.unconfirmed_b = ctl.state_path.read_bytes()
                self.assertEqual(self.legacy.EXIT_OK, self.legacy_resume(ctl, "verify legacy restoration"))
                for remaining, (pending_operation, submission) in enumerate(reversed(list(zip(operations, submissions))), 3):
                    token = ar.canonical_digest(pending_operation)
                    path = f"docs/evidence/restoration-{remaining}.json"
                    ar.atomic_write_json(child.work / path, {
                        "restorationOf": token, "pendingSource": pending_operation["candidate_commit"],
                        "outcome": "restored_confirmed",
                        **({"pendingSubmission": submission} if pending_operation["candidate_commit"] else {}),
                        "transactionId": f"legacy-guard-{submission}", "verifiedFiles": ["protected-fixture"],
                    })
                    git(child.work, "add", path)
                    git(child.work, "commit", "-qm", "Record the exact pending operation's restoration")
                    git(child.work, "push", "origin", "HEAD:refs/heads/" + child.branch)
                    ctl.run_gate("unit")
                    old_finding = f"R{remaining - 1}-F1"
                    confirmed = {**self.data("b", [fixed(old_finding, ctl.git.head())]),
                                 "runtime_restoration": "restored_confirmed", "evidence_refs": [
                                     f"Retained guard receipt https://github.com/owner/repo/blob/{ctl.git.head()}/{path}"]}
                    if remaining == 5:
                        confirmed["status"] = "paused"
                        self.assertEqual(self.legacy.EXIT_PAUSED, self.legacy_review(ctl, confirmed))
                        self.assertEqual(self.legacy.EXIT_OK, self.legacy_resume(ctl, "legacy paused confirmation settled"))
                        break
                    child.reviewer.script = [{"decision": "changes_required", "findings": [finding(f"R{remaining}-F1")],
                                              "assessments": [(old_finding, "fix_verified")]}]
                    self.assertEqual("changes_required", self.submit(ctl, confirmed))
                    if remaining == 4:
                        self.assertEqual(self.legacy.EXIT_PAUSED, self.legacy_review(ctl, {
                            **self.data("b"), "status": "paused",
                            "summary": "One separately pending legacy operation remains."}))
                        self.one_unconfirmed_b = ctl.state_path.read_bytes()
                        self.assertEqual(self.legacy.EXIT_OK, self.legacy_resume(ctl, "inspect the other legacy operation"))
                transaction = "same-legacy-transaction"
                path = "docs/evidence/legacy-pending-retry.json"
                ar.atomic_write_json(child.work / path, {"transactionId": transaction, "outcome": "pending"})
                git(child.work, "add", path)
                git(child.work, "commit", "-qm", "Pin the pending transaction evidence")
                git(child.work, "push", "origin", "HEAD:refs/heads/" + child.branch)
                repeated = {**self.data("b"), "status": "paused", "runtime_restoration": "pending",
                            "summary": "Retry of the same identified guard transaction.",
                            "evidence_refs": [f"https://github.com/owner/repo/blob/{ctl.git.head()}/{path}"]}
                for suffix in ("initial", "new progress"):
                    self.assertEqual(self.legacy.EXIT_PAUSED, self.legacy_review(ctl, {
                        **repeated, "summary": f"Retry of the same identified guard transaction, {suffix}."}))
                    self.assertEqual(self.legacy.EXIT_OK, self.legacy_resume(ctl, "inspect identified retry"))
                path = "docs/evidence/legacy-restore-retry.json"
                ar.atomic_write_json(child.work / path, {"transactionId": transaction, "outcome": "restored_confirmed",
                    "verifiedFiles": ["protected-fixture"], "hostChecks": {"transactionSucceeded": True}})
                git(child.work, "add", path)
                git(child.work, "commit", "-qm", "Settle the identified retry")
                git(child.work, "push", "origin", "HEAD:refs/heads/" + child.branch)
                self.assertEqual(self.legacy.EXIT_PAUSED, self.legacy_review(ctl, {
                    **self.data("b"), "status": "needs_owner_decision", "runtime_restoration": "restored_confirmed",
                    "owner_decision_needed": "Feature dependency selection is separate from the restored guard.",
                    "validation": [{"command": "dotnet restore", "required": True, "result": "fail",
                                    "duration": "fixture", "scope_and_limits": "The package registry is unavailable."}],
                    "evidence_refs": [f"https://github.com/owner/repo/blob/{ctl.git.head()}/{path}"]}))
                self.assertEqual(self.legacy.EXIT_OK, self.legacy_resume(ctl, "resume after identified retry restoration"))
                self.legacy_additional_history(child, ctl, operations[1])
                self.active_b = ctl.state_path.read_bytes()
                self.stop("b", acknowledge=True)
        os.environ["CLAUDE_CODE_SESSION_ID"] = caller
        self.original_bytes = ar.foreground_sprint_path(self.sprint_id).read_bytes()
        self.authority = env.root / "owner.md"
        self.authority.write_text("Owner accepts the historical R1-F6/A1 gap for 20261201T061336Z and "
                                  "20261201T061601Z, 20261201T065533Z, 20261201T070000Z, and 20261201T071500Z. Exactly 21600 seconds with a prior-work debit.", encoding="utf-8")
        self.terms_path = env.root / "terms.json"
        self.debit_receipt = env.root / "historical-work-interval.json"
        ar.atomic_write_json(self.debit_receipt, {"schema_version": "agent-review.prior-work-interval.v1",
            "earliest_start": "2026-12-01T05:00:00Z", "latest_end": "2026-12-01T10:57:00Z",
            "provenance": "Recorded bounds for the simulated owner handoff, fixed before intake."})
        self.terms = dict(schema_version=ar.SPRINT_CONTINUATION_SCHEMA, sprint_id=self.sprint_id,
                          sprint_sha256=self.original["sprint_sha256"], authority_sha256=ar.sha256_file(self.authority),
                          from_workflow=self.original["workflow"], to_workflow=self.new_fp,
                          reviewed_source=self.reviewed_source,
                          children={name: self.children[name].enrollment for name in "ab"},
                          allowance_seconds=21600, prior_active_seconds=21420, prior_work_evidence={
                              "earliest_start": "2026-12-01T05:00:00Z", "latest_end": "2026-12-01T10:57:00Z",
                              "source": self.debit_receipt.name, "source_sha256": ar.sha256_file(self.debit_receipt)},
                          historical_exception={"enrollment": self.children["a"].enrollment,
                              "report_sha256": ar.canonical_digest(self.pending), "finding": "R1-F6",
                              "criterion": "A1", "episodes": ["20261201T061336Z", "20261201T061601Z", "20261201T065533Z", "20261201T070000Z", "20261201T071500Z"],
                              "disposition": "not-established", "evidence": [
                                  self.episode("a", self.pending["candidate_commit"], "old-staging", "20261201T061336Z"),
                                  self.episode("a", self.pending["candidate_commit"], "other-staging", "20261201T065533Z"),
                                  self.episode("c", self.controller("c", old).state["handoff"]["H"],
                                               "related", "20261201T061601Z"),
                                  self.episode("a", self.pending["candidate_commit"], "validation-staging", "20261201T070000Z"),
                                  self.episode("a", self.pending["candidate_commit"], "owner-staging", "20261201T071500Z")],
                              "validation_scope": self.validation_scopes(self.pending)})
        self.args = argparse.Namespace(id=self.sprint_id, terms=self.terms_path, authority=self.authority,
                                       authority_binding=self.authority_binding(self.terms),
                                       prior_work_receipt=self.debit_receipt, acknowledge_stop=[])
        self.github = {child.enrollment: child.gh for child in self.children.values()}

    def legacy_additional_history(self, child, ctl, original_null):
        def pause(data):
            self.assertEqual(self.legacy.EXIT_PAUSED, self.legacy_review(ctl, data))
            snapshot = ctl.state_path.read_bytes()
            self.assertEqual(self.legacy.EXIT_OK, self.legacy_resume(ctl, "observe ongoing legacy fixture"))
            return snapshot

        def commit_receipts(items, message):
            for path, value in items:
                ar.atomic_write_json(child.work / path, value)
                git(child.work, "add", path)
            git(child.work, "commit", "-qm", message)
            git(child.work, "push", "origin", "HEAD:refs/heads/" + child.branch)
            return [f"https://github.com/owner/repo/blob/{ctl.git.head()}/{path}" for path, _ in items]

        def receipt(report, **extra):
            return {"restorationOf": ar.canonical_digest(report), "pendingSource": report["candidate_commit"],
                    "outcome": "restored_confirmed", **extra}

        def confirm(citations):
            return pause({**self.data("b"), "status": "paused", "runtime_restoration": "restored_confirmed",
                          "evidence_refs": citations})

        # The original null-candidate report is submitted again for different work.
        pause(original_null)
        git(child.work, "commit", "--allow-empty", "-qm", "Inherit but do not regenerate the old null receipt")
        git(child.work, "push", "origin", "HEAD:refs/heads/" + child.branch)
        inherited = f"https://github.com/owner/repo/blob/{ctl.git.head()}/docs/evidence/restoration-4.json"
        self.inherited_unconfirmed_b = confirm([inherited])
        confirm(commit_receipts([("docs/evidence/new-null-receipt.json",
                                  receipt(original_null, transactionId="new-null-operation"))], "Fresh null-candidate receipt"))

        # An explicit bad result is the first report about this particular work.
        failed_current = {**self.data("b"), "status": "paused", "runtime_restoration": "restored_confirmed",
                          "summary": "This report is the first record of the failed verification.",
                          "validation": [{"command": "Get-FileHash installed.dll", "required": True, "result": "fail",
                                          "duration": "fixture", "scope_and_limits": "Installed file digest mismatch."}]}
        self.first_failed_b = pause(failed_current)
        self.adverse_completion_b = confirm(commit_receipts([
            ("docs/evidence/adverse-receipt.json", receipt(failed_current, verifiedOriginalHostRestoration=False))],
            "Record an explicitly adverse legacy outcome"))
        confirm(commit_receipts([("docs/evidence/repaired-receipt.json",
                                  receipt(failed_current, verifiedOriginalHostRestoration=True))], "Record genuine completion"))

        operations = [{**self.data("b"), "status": "paused", "runtime_restoration": "pending",
                       "summary": f"Pending independent transaction {name}."} for name in ("one", "two")]
        for operation in operations:
            pause(operation)
        confirm(commit_receipts([(f"docs/evidence/paired-completion-{i}.json", receipt(operation))
                                 for i, operation in enumerate(operations)], "Record two independent completions"))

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

    def admission(self, terms, *, derived_authority=False, acknowledgments=()):
        ar.atomic_write_json(self.terms_path, terms)
        args = argparse.Namespace(**vars(self.args))
        args.acknowledge_stop = list(acknowledgments)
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

    def validation_scopes(self, report):
        first, *rest = report["validation"]
        historical_link = report["criterion_evidence"]["A1"].split()[-1].rstrip(".")
        return {ar.canonical_digest(check): {"scope": scope, "support": check["scope_and_limits"],
                                            "gap_citation": link}
                for check, scope, link in [(first, "historical_restoration", historical_link),
                                            *((check, "other", None) for check in rest)]}

    def confirmation(self, ctl, report, operation=None):
        pending = ctl.status()["pending_restorations"]
        operation = operation or next(iter(pending))
        return {**report, "status": "paused", "runtime_restoration": "restored_confirmed",
                "restoration_operation": operation, "confirms_restoration_report": pending[operation],
                "summary": "Confirmed the exact pending operation."}

    def review(self, controller, data):
        path = self.env.root / "foreground-report.json"
        ar.atomic_write_json(path, data)
        with contextlib.redirect_stdout(io.StringIO()) as out:
            exit_code = ar.review_command(controller, path)
        return exit_code, json.loads(out.getvalue())

    def resume(self, controller, reason, **options):
        with contextlib.redirect_stdout(io.StringIO()):
            return ar.resume_command(controller, reason, **options)

    def legacy_resume(self, controller, reason):
        with contextlib.redirect_stdout(io.StringIO()):
            return self.legacy.resume_command(controller, reason)

    def legacy_review(self, controller, data):
        path = self.env.root / "legacy-foreground-report.json"
        ar.atomic_write_json(path, data)
        with contextlib.redirect_stdout(io.StringIO()):
            return self.legacy.review_command(controller, path)

    def stop(self, name, reason="cooperative fixture stop", acknowledge=False):
        child = self.children[name]
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(self.legacy.EXIT_OK, self.legacy.main(
                ["stop", "--enrollment", child.enrollment, "--reason", reason], root=self.env.wf))
            if acknowledge:
                ctl = self.controller(name, self.env.wf)
                self.assertEqual(self.legacy.EXIT_PAUSED, self.legacy.review_command(ctl, self.env.root / "unused.json"))

    def assert_refusal(self, terms, error, before, *, derived=False):
        with self.assertRaisesRegex(ar.UsageError, error):
            self.admission(terms, derived_authority=derived)
        self.assertEqual(before, self.state_bytes())
        self.assertIsNone(ar.load_sprint_continuation(self.sprint_id, self.original["sprint_sha256"])[0])

    @contextlib.contextmanager
    def after_flush(self, path, action):
        stage = path.with_name(path.name + f".{os.getpid()}.tmp")
        actual = os.fsync
        observed = []

        def flush(fd):
            actual(fd)
            if stage.exists() and os.path.samestat(os.fstat(fd), stage.stat()):
                action()
                observed.append(True)

        with mock.patch.object(ar.os, "fsync", flush):
            yield
        self.assertEqual([True], observed)

    @contextlib.contextmanager
    def peer_arrives_during_runtime_scan(self):
        first, second = self.env.root / "runtime.lock", self.env.root / "runtime-z.lock"
        armed = False
        acquired = False
        real_hold = ar.Git.hold_head
        real_exists = Path.exists

        @contextlib.contextmanager
        def after_source_lock(repo, commit, branch):
            nonlocal armed
            with real_hold(repo, commit, branch):
                if branch == self.children["b"].branch:
                    armed = True
                yield

        def exists(path):
            nonlocal acquired
            observed = real_exists(path)
            if armed and not acquired and ar.same_path(path, second):
                with first.open("xb") as handle:
                    handle.write(b"peer active")
                acquired = True
            return observed

        try:
            with (mock.patch.object(ar.Git, "hold_head", after_source_lock),
                  mock.patch.object(Path, "exists", exists)):
                yield
            self.assertTrue(acquired)
            self.assertEqual(b"peer active", first.read_bytes())
        finally:
            if acquired:
                first.unlink()

    def test_existing_handoffs_shared_admission_refusals_recovery_and_review(self):
        self.assertEqual(self.original["workflow"], self.legacy.workflow_fingerprint(self.env.wf))
        self.assertNotEqual(self.new_fp, self.original["workflow"])
        remaining = ar.foreground_sprint_status(self.sprint_id)["remaining_seconds"]
        time.sleep(remaining + .05)
        self.assertEqual(0, ar.foreground_sprint_status(self.sprint_id)["remaining_seconds"])
        before = self.state_bytes()
        old_b = self.controller("b", self.env.wf)
        stop_bytes, stop_stat = old_b.stop_path.read_bytes(), old_b.stop_path.stat()
        old_b.stop_path.unlink()
        try:
            for snapshot, problem in ((self.active_b, "original foreground session"),
                                      (self.unconfirmed_b, "unconfirmed current restoration"),
                                      (self.one_unconfirmed_b, "unconfirmed current restoration"),
                                      (self.inherited_unconfirmed_b, "unconfirmed current restoration"),
                                      (self.first_failed_b, "unconfirmed current restoration"),
                                      (self.adverse_completion_b, "unconfirmed current restoration")):
                old_b.state_path.write_bytes(snapshot)
                self.assert_refusal(self.terms, problem, self.state_bytes())
        finally:
            old_b.state_path.write_bytes(before["b"])
            old_b.stop_path.write_bytes(stop_bytes)
            os.utime(old_b.stop_path, ns=(stop_stat.st_atime_ns, stop_stat.st_mtime_ns))
        self.assertFalse(self.controller("a", self.env.wf).stop_path.exists())
        self.assert_refusal({**self.terms, "prior_active_seconds": 21421,
            "prior_work_evidence": {**self.terms["prior_work_evidence"], "latest_end": "2026-12-01T10:57:01Z"}},
            "prior-work receipt hash or conservative interval differs", before, derived=True)
        original_receipt = self.debit_receipt.read_bytes()
        try:
            future_end = ar.dt.datetime.now(ar.dt.timezone.utc) + ar.dt.timedelta(minutes=5)
            future_start = future_end - ar.dt.timedelta(seconds=self.terms["prior_active_seconds"])
            interval = {"earliest_start": future_start.isoformat(), "latest_end": future_end.isoformat()}
            ar.atomic_write_json(self.debit_receipt, {**json.loads(original_receipt), **interval})
            self.assert_refusal({**self.terms, "prior_work_evidence": {
                **self.terms["prior_work_evidence"], **interval, "source_sha256": ar.sha256_file(self.debit_receipt)}},
                "ends after actual admission", before, derived=True)
        finally:
            self.debit_receipt.write_bytes(original_receipt)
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
            ({"historical_exception": None}, "unconfirmed current restoration", True),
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
        exception = self.terms["historical_exception"]
        for stamp, index in (("20261201T070000Z", 3), ("20261201T071500Z", 4)):
            try:
                self.authority.write_text(owner_text.replace(stamp, ""), encoding="utf-8")
                omitted = {**exception, "episodes": [episode for episode in exception["episodes"] if episode != stamp],
                           "evidence": [item for i, item in enumerate(exception["evidence"]) if i != index]}
                self.assert_refusal({**self.terms, "authority_sha256": ar.sha256_file(self.authority),
                                     "historical_exception": omitted},
                                    "every report-cited staging reconciliation", before, derived=True)
            finally:
                self.authority.write_text(owner_text, encoding="utf-8")
        wrong_evidence = [dict(item) for item in self.terms["historical_exception"]["evidence"]]
        wrong_evidence[0]["episodes"], wrong_evidence[1]["episodes"] = wrong_evidence[1]["episodes"], wrong_evidence[0]["episodes"]
        self.assert_refusal({**self.terms, "historical_exception": {**self.terms["historical_exception"],
            "evidence": wrong_evidence}}, "different or duplicate episodes", before, derived=True)
        a_state = self.children["a"].dir / "state.json"
        previous = types.ModuleType("round4_validation")
        previous.__file__ = ar.__file__
        round4 = git(Path(ar.__file__).resolve().parent, "show",
                     "3842c14c3fccc81433d955730e13736dd6383851:agent_review/agent_review.py")
        exec(compile(round4, ar.__file__, "exec"), previous.__dict__)
        for result in ("not_run", "fail"):
            feature = dict(command="focused feature test", required=True, result="pass",
                           duration="fixture", scope_and_limits="The product feature assertions passed.")
            runtime = dict(command="current runtime restoration", required=True, result=result,
                           duration="fixture", scope_and_limits="Unexcepted current restoration.")
            candidate = {**self.pending, "validation": [feature, runtime]}
            changed_state = ar.read_json(a_state)
            changed_state["last_report"] = changed_state["reports"][-1]["report"] = candidate
            ar.atomic_write_json(a_state, changed_state)
            correct = {ar.canonical_digest(check): dict(scope=scope, support=check["scope_and_limits"], gap_citation=None)
                       for check, scope in ((feature, "other"), (runtime, "current_restoration"))}
            feature_key, runtime_key = map(ar.canonical_digest, (feature, runtime))
            swapped = {feature_key: correct[runtime_key], runtime_key: correct[feature_key]}
            reassigned = {key: {**correct[key], "scope": swapped[key]["scope"]} for key in correct}
            old_swapped = [{"scope": swapped[key]["scope"], "reason": swapped[key]["support"]}
                           for key in (feature_key, runtime_key)]
            self.assertIsNone(previous.continuation_validation_scope(old_swapped, candidate))
            try:
                for assessments, error in ((correct, "current restoration validation is outstanding"),
                                           (swapped, "conflicting prior validation"),
                                           (reassigned, "conflicting or unresolved restoration validation")):
                    self.assert_refusal({**self.terms, "historical_exception": {**exception,
                        "report_sha256": ar.canonical_digest(candidate), "validation_scope": assessments}},
                        error, self.state_bytes(), derived=True)
            finally:
                a_state.write_bytes(before["a"])

        adverse_cases = [
            ({**self.pending, "validation": [{**self.pending["validation"][0], "scope_and_limits":
                "Restoration of the current shared copy failed after historical staging. " + self.pending["evidence_refs"][0]},
                *self.pending["validation"][1:]]}, "lacks support for the authorized staging gap"),
            ({**self.pending, "evidence_refs": [
                *self.pending["evidence_refs"],
                f"https://github.com/owner/repo/blob/{self.pending['candidate_commit']}/docs/evidence/failed-host.json?plain=1"]},
             "adverse protected-host restoration"),
            ({**self.pending, "validation": [{**self.pending["validation"][0], "scope_and_limits":
                "Restoration of the live shared copy failed again today. Historical staging receipt "
                + self.pending["evidence_refs"][0]}, *self.pending["validation"][1:]]},
             "lacks support for the authorized staging gap"),
        ]
        review5 = types.ModuleType("round5_validation")
        review5.__file__ = ar.__file__
        prior_source = git(Path(ar.__file__).resolve().parent, "show",
                           "e2927eb208476e69f1a0d39456f6989bd1f5bb67:agent_review/agent_review.py")
        exec(compile(prior_source, ar.__file__, "exec"), review5.__dict__)
        reversed_current, _ = adverse_cases[0]
        # Isolate the false acceptance from the old, separately overbroad dependency classifier.
        reversed_current = {**reversed_current, "validation": reversed_current["validation"][:1]}
        self.assertIsNone(review5.continuation_validation_scope(
            {key: {**value, "gap_citation": self.pending["evidence_refs"][0]}
             for key, value in self.validation_scopes(reversed_current).items()},
            reversed_current, self.controller("a", self.env.wf),
            {(self.pending["candidate_commit"], "docs/evidence/old-staging.json")}))
        for candidate, error in adverse_cases:
            changed_state = ar.read_json(a_state)
            changed_state["last_report"] = changed_state["reports"][-1]["report"] = candidate
            ar.atomic_write_json(a_state, changed_state)
            try:
                self.assert_refusal({**self.terms, "historical_exception": {**exception,
                    "report_sha256": ar.canonical_digest(candidate), "validation_scope": self.validation_scopes(candidate)}},
                    error, self.state_bytes(), derived=True)
            finally:
                a_state.write_bytes(before["a"])

        adverse_sibling = self.episode("c", exception["evidence"][2]["source"],
                                       "related-adverse", "20261201T061601Z")
        self.assert_refusal({**self.terms, "historical_exception": {**exception,
            "evidence": [*exception["evidence"][:2], adverse_sibling, *exception["evidence"][3:]]}},
            "selected episode records an adverse", before, derived=True)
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
        a = self.controller("a", self.env.wf)
        a_work = self.children["a"].work
        a_head = a.git.head()
        path = "docs/evidence/old-staging.json"
        published_blob = ar.read_json(a_work / path)
        for identity in (None, "20261201T061336Z-duplicate"):
            extra = {"hostChecks": {"transactionSucceeded": True}}
            if identity is not None:
                extra["sessionId"] = identity
            ar.atomic_write_json(a_work / path, {
                **published_blob, "historicalSessions": [*published_blob["historicalSessions"], extra]})
            git(a_work, "add", path)
            git(a_work, "commit", "-qm", "Mutate published historical episode identities")
            changed_head = a.git.head()
            git(a_work, "push", "origin", "HEAD:refs/heads/" + self.children["a"].branch)
            modified_report = {**self.pending, "candidate_commit": changed_head, "evidence_refs": [
                ref.replace(a_head, changed_head) for ref in self.pending["evidence_refs"]]}
            modified_report["owner_decision_needed"] = self.pending["owner_decision_needed"].replace(a_head, changed_head)
            modified_report["validation"] = [{**row, "scope_and_limits": row["scope_and_limits"].replace(a_head, changed_head)}
                                             for row in self.pending["validation"]]
            modified_report["criterion_evidence"] = {
                key: value.replace(a_head, changed_head) for key, value in self.pending["criterion_evidence"].items()}
            modified_state = ar.read_json(a_state)
            modified_state["last_report"] = modified_state["reports"][-1]["report"] = modified_report
            ar.atomic_write_json(a_state, modified_state)
            exception = self.terms["historical_exception"]
            altered = {**self.terms, "historical_exception": {**exception,
                "report_sha256": ar.canonical_digest(modified_report),
                "validation_scope": self.validation_scopes(modified_report), "evidence": [
                    self.episode("a", changed_head, "old-staging", "20261201T061336Z"),
                    self.episode("a", changed_head, "other-staging", "20261201T065533Z"), exception["evidence"][2],
                    self.episode("a", changed_head, "validation-staging", "20261201T070000Z"),
                    self.episode("a", changed_head, "owner-staging", "20261201T071500Z")]}}
            try:
                self.assert_refusal(altered, "session identity is missing or ambiguous", self.state_bytes(), derived=True)
            finally:
                a_state.write_bytes(before["a"])
                git(a_work, "update-ref", "HEAD", a_head, changed_head)
                git(a_work, "checkout", a_head, "--", path)
                git(self.env.origin, "update-ref", "refs/heads/" + self.children["a"].branch, a_head, changed_head)

        # The draft still names the same source after target movement. An unchanged
        # merge base is allowed, but incorporating this child into the target is not.
        original_target = git(self.env.origin, "rev-parse", "refs/heads/master")
        tree = git(a_work, "rev-parse", f"{original_target}^{{tree}}")
        advanced_target = git(a_work, "commit-tree", tree, "-p", original_target, "-m", "Unrelated target advance")
        absorbed_target = git(a_work, "commit-tree", tree, "-p", advanced_target, "-p", a_head, "-m", "Different comparison base")
        git(a_work, "push", "origin", f"{absorbed_target}:refs/heads/master")
        self.assert_refusal(self.terms, "independent comparison base moved", before)
        git(self.env.origin, "update-ref", "refs/heads/master", advanced_target, absorbed_target)

        # Read the actual local Git head before injecting a peer at the last Git
        # boundary. PR observations only tell the fixture when that boundary starts.
        last_gh = self.children["e"].gh
        first_gh = self.children["a"].gh
        second_gh = self.children["b"].gh
        last_view, first_view, second_view = last_gh.pr, first_gh.pr, second_gh.pr
        actual_head = ar.Git.head
        b_work = self.children["b"].work
        for event, problem in (("lock", "appeared before continuation commit"),
                               ("stop", "new stop before continuation commit")):
            final_check_started = False
            last_sibling_seen = False

            def record_last_sibling(number):
                nonlocal last_sibling_seen
                last_sibling_seen = True
                return last_view(number)

            def mark_final_check(number):
                nonlocal final_check_started
                result = second_view(number)
                if last_sibling_seen and number == self.children["b"].number:
                    final_check_started = True
                return result

            def observe_real_head(repo):
                result = actual_head(repo)
                if final_check_started and ar.same_path(repo.root, b_work):
                    if event == "lock":
                        runtime_lock.touch()
                    elif not a.stop_path.exists():
                        self.stop("a", "new peer stop after the final Git read")
                return result

            last_gh.pr, second_gh.pr = record_last_sibling, mark_final_check
            try:
                with mock.patch.object(ar.Git, "head", observe_real_head):
                    self.assert_refusal(self.terms, problem, before)
            finally:
                last_gh.pr, second_gh.pr = last_view, second_view
                runtime_lock.unlink(missing_ok=True)
                a.stop_path.unlink(missing_ok=True)

        with self.peer_arrives_during_runtime_scan():
            self.assert_refusal(self.terms, "runtime transaction lock appeared", before)
        peer = ar.Git(self.children["b"].work)
        with peer.hold_head(peer.head(), self.children["b"].branch):
            with mock.patch.object(ar, "REF_PREPARE_TIMEOUT", .35):
                self.assert_refusal(self.terms, "source lock preparation timed out", before)
        # The failed preparation releases A's transaction.
        first_ref = ar.Git(self.children["a"].work)
        with first_ref.hold_head(a_head, self.children["a"].branch):
            self.assertEqual(a_head, first_ref.head())

        grant_path = ar.foreground_sprint_path(self.sprint_id).with_suffix(".continuation.json")
        head_tree = git(a_work, "rev-parse", "HEAD^{tree}")
        a_moved = git(a_work, "commit-tree", head_tree, "-p", a_head, "-m", "Move source during peer's check")
        grant_flushed = False
        moved = False

        def mark_flushed():
            nonlocal grant_flushed
            grant_flushed = True

        def move_first_during_second(repo):
            nonlocal moved
            result = actual_head(repo)
            if grant_flushed and not moved and ar.same_path(repo.root, b_work):
                attempted = subprocess.run(["git", "-C", str(a_work), "update-ref", "HEAD", a_moved, a_head],
                                           capture_output=True, text=True, check=False)
                self.assertIn("lock", attempted.stderr.lower())
                self.assertNotEqual(0, attempted.returncode)
                moved = True
                raise ar.UsageError("source moved attempt refused while durable grant held both refs")
            return result

        try:
            with (self.after_flush(grant_path, mark_flushed),
                  mock.patch.object(ar.Git, "head", move_first_during_second)):
                self.assert_refusal(self.terms, "source moved", before)
            self.assertTrue(moved)
        finally:
            self.assertEqual(a_head, a.git.head())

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

        written_under_lock = []
        replace_file = os.replace

        def check_ref_lock_at_replacement(source, destination):
            if destination == grant_path:
                attempted = subprocess.run(["git", "-C", str(a_work), "update-ref", "HEAD", a_moved, a_head],
                                           capture_output=True, text=True, check=False)
                self.assertNotEqual(0, attempted.returncode)
                self.assertIn("lock", attempted.stderr.lower())
                self.assertEqual(a_head, git(a_work, "rev-parse", "HEAD"))
                written_under_lock.append(True)
            replace_file(source, destination)

        last_prepared = None
        real_hold = ar.Git.hold_head

        @contextlib.contextmanager
        def delay_last_preparation(repo, commit, branch):
            nonlocal last_prepared
            with real_hold(repo, commit, branch):
                if branch == self.children["b"].branch and last_prepared is None:
                    time.sleep(1.1)
                    last_prepared = ar.dt.datetime.now(ar.dt.timezone.utc)
                yield

        def admit_first():
            try:
                with (mock.patch.object(ar.os, "replace", check_ref_lock_at_replacement),
                      mock.patch.object(ar.Git, "hold_head", delay_last_preparation)):
                    self.admission(self.terms)
            except Exception as exc:
                failures.append(exc)

        final_remote_finished = None
        last_sibling_seen = False

        def note_late_sibling(number):
            nonlocal last_sibling_seen
            last_sibling_seen = True
            return last_view(number)

        def delay_final_remote(number):
            nonlocal final_remote_finished
            result = second_view(number)
            if last_sibling_seen and number == self.children["b"].number and final_remote_finished is None:
                time.sleep(1.1)
                final_remote_finished = ar.dt.datetime.now(ar.dt.timezone.utc)
            return result

        first_gh.pr, last_gh.pr, second_gh.pr = hold_admission, note_late_sibling, delay_final_remote
        worker = threading.Thread(target=admit_first)
        worker.start()
        try:
            self.assertTrue(entered.wait(15))
            with self.assertRaisesRegex(ar.UsageError, "locked by pid"):
                ar.continue_foreground_sprint(self.args, self.installed, lambda state: self.github[state["enrollment_id"]])
        finally:
            release.set()
            worker.join(30)
            first_gh.pr, last_gh.pr, second_gh.pr = first_view, last_view, second_view
        self.assertFalse(worker.is_alive())
        self.assertEqual([True], written_under_lock)
        self.assertEqual(1, len(failures))
        self.assertIsInstance(failures[0], ar.UsageError)
        self.assertEqual(before["b"], self.state_bytes()["b"])
        first = ar.foreground_sprint_status(self.sprint_id)["continuation"]
        self.assertIsNotNone(final_remote_finished)
        self.assertGreaterEqual(ar.parse_iso(first["admitted_at"]), final_remote_finished)
        self.assertIsNotNone(last_prepared)
        self.assertGreaterEqual(ar.parse_iso(first["admitted_at"]), last_prepared)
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
        a = self.controller("a")
        os.environ["CLAUDE_CODE_SESSION_ID"] = self.children["a"].session
        self.assertEqual(self.pending, a.state["last_report"])
        unseen = {**self.data("a"), "runtime_restoration": "historical_exception",
                  "evidence_refs": ["The proposed report has new evidence but no amendment citation."],
                  "historical_restoration_exception": first["historical_restoration_exception_sha256"]}
        self.assertIn("not been verifiably displayed", a.admit_report(unseen, "undisplayed amendment"))
        pending_a = self.consent_seen("a", {**self.data("a"), "status": "paused", "runtime_restoration": "pending", "restoration_operation": "replay-a"})
        self.assertEqual(ar.EXIT_PAUSED, self.review(a, pending_a)[0])
        self.assertEqual(ar.EXIT_OK, self.resume(a, "inspect the separately pending workspace"))
        pending_b = {**pending_a, "restoration_operation": "replay-b",
                     "summary": "A different protected fixture is pending."}
        self.assertEqual(ar.EXIT_PAUSED, self.review(a, pending_b)[0])
        self.assertEqual(ar.EXIT_OK, self.resume(a, "confirm the second protected fixture"))
        self.assertEqual(ar.EXIT_PAUSED, self.review(a, self.confirmation(a, pending_b, "replay-b"))[0])
        self.assertEqual({"replay-a"}, set(a.status()["pending_restorations"]))
        self.assertEqual(ar.EXIT_OK, self.resume(a, "attempt a ready claim before completing the first fixture"))
        calls = len(self.children["a"].reviewer.calls)
        with self.assertRaisesRegex(ar.UsageError, "current restoration is pending"):
            self.review(a, unseen)
        original_pending = a.status()["pending_restorations"]
        ready_claim = self.consent_seen("a", {
            **self.data("a", [{"finding_id": "R1-F6", "disposition": "rebutted", "commits": [],
                               "evidence": "OWNER AMENDMENT 2 accepts the exact historical staging gap."}]),
            "runtime_restoration": "restored_confirmed",
            "historical_restoration_exception": first["historical_restoration_exception_sha256"],
        })
        a.run_gate("unit")
        mistaken = {**ready_claim, "restoration_operation": "unknown"}
        with self.assertRaisesRegex(ar.UsageError, "must name the current pending report and live source"):
            self.review(a, mistaken)
        self.assertEqual("develop", a.state["phase"])
        self.assertEqual(original_pending, a.status()["pending_restorations"])
        self.assertEqual(calls, len(self.children["a"].reviewer.calls))
        waiting_b = old_b.state_path.read_bytes()
        with self.assertRaisesRegex(ar.UsageError, "current pending restoration on the admitted grant"):
            self.admission(self.terms)
        self.assertEqual(waiting_b, old_b.state_path.read_bytes())
        self.assertEqual(first["sha256"], ar.foreground_sprint_status(self.sprint_id)["continuation"]["sha256"])
        confirmed_a = self.confirmation(a, pending_a)
        failed_a = {**confirmed_a, "validation": [*confirmed_a["validation"], {
            "command": "Get-FileHash installed.dll", "required": True, "result": "fail",
            "duration": "fixture", "scope_and_limits": "The installed DLL for replay-a still differs from its saved SHA-256.",
        }]}
        with self.assertRaisesRegex(ar.UsageError, "current restoration verification is not passing"):
            self.review(a, failed_a)
        self.assertEqual(original_pending, a.status()["pending_restorations"])
        self.assertEqual(ar.EXIT_PAUSED, self.review(a, confirmed_a)[0])
        self.assertEqual(ar.EXIT_OK, self.resume(a, "restored current workspace"))

        self.stop("b", "new operator stop during interrupted continuation")
        with self.assertRaisesRegex(ar.UsageError, "idle unfinished foreground develop boundary"):
            self.admission(self.terms)
        old_b = self.controller("b", self.env.wf)
        stop_identity = ar.canonical_digest(ar.stop_snapshot(old_b.stop_path))
        stopped_b = ar.Controller(old_b.dir, github=self.children["b"].gh, developer=self.children["b"].developer,
                                  workflow_root=self.env.wf)
        self.assertEqual(stop_identity, stopped_b.status()["stop_request_sha256"])
        original_fsync = os.fsync
        last_state_stage = old_b.state_path.with_name(old_b.state_path.name + f".{os.getpid()}.tmp")
        injected = False

        def lock_during_durable_child_write(fd):
            nonlocal injected
            original_fsync(fd)
            if last_state_stage.exists() and os.path.samestat(os.fstat(fd), last_state_stage.stat()):
                runtime_lock.touch()
                injected = True

        try:
            with mock.patch.object(ar.os, "fsync", lock_during_durable_child_write):
                with self.assertRaisesRegex(ar.UsageError, "appeared before continuation commit"):
                    self.admission(self.terms, acknowledgments=[f"b={stop_identity}"])
            self.assertTrue(injected)
            self.assertEqual(waiting_b, old_b.state_path.read_bytes())
            self.assertEqual(first["sha256"], ar.foreground_sprint_status(self.sprint_id)["continuation"]["sha256"])
        finally:
            runtime_lock.unlink(missing_ok=True)
        try:
            with self.after_flush(old_b.state_path, lambda: git(b_work, "update-ref", "HEAD", b_moved, b_head)):
                with self.assertRaisesRegex(ar.UsageError, "source moved"):
                    self.admission(self.terms, acknowledgments=[f"b={stop_identity}"])
            self.assertEqual(waiting_b, old_b.state_path.read_bytes())
            retained = ar.foreground_sprint_status(self.sprint_id)["continuation"]
            self.assertEqual((first["sha256"], first["deadline"]), (retained["sha256"], retained["deadline"]))
        finally:
            git(b_work, "update-ref", "HEAD", b_head, b_moved)
        git(b_work, "branch", "codex/fixture-shadow", b_head)
        try:
            with self.after_flush(old_b.state_path, lambda: git(b_work, "symbolic-ref", "HEAD", "refs/heads/codex/fixture-shadow")):
                with self.assertRaisesRegex(ar.UsageError, "worktree branch moved"):
                    self.admission(self.terms, acknowledgments=[f"b={stop_identity}"])
            self.assertEqual(waiting_b, old_b.state_path.read_bytes())
            self.assertEqual(first["sha256"], ar.foreground_sprint_status(self.sprint_id)["continuation"]["sha256"])
        finally:
            git(b_work, "symbolic-ref", "HEAD", f"refs/heads/{self.children['b'].branch}")
        with self.peer_arrives_during_runtime_scan():
            with self.assertRaisesRegex(ar.UsageError, "runtime transaction lock appeared"):
                self.admission(self.terms, acknowledgments=[f"b={stop_identity}"])
        self.assertEqual(waiting_b, old_b.state_path.read_bytes())
        final = self.admission(self.terms, acknowledgments=[f"b={stop_identity}"])["continuation"]
        self.assertTrue(old_b.stop_path.exists())
        self.assertEqual((first["sha256"], first["admitted_at"], first["deadline"]),
                         (final["sha256"], final["admitted_at"], final["deadline"]))
        self.assertEqual(180, int((ar.parse_iso(final["deadline"]) - ar.parse_iso(final["admitted_at"])).total_seconds()))
        self.assertGreaterEqual(final["elapsed_seconds"], 21420)
        applied = self.state_bytes()
        self.assertEqual(final["sha256"], self.admission(self.terms)["continuation"]["sha256"])
        self.assertEqual(applied, self.state_bytes())
        with self.assertRaisesRegex(ar.UsageError, "another continuation authority"):
            self.admission({**self.terms, "prior_work_evidence": {
                **self.terms["prior_work_evidence"], "source": "alternate label"}},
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
        self.assertIn(self.pending, [entry["report"] for entry in a.state["reports"]])
        self.assertEqual("open", a.state["findings"]["R1-F6"]["status"])

        amended = self.data("a", [{"finding_id": "R1-F6", "disposition": "rebutted", "commits": [],
                                  "evidence": "OWNER AMENDMENT 2 accepts this exact historical gap."}])
        amended.update(runtime_restoration="historical_exception",
                       historical_restoration_exception=final["historical_restoration_exception_sha256"])
        self.assertIn("does not say it was prepared under owner amendments", a.admit_report(amended, "old report"))
        amended = self.consent_seen("a", amended)
        amended_record = a.effective_task()["amendments"]
        amended_bytes = a.guidance_path(amended_record["sha256"], "amendments").read_bytes()
        self.assertEqual(self.legacy_amendment_bytes, self.legacy_amendment_file.read_bytes())
        self.assertTrue(amended_bytes.startswith(self.legacy_amendment_bytes))
        self.assertIn(b"Control path for owner amendment 2: `sprint-continue`", amended_bytes[len(self.legacy_amendment_bytes):])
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
        self.assertEqual(ar.EXIT_PAUSED, self.review(a, {**amended, "runtime_restoration": "pending", "restoration_operation": "current-a",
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
        self.assertEqual(ar.EXIT_PAUSED, self.review(a, self.confirmation(a, amended))[0])
        self.assertEqual(ar.EXIT_OK, self.resume(a, "current restoration is explicitly confirmed"))
        self.children["a"].reviewer.script = [{"decision": "ready_for_owner_review",
            "assessments": [("R1-F6", "rebuttal_accepted", "OWNER AMENDMENT 2 withdrew exact historical restoration for these episodes.")]}]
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
        report_b = self.consent_seen("b", self.data("b"))
        self.assertEqual(ar.EXIT_PAUSED, self.review(b, {**report_b, "status": "paused",
            "runtime_restoration": "pending", "restoration_operation": "ordinary-a",
            "summary": "The first ordinary operation is pending."})[0])
        self.assertEqual(ar.EXIT_OK, self.resume(b, "inspect the first ordinary obligation"))
        earlier_confirmation = self.confirmation(b, report_b)
        self.assertEqual(ar.EXIT_PAUSED, self.review(b, earlier_confirmation)[0])
        self.assertEqual(ar.EXIT_OK, self.resume(b, "ordinary child has confirmed the first restoration"))

        git(b_work, "commit", "--allow-empty", "-qm", "New migrated B candidate")
        git(b_work, "push", "origin", "HEAD:refs/heads/" + self.children["b"].branch)
        b.run_gate("unit")
        report_b = self.consent_seen("b", self.data("b", [fixed("R4-F1", b.git.head())]))
        newer_pending = {**report_b, "status": "paused", "runtime_restoration": "pending", "restoration_operation": "ordinary-b",
                         "summary": "The newer ordinary operation is pending."}
        self.assertEqual(ar.EXIT_PAUSED, self.review(b, newer_pending)[0])
        self.assertEqual(ar.EXIT_OK, self.resume(b, "inspect the newer ordinary obligation"))
        same_head_old_confirmation = self.confirmation(b, report_b)
        self.assertEqual(ar.EXIT_PAUSED, self.review(b, newer_pending)[0])
        self.assertEqual(ar.EXIT_OK, self.resume(b, "inspect the latest distinct submission at this head"))
        before_calls = len(self.children["b"].reviewer.calls)
        for stale in (earlier_confirmation, same_head_old_confirmation):
            with self.assertRaisesRegex(ar.UsageError, "must name the current pending report and live source"):
                self.review(b, stale)
        with self.assertRaisesRegex(ar.UsageError, "current restoration is pending"):
            self.review(b, report_b)
        self.assertEqual(before_calls, len(self.children["b"].reviewer.calls))
        self.assertEqual(ar.EXIT_PAUSED, self.review(b, self.confirmation(b, report_b))[0])
        self.assertEqual(ar.EXIT_OK, self.resume(b, "ordinary child has confirmed the newer restoration"))
        self.children["b"].reviewer.script = [{"decision": "ready_for_owner_review",
                                                "assessments": [("R4-F1", "fix_verified")]}]
        self.children["b"].reviewer.during_run = lambda: time.sleep(
            ar.foreground_sprint_status(self.sprint_id)["continuation"]["remaining_seconds"] + .05)
        self.assertEqual("ready_for_owner_review", self.submit(b, report_b))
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

    def test_expired_interrupted_grant_settles_through_public_command(self):
        remaining = ar.foreground_sprint_status(self.sprint_id)["remaining_seconds"]
        time.sleep(remaining + .05)
        interval = {"earliest_start": "2026-12-01T05:00:00Z", "latest_end": "2026-12-01T10:59:35Z"}
        ar.atomic_write_json(self.debit_receipt, {**ar.read_json(self.debit_receipt), **interval})
        terms = {**self.terms, "prior_active_seconds": 21575,
                 "prior_work_evidence": {**self.terms["prior_work_evidence"], **interval,
                                         "source_sha256": ar.sha256_file(self.debit_receipt)}}
        shared_path = ar.foreground_sprint_path(self.sprint_id).with_suffix(".continuation.json")
        original_hold = ar.Git.hold_head
        cleanup_failure = False

        @contextlib.contextmanager
        def fail_once_after_release(repo, commit, branch):
            nonlocal cleanup_failure
            with original_hold(repo, commit, branch):
                yield
            if shared_path.is_file() and not cleanup_failure:
                cleanup_failure = True
                raise OSError("fixture error after releasing the source lock")

        old_states = self.state_bytes()
        with mock.patch.object(ar.Git, "hold_head", fail_once_after_release):
            with self.assertRaisesRegex(ar.UsageError, "shared allowance was admitted"):
                self.admission(terms, derived_authority=True)
        self.assertTrue(cleanup_failure)
        self.assertEqual(old_states, self.state_bytes())
        published_before_cleanup = ar.foreground_sprint_status(self.sprint_id)["continuation"]
        b = self.controller("b", self.env.wf)
        composed = ar.compose_developer_settings(b.cfg, self.installed, b.state["enrollment_id"], b.state["repo_root"])
        token = ar.sha256_text(json.dumps(composed, indent=2) + "\n")[:16]
        obstruction = b.dir / f"developer-settings-{token}.json"
        obstruction.mkdir()
        try:
            with self.assertRaisesRegex(ar.UsageError, "the shared allowance was admitted"):
                self.admission(terms, derived_authority=True)
        finally:
            obstruction.rmdir()
        legacy_b = b.state_path.read_bytes()
        a = self.controller("a")
        initial = ar.foreground_sprint_status(self.sprint_id)["continuation"]
        self.assertEqual((published_before_cleanup["sha256"], published_before_cleanup["deadline"]),
                         (initial["sha256"], initial["deadline"]))
        pending = self.consent_seen("a", {**self.data("a"), "status": "paused", "runtime_restoration": "pending",
                                           "restoration_operation": "admitted-cleanup"})
        self.assertEqual(ar.EXIT_PAUSED, self.review(a, pending)[0])
        self.assertGreater(ar.foreground_sprint_status(self.sprint_id)["continuation"]["remaining_seconds"], 0)
        self.assertEqual(ar.EXIT_OK, self.resume(a, "record a separate feature validation result"))
        feature = self.consent_seen("a", {**self.data("a"), "status": "paused", "validation": [
            {"command": "dotnet restore", "required": True, "result": "fail", "duration": "fixture",
             "scope_and_limits": "Separate package registry failure."}]})
        self.assertEqual(ar.EXIT_PAUSED, self.review(a, feature)[0])
        time.sleep(ar.foreground_sprint_status(self.sprint_id)["continuation"]["remaining_seconds"] + .05)
        with self.assertRaisesRegex(ar.UsageError, "current pending restoration"):
            self.admission(terms, derived_authority=True)
        self.assertEqual(legacy_b, b.state_path.read_bytes())
        confirmation = self.confirmation(a, pending)
        proof = self.env.root / "admitted-cleanup-receipt.json"
        ar.atomic_write_json(proof, {
            "schema_version": "agent-review.restoration-settlement.v1", "enrollment": self.children["a"].enrollment,
            "operation": "admitted-cleanup", "pending_submission": confirmation["confirms_restoration_report"],
            "candidate": confirmation["candidate_commit"], "outcome": "restored_confirmed",
            "evidence": "The fixture transaction completed and its protected state was verified.",
        })
        confirmation["evidence_refs"].append(ar.sha256_file(proof))
        report_path = self.env.root / "restoration-settlement-report.json"
        ar.atomic_write_json(report_path, confirmation)
        argv = ["settle-restoration", "--enrollment", self.children["a"].enrollment, "--report", str(report_path),
                "--receipt", str(proof)]
        calls = len(self.children["a"].reviewer.calls)
        runtime_lock = self.env.root / "runtime.lock"
        with (mock.patch.object(ar, "GitHub", return_value=self.children["a"].gh),
              mock.patch.object(ar, "ClaudeDeveloper", return_value=self.children["a"].developer),
              contextlib.redirect_stderr(io.StringIO()), contextlib.redirect_stdout(io.StringIO())):
            runtime_lock.touch()
            try:
                self.assertEqual(ar.EXIT_USAGE, ar.main(argv, root=self.installed))
            finally:
                runtime_lock.unlink()
            prior = a.state_path.read_bytes()
            adverse = {**confirmation, "validation": [*confirmation["validation"], {
                "command": "Get-FileHash installed.dll", "required": True, "result": "fail",
                "duration": "fixture", "scope_and_limits": "The installed DLL for admitted-cleanup still differs from its saved SHA-256.",
            }]}
            ar.atomic_write_json(report_path, adverse)
            self.assertEqual(ar.EXIT_USAGE, ar.main(argv, root=self.installed))
            self.assertEqual(prior, a.state_path.read_bytes())
            self.assertEqual(legacy_b, b.state_path.read_bytes())
            ar.atomic_write_json(report_path, confirmation)
            work = self.children["a"].work
            git(work, "branch", "codex/settlement-shadow", confirmation["candidate_commit"])
            try:
                with self.after_flush(a.state_path, lambda: git(work, "symbolic-ref", "HEAD", "refs/heads/codex/settlement-shadow")):
                    self.assertEqual(ar.EXIT_USAGE, ar.main(argv, root=self.installed))
                self.assertEqual(prior, a.state_path.read_bytes())
            finally:
                git(work, "symbolic-ref", "HEAD", f"refs/heads/{self.children['a'].branch}")
            self.assertEqual(ar.EXIT_OK, ar.main(argv, root=self.installed))
            self.assertEqual(ar.EXIT_USAGE, ar.main(argv, root=self.installed))
        self.assertEqual(calls, len(self.children["a"].reviewer.calls))
        a.reload()
        self.assertNotIn("continuation_pending_restoration", a.state)
        self.assertIn(feature, [entry["report"] for entry in a.state["reports"]])
        self.assertEqual(ar.sha256_file(proof), a.state["continuation_restoration_receipts"][-1]["sha256"])
        final = self.admission(terms, derived_authority=True)["continuation"]
        self.assertEqual((initial["sha256"], initial["admitted_at"], initial["deadline"]),
                         (final["sha256"], final["admitted_at"], final["deadline"]))
        self.assertEqual(0, final["remaining_seconds"])
        self.assertEqual(final["sha256"], self.controller("b").state["sprint_continuation"])
        for ctl in (a, self.controller("b")):
            with self.assertRaisesRegex(ar.Stop, "shared work allowance"):
                ctl.require_sprint_time()
