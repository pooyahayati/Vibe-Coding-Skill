"""B2 behavior identity, retained outcomes and real local CLI propagation."""
from __future__ import annotations
import copy
import json
import os
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import behavior_contract as behavior
import execution_plan
import project_state
import resume_context


def contract(tier=0):
    return {"format": "vibe-task-contract", "schema_version": 1, "task_id": "settings-label",
            "objective": "Correct a typo", "scope": ["settings.txt"], "risk_tier": tier,
            "acceptance_criteria": [{"id": "label", "description": "The supplied label is shown without changing the setting",
                "required": True, "behavior": {"user_action": "Open settings", "expected_result": "See the supplied label",
                    "protected_invariants": ["Stored setting unchanged"]}}],
            "evidence_requirements": [{"id": "view", "criterion_ids": ["label"], "kind": "visual-check", "origin": "manual", "required": True}]}


def design_decision(key="primary-palette", kind="choice"):
    return {"id": key, "kind": kind, "description": "Primary visual proposal",
            "scope": ["settings.txt"], "status": "proposed",
            "basis": {"reference": "DESIGN.md#primary", "revision": "sample-1"}, "authority": None}


class BehaviorContractTests(unittest.TestCase):
    def test_owner_choice_holds_only_dependent_work_and_cannot_self_approve(self):
        import specialist_handoff
        decision = {"id": "expiry", "question": "When should an unpaid order expire?",
                    "scope": ["orders"], "status": "proposed", "choice": "24 hours"}
        c = dict(contract(1), schema_version=2, objective="Expire unpaid orders",
                 scope=["orders", "reports", "labels"], owner_decisions=[decision])
        with tempfile.TemporaryDirectory() as td:
            p = execution_plan.draft(Path(td), c["objective"], task_contract=c)
        c = p["task_contract"]
        self.assertEqual(c["owner_decisions"], [decision])
        stream, = p["workstreams"]
        p["workstreams"] = [dict(stream, id=name, scope=[name], depends_on=deps)
                            for name, deps in (("orders", []), ("reports", ["orders"]), ("labels", []))]
        self.assertEqual(execution_plan.validate_plan(p, c)["owner_decision_holds"],
                         {"orders": ["expiry"], "reports": ["expiry"]})
        assignment = {"format": "vibe-specialist-assignment", "schema_version": 1, "task_id": c["task_id"],
                      "assignment_id": "edit", "specialist_id": "ui-ux-skill", "stage": "build",
                      "contract_sha256": behavior.digest(c), "criterion_ids": ["label"], "scope": ["orders"],
                      "settled_decisions": [], "protected_invariants": ["Stored setting unchanged"],
                      "authorized_actions": ["Edit assigned text"], "evidence_requirement_ids": ["view"],
                      "platform": {"stack": "fixture", "runtime": "Python"}}
        with self.assertRaisesRegex(ValueError, "owner decisions"):
            specialist_handoff.validate_assignment(assignment, c)
        specialist_handoff.validate_assignment(dict(assignment, scope=["labels"]), c)
        grant = {"kind": "delegation", "reference": "fixture:1", "statement": "Choose the order timeout"}
        for bad in (dict(decision, status="confirmed"), dict(decision, authority=grant),
                    dict(decision, status="confirmed", authority=grant), dict(decision, scope=["../escape"])):
            with self.assertRaises(ValueError):
                behavior.validate(dict(c, owner_decisions=[bad]))
        revised = dict(c, owner_decisions=[dict(decision, status="delegated", authority=grant)])
        p.update(task_contract=revised, task_contract_sha256=behavior.digest(revised))
        self.assertEqual(execution_plan.validate_plan(p, c)["gate"], "BLOCK")
        self.assertEqual(execution_plan.validate_plan(p, revised)["gate"], "PASS")

    def test_planning_retains_raised_risk_and_active_formal_routes(self):
        import specialist_handoff
        c = dict(contract(1), objective="Roll out the version change")
        facts = {"operation": "feature", "environment": "production",
                 "data_sensitivity": "none", "change_boundary": "local"}
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            p = execution_plan.draft(root, c["objective"], task_contract=c, risk_facts=facts)
            effective = p["task_contract"]
            self.assertEqual((c["risk_tier"], effective["risk_tier"], effective["risk_facts"]), (1, 3, facts))
            self.assertEqual(execution_plan.validate_plan(p, c)["gate"], "BLOCK")
            self.assertEqual(execution_plan.validate_plan(p, effective)["gate"], "PASS")
            p.update(task_contract=c, task_contract_sha256=behavior.digest(c))
            self.assertEqual(execution_plan.validate_plan(p, c)["gate"], "BLOCK")
            p = execution_plan.draft(root, c["objective"], stage="verify", task_contract=c,
                                     explicit_specialists=["security-and-hardening"])
            self.assertEqual(execution_plan.validate_plan(p, c)["gate"], "BLOCK")
            effective = p["task_contract"]
            aid, = effective["specialist_assignment_ids"]
            spec = {"format": "vibe-specialist-assignment", "schema_version": 1, "task_id": c["task_id"],
                    "assignment_id": aid, "specialist_id": "security-and-hardening", "stage": "verify",
                    "contract_sha256": behavior.digest(effective), "criterion_ids": ["label"], "scope": c["scope"],
                    "settled_decisions": [], "protected_invariants": ["Stored setting unchanged"],
                    "authorized_actions": [], "evidence_requirement_ids": ["view"],
                    "platform": {"stack": "fixture", "runtime": "Python"}}
            p["bound_specialist_assignments"] = [spec]
            self.assertEqual(execution_plan.validate_plan(p, c)["gate"], "BLOCK")
            self.assertEqual(execution_plan.validate_plan(p, effective)["gate"], "PASS")
            with self.assertRaisesRegex(ValueError, "specialist and stage"):
                specialist_handoff.validate_assignment(dict(spec, stage="review"), effective)
            inactive = execution_plan.draft(root, c["objective"], stage="ship", task_contract=c,
                                            explicit_specialists=["ui-ux-skill"])
            self.assertNotIn("specialist_assignment_ids", inactive["task_contract"])

    def test_design_authority_cannot_be_inferred_or_reused_for_changed_choices(self):
        c = contract()
        c["schema_version"] = 2
        c["design_decisions"] = [design_decision(), design_decision("primary-sample", "sample")]
        promoted = copy.deepcopy(c)
        row = promoted["design_decisions"][0]
        row["status"] = "approved"
        with self.assertRaisesRegex(ValueError, "scoped owner authority"):
            behavior.validate(promoted)
        row["authority"] = {"kind": "implementation-permission", "reference": "conversation:connect",
                            "actor": "owner", "statement": "Connect the working application"}
        with self.assertRaisesRegex(ValueError, "implementation permission"):
            behavior.validate(promoted)
        row["status"] = "delegated"
        row["authority"] = {"kind": "design-delegation", "reference": "conversation:palette",
                            "actor": "owner", "statement": "Use your proposed palette"}
        self.assertEqual(behavior.validate(promoted)["design_decisions"][1]["status"], "proposed")
        claimed = copy.deepcopy(promoted)
        claimed["design_decisions"][0]["status"] = "approved"
        claimed["design_decisions"][0]["authority"]["kind"] = "visual-approval"
        with self.assertRaisesRegex(ValueError, "reuse previous owner authority"):
            behavior.inherit_design_decisions(promoted, claimed)
        self.assertEqual(behavior.inherit_design_decisions(promoted, contract())["design_decisions"], promoted["design_decisions"])
        for field, value in (("basis", {"reference": "DESIGN.md#primary", "revision": "sample-2"}),
                             ("scope", ["settings.txt", "new-screen.html"])):
            changed = copy.deepcopy(promoted)
            changed["design_decisions"][0][field] = value
            with self.subTest(field=field), self.assertRaisesRegex(ValueError, "reuse previous owner authority"):
                behavior.inherit_design_decisions(promoted, changed)
        changed["design_decisions"][0].update(status="proposed", authority=None)
        self.assertEqual(behavior.inherit_design_decisions(promoted, changed)["design_decisions"][0]["status"], "proposed")
        self.assertTrue(behavior.compare(promoted, contract()))
        legacy = contract()
        self.assertNotIn("design_decisions", behavior.inherit_design_decisions(legacy, legacy))
        legacy["design_decisions"] = [dict(design_decision(), status="unknown", basis=None)]
        self.assertEqual(behavior.validate(legacy)["design_decisions"][0]["status"], "unknown")
        malformed = copy.deepcopy(legacy)
        malformed["design_decisions"][0]["status"] = []
        with self.assertRaisesRegex(ValueError, "invalid or duplicate"):
            behavior.validate(malformed)

    def test_design_decisions_survive_new_tasks_plan_handoff_and_resume(self):
        with tempfile.TemporaryDirectory() as td, patch.dict(os.environ, {"VIBE_CODING_HOME": str(Path(td) / "local")}):
            root = Path(td) / "product"
            root.mkdir()
            subprocess.run(["git", "init", "-q", str(root)], check=True)
            (root / "settings.txt").write_text("Preview", encoding="utf-8")
            (root / "DESIGN.md").write_text("Primary sample is proposed; owner review pending.", encoding="utf-8")
            subprocess.run(["git", "add", "."], cwd=root, check=True)
            subprocess.run(["git", "-c", "user.name=Fixture", "-c", "user.email=test@example.invalid", "commit", "-qm", "baseline"], cwd=root, check=True)
            initial = contract()
            initial["design_decisions"] = [design_decision(), design_decision("primary-sample", "sample")]
            project_state.capture(root, task_contract=initial)
            successor = dict(contract(), task_id="connect-workflow")
            plan = execution_plan.draft(root, successor["objective"], task_contract=successor)
            self.assertEqual(plan["task_contract"]["design_decisions"], initial["design_decisions"])
            state = project_state.capture(root, task_contract=successor, new_task=True)
            self.assertEqual(state["task_contract"], plan["task_contract"])
            self.assertFalse(state["acceptance"].get("receipt_verified", False))
            missing = copy.deepcopy(plan)
            missing["task_contract"].pop("design_decisions")
            missing["task_contract_sha256"] = behavior.digest(missing["task_contract"])
            self.assertEqual(execution_plan.validate_plan(missing, state["task_contract"])["gate"], "BLOCK")
            saved = project_state.state_path(root).read_bytes()
            approved = copy.deepcopy(state["task_contract"])
            approved["design_decisions"][0]["status"] = "approved"
            with self.assertRaisesRegex(ValueError, "scoped owner authority"):
                project_state.capture(root, task_contract=approved, accept_contract_change="Head accepted technical work")
            self.assertEqual(project_state.state_path(root).read_bytes(), saved)
            approved["design_decisions"][0]["authority"] = {
                "kind": "visual-approval", "reference": "conversation:sample-1", "actor": "owner",
                "statement": "Approve the palette in sample-1; sample layout still needs review"}
            accepted = project_state.capture(root, task_contract=approved)
            self.assertEqual(accepted["design_decision_history"][0]["decision"]["status"], "proposed")
            pending = copy.deepcopy(approved)
            pending["design_decisions"][0].update(status="proposed", authority=None,
                                                 basis={"reference": "DESIGN.md#primary", "revision": "sample-2"})
            project_state.capture(root, task_contract=pending)
            backend = dict(contract(), task_id="independent-backend", scope=["backend.py"])
            state = project_state.capture(root, task_contract=backend, new_task=True)
            self.assertEqual(state["task_contract"]["design_decisions"], pending["design_decisions"])
            self.assertEqual(state["design_decision_history"][-1]["decision"]["status"], "approved")
            recycled = copy.deepcopy(pending)
            recycled["design_decisions"][0].update(status="approved",
                authority=copy.deepcopy(approved["design_decisions"][0]["authority"]))
            with self.assertRaisesRegex(ValueError, "reuse previous owner authority"):
                project_state.capture(root, task_contract=recycled, new_task=True)
            with self.assertRaisesRegex(ValueError, "reuse previous owner authority"):
                behavior.design_completion(recycled, root)
            recycled["design_decisions"][0]["authority"]["reference"] = "conversation:sample-2"
            self.assertEqual(project_state.inherit_contract(root, recycled), recycled)
            handoff = project_state.handoff(root, False)
            self.assertIn('"status": "proposed"', handoff["markdown"])
            resumed = resume_context.build_context(root)
            self.assertEqual(resumed["local_state"]["project_state"]["task_contract"], state["task_contract"])
            self.assertIn("DESIGN.md", [doc["name"] for doc in resumed["documents"]])
            self.assertIn("primary-sample", resume_context.render_markdown(resumed))

    def test_confirmed_security_outcome_needs_protection_and_behavioral_obligation(self):
        c = contract(2)
        row = c["acceptance_criteria"][0]
        row["security_boundary"] = True
        with self.assertRaisesRegex(ValueError, "schema 2"):
            behavior.validate(c)
        c["schema_version"] = 2
        with self.assertRaisesRegex(ValueError, "protective outcome"):
            behavior.validate(c)
        row["behavior"]["failure_expectation"] = "An unauthorized save is denied without writing the setting"
        self.assertEqual(behavior.validate(c), c)
        c["evidence_requirements"][0]["kind"] = "security-scan"
        with self.assertRaisesRegex(ValueError, "behavioral evidence"):
            behavior.validate(c)

    def test_risk_reclassification_preserves_commitments_and_known_material_facts(self):
        old = contract(3)
        old["objective"] = "Fix a typo in production instructions"
        old["specialist_assignment_ids"] = ["retained-review"]
        facts = {"operation": "tiny", "environment": "local", "data_sensitivity": "none",
                 "change_boundary": "local", "change_effect": "non-runtime",
                 "scope_evidence": "Inspected settings.txt: label spelling only, no executable or operational change."}
        corrected = dict(copy.deepcopy(old), risk_tier=0, risk_facts=facts)
        behavior.reconcile_risk(old, corrected)
        for field in ("scope", "acceptance_criteria", "evidence_requirements", "specialist_assignment_ids"):
            altered = copy.deepcopy(corrected)
            if field == "scope":
                altered[field] = ["README.md"]
            elif field == "specialist_assignment_ids":
                altered[field] = []
            else:
                altered[field][0]["id"] = "changed"
            with self.subTest(field=field), self.assertRaises(ValueError):
                behavior.reconcile_risk(old, altered)
        unreviewed = dict(copy.deepcopy(corrected), risk_facts={k: v for k, v in facts.items() if k not in {"change_effect", "scope_evidence"}})
        with self.assertRaises(ValueError):
            behavior.reconcile_risk(old, unreviewed)
        for field, value in [("operation", "auth"), ("operation", "destructive"),
                             ("environment", "production"), ("data_sensitivity", "financial")]:
            known = dict(copy.deepcopy(old), risk_facts=dict(facts, **{field: value, "change_effect": "behavioral"}))
            with self.subTest(field=field, value=value), self.assertRaisesRegex(ValueError, "known material risk"):
                behavior.reconcile_risk(known, corrected)
            same_tier = dict(copy.deepcopy(corrected), risk_tier=3)
            self.assertTrue(behavior.material_risk_losses(known, same_tier))

    def test_retained_scope_assessment_drives_planning_without_weakening_old_floor(self):
        c = dict(contract(), objective="Correct a production documentation typo",
                 risk_facts={"operation": "tiny", "environment": "local", "data_sensitivity": "none",
                     "change_boundary": "local", "change_effect": "non-runtime",
                     "scope_evidence": "Inspected settings.txt spelling; operational instructions and behavior unchanged."})
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            (root / "settings.txt").write_text("Production label spelling", encoding="utf-8")
            draft = execution_plan.draft(root, c["objective"], task_contract=c)
            self.assertEqual(draft["planning_basis"]["risk_tier"], 0)
            self.assertFalse(draft["execution_plan_required"])
            self.assertEqual(execution_plan.validate_plan(draft, c)["gate"], "PASS")
            missing_assessment = copy.deepcopy(draft)
            missing_assessment["task_contract"].pop("risk_facts")
            missing_assessment["task_contract_sha256"] = behavior.digest(missing_assessment["task_contract"])
            self.assertEqual(execution_plan.validate_plan(missing_assessment, c)["gate"], "BLOCK")
            prior = dict(c, risk_tier=3)
            high = execution_plan.draft(root, c["objective"], task_contract=prior)
            self.assertTrue(high["execution_plan_required"])
            self.assertEqual(high["risk_policy"]["tier"], 3)
            with self.assertRaisesRegex(ValueError, "risk facts differ"):
                execution_plan.draft(root, c["objective"], task_contract=c, risk_facts={"operation": "auth"})

    def test_bound_root_owner_conflicts_with_nested_owner_but_disjoint_scopes_pass(self):
        c = contract()
        c["scope"] = ["."]
        with tempfile.TemporaryDirectory() as td:
            plan = execution_plan.draft(Path(td), c["objective"], task_contract=c)
        first = plan["workstreams"][0]
        first.update(id="root", owner="agent-a")
        plan["workstreams"].append(dict(copy.deepcopy(first), id="nested", owner="agent-b", scope=["scripts"]))
        plan["coordination"]["recommended_parallelism"] = 2
        for scope in (".", "./", ".\\"):
            with self.subTest(scope=scope):
                first["scope"] = [scope]
                result = execution_plan.validate_plan(plan, c)
                self.assertEqual(result["gate"], "BLOCK")
                self.assertTrue(any("ownership scopes overlap" in f for f in result["failures"]))
        first["scope"] = ["./scripts/backend/"]
        plan["workstreams"][1]["scope"] = ["scripts/frontend"]
        self.assertEqual(execution_plan.validate_plan(plan, c)["gate"], "PASS")
        for root in ("./", ".\\"):
            with self.subTest(retained_scope=root):
                c["scope"] = [root]
                plan["task_contract"] = copy.deepcopy(c)
                plan["task_contract_sha256"] = behavior.digest(c)
                self.assertEqual(execution_plan.validate_plan(plan, c)["gate"], "PASS")
                with tempfile.TemporaryDirectory() as td:
                    nested = execution_plan.draft(Path(td), c["objective"], ["./scripts/[id]/feature.py"], task_contract=c)
                self.assertEqual(execution_plan.validate_plan(nested, c)["gate"], "BLOCK")
                self.assertEqual(execution_plan.validate_plan(nested, dict(c, risk_tier=1))["gate"], "PASS")

    def test_contract_rejects_invalid_identity_behavior_and_requirement_links(self):
        original = contract()
        variants = [dict(original, schema_version=True), dict(original, risk_tier=True)]
        for field, value in [("id", ""), ("behavior", {"user_action": "Open settings"})]:
            item = copy.deepcopy(original)
            item["acceptance_criteria"][0][field] = value
            variants.append(item)
        for field, value in [("criterion_ids", ["unknown"]), ("origin", []), ("required", False)]:
            item = copy.deepcopy(original)
            item["evidence_requirements"][0][field] = value
            variants.append(item)
        for item in variants:
            with self.subTest(item=item), self.assertRaises(ValueError):
                behavior.validate(item)
        self.assertEqual(behavior.digest(original), behavior.digest(json.loads(json.dumps(original))))

    def test_light_plan_preserves_ids_and_floor_without_forcing_new_plan(self):
        with tempfile.TemporaryDirectory() as td:
            bound = execution_plan.draft(Path(td), "Correct a typo", task_contract=contract())
            self.assertFalse(bound["execution_plan_required"])
            self.assertEqual(bound["task_contract"], contract())
            self.assertEqual(bound["workstreams"][0]["criterion_ids"], ["label"])
            self.assertEqual(execution_plan.validate_plan(bound, contract())["gate"], "PASS")
            high = execution_plan.draft(Path(td), "Correct a typo", task_contract=contract(2))
            self.assertTrue(high["execution_plan_required"])
            self.assertEqual(high["planning_basis"]["risk_tier"], 2)
            self.assertEqual(high["risk_policy"]["tier"], 2)
            legacy = execution_plan.draft(Path(td), "Correct a typo")
            self.assertNotIn("task_contract", legacy)
            self.assertFalse(execution_plan.validate_plan(legacy)["task_contract_checked"])

    def test_plan_blocks_required_outcome_drift_and_removed_binding(self):
        with tempfile.TemporaryDirectory() as td:
            original = execution_plan.draft(Path(td), "Correct a typo", task_contract=contract())
        variants = []
        for field, value in [("description", "Different behavior"), ("required", False),
                             ("behavior", {"user_action": "Open settings", "expected_result": "Different result"})]:
            altered = copy.deepcopy(original)
            altered["task_contract"]["acceptance_criteria"][0][field] = value
            altered["task_contract_sha256"] = behavior.digest(altered["task_contract"])
            variants.append(altered)
        missing = copy.deepcopy(original)
        missing.pop("task_contract")
        missing.pop("task_contract_sha256")
        variants.append(missing)
        for key in ("criterion_ids", "evidence_requirement_ids"):
            altered = copy.deepcopy(original)
            altered["workstreams"][0][key] = []
            variants.append(altered)
        for altered in variants:
            with self.subTest(altered=altered):
                self.assertEqual(execution_plan.validate_plan(altered, contract())["gate"], "BLOCK")

    def test_reported_outcomes_never_become_receipt_verified(self):
        c = contract()
        self.assertEqual(behavior.completion(c, None)["outcomes"][0]["status"], "unverified")
        report = {"schema_version": 2, "status": "Done", "risk_tier": 0, "blockers": [],
                  "acceptance_criteria": [dict(copy.deepcopy(c["acceptance_criteria"][0]), met=True, evidence_ids=["observed"])],
                  "evidence": [{"id": "observed", "kind": "visual-check", "required": True, "result": "pass"}]}
        result = behavior.completion(c, report)
        self.assertEqual(result["outcomes"][0]["status"], "reported-met")
        self.assertIn("not verified", result["reason"])
        self.assertEqual(behavior.completion(c, report, stale=True)["outcomes"][0]["status"], "unverified")
        report["acceptance_criteria"][0]["behavior"]["protected_invariants"] = []
        self.assertEqual(behavior.completion(c, report)["gate"], "BLOCK")
        report["acceptance_criteria"][0]["met"] = False
        self.assertEqual(behavior.completion(c, report)["outcomes"][0]["status"], "unmet")

    def test_plan_preserves_required_specialist_ids_against_independent_baseline(self):
        baseline = dict(contract(), specialist_assignment_ids=["security-review", "ui-review"])
        reordered = dict(copy.deepcopy(baseline), specialist_assignment_ids=["ui-review", "security-review", "extra-review"])
        self.assertEqual(behavior.compare(baseline, reordered), [])
        with tempfile.TemporaryDirectory() as td:
            plan = execution_plan.draft(Path(td), baseline["objective"], task_contract=contract())
        failures = execution_plan.validate_plan(plan, baseline)["failures"]
        self.assertIn("required specialist assignment removed: security-review", failures)
        self.assertIn("required specialist assignment removed: ui-review", failures)

    def test_cli_capture_handoff_resume_preserve_contract_and_stale_result(self):
        with tempfile.TemporaryDirectory() as td:
            base = Path(td)
            root = base / "product"
            root.mkdir()
            env = dict(os.environ, VIBE_CODING_HOME=str(base / "local"), PYTHONDONTWRITEBYTECODE="1")
            subprocess.run(["git", "init", "-q"], cwd=root, check=True)
            (root / "settings.txt").write_text("new label", encoding="utf-8")
            subprocess.run(["git", "add", "settings.txt"], cwd=root, check=True)
            subprocess.run(["git", "-c", "user.name=B2 Test", "-c", "user.email=b2-test@example.invalid",
                            "commit", "-qm", "fixture"], cwd=root, check=True)
            c_path = base / "contract.json"
            accepted = contract()
            accepted["acceptance_criteria"][0]["behavior"]["user_action"] = "باز کردن تنظیمات"
            c_path.write_text(json.dumps(accepted), encoding="utf-8")
            def cli(script, *args, expected=0):
                p = subprocess.run([sys.executable, "-X", "utf8", str(ROOT / "scripts" / script), *args], env=env, text=True, encoding="utf-8", capture_output=True)
                self.assertEqual(p.returncode, expected, p.stdout + p.stderr)
                return json.loads(p.stdout)
            plan = cli("execution_plan.py", "draft", "--root", str(root), "--task-contract", str(c_path), "--json")
            self.assertEqual(plan["task_contract"]["acceptance_criteria"][0]["id"], "label")
            first = cli("project_state.py", "capture", "--root", str(root), "--task-contract", str(c_path), "--json")
            self.assertEqual(first["completion_schema"], 3)
            snapshot = Path(first["state_path"])
            before = snapshot.read_bytes()
            changed = contract()
            changed["acceptance_criteria"][0]["behavior"]["user_action"] = "باز کردن تنظیمات"
            changed["acceptance_criteria"][0]["behavior"]["protected_invariants"] = ["Different invariant"]
            c_path.write_text(json.dumps(changed), encoding="utf-8")
            cli("project_state.py", "capture", "--root", str(root), "--task-contract", str(c_path), "--json", expected=2)
            self.assertEqual(before, snapshot.read_bytes())
            c_path.write_text(json.dumps(accepted), encoding="utf-8")
            observed = cli("receipt_validation.py", "--root", str(root), "--task-contract", str(c_path), "--requirement", "view",
                           "--observation", json.dumps({"description": "Read the supplied label; stored setting is unchanged",
                                                        "method": "inspect fixture text", "environment": "local fixture"}))
            report = {"schema_version": 3, "status": "Done", "risk_tier": 0,
                      "task_id": accepted["task_id"], "contract_sha256": behavior.digest(accepted),
                      "acceptance_criteria": [dict(accepted["acceptance_criteria"][0], met=True, evidence_ids=[observed["receipt"]["id"]])],
                      "evidence": [{"id": observed["receipt"]["id"], "kind": "visual-check", "origin": "manual",
                                    "required": True, "result": "pass", "requirement_id": "view",
                                    "receipt_ref": observed["receipt_ref"], "receipt_sha256": observed["receipt_sha256"]}]}
            r_path = base / "report.json"
            r_path.write_text(json.dumps(report), encoding="utf-8")
            done = cli("project_state.py", "handoff", "--root", str(root), "--completion-report", str(r_path),
                       "--how-to-use", "Open settings", "--how-to-check", "Inspect the supplied label", "--next-action", "Review the change", "--write-local", "--json")
            self.assertIn("receipt-qualified", done["markdown"])
            self.assertFalse(done["state"]["acceptance"]["execution_verified"])
            self.assertIn("Stored setting unchanged", done["markdown"])
            self.assertIn("باز کردن تنظیمات", done["markdown"])
            self.assertIn("How to use: Open settings", done["markdown"])
            (root / "settings.txt").write_text("another label", encoding="utf-8")
            resumed = cli("resume_context.py", "--root", str(root), "--json")
            self.assertEqual(resumed["local_state"]["project_state"]["acceptance"]["gate"], "BLOCK")
            for _ in range(2):
                state = cli("project_state.py", "capture", "--root", str(root), "--json", expected=2)
                self.assertEqual(state["acceptance"]["outcomes"][0]["status"], "unverified")
            self.assertFalse((root / "handoff.md").exists())
            self.assertEqual(sorted(p.name for p in root.iterdir()), [".git", "settings.txt"])
            changed["risk_tier"] = 2
            c_path.write_text(json.dumps(changed), encoding="utf-8")
            reconciled = cli("project_state.py", "capture", "--root", str(root), "--task-contract", str(c_path),
                             "--accept-contract-change", "Head accepted the changed protected outcome", "--json", expected=2)
            self.assertEqual(reconciled["contract_reconciliation"]["previous_sha256"], behavior.digest(accepted))
            self.assertFalse(reconciled["contract_reconciliation"]["authorization_verified"])
            self.assertEqual(reconciled["acceptance"]["gate"], "BLOCK")
            changed["risk_tier"] = 0
            c_path.write_text(json.dumps(changed), encoding="utf-8")
            before = snapshot.read_bytes()
            cli("project_state.py", "capture", "--root", str(root), "--task-contract", str(c_path),
                "--accept-contract-change", "Attempt to lower the known floor", "--json", expected=2)
            self.assertEqual(before, snapshot.read_bytes())

    def test_cross_boundary_contract_keeps_outcomes_with_separate_owners(self):
        c = contract(2)
        c["scope"] = ["web", "api"]
        c["acceptance_criteria"].append({"id": "data", "description": "Stored value is unchanged", "required": True})
        c["evidence_requirements"].append({"id": "stored", "criterion_ids": ["data"], "kind": "integration", "origin": "reported", "required": True})
        with tempfile.TemporaryDirectory() as td:
            p = execution_plan.draft(Path(td), c["objective"], task_contract=c)
        original = p["workstreams"][0]
        p["workstreams"] = [dict(original, id="web", owner="ui-owner", scope=["web"], criterion_ids=["label"], evidence_requirement_ids=["view"]),
                            dict(original, id="api", owner="api-owner", scope=["api"], criterion_ids=["data"], evidence_requirement_ids=["stored"])]
        for boundary in p["integration_points"]:
            boundary.update(contract="Preserve the existing setting response", status="confirmed", producers=["api"], consumers=["web"])
        self.assertTrue(p["execution_plan_required"])
        self.assertEqual(execution_plan.validate_plan(p, c)["gate"], "PASS")
        p["workstreams"][1]["criterion_ids"] = []
        self.assertEqual(execution_plan.validate_plan(p, c)["gate"], "BLOCK")


if __name__ == "__main__":
    unittest.main()
