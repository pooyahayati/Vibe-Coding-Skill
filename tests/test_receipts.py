"""E2 qualifying execution/manual evidence and retained schema migration."""
from __future__ import annotations
import copy
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "scripts"))
import behavior_contract as behavior
import completion_gate as gate
import evidence_capture as capture
import receipt_validation as receipts
import project_state
from test_cross_platform import receipt_contract


class ReceiptCompletionTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name).resolve() / "product"
        (self.root / "src/generated").mkdir(parents=True)
        (self.root / "src/value.txt").write_text("accepted", encoding="utf-8")
        (self.root / "check.py").write_text("assert True", encoding="utf-8")
        subprocess.run(["git", "init", "-q", str(self.root)], check=True)
        for args in (["config", "user.name", "Test"], ["config", "user.email", "test@example.invalid"], ["add", "."], ["commit", "-qm", "baseline"]):
            subprocess.run(["git", *args], cwd=self.root, check=True, capture_output=True)
        env = patch.dict(os.environ, {"VIBE_CODING_HOME": str(self.root.parent / "state"), "PYTHONDONTWRITEBYTECODE": "1"})
        env.start()
        self.addCleanup(env.stop)
        self.c = receipt_contract()
        self.r = capture.capture(self.root, self.c, "check", [sys.executable, "check.py"])
        row = dict(copy.deepcopy(self.c["acceptance_criteria"][0]), met=True, evidence_ids=[self.r["receipt"]["id"]])
        self.report = {"schema_version": 3, "task_id": self.c["task_id"], "contract_sha256": behavior.digest(self.c),
            "status": "Done", "risk_tier": 1, "blockers": [], "acceptance_criteria": [row],
            "evidence": [{"id": self.r["receipt"]["id"], "kind": "unit-test", "origin": "collected", "result": "pass", "required": True,
                          "requirement_id": "check", "receipt_ref": self.r["receipt_ref"], "receipt_sha256": self.r["receipt_sha256"]}]}

    def test_explicit_incidental_risk_correction_invalidates_old_completion_binding(self):
        first = project_state.capture(self.root, task_contract=self.c, completion_report=self.report)
        self.assertEqual(first["acceptance"]["gate"], "PASS")
        corrected = dict(copy.deepcopy(self.c), risk_tier=0,
                         risk_facts={"operation": "tiny", "environment": "local", "data_sensitivity": "none",
                             "change_boundary": "local", "change_effect": "non-runtime",
                             "scope_evidence": "Inspected source fixture: descriptive text only; stored setting and executable check unchanged."})
        state = project_state.capture(self.root, task_contract=corrected,
                                      reclassify_risk="Head confirmed the previous standard floor was incidental")
        self.assertEqual(state["task_contract"], corrected)
        self.assertEqual(state["acceptance"]["gate"], "BLOCK")
        self.assertFalse(state["acceptance"]["execution_verified"])
        self.assertEqual(state["contract_revisions"][-1]["previous_sha256"], behavior.digest(self.c))
        # A resume cannot implicitly recover the old completion claim.
        self.assertEqual(project_state.capture(self.root)["acceptance"]["gate"], "BLOCK")

    def evaluate(self, report=None, contract=None, **options):
        return gate.evaluate(report or self.report, task_contract=contract or self.c, root=self.root, **options)

    def test_owner_source_survives_resume_and_unrelated_legacy_task(self):
        import resume_context
        question = {"id": "expiry", "scope": ["src"], "question": "When do orders expire?", "status": "pending"}
        c = dict(self.c, schema_version=2, owner_decisions=[question])
        def verify(contract):
            receipt = capture.capture(self.root, contract, "check", [sys.executable, "check.py"])
            report = copy.deepcopy(self.report)
            report["task_id"] = contract["task_id"]
            report["contract_sha256"] = behavior.digest(contract)
            report["evidence"][0].update(id=receipt["receipt"]["id"], receipt_ref=receipt["receipt_ref"],
                                         receipt_sha256=receipt["receipt_sha256"])
            report["acceptance_criteria"][0]["evidence_ids"] = [receipt["receipt"]["id"]]
            return self.evaluate(report, contract)
        project_state.capture(self.root, task_contract=c)
        self.assertEqual(verify(c)["pending_owner_decisions"], ["expiry"])
        self.assertEqual(self.evaluate()["gate"], "BLOCK")
        self.assertIn(question["question"], project_state.handoff(self.root, False)["markdown"])
        other = dict(self.c, task_id="other", scope=["docs"])
        self.assertEqual(project_state.capture(self.root, task_contract=other, new_task=True)["task_contract"], other)
        again = dict(self.c, schema_version=2, task_id="again")
        state = project_state.capture(self.root, task_contract=again, new_task=True)
        self.assertEqual(state["task_contract"]["owner_decisions"], [question])
        self.assertIn(question["question"], resume_context.render_markdown(resume_context.build_context(self.root)))
        answer = dict(question, status="confirmed", choice="24 hours",
                      authority={"kind": "user", "reference": "fixture:reply-1", "statement": "Use 24 hours."})
        settled = dict(again, owner_decisions=[answer])
        self.assertIn("capture the current owner", str(verify(settled)["failures"]))
        project_state.capture(self.root, task_contract=settled)
        accepted = verify(settled)
        self.assertEqual(accepted["gate"], "PASS", accepted["failures"])
        project_state.capture(self.root, task_contract=dict(again, owner_decisions=[question]),
                              accept_contract_change="Owner requested a review")
        for stale in (answer, dict(answer, choice="72 hours")):
            with self.assertRaisesRegex(ValueError, "fresh authority"):
                project_state.capture(self.root, task_contract=dict(again, owner_decisions=[stale]))
        renewed = dict(answer, authority=dict(answer["authority"], reference="fixture:reply-2"))
        project_state.capture(self.root, task_contract=dict(again, owner_decisions=[renewed]))

    def test_design_delivery_distinguishes_functional_preview_and_accepted_ui(self):
        from test_behavior_contract import design_decision
        c = copy.deepcopy(self.c)
        sample = design_decision("primary-sample", "sample")
        sample["scope"] = ["src"]
        c["design_decisions"] = [sample]
        c["design_delivery"] = {"mode": "accepted-ui", "decision_ids": [sample["id"]], "criterion_ids": ["setting"]}
        c["evidence_requirements"].append({"id": "render", "criterion_ids": ["setting"], "kind": "visual-check",
                                          "origin": "manual", "required": True, "input_paths": ["src"]})

        def report_for(current):
            results = [capture.capture(self.root, current, "check", [sys.executable, "check.py"])]
            if any(e["id"] == "render" for e in current["evidence_requirements"]):
                results.append(receipts.observe(self.root, current, "render", {
                    "description": "Synthetic rendered-review fixture matches the bound sample",
                    "method": "Fixture observation, not a real product visual review", "environment": "isolated local fixture"}))
            evidence = [{"id": r["receipt"]["id"], "kind": r["receipt"]["kind"], "origin": r["receipt"]["origin"],
                         "result": "pass", "required": True, "requirement_id": r["receipt"]["requirement_id"],
                         "receipt_ref": r["receipt_ref"], "receipt_sha256": r["receipt_sha256"]} for r in results]
            return dict(self.report, task_id=current["task_id"], contract_sha256=behavior.digest(current), evidence=evidence,
                        acceptance_criteria=[dict(current["acceptance_criteria"][0], met=True, evidence_ids=[e["id"] for e in evidence])])

        project_state.capture(self.root, task_contract=c)
        pending = self.evaluate(report_for(c), c)
        self.assertTrue(all(e["qualified"] for e in pending["receipt_resolution"]))
        self.assertEqual(pending["gate"], "BLOCK")
        self.assertIn("primary-sample", str(pending["failures"]))
        self.assertFalse(pending["design_acceptance"]["rollout_design_ready"])

        # A functional-only successor cannot drop known obligations by omitting them.
        missing = dict(copy.deepcopy(self.c), task_id="functional-successor")
        blocked = self.evaluate(report_for(missing), missing)
        self.assertEqual(blocked["gate"], "BLOCK")
        self.assertIn("design", str(blocked["failures"]))
        effective = project_state.capture(self.root, task_contract=missing, new_task=True)["task_contract"]
        for mode in ("provisional-ui", "functional-only"):
            with self.subTest(mode=mode):
                current = copy.deepcopy(effective)
                current["design_delivery"] = dict(c["design_delivery"], mode=mode)
                result = self.evaluate(report_for(current), current)
                self.assertEqual(result["gate"], "PASS", result)
                self.assertEqual(result["design_acceptance"]["state"], mode)
                self.assertEqual(result["completion_scope"], mode)
                self.assertEqual(result["design_acceptance"]["pending_ids"], ["primary-sample"])
                self.assertFalse(result["design_acceptance"]["rollout_design_ready"])

        backend = dict(copy.deepcopy(effective), task_id="backend-slice", scope=["check.py"])
        self.assertEqual(self.evaluate(report_for(backend), backend)["design_acceptance"]["state"], "not-applicable")

        approved = copy.deepcopy(c)
        approved["task_id"] = "accepted-ui"
        approved["design_decisions"][0].update(status="approved", authority={"kind": "visual-approval",
            "reference": "owner:sample-1", "actor": "owner", "statement": "Approve this sample for src"})
        project_state.capture(self.root, task_contract=approved, new_task=True)
        report = report_for(approved)
        result = self.evaluate(report, approved)
        self.assertEqual(result["gate"], "PASS", result)
        self.assertTrue(result["design_acceptance"]["owner_approved"])
        self.assertTrue(result["design_acceptance"]["rollout_design_ready"])
        (self.root / "README.md").write_text("unrelated documentation", encoding="utf-8")
        self.assertEqual(self.evaluate(report, approved)["gate"], "PASS")
        for field, value in (("scope", ["src", "extra"]), ("basis", {"reference": "DESIGN.md#primary", "revision": "sample-2"})):
            changed = copy.deepcopy(approved)
            changed["design_decisions"][0][field] = value
            self.assertEqual(self.evaluate(report, changed)["gate"], "BLOCK")
        (self.root / "src/value.txt").write_text("changed rendered input", encoding="utf-8")
        stale = self.evaluate(report, approved)
        self.assertEqual(stale["gate"], "BLOCK")
        self.assertFalse(stale["design_acceptance"]["rollout_design_ready"])
        delegated = copy.deepcopy(approved)
        delegated["design_decisions"][0].update(status="delegated", authority={"kind": "design-delegation",
            "reference": "owner:delegate-sample-1", "actor": "owner", "statement": "Delegate the final sample decision for this scope"})
        result = self.evaluate(report_for(delegated), delegated)
        self.assertEqual(result["gate"], "PASS", result)
        self.assertEqual(result["design_acceptance"]["state"], "delegated")
        self.assertFalse(result["design_acceptance"]["owner_approved"])

        for mutation in ("no-render", "wrong-scope", "excluded-scope", "missing-link"):
            invalid = copy.deepcopy(approved)
            if mutation == "no-render":
                invalid["evidence_requirements"] = invalid["evidence_requirements"][:1]
            elif mutation == "wrong-scope":
                invalid["evidence_requirements"][-1]["input_paths"] = ["check.py"]
            elif mutation == "excluded-scope":
                invalid["evidence_requirements"][-1]["input_excludes"] = ["src/value.txt"]
            else:
                invalid["design_delivery"]["decision_ids"] = []
            with self.subTest(mutation=mutation), self.assertRaises(ValueError):
                behavior.validate(invalid)

    def test_weakened_check_needs_bound_review_and_equivalent_replacement_can_pass(self):
        import change_budget
        from test_cross_platform import git
        check = self.root / "check.py"
        check.write_text("from pathlib import Path\nassert Path('src/value.txt').read_text() == 'accepted'\n", encoding="utf-8")
        git(self.root, "add", "check.py")
        git(self.root, "commit", "-qm", "accepted check")
        c = copy.deepcopy(self.c)
        c["verification_baseline"] = {"revision": git(self.root, "rev-parse", "HEAD"), "paths": ["check.py"]}
        c["schema_version"] = 2
        report = copy.deepcopy(self.report)
        report["contract_sha256"] = behavior.digest(c)
        def rerun():
            result = capture.capture(self.root, c, "check", [sys.executable, "check.py"])
            report["acceptance_criteria"][0]["evidence_ids"] = [result["receipt"]["id"]]
            report["evidence"][0].update(id=result["receipt"]["id"], result=result["receipt"]["result"],
                receipt_ref=result["receipt_ref"], receipt_sha256=result["receipt_sha256"])
            return self.evaluate(report, c)
        initial = rerun()
        self.assertEqual(initial["gate"], "PASS", initial)
        (self.root / "src/value.txt").write_text("lost", encoding="utf-8")
        self.assertEqual(rerun()["gate"], "BLOCK")
        check.write_text("assert True", encoding="utf-8")
        git(self.root, "update-index", "--assume-unchanged", "check.py")
        blocked = rerun()
        self.assertEqual(report["evidence"][0]["result"], "pass")
        self.assertEqual(blocked["gate"], "BLOCK")
        self.assertIn("integrity review", str(blocked["failures"]))
        git(self.root, "update-index", "--no-assume-unchanged", "check.py")
        check.write_text("from pathlib import Path\nvalue = Path('src/value.txt').read_text()\nassert value == 'accepted', value\n", encoding="utf-8")
        (self.root / "src/value.txt").write_text("accepted", encoding="utf-8")
        report["verification_review"] = dict(change_budget.verification_changes(self.root, c["verification_baseline"]),
            decision="equivalent-or-stronger", rationale="Same stored-value assertion with failure diagnostics",
            replacement_evidence="check.py still rejects the lost value; fresh check receipt")
        self.assertEqual(rerun()["gate"], "PASS")
        project_state.capture(self.root, task_contract=c, completion_report=report)
        check.write_text("assert True", encoding="utf-8")
        self.assertEqual(rerun()["gate"], "BLOCK")  # earlier review cannot bless a different edit
        self.assertTrue(behavior.compare(c, self.c))
        c["verification_baseline"]["revision"] = "a" * 40
        self.assertEqual(rerun()["gate"], "BLOCK")

    def test_security_denial_that_still_mutates_blocks_through_resume(self):
        import execution_plan
        import resume_context
        import specialist_handoff
        c = copy.deepcopy(self.c)
        c["schema_version"] = 2
        criterion = c["acceptance_criteria"][0]
        criterion.update(security_boundary=True, behavior={
            "user_action": "A non-owner attempts to save the protected setting",
            "expected_result": "Access denied and stored setting unchanged",
            "failure_expectation": "No write after a denied operation",
            "protected_invariants": ["Stored setting unchanged"]})
        plan = execution_plan.draft(self.root, c["objective"], task_contract=c)
        self.assertEqual(execution_plan.validate_plan(plan, c)["gate"], "PASS")
        assignment = {"format": "vibe-specialist-assignment", "schema_version": 1, "task_id": c["task_id"],
            "assignment_id": "security-verify", "specialist_id": "security-and-hardening", "stage": "verify",
            "contract_sha256": behavior.digest(c), "criterion_ids": [criterion["id"]], "scope": ["src"],
            "settled_decisions": [], "protected_invariants": ["Stored setting unchanged"], "authorized_actions": [],
            "evidence_requirement_ids": [], "platform": {"stack": "fixture", "runtime": "Python"}}
        with self.assertRaisesRegex(ValueError, "omitted"):
            specialist_handoff.validate_assignment(assignment, c)
        assignment["stage"] = "design"  # advisory/design handoffs still need no invented test
        specialist_handoff.validate_assignment(assignment, c)
        assignment.update(stage="verify", evidence_requirement_ids=["check"])
        specialist_handoff.validate_assignment(assignment, c)
        (self.root / "check.py").write_text("from pathlib import Path\nexec(Path('src/handler.py').read_text())\nstate = {'value': 'accepted'}\nassert save(state) == 403\nassert state['value'] == 'accepted'\n", encoding="utf-8")
        handler = self.root / "src/handler.py"
        handler.write_text("def save(state):\n    state['value'] = 'lost'\n    return 403\n", encoding="utf-8")
        report = copy.deepcopy(self.report)
        report["contract_sha256"] = behavior.digest(c)
        for implementation, expected in ((None, "BLOCK"), ("def save(state):\n    return 403\n", "PASS")):
            if implementation:
                handler.write_text(implementation, encoding="utf-8")
            result = capture.capture(self.root, c, "check", [sys.executable, "-B", "check.py"])
            report["acceptance_criteria"] = [dict(criterion, met=True, evidence_ids=[result["receipt"]["id"]])]
            report["evidence"][0].update(id=result["receipt"]["id"], result=result["receipt"]["result"],
                receipt_ref=result["receipt_ref"], receipt_sha256=result["receipt_sha256"])
            state = project_state.capture(self.root, task_contract=c, completion_report=report)
            self.assertEqual(state["acceptance"]["gate"], expected)
            resumed = resume_context.build_context(self.root)["local_state"]["project_state"]
            self.assertEqual(resumed["task_contract"], c)
            self.assertEqual(resumed["acceptance"]["gate"], expected)

    def test_operational_requirement_binds_recovery_workload_and_environment(self):
        c = copy.deepcopy(self.c)
        c["schema_version"] = 2
        obligation = c["evidence_requirements"][0]
        obligation.update(kind="recovery-drill", context_keys=["environment", "dataset"])
        context = {"environment": "isolated-python", "dataset": "stored-setting-v1", "unrelated": "first"}
        (self.root / "check.py").write_text("from pathlib import Path\nrestored = Path('src/value.txt').read_text()\nassert restored == 'accepted', 'restored value differs'\n", encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "context"):
            capture.capture(self.root, c, "check", [sys.executable, "check.py"])
        report = copy.deepcopy(self.report)
        report["contract_sha256"] = behavior.digest(c)
        for restored, expected in (("lost", "BLOCK"), ("accepted", "PASS")):
            (self.root / "src/value.txt").write_text(restored, encoding="utf-8")
            result = capture.capture(self.root, c, "check", [sys.executable, "check.py"], context=context)
            report["evidence"][0].update(id=result["receipt"]["id"], kind="recovery-drill", result=result["receipt"]["result"],
                receipt_ref=result["receipt_ref"], receipt_sha256=result["receipt_sha256"])
            report["acceptance_criteria"][0]["evidence_ids"] = [result["receipt"]["id"]]
            self.assertEqual(self.evaluate(report, c, context=context)["gate"], expected)
        self.assertEqual(self.evaluate(report, c, context=dict(context, unrelated="changed"))["gate"], "PASS")
        self.assertEqual(self.evaluate(report, c, context=dict(context, dataset="different"))["gate"], "BLOCK")
        self.assertEqual(self.evaluate(report, c, context={})["gate"], "BLOCK")
        import resume_context
        saved = project_state.capture(self.root, task_contract=c, completion_report=report, delivery_context=context)
        self.assertTrue(saved["acceptance"]["receipt_verified"])
        self.assertEqual(project_state.current_state(self.root, completion_report=report)["acceptance"]["gate"], "BLOCK")
        for supplied, expected in ((None, "BLOCK"), (dict(context, dataset="different"), "BLOCK"),
                                   (dict(context, unrelated="changed"), "PASS")):
            packet = resume_context.build_context(self.root, delivery_context=supplied)
            state = packet["local_state"]["project_state"]
            self.assertEqual(state["acceptance"]["gate"], expected)
            if supplied is None:
                self.assertEqual(state["delivery_context_status"], "historical")
                self.assertEqual(state["delivery_context"], context)
        self.assertEqual(behavior.completion(c, self.report, expected_schema=2)["gate"], "BLOCK")
        obligation["kind"] = "performance-measurement"
        obligation.pop("context_keys")
        with self.assertRaisesRegex(ValueError, "context_keys"):
            behavior.validate(c)

    def test_diagnostics_integrity_and_receipts_without_logs_remain_supported(self):
        self.assertTrue(self.evaluate()["receipt_verified"])
        path = Path(self.r["diagnostics_path"])
        original = path.read_bytes()
        path.write_bytes(original + b"altered")
        self.assertFalse(self.evaluate()["receipt_verified"])
        path.write_bytes(original)
        self.assertTrue(self.evaluate()["receipt_verified"])
        path.unlink()
        self.assertFalse(self.evaluate()["receipt_verified"])
        # Same existing receipt format without the optional log, as before T4.
        legacy = capture.capture(self.root, self.c, "check", [sys.executable, "check.py"], diagnostics=False)
        report = copy.deepcopy(self.report)
        report["acceptance_criteria"][0]["evidence_ids"] = [legacy["receipt"]["id"]]
        report["evidence"][0].update(id=legacy["receipt"]["id"], receipt_ref=legacy["receipt_ref"],
                                     receipt_sha256=legacy["receipt_sha256"])
        self.assertTrue(self.evaluate(report)["receipt_verified"])

    def test_workspace_and_receipts_survive_remote_changes_and_legacy_adoption(self):
        import local_workspace as workspace
        import resume_context
        from test_cross_platform import git
        saved = project_state.capture(self.root, task_contract=self.c, completion_report=self.report)
        identity = workspace.project_id(self.root)
        for url in ("https://example.invalid/owner/product.git", "git@example.invalid:owner/product.git"):
            git(self.root, "remote", "remove", "origin") if workspace.git_origin(self.root) else None
            git(self.root, "remote", "add", "origin", url)
            self.assertEqual(workspace.project_id(self.root), identity)
            self.assertEqual(project_state.load_previous(self.root)["task_contract"], self.c)
            self.assertTrue(resume_context.build_context(self.root)["local_state"]["project_state"]["acceptance"]["receipt_verified"])
        # Simulate the legacy origin-derived folder before collecting new evidence.
        path = workspace.project_workspace(self.root)
        legacy = path.with_name("product-0123456789abcdef")
        path.rename(legacy)
        metadata = json.loads((legacy / "metadata.json").read_text())
        metadata["project_id"] = legacy.name
        (legacy / "metadata.json").write_text(json.dumps(metadata), encoding="utf-8")
        self.assertEqual(workspace.project_id(self.root), legacy.name)
        receipt = capture.capture(self.root, self.c, "check", [sys.executable, "check.py"])
        git(self.root, "remote", "set-url", "origin", "https://example.invalid/renamed/product.git")
        row = dict(self.report["evidence"][0], id=receipt["receipt"]["id"], receipt_ref=receipt["receipt_ref"], receipt_sha256=receipt["receipt_sha256"])
        self.assertTrue(receipts.validate(receipt["receipt"], row, self.c, self.c["evidence_requirements"][0], self.root, {})["qualified"])
        self.assertEqual(project_state.load_previous(self.root)["task_contract"], saved["task_contract"])

    def test_same_name_projects_are_isolated_and_ambiguous_legacy_state_blocks(self):
        import local_workspace as workspace
        other = self.root.parent / "other/product"
        other.mkdir(parents=True)
        subprocess.run(["git", "init", "-q", str(other)], check=True)
        self.assertNotEqual(workspace.project_workspace(other, create=True), workspace.project_workspace(self.root))
        duplicate = workspace.project_workspace(self.root).with_name("product-duplicate")
        duplicate.mkdir()
        (duplicate / "metadata.json").write_text(json.dumps({"project_root": str(self.root), "project_id": duplicate.name}), encoding="utf-8")
        with self.assertRaisesRegex(RuntimeError, "ambiguous"):
            project_state.load_previous(self.root)

    def test_recovery_restores_contract_and_rechecks_current_receipts(self):
        import state_recovery
        import resume_context
        saved = project_state.capture(self.root, task_contract=self.c, completion_report=self.report)
        project_state.state_path(self.root).write_text("{broken", encoding="utf-8")
        with self.assertRaises(RuntimeError):
            resume_context.build_context(self.root)
        restored = state_recovery.repair(self.root, True)
        self.assertEqual(restored["status"], "PASS")
        state = project_state.load_previous(self.root)
        self.assertEqual(state["task_contract"], saved["task_contract"])
        self.assertEqual(state["completion_schema"], 3)
        (self.root / "src/value.txt").write_text("stale", encoding="utf-8")
        self.assertFalse(resume_context.build_context(self.root)["local_state"]["project_state"]["acceptance"]["receipt_verified"])

    def test_interrupted_capture_keeps_new_obligations_and_unknown_loss_blocks(self):
        import local_workspace as workspace
        import state_recovery
        import resume_context
        project_state.capture(self.root, task_contract=self.c)
        revised = dict(copy.deepcopy(self.c), specialist_assignment_ids=["mandatory-review"])
        original = workspace.atomic_json
        def interrupted(path, value):
            if path.name == "project-state.json":
                raise OSError("injected interruption")
            return original(path, value)
        with patch.object(workspace, "atomic_json", side_effect=interrupted):
            with self.assertRaises(OSError):
                project_state.capture(self.root, task_contract=revised)
        with self.assertRaises(RuntimeError):
            project_state.load_previous(self.root)
        self.assertEqual(state_recovery.repair(self.root, True)["status"], "PASS")
        self.assertEqual(project_state.load_previous(self.root)["task_contract"], revised)
        project_state.backup_path(self.root).unlink()
        project_state.state_path(self.root).write_text("{broken", encoding="utf-8")
        self.assertEqual(state_recovery.repair(self.root, True)["status"], "BLOCK")
        for action in (lambda: resume_context.build_context(self.root), lambda: project_state.capture(self.root, task_contract=self.c)):
            with self.assertRaises(RuntimeError):
                action()
        restored = project_state.capture(self.root, task_contract=revised, reconcile_recovery="Reconstructed from independently verified approved scope")
        self.assertEqual(restored["task_contract"]["specialist_assignment_ids"], ["mandatory-review"])
        self.assertEqual(restored["completion_schema"], 3)
        self.assertFalse(restored["acceptance"].get("receipt_verified", False))

    def test_atomic_replacement_failure_does_not_truncate_valid_state(self):
        import local_workspace as workspace
        path = self.root.parent / "atomic.json"
        workspace.atomic_json(path, {"required": "original"})
        with patch.object(workspace.os, "replace", side_effect=OSError("interrupted replace")):
            with self.assertRaises(OSError):
                workspace.atomic_json(path, {"required": "replacement"})
        self.assertEqual(json.loads(path.read_text()), {"required": "original"})
        self.assertEqual(list(path.parent.glob("atomic.json.*.tmp")), [])

    def test_missing_primary_and_partial_json_restore_without_dropping_risk_floor(self):
        import state_recovery
        import local_workspace as workspace
        project_state.capture(self.root, task_contract=self.c)
        project_state.state_path(self.root).unlink()
        with self.assertRaises(RuntimeError):
            project_state.load_previous(self.root)
        self.assertEqual(state_recovery.repair(self.root, True)["status"], "PASS")
        # Syntactically valid but incomplete JSON is not an accepted baseline.
        project_state.state_path(self.root).write_text("{}", encoding="utf-8")
        self.assertEqual(state_recovery.repair(self.root, True)["status"], "PASS")
        self.assertEqual(project_state.load_previous(self.root)["task_contract"], self.c)
        workspace.atomic_json(project_state.recovery_path(self.root), {"recovery_required": True})
        weaker = dict(copy.deepcopy(self.c), risk_tier=0)
        with self.assertRaises(ValueError):
            project_state.capture(self.root, task_contract=weaker, reconcile_recovery="Cannot bypass a recoverable baseline")
        self.assertTrue(project_state.recovery_path(self.root).exists())

    def test_actual_receipt_pass_reuse_excluded_output_and_source_staleness(self):
        result = self.evaluate()
        self.assertEqual(result["gate"], "PASS", result)
        self.assertTrue(result["receipt_verified"])
        (self.root / "README.md").write_text("unrelated documentation", encoding="utf-8")
        (self.root / "src/generated/log.txt").write_text("generated", encoding="utf-8")
        self.assertEqual(self.evaluate()["gate"], "PASS")
        (self.root / "src/new.txt").write_text("new source", encoding="utf-8")
        self.assertEqual(self.evaluate()["gate"], "BLOCK")

    def test_literal_route_execution_receipt_and_bracket_reference_remain_bound(self):
        name = "src/[id]/page.tsx"
        path = self.root / name
        path.parent.mkdir()
        path.write_text("accepted", encoding="utf-8")
        self.c["evidence_requirements"][0].update(input_paths=[name], input_excludes=[], artifact_paths=[name])
        self.r = capture.capture(self.root, self.c, "check", [sys.executable, "-c",
            "from pathlib import Path; assert Path('page.tsx').read_text() == 'accepted'"], cwd=path.parent)
        self.assertEqual(self.r["receipt"]["result"], "pass")
        self.assertTrue(self.r["receipt"]["process_started"])
        receipt_path = Path(self.r["receipt_path"])
        reference = "execution[id].json"
        receipt_path.rename(receipt_path.with_name(reference))
        self.report["contract_sha256"] = behavior.digest(self.c)
        self.report["evidence"][0].update(id=self.r["receipt"]["id"], receipt_ref=reference, receipt_sha256=self.r["receipt_sha256"])
        self.report["acceptance_criteria"][0]["evidence_ids"] = [self.r["receipt"]["id"]]
        self.assertEqual(self.evaluate()["gate"], "PASS")
        path.write_text("stale", encoding="utf-8")
        self.assertEqual(self.evaluate()["gate"], "BLOCK")

    def test_failed_missing_altered_escaping_and_cross_task_receipts_block(self):
        for change in ({"receipt_ref": "../outside.json"}, {"receipt_ref": "missing.json"},
                       {"receipt_sha256": "0" * 64}, {"origin": "manual"}, {"requirement_id": "other"}):
            report = copy.deepcopy(self.report)
            report["evidence"][0].update(change)
            self.assertEqual(self.evaluate(report)["gate"], "BLOCK")
        path = Path(self.r["receipt_path"])
        for field, value in (("result", "fail"), ("task_id", "other"), ("process_started", False),
                             ("artifacts", {}), ("command", dict(self.r["receipt"]["command"], shell=True))):
            record = copy.deepcopy(self.r["receipt"])
            record[field] = value
            path.write_text(json.dumps(record), encoding="utf-8")
            report = copy.deepcopy(self.report)
            report["evidence"][0]["receipt_sha256"] = behavior.digest(record)
            self.assertEqual(self.evaluate(report)["gate"], "BLOCK")

    def test_bound_report_rejects_legacy_downgrade_and_changed_required_behavior(self):
        padded = copy.deepcopy(self.report)
        padded["status"] = " Done\n"
        self.assertTrue(self.evaluate(padded)["receipt_verified"])
        padded["evidence"][0].update(receipt_ref="missing.json", provenance={"source": "local", "reference": "log"})
        self.assertEqual(self.evaluate(padded)["gate"], "BLOCK")
        old = copy.deepcopy(self.report)
        old["schema_version"] = 2
        self.assertEqual(self.evaluate(old)["gate"], "BLOCK")
        # Unbound in-flight version 2 remains the declared-evidence route.
        old["risk_tier"] = 0
        self.assertFalse(gate.evaluate(old)["receipt_verified"])
        for key, value in (("description", "Different outcome"), ("required", False)):
            changed = copy.deepcopy(self.report)
            changed["acceptance_criteria"][0][key] = value
            self.assertEqual(self.evaluate(changed)["gate"], "BLOCK")
        self.assertEqual(self.evaluate(context={"dataset": "changed"})["gate"], "BLOCK")

    def test_only_linked_criteria_are_receipt_qualified(self):
        c, report = copy.deepcopy(self.c), copy.deepcopy(self.report)
        extra = {"id": "restore", "description": "Restore data", "required": False}
        shared = {"id": "read", "description": "Read stored value", "required": True}
        c["acceptance_criteria"].extend([extra, shared])
        c["evidence_requirements"][0]["criterion_ids"].append("read")
        r = capture.capture(self.root, c, "check", [sys.executable, "check.py"])
        report["contract_sha256"] = behavior.digest(c)
        report["evidence"][0].update(id=r["receipt"]["id"], receipt_ref=r["receipt_ref"], receipt_sha256=r["receipt_sha256"])
        report["acceptance_criteria"] = [dict(row, met=True, evidence_ids=[r["receipt"]["id"]]) for row in c["acceptance_criteria"]]
        for refs in ([r["receipt"]["id"]], []):
            report["acceptance_criteria"][1]["evidence_ids"] = refs
            result = behavior.completion(c, report, root=self.root, expected_schema=3)
            self.assertEqual(result["gate"], "PASS")
            self.assertEqual([o["status"] for o in result["outcomes"]], ["receipt-qualified", "unverified", "receipt-qualified"])

    def test_artifact_mutation_and_narrowed_input_scope_block(self):
        artifact = self.root.parent / "package.zip"
        artifact.write_bytes(b"actual artifact")
        c = copy.deepcopy(self.c)
        c["evidence_requirements"][0]["artifact_paths"] = [str(artifact)]
        r = capture.capture(self.root, c, "check", [sys.executable, "check.py"])
        report = copy.deepcopy(self.report)
        report["contract_sha256"] = behavior.digest(c)
        report["evidence"][0].update(id=r["receipt"]["id"], receipt_ref=r["receipt_ref"], receipt_sha256=r["receipt_sha256"])
        report["acceptance_criteria"][0]["evidence_ids"] = [r["receipt"]["id"]]
        self.assertEqual(self.evaluate(report, c)["gate"], "PASS")
        artifact.write_bytes(b"different")
        self.assertEqual(self.evaluate(report, c)["gate"], "BLOCK")
        record = copy.deepcopy(self.r["receipt"])
        record["inputs"]["paths"] = ["check.py"]
        Path(self.r["receipt_path"]).write_text(json.dumps(record), encoding="utf-8")
        report = copy.deepcopy(self.report)
        report["evidence"][0]["receipt_sha256"] = behavior.digest(record)
        self.assertEqual(self.evaluate(report)["gate"], "BLOCK")

    def test_manual_observation_is_supported_without_fabricating_execution(self):
        c = copy.deepcopy(self.c)
        c["evidence_requirements"][0].update(origin="manual", kind="visual-check")
        r = receipts.observe(self.root, c, "check", {"description": "Inspected settings and observed stored value preserved", "method": "rendered inspection", "environment": "test browser"})
        report = copy.deepcopy(self.report)
        report["contract_sha256"] = behavior.digest(c)
        report["evidence"][0].update(id=r["receipt"]["id"], kind="visual-check", origin="manual", receipt_ref=r["receipt_ref"], receipt_sha256=r["receipt_sha256"])
        report["acceptance_criteria"][0]["evidence_ids"] = [r["receipt"]["id"]]
        self.assertEqual(self.evaluate(report, c)["gate"], "PASS")
        result = behavior.completion(c, report, root=self.root, expected_schema=3)
        self.assertTrue(result["receipt_verified"])
        self.assertFalse(result["execution_verified"])
        self.assertEqual(result["outcomes"][0]["status"], "receipt-qualified")
        with self.assertRaises(ValueError):
            receipts.observe(self.root, self.c, "check", {"description": "pass"})
        c["evidence_requirements"][0]["unsupported_policy"] = True
        report["contract_sha256"] = behavior.digest(c)
        record = copy.deepcopy(r["receipt"])
        record["contract_sha256"] = report["contract_sha256"]
        Path(r["receipt_path"]).write_text(json.dumps(record), encoding="utf-8")
        report["evidence"][0]["receipt_sha256"] = behavior.digest(record)
        self.assertEqual(self.evaluate(report, c)["gate"], "BLOCK")
        with self.assertRaises(ValueError):
            receipts.observe(self.root, c, "check", record["observation"])

    def test_state_activation_survives_resume_and_downgrade_is_blocked(self):
        state = project_state.capture(self.root, task_contract=self.c, receipt_completion=True, completion_report=self.report)
        self.assertEqual(state["completion_schema"], 3)
        self.assertTrue(state["acceptance"]["execution_verified"])
        old = copy.deepcopy(self.report)
        old["schema_version"] = 2
        state = project_state.capture(self.root, completion_report=old)
        self.assertEqual(state["acceptance"]["gate"], "BLOCK")
        self.assertEqual(state["completion_schema"], 3)

    def test_fresh_structured_state_defaults_to_receipts_through_handoff_and_resume(self):
        import resume_context
        # The caller omits activation, exactly as in the reported new-task gap.
        old = copy.deepcopy(self.report)
        old["schema_version"] = 2
        state = project_state.capture(self.root, task_contract=self.c, completion_report=old)
        self.assertEqual(state["completion_schema"], 3)
        self.assertEqual(state["acceptance"]["gate"], "BLOCK")
        state = project_state.handoff(self.root, True, completion_report=self.report)["state"]
        self.assertTrue(state["acceptance"]["execution_verified"])
        resumed = resume_context.build_context(self.root)["local_state"]["project_state"]
        self.assertEqual(resumed["completion_schema"], 3)
        self.assertTrue(resumed["acceptance"]["receipt_verified"])

    def test_retained_legacy_is_supported_but_new_tasks_do_not_inherit_it(self):
        import resume_context
        # Model an actual pre-receipt snapshot, not a flag allowing fresh tasks
        # to opt out. Older B2 snapshots have no completion_schema field.
        saved = project_state.capture(self.root, task_contract=self.c)
        for legacy_schema in (None, 2):
            with self.subTest(legacy_schema=legacy_schema):
                legacy = copy.deepcopy(saved)
                legacy.pop("completion_schema")
                if legacy_schema is not None:
                    legacy["completion_schema"] = legacy_schema
                project_state.state_path(self.root).write_text(json.dumps(legacy), encoding="utf-8")
                project_state.backup_path(self.root).unlink(missing_ok=True)  # pre-A1 state had no retained copy
                old = copy.deepcopy(self.report)
                old["schema_version"] = 2
                old["evidence"][0]["provenance"] = {"source": "local fixture observation", "reference": self.r["receipt_path"]}
                state = project_state.capture(self.root, completion_report=old)
                self.assertEqual(state["completion_schema"], 2)
                self.assertEqual(state["acceptance"]["gate"], "PASS")
                self.assertFalse(state["acceptance"]["execution_verified"])
                self.assertEqual(state["acceptance"]["outcomes"][0]["status"], "reported-met")
                resumed = resume_context.build_context(self.root)["local_state"]["project_state"]
                self.assertEqual(resumed["completion_schema"], 2)
                migrated = project_state.capture(self.root, receipt_completion=True, completion_report=self.report)
                self.assertTrue(migrated["acceptance"]["execution_verified"])
                self.assertEqual(project_state.capture(self.root, completion_report=old)["acceptance"]["gate"], "BLOCK")
                project_state.state_path(self.root).write_text(json.dumps(legacy), encoding="utf-8")
                project_state.backup_path(self.root).unlink(missing_ok=True)
                replacement = dict(copy.deepcopy(self.c), task_id="next-task")
                next_state = project_state.capture(self.root, task_contract=replacement, new_task=True, completion_report=old)
                self.assertEqual(next_state["completion_schema"], 3)
                self.assertEqual(next_state["acceptance"]["gate"], "BLOCK")
        # A project-only snapshot is not evidence of an in-flight legacy task.
        project_only = {k: v for k, v in saved.items() if k not in ("task_contract", "task_contract_sha256", "acceptance")}
        project_only["completion_schema"] = 2
        project_state.state_path(self.root).write_text(json.dumps(project_only), encoding="utf-8")
        project_state.backup_path(self.root).unlink(missing_ok=True)
        self.assertEqual(project_state.capture(self.root, task_contract=self.c)["completion_schema"], 3)

    def test_unstarted_required_specialist_survives_state_and_explicit_reconciliation(self):
        import resume_context
        import specialist_handoff
        c = dict(copy.deepcopy(self.c), specialist_assignment_ids=["security-review"])
        state = project_state.capture(self.root, task_contract=c)
        self.assertEqual(self.evaluate()["gate"], "BLOCK")  # The old contract omitted the retained assignment.
        snapshot = project_state.state_path(self.root)
        before = snapshot.read_bytes()
        for ids in (None, [], ["replacement-review"]):
            changed = copy.deepcopy(c)
            changed.pop("specialist_assignment_ids")
            if ids is not None:
                changed["specialist_assignment_ids"] = ids
            with self.subTest(ids=ids), self.assertRaisesRegex(ValueError, "required specialist assignment"):
                project_state.capture(self.root, task_contract=changed)
            self.assertEqual(snapshot.read_bytes(), before)
        transferred = project_state.handoff(self.root, True)
        self.assertEqual(transferred["state"]["task_contract"]["specialist_assignment_ids"], ["security-review"])
        self.assertIn("security-review", transferred["markdown"])
        resumed = resume_context.build_context(self.root)["local_state"]["project_state"]
        self.assertEqual(resumed["task_contract"]["specialist_assignment_ids"], ["security-review"])
        self.assertIn("required specialist assignment missing: security-review",
                      specialist_handoff.completion_failures(self.root, c))
        r = capture.capture(self.root, c, "check", [sys.executable, "check.py"])
        pending_report = copy.deepcopy(self.report)
        pending_report["contract_sha256"] = behavior.digest(c)
        pending_report["acceptance_criteria"][0]["evidence_ids"] = [r["receipt"]["id"]]
        pending_report["evidence"][0].update(id=r["receipt"]["id"], receipt_ref=r["receipt_ref"], receipt_sha256=r["receipt_sha256"])
        blocked = project_state.capture(self.root, completion_report=pending_report)
        self.assertEqual(blocked["acceptance"]["gate"], "BLOCK")
        self.assertTrue(any("security-review" in failure for failure in blocked["acceptance"]["failures"]))
        changed = copy.deepcopy(c)
        changed.pop("specialist_assignment_ids")
        reconciled = project_state.capture(self.root, task_contract=changed,
            accept_contract_change="Head removed the unstarted review after reconciling scope")
        self.assertEqual(reconciled["contract_reconciliation"]["previous_contract"], c)
        self.assertFalse(reconciled["contract_reconciliation"]["authorization_verified"])
        self.assertEqual(reconciled["acceptance"]["gate"], "BLOCK")
        # A pre-reconciliation receipt cannot qualify against the new digest.
        self.assertEqual(project_state.capture(self.root, completion_report=pending_report)["acceptance"]["gate"], "BLOCK")

    def test_high_risk_requires_explicit_review_even_when_outcome_has_a_passing_check(self):
        c = copy.deepcopy(self.c)
        c["risk_tier"] = 2
        c["evidence_requirements"].append({"id": "review", "criterion_ids": ["setting"], "kind": "code-review", "origin": "manual", "required": True})
        first = capture.capture(self.root, c, "check", [sys.executable, "check.py"])
        second = receipts.observe(self.root, c, "review", {"description": "Reviewed the changed setting and denial behavior", "method": "source review", "environment": "local test checkout"})
        report = copy.deepcopy(self.report)
        report.update(risk_tier=2, commit=capture.local_workspace.run_git(self.root, "rev-parse", "HEAD")[1], contract_sha256=behavior.digest(c))
        report["evidence"] = []
        for result in (first, second):
            r = result["receipt"]
            report["evidence"].append({"id": r["id"], "kind": r["kind"], "origin": r["origin"], "result": r["result"], "required": True,
                                      "requirement_id": r["requirement_id"], "receipt_ref": result["receipt_ref"], "receipt_sha256": result["receipt_sha256"]})
        report["acceptance_criteria"][0]["evidence_ids"] = [first["receipt"]["id"], second["receipt"]["id"]]
        self.assertEqual(self.evaluate(report, c)["gate"], "PASS")
        report["evidence"].pop()
        self.assertEqual(self.evaluate(report, c)["gate"], "BLOCK")

    def test_high_risk_single_relevant_receipt_is_sufficient_but_failures_and_staleness_block(self):
        check = self.root / "check.py"
        check.write_text("from pathlib import Path\nassert Path('src/value.txt').read_text() == 'accepted'\n", encoding="utf-8")
        for tier in (2, 3):
            with self.subTest(tier=tier):
                c = dict(copy.deepcopy(self.c), risk_tier=tier)
                c["evidence_requirements"][0]["kind"] = "integration"
                captured = capture.capture(self.root, c, "check", [sys.executable, "check.py"])
                report = copy.deepcopy(self.report)
                report.update(risk_tier=tier, commit=capture.local_workspace.run_git(self.root, "rev-parse", "HEAD")[1],
                              contract_sha256=behavior.digest(c))
                r = captured["receipt"]
                report["evidence"][0].update(id=r["id"], kind=r["kind"], receipt_ref=captured["receipt_ref"], receipt_sha256=captured["receipt_sha256"])
                report["acceptance_criteria"][0]["evidence_ids"] = [r["id"]]
                self.assertTrue(self.evaluate(report, c)["receipt_verified"])
                (self.root / "src/value.txt").write_text("wrong", encoding="utf-8")
                self.assertEqual(self.evaluate(report, c)["gate"], "BLOCK")
                failed = capture.capture(self.root, c, "check", [sys.executable, "check.py"])
                self.assertEqual(failed["receipt"]["result"], "fail")
                report["evidence"][0].update(id=failed["receipt"]["id"], result="fail", receipt_ref=failed["receipt_ref"], receipt_sha256=failed["receipt_sha256"])
                report["acceptance_criteria"][0]["evidence_ids"] = [failed["receipt"]["id"]]
                self.assertEqual(self.evaluate(report, c)["gate"], "BLOCK")
                (self.root / "src/value.txt").write_text("accepted", encoding="utf-8")

    def test_reported_claim_stays_unverified_and_non_done_needs_no_receipt(self):
        c = copy.deepcopy(self.c)
        c["evidence_requirements"][0]["origin"] = "reported"
        record = copy.deepcopy(self.r["receipt"])
        record.update(origin="reported", contract_sha256=behavior.digest(c), provenance={"resolution": "verified"})
        Path(self.r["receipt_path"]).write_text(json.dumps(record), encoding="utf-8")
        report = copy.deepcopy(self.report)
        report["contract_sha256"] = behavior.digest(c)
        report["evidence"][0].update(origin="reported", receipt_sha256=behavior.digest(record))
        self.assertEqual(self.evaluate(report, c)["gate"], "BLOCK")
        report.update(status="Unverified", acceptance_criteria=[], evidence=[])
        result = self.evaluate(report, c)
        self.assertEqual(result["gate"], "PASS")
        self.assertFalse(result["receipt_verified"])

    def test_gate_cli_and_resume_use_current_scoped_receipt_validation(self):
        import resume_context
        state = project_state.capture(self.root, task_contract=self.c, receipt_completion=True, completion_report=self.report)
        self.assertTrue(state["acceptance"]["receipt_verified"])
        resumed = resume_context.build_context(self.root)
        self.assertTrue(resumed["local_state"]["project_state"]["acceptance"]["receipt_verified"])
        (self.root / "src/value.txt").write_text("changed", encoding="utf-8")
        self.assertFalse(resume_context.build_context(self.root)["local_state"]["project_state"]["acceptance"]["receipt_verified"])
        base = self.root.parent
        report = base / "report.json"
        contract = base / "contract.json"
        report.write_text(json.dumps(self.report), encoding="utf-8")
        contract.write_text(json.dumps(self.c), encoding="utf-8")
        process = subprocess.run([sys.executable, "-X", "utf8", str(ROOT / "scripts/completion_gate.py"), str(report),
                                  "--task-contract", str(contract), "--root", str(self.root), "--json"], text=True, encoding="utf-8", capture_output=True)
        self.assertEqual(process.returncode, 2, process.stdout + process.stderr)
        self.assertEqual(json.loads(process.stdout)["gate"], "BLOCK")


if __name__ == "__main__":
    unittest.main()
