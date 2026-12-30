"""I1: exercise representative routes from an extracted, install-checked ZIP."""
from __future__ import annotations

import copy
import json
import os
import subprocess
import sys
import tempfile
import textwrap
import unittest
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tests"))


class PortableIntegrationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        temporary = tempfile.TemporaryDirectory(prefix="vibe-i1-package-")
        cls.addClassCleanup(temporary.cleanup)
        cls.base = Path(temporary.name).resolve()
        cls.package_env = dict(os.environ, VIBE_CODING_HOME=str(cls.base / "package-state"),
                               PYTHONDONTWRITEBYTECODE="1", PYTHONPATH="")
        process = subprocess.run([sys.executable, "-X", "utf8", str(ROOT / "scripts/build_release.py"),
                                  "--output-dir", str(cls.base / "artifacts"), "--json"],
                                 cwd=cls.base, env=cls.package_env, capture_output=True, text=True,
                                 encoding="utf-8", timeout=180)
        if process.returncode:
            raise AssertionError(process.stdout + process.stderr)
        cls.build = json.loads(process.stdout[process.stdout.index("{"):])
        if cls.build["installation_status"] not in {"PASS", "WARN"}:
            raise AssertionError(cls.build)
        with zipfile.ZipFile(cls.base / "artifacts" / cls.build["archive"]) as archive:
            archive.extractall(cls.base / "installed")
        cls.installed = cls.base / "installed/vibe-coding-skill"

    def setUp(self):
        temporary = tempfile.TemporaryDirectory(prefix="vibe-i1-route-")
        self.addCleanup(temporary.cleanup)
        self.home = Path(temporary.name).resolve()
        self.product = self.home / "product"
        self.product.mkdir()
        self.env = dict(self.package_env, VIBE_CODING_HOME=str(self.home / "state"))
        self.git("init", "-q")
        self.git("config", "user.name", "Portable Integration Fixture")
        self.git("config", "user.email", "i1@example.invalid")

    def test_installed_document_roles_survive_mixed_layout_and_owner_choices(self):
        docs = self.product / "docs"
        docs.mkdir()
        (self.product / "STATUS.md").write_text("# Active milestone\n", encoding="utf-8")
        (docs / "brief.md").write_text("# Product\n\n## Invariants\n- Preserve invoices.\n", encoding="utf-8")
        (docs / "DESIGN.md").write_text("# Approved design\n", encoding="utf-8")
        bindings = {"PROJECT.md": "docs/brief.md", "PROJECT_GRAPH.md": "docs/ARCHITECTURE.md"}
        (docs / "document-paths.json").write_text(json.dumps(bindings), encoding="utf-8")
        self.git("add", "STATUS.md", "docs")
        self.git("commit", "-qm", "Record project documents")
        args = ("--root", self.product, "--profile", "significant", "--objective", "Deliver invoices",
                "--architecture", "Single process", "--stack", "Python", "--graph-summary", "App uses storage", "--json")
        preview = self.cli("bootstrap_project.py", *args, "--dry-run")
        self.assertIn("docs/ARCHITECTURE.md", preview["created_or_planned"])
        self.assertFalse((docs / "ARCHITECTURE.md").exists())
        self.cli("bootstrap_project.py", *args)
        self.assertIn("App uses storage", (docs / "ARCHITECTURE.md").read_text(encoding="utf-8"))
        self.assertFalse((docs / "STATUS.md").exists())
        self.assertFalse((docs / "PROJECT_GRAPH.md").exists())
        route = self.cli("context_router.py", "--root", self.product, "--task", "Review the dashboard",
                         "--complexity", "large", "--specialist", "ui-ux-skill", "--json")
        for path in ("STATUS.md", "docs/brief.md", "docs/ARCHITECTURE.md", "docs/DESIGN.md"):
            self.assertIn(path, route["context_plan"]["load"])
        self.assertIn("docs/brief.md", route["project"]["invariant_sources"])
        handoff = self.cli("project_state.py", "handoff", "--root", self.product, "--json")
        self.assertEqual(handoff["state"]["documents"]["PROJECT.md"]["path"], "docs/brief.md")
        self.assertIn("docs/ARCHITECTURE.md", handoff["markdown"])
        resume = self.cli("resume_context.py", "--root", self.product, "--json")
        self.assertIn("docs/DESIGN.md", [doc["name"] for doc in resume["documents"]])
        self.assertIn("docs/brief.md", resume["resume_order"])
        self.assertEqual(resume["resume_order"].count("docs/ARCHITECTURE.md"), 1)

        (docs / "STATUS.md").write_text("# Different status\n", encoding="utf-8")
        blocked = self.cli("bootstrap_project.py", *args, "--force", expected=2)
        self.assertIn("Ambiguous STATUS.md", blocked["error"])
        self.assertEqual((self.product / "STATUS.md").read_text(encoding="utf-8"), "# Active milestone\n")
        resumed = self.cli("resume_context.py", "--root", self.product, "--json")
        self.assertTrue(any("Ambiguous STATUS.md" in message for message in resumed["warnings"]))
        self.assertNotIn("STATUS.md", resumed["resume_order"])

    def test_installed_readiness_rejects_partial_or_legacy_release_evidence(self):
        version = (self.installed / "VERSION").read_text(encoding="utf-8").strip()
        report = {"schema_version": 2, "version": version, "commit": "a" * 40,
                  "checks": [{"name": "Validate Skill", "conclusion": "success", "commit": "a" * 40,
                              "run_id": 1, "run_attempt": 1, "validation_scope": "full"}]}
        args = ["--channel", "beta", "--json"]
        self.assertEqual(self.cli("release_readiness.py", self.json_file("full-readiness", report), *args)["gate"], "PASS")
        report["checks"][0]["validation_scope"] = "partial"
        self.assertEqual(self.cli("release_readiness.py", self.json_file("partial-readiness", report), *args, expected=2)["gate"], "BLOCK")
        report["checks"][0]["validation_scope"] = "full"
        report.pop("schema_version")
        self.assertEqual(self.cli("release_readiness.py", self.json_file("legacy-readiness", report), *args, expected=2)["gate"], "BLOCK")

    def test_installed_design_decisions_survive_successor_task(self):
        from test_behavior_contract import contract, design_decision
        (self.product / "settings.txt").write_text("Proposed UI", encoding="utf-8")
        self.git("add", ".")
        self.git("commit", "-qm", "fixture")
        original = contract()
        original["design_decisions"] = [design_decision("primary-sample", "sample")]
        self.cli("project_state.py", "capture", "--root", self.product,
                 "--task-contract", self.json_file("design-first", original), "--json")
        next_task = dict(contract(), task_id="connect-workflow")
        source = self.json_file("design-next", next_task)
        planned = self.cli("execution_plan.py", "draft", "--root", self.product, "--task-contract", source, "--json")
        state = self.cli("project_state.py", "capture", "--root", self.product, "--task-contract", source, "--new-task", "--json")
        self.assertEqual(state["task_contract"], planned["task_contract"])
        self.assertEqual(state["task_contract"]["design_decisions"], original["design_decisions"])
        handoff = self.cli("project_state.py", "handoff", "--root", self.product, "--json")
        self.assertIn('"status": "proposed"', handoff["markdown"])
        resumed = self.cli("resume_context.py", "--root", self.product, "--json")
        self.assertEqual(resumed["local_state"]["project_state"]["task_contract"], state["task_contract"])
        observation = json.dumps({"description": "Synthetic rendered fixture matches the proposed sample",
                                  "method": "Fixture observation", "environment": "isolated installed route"})

        def complete(current, expected):
            path = self.json_file("design-completion-contract", current)
            receipt = self.cli("receipt_validation.py", "--root", self.product, "--task-contract", path,
                               "--requirement", "view", "--observation", observation)
            report = self.report(current, receipt)
            report["evidence"][0]["requirement_id"] = "view"
            return self.cli("completion_gate.py", self.json_file("design-report", report), "--root", self.product,
                            "--task-contract", path, "--json", expected=expected)

        self.assertIn("design_delivery", str(complete(state["task_contract"], 2)["failures"]))
        current = copy.deepcopy(state["task_contract"])
        current["design_delivery"] = {"mode": "accepted-ui", "decision_ids": ["primary-sample"], "criterion_ids": ["label"]}
        pending = complete(current, 2)
        self.assertEqual(pending["design_acceptance"]["pending_ids"], ["primary-sample"])
        current["design_decisions"][0].update(status="approved", authority={"kind": "visual-approval", "actor": "owner",
            "reference": "owner:sample-1", "statement": "Approve this sample for settings.txt"})
        self.cli("project_state.py", "capture", "--root", self.product,
                 "--task-contract", self.json_file("design-approved", current), "--json")
        self.assertTrue(complete(current, 0)["design_acceptance"]["rollout_design_ready"])

    def test_installed_reviewed_risk_survives_capture_handoff_resume_and_planning(self):
        (self.product / "settings.txt").write_text("Production authentication label\n", encoding="utf-8")
        self.git("add", ".")
        self.git("commit", "-qm", "fixture")
        old = self.contract(tier=3)
        old["objective"] = "Fix a production authentication documentation typo"
        old["specialist_assignment_ids"] = ["retained-review"]
        old_path = self.json_file("old-risk", old)
        first = self.cli("project_state.py", "capture", "--root", self.product, "--task-contract", old_path, "--json")
        before = Path(first["state_path"]).read_bytes()
        facts = {"operation": "tiny", "environment": "local", "data_sensitivity": "none",
                 "change_boundary": "local", "change_effect": "non-runtime",
                 "scope_evidence": "Inspected settings.txt: descriptive label spelling only; no operational, security or data behavior changes."}
        corrected = dict(copy.deepcopy(old), risk_tier=0, risk_facts=facts)
        corrected_path = self.json_file("reviewed-risk", corrected)
        self.cli("project_state.py", "capture", "--root", self.product, "--task-contract", corrected_path, "--json", expected=2)
        self.assertEqual(Path(first["state_path"]).read_bytes(), before)
        reason = "Head inspected the retained task: prior tier came only from incidental production/authentication signals."
        (self.product / "settings.txt").unlink()
        failure = self.cli("project_state.py", "capture", "--root", self.product, "--task-contract", corrected_path,
                           "--reclassify-risk", reason, "--json", expected=2)
        self.assertIn("current routing", failure["error"])
        self.assertEqual(Path(first["state_path"]).read_bytes(), before)
        (self.product / "settings.txt").write_text("Production authentication label\n", encoding="utf-8")
        state = self.cli("project_state.py", "capture", "--root", self.product, "--task-contract", corrected_path,
                         "--reclassify-risk", reason, "--json")
        self.assertEqual(state["task_contract"], corrected)
        self.assertEqual(state["contract_revisions"][-1]["previous_contract"], old)
        self.assertEqual(state["contract_reconciliation"]["kind"], "incidental-risk-reclassification")
        self.assertFalse(state["contract_reconciliation"]["authorization_verified"])
        self.assertEqual(state["acceptance"]["gate"], "UNVERIFIED")
        handoff = self.cli("project_state.py", "handoff", "--root", self.product, "--write-local", "--json")
        self.assertIn("Risk reclassification: " + reason, handoff["markdown"])
        self.assertIn("retained-review", handoff["markdown"])
        resumed = self.cli("resume_context.py", "--root", self.product, "--json")
        self.assertEqual(resumed["local_state"]["project_state"]["task_contract"], corrected)
        plan = self.cli("execution_plan.py", "draft", "--root", self.product, "--task-contract", corrected_path, "--json")
        self.assertEqual(plan["planning_basis"]["risk_tier"], 0)
        self.assertFalse(plan["execution_plan_required"])
        args = [item for key, value in facts.items() for item in ("--risk-" + key.replace("_", "-"), value)]
        route = self.cli("context_router.py", "--root", self.product, "--task", old["objective"],
                         "--path", "settings.txt", *args, "--json")
        self.assertEqual(route["task"]["risk"]["tier"], 0)
        # General reconciliation cannot strip later-confirmed material risk.
        known = dict(copy.deepcopy(corrected), risk_tier=3,
                     risk_facts=dict(facts, operation="auth", change_effect="behavioral"))
        self.cli("project_state.py", "capture", "--root", self.product,
                 "--task-contract", self.json_file("known-risk", known), "--json")
        replacement = dict(copy.deepcopy(corrected), risk_tier=3)
        failure = self.cli("project_state.py", "capture", "--root", self.product,
                           "--task-contract", self.json_file("weakened-risk", replacement),
                           "--accept-contract-change", "Attempt to discard known auth effects", "--json", expected=2)
        self.assertIn("known material risk", failure["error"])

    def test_installed_light_specialist_route_and_preparation(self):
        (self.product / "Button.tsx").write_text("export const Label = () => <span>Save</span>;", encoding="utf-8")
        facts = ["--risk-operation", "tiny", "--risk-environment", "local", "--risk-data-sensitivity", "none",
                 "--risk-change-boundary", "local", "--guidance-evidence",
                 "Inspected the accepted design and diff: label spelling only; behavior, accessibility and contracts preserved."]
        args = ["--root", self.product, "--task", "Correct label spelling", "--path", "Button.tsx",
                "--stage", "build", "--context-concern", "ui", *facts, "--json"]
        route = self.cli("context_router.py", *args)
        self.assertFalse(route["required_specialists"][0]["handoff_required"])
        plan = self.cli("execution_plan.py", "draft", *args)
        self.assertEqual(plan["specialist_assignments"], [])
        self.assertEqual(plan["specialist_guidance"][0]["participation"], "guidance-only")
        contextual = ["--context-concern", "rtl", "--context-concern", "responsive",
                      "--domain-effect", "rtl=preserved", "--domain-effect", "responsive=preserved"]
        route = self.cli("context_router.py", *args, *contextual)
        plan = self.cli("execution_plan.py", "draft", *args, *contextual)
        self.assertFalse(route["required_specialists"][0]["handoff_required"])
        self.assertEqual(plan["specialist_assignments"], [])
        changed = [*contextual[:-1], "responsive=changed"]
        self.assertTrue(self.cli("context_router.py", *args, *changed)["required_specialists"][0]["handoff_required"])
        # The same existing offline fixture calls prepare/assign public entrypoints,
        # loading runtime modules exclusively from this extracted package.
        program = textwrap.dedent('''
            import importlib, sys
            from pathlib import Path
            installed, tests = map(Path, sys.argv[1:])
            sys.path.insert(0, str(installed / "scripts"))
            modules = [importlib.import_module(name) for name in ("specialist_manager", "specialist_handoff")]
            assert all(Path(m.__file__).resolve().is_relative_to(installed) for m in modules)
            sys.path.append(str(tests))
            import test_specialists as routing
            routing.ROOT = installed
            case = routing.SpecialistTests()
            try:
                case.setUp()
                case.test_router_and_plan_keep_guidance_separate_and_incomplete_inspection_formal()
                case.test_daily_inventory_reports_unused_failure_without_blocking_backend()
            finally:
                case.doCleanups()
            import test_handoffs as fixtures
            fixtures.ROOT = installed
            case = fixtures.HandoffTests()
            try:
                case.setUp()
                case.test_preparation_reuses_only_the_same_assignment_without_duplicate_upstream_checks()
            finally:
                case.doCleanups()
        ''')
        process = subprocess.run([sys.executable, "-X", "utf8", "-c", program, str(self.installed), str(ROOT / "tests")],
                                 cwd=self.product, env=self.env, capture_output=True, text=True, encoding="utf-8", timeout=60)
        self.assertEqual(process.returncode, 0, process.stdout + process.stderr)

    def test_installed_assignment_isolation_uses_retained_resources_after_default_update(self):
        program = textwrap.dedent('''
            import importlib, sys
            from pathlib import Path
            installed, tests = map(Path, sys.argv[1:])
            sys.path.insert(0, str(installed / "scripts"))
            for name in ("specialist_manager", "specialist_handoff", "assignment_runtime", "resume_context"):
                assert Path(importlib.import_module(name).__file__).resolve().is_relative_to(installed)
            sys.path.append(str(tests))
            import test_handoffs as fixtures
            fixtures.ROOT = installed
            case = fixtures.HandoffTests()
            try:
                case.setUp()
                case.test_isolated_runtime_two_projects_use_actual_old_and_new_resources()
            finally:
                case.doCleanups()
        ''')
        process = subprocess.run([sys.executable, "-X", "utf8", "-c", program, str(self.installed), str(ROOT / "tests")],
                                 cwd=self.product, env=self.env, capture_output=True, text=True, encoding="utf-8", timeout=60)
        self.assertEqual(process.returncode, 0, process.stdout + process.stderr)

    def test_portable_release_gate_blocks_without_installed_native_trivy(self):
        self.env["PATH"] = str(self.home / "no-executables")
        result = self.cli("trivy_compat.py", "--release-target", self.product,
                          "--output", self.home / "security/report.json", "--json", expected=2)
        self.assertEqual(result["gate"], "BLOCK")
        self.assertFalse(result["release_scan_verified"])

    def test_installed_dependency_cli_enforces_selected_version_and_license_policy(self):
        # Execute the installed entrypoint with deterministic providers, without network or source imports.
        code = textwrap.dedent('''
            import json, sys
            from unittest import mock
            from pathlib import Path
            sys.path.insert(0, sys.argv[1])
            import dependency_guard as guard
            metadata = json.loads(sys.argv[2])
            package = {"license": "MIT", "repository": "https://example.test/latest",
                       "dist-tags": {"latest": "2.0.0"}, "versions": {"1.0.0": metadata}}
            sys.argv = [str(Path(guard.__file__)), "npm", "fixture", "--version", "1.0.0",
                        "--necessity", "required", "--purpose", "Protocol parser",
                        "--allow-license", "MIT", "--skip-deps-dev", "--skip-repo-health", "--json"]
            with mock.patch.object(guard, "http_json", return_value=package) as registry, \\
                 mock.patch.object(guard, "osv_lookup", return_value={"checked": True, "vulnerabilities": []}):
                result = guard.main()
                registry.assert_called_once_with("https://registry.npmjs.org/fixture")
            raise SystemExit(result)
        ''')
        for metadata, decision, exit_code in [
            ({}, "REVIEW REQUIRED", 1),
            ({"license": "MIT AND GPL-3.0-only", "repository": "https://example.test/v1"}, "REVIEW REQUIRED", 1),
            ({"license": "GPL-3.0-only", "repository": "https://example.test/v1"}, "REVIEW REQUIRED", 1),
            ({"license": "MIT OR GPL-3.0-only", "repository": "https://example.test/v1"}, "ACCEPT", 0),
        ]:
            with self.subTest(metadata=metadata):
                process = subprocess.run(
                    [sys.executable, "-X", "utf8", "-c", code, str(self.installed / "scripts"), json.dumps(metadata)],
                    cwd=self.product, env=self.env, capture_output=True, text=True, encoding="utf-8", timeout=60,
                )
                self.assertEqual(process.returncode, exit_code, process.stdout + process.stderr)
                report = json.loads(process.stdout)
                self.assertEqual(report["decision"], decision)
                self.assertEqual(report["evidence"]["registry"]["metadata_version"], "1.0.0")
                if not metadata:
                    self.assertTrue({"license.missing", "provenance.repository_missing"}
                                    <= {s["code"] for s in report["signals"]})

    def git(self, *args):
        return subprocess.run(["git", *args], cwd=self.product, check=True, capture_output=True)

    def test_installed_integration_stage_routes_do_not_invent_publication_evidence(self):
        code = textwrap.dedent('''
            import sys
            from unittest import mock
            sys.path.insert(0, sys.argv[1])
            import integration_guard as guard
            sys.argv = [guard.__file__, *sys.argv[2:]]
            with mock.patch.object(guard, "run", return_value=(0, "fixture-head")), \\
                 mock.patch.object(guard.github_traceability, "detect", return_value={}), \\
                 mock.patch.object(guard.graph_provider, "status", return_value={
                     "available": True, "graph_exists": True, "stale": True, "fresh": False}), \\
                 mock.patch.object(guard.shutil, "which", side_effect=lambda name: "git" if name == "git" else None):
                raise SystemExit(guard.main())
        ''')
        cases = [([], 0, "WARN", "NOT_CHECKED"),
                 (["--operation", "development", "--graph-use", "source"], 0, "WARN", "NOT_CHECKED"),
                 (["--operation", "development", "--graph-use", "authoritative"], 2, "FAIL", "NOT_CHECKED"),
                 (["--operation", "publication", "--graph-use", "source"], 2, "FAIL", "BLOCK"),
                 (["--operation", "publication", "--graph-use", "source", "--release-target", str(self.product),
                   "--release-report", str(self.home / "private/scan.json")], 2, "FAIL", "BLOCK")]
        for args, expected, status, security_gate in cases:
            with self.subTest(args=args):
                process = subprocess.run(
                    [sys.executable, "-X", "utf8", "-c", code, str(self.installed / "scripts"),
                     "--root", str(self.product), "--tier", "3", "--json", *args],
                    cwd=self.product, env=self.env, capture_output=True, text=True, encoding="utf-8", timeout=60,
                )
                self.assertEqual(process.returncode, expected, process.stdout + process.stderr)
                result = json.loads(process.stdout)
                self.assertEqual(result["status"], status)
                self.assertEqual(result["publication_security_gate"], security_gate)
                self.assertFalse(result["release_scan_verified"])
                self.assertFalse(result["task_evidence_checked"])
        self.assertFalse((self.product / ".vibe").exists())
        self.assertFalse((self.home / "private/scan.json").exists())

    def test_installed_wordpress_cli_preserves_long_state_with_stderr_warnings(self):
        source = self.product / "plugin-source"
        source.mkdir()
        (source / "demo.php").write_text("<?php\n/* Plugin Name: Demo\nVersion: 1.0.0\n"
                                         "Requires at least: 7.2\nRequires PHP: 8.3\n*/\n", encoding="utf-8")
        artifact = self.home / "demo.zip"
        packaged = self.cli("wordpress_artifact.py", "package", "--source-root", source,
                            "--output", artifact, "--slug", "demo", "--json")
        code = textwrap.dedent('''
            import json, subprocess, sys
            from unittest import mock
            sys.path.insert(0, sys.argv[1])
            import wordpress_artifact as wp
            plugins = [{"name": "demo", "status": "inactive"}] + [
                {"name": "other-" + str(i), "status": "active"} for i in range(150)]
            def run(command, **kwargs):
                if "list" in command:
                    stdout = json.dumps(plugins)
                elif "eval" in command:
                    stdout = '{"wordpress":"7.2","php":"8.3.0"}'
                elif "get" in command:
                    stdout = "1.0.0\\n"
                else:
                    stdout = "Success"
                return subprocess.CompletedProcess(command, 0, stdout, "PHP Warning: fixture diagnostic")
            sys.argv = ["wordpress_artifact.py", "runtime-check", "--artifact", sys.argv[2],
                        "--wordpress-root", sys.argv[3], "--wp-bin", "fixture-wp", "--json"]
            with mock.patch.object(wp.shutil, "which", return_value="fixture-wp"), \\
                 mock.patch.object(wp.subprocess, "run", side_effect=run):
                raise SystemExit(wp.main())
        ''')
        process = subprocess.run(
            [sys.executable, "-X", "utf8", "-c", code, str(self.installed / "scripts"), str(artifact), str(self.product)],
            cwd=self.product, env=self.env, capture_output=True, text=True, encoding="utf-8", timeout=60,
        )
        self.assertEqual(process.returncode, 0, process.stdout + process.stderr)
        result = json.loads(process.stdout)
        self.assertTrue(result["ok"])
        self.assertEqual(result["artifact_sha256"], packaged["artifact_sha256"])
        self.assertEqual(result["installed_version"], "1.0.0")
        self.assertTrue(result["plugin_present_before"])
        self.assertFalse(result["fresh_plugin_install_checked"])
        self.assertFalse(result["data_freshness_verified"])
        self.assertGreater(len(result["steps"][0]["stdout"]), 4000)
        self.assertEqual(len(json.loads(result["steps"][0]["stdout"])), 151)
        self.assertIn("PHP Warning", result["steps"][0]["stderr"])

    def json_file(self, name, value):
        path = self.home / (name + ".json")
        path.write_text(json.dumps(value, ensure_ascii=False), encoding="utf-8")
        return str(path)

    def cli(self, script, *args, expected=0):
        process = subprocess.run([sys.executable, "-X", "utf8", str(self.installed / "scripts" / script), *map(str, args)],
                                 cwd=self.product, env=self.env, capture_output=True, text=True,
                                 encoding="utf-8", timeout=60)
        self.assertEqual(process.returncode, expected, process.stdout + process.stderr)
        return json.loads(process.stdout)

    def contract(self, tier=0, origin="manual", kind="manual-check"):
        return {"format": "vibe-task-contract", "schema_version": 1, "task_id": "portable-fixture",
                "objective": "Correct the fixture label", "scope": ["settings.txt"], "risk_tier": tier,
                "acceptance_criteria": [{"id": "label", "description": "The fixture contains the supplied label",
                    "required": True, "behavior": {"user_action": "Read the fixture", "expected_result": "See accepted"}}],
                "evidence_requirements": [{"id": "check", "criterion_ids": ["label"], "kind": kind,
                    "origin": origin, "required": True, "input_paths": ["settings.txt"], "input_excludes": []}]}

    def report(self, contract, result):
        receipt = result["receipt"]
        report = {"schema_version": 3, "task_id": contract["task_id"], "contract_sha256": receipt["contract_sha256"],
                "status": "Done", "risk_tier": contract["risk_tier"], "blockers": [],
                "acceptance_criteria": [dict(copy.deepcopy(contract["acceptance_criteria"][0]), met=True, evidence_ids=[receipt["id"]])],
                "evidence": [{"id": receipt["id"], "kind": receipt["kind"], "origin": receipt["origin"],
                    "result": receipt["result"], "required": True, "requirement_id": "check",
                    "receipt_ref": result["receipt_ref"], "receipt_sha256": result["receipt_sha256"]}]}
        if contract["risk_tier"] >= 2:
            report["commit"] = self.git("rev-parse", "HEAD").stdout.decode().strip()
        return report

    def test_installed_document_and_python_route_does_not_invent_runtime_or_specialists(self):
        (self.product / "scripts").mkdir()
        for name in ("README.md", "ROADMAP.md"):
            (self.product / name).write_text(
                "The output is a document.\n```js\ndocument.querySelector('button');\n```\n"
                "WooCommerce example: <?php /* Plugin Name: Example */\n", encoding="utf-8")
        (self.product / "scripts/validate_release.py").write_text("VALUE = 1\n", encoding="utf-8")
        args = ["--root", self.product, "--task",
                "Update repository guidance and Python validation; product UI changes are out of scope",
                "--path", "README.md", "--path", "ROADMAP.md",
                "--path", "scripts/validate_release.py", "--context-runtime", "python"]
        route = self.cli("context_router.py", *args, "--json")
        self.assertEqual(route["packs"], [])
        self.assertEqual(route["required_specialists"], [])
        self.assertEqual(route["integration_points"], [])
        plan = self.cli("execution_plan.py", "draft", *args, "--json")
        self.assertEqual(plan["specialist_assignments"], [])

    def test_bounded_routing_uses_installed_prefix_reader_and_surfaces_limitations(self):
        entry = self.product / "plugin.php"
        entry.write_text("<?php\n/* Plugin Name: Portable Prefix Fixture */\n" + " " * 70_000, encoding="utf-8")
        args = ["--root", self.product, "--task", "Update settings behavior", "--path", "plugin.php"]
        route = self.cli("context_router.py", *args, "--json")
        self.assertIn("wordpress", {row["name"] for row in route["packs"]})
        self.assertTrue(route["task"]["routing_uncertainties"])
        self.assertEqual(route["context_plan"]["inspection"]["scans"]["affected"]["bytes_read"], 65_536)
        plain = subprocess.run([sys.executable, "-X", "utf8", str(self.installed / "scripts/context_router.py"), *map(str, args)],
                               cwd=self.product, env=self.env, capture_output=True, text=True, encoding="utf-8", timeout=60)
        self.assertEqual(plain.returncode, 0, plain.stderr)
        self.assertIn("WARNING: affected inspection incomplete", plain.stdout)
        self.assertIn("Head must assess", plain.stdout)
        entry.write_text("<?php function report() { return 1; }\n" + " " * 70_000, encoding="utf-8")
        route = self.cli("context_router.py", *args, "--json")
        self.assertNotIn("wordpress", {row["name"] for row in route["packs"]})
        drafted = self.cli("execution_plan.py", "draft", *args, "--json")
        self.assertFalse(drafted["execution_plan_required"])
        self.assertTrue(drafted["context_plan"]["task"]["routing_uncertainties"])

    def test_installed_hidden_route_preserves_scoped_instructions_and_reports_missing_input(self):
        (self.product / ".github/workflows").mkdir(parents=True)
        for relative in ("AGENTS.md", ".github/AGENTS.md"):
            (self.product / relative).write_text("# Invariants\n- Keep required checks.\n", encoding="utf-8")
        (self.product / ".github/workflows/[check].yml").write_text("name: verify\non: push\n", encoding="utf-8")
        args = ["--root", self.product, "--task", "Update the workflow", "--path", "./.github/workflows/[check].yml", "--json"]
        route = self.cli("context_router.py", *args)
        self.assertIn(".github/AGENTS.md", route["context_plan"]["load"])
        self.assertGreater(route["context_plan"]["inspection"]["scans"]["affected"]["inspected_files"], 0)
        draft = self.cli("execution_plan.py", "draft", *args)
        self.assertIn(".github/AGENTS.md", draft["context_plan"]["context_plan"]["load"])
        missing = self.cli("context_router.py", "--root", self.product, "--task", "Inspect workflow", "--path", ".github/missing.yml", "--json")
        self.assertTrue(missing["task"]["routing_uncertainties"])

    def test_installed_root_ownership_blocks_conflicts_and_preserves_covered_drift(self):
        contract = self.contract()
        contract["scope"] = ["./"]
        contract_path = self.json_file("root-contract", contract)
        plan = self.cli("execution_plan.py", "draft", "--root", self.product,
                        "--task-contract", contract_path, "--path", "scripts/[id]/feature.py", "--json")
        self.assertEqual(plan["task_contract"], dict(contract, risk_tier=1))
        stale = self.cli("execution_plan.py", "validate", self.json_file("before-retention", plan),
                         "--task-contract", contract_path, "--json", expected=2)
        self.assertTrue(any("effective routed contract" in f for f in stale["failures"]))
        contract_path = self.json_file("retained-contract", dict(contract, risk_tier=1))
        self.cli("project_state.py", "capture", "--root", self.product, "--task-contract", contract_path, "--json")
        first = plan["workstreams"][0]
        first.update(id="root", owner="agent-a", scope=["."])
        plan["workstreams"].append(dict(copy.deepcopy(first), id="nested", owner="agent-b", scope=["./scripts"]))
        plan["coordination"]["recommended_parallelism"] = 2
        blocked = self.cli("execution_plan.py", "validate", self.json_file("overlap", plan),
                           "--task-contract", contract_path, "--json", expected=2)
        self.assertTrue(any("ownership scopes overlap" in f for f in blocked["failures"]))
        plan["workstreams"] = [first]
        plan["coordination"]["recommended_parallelism"] = 1
        plan_path = self.json_file("root-plan", plan)
        self.assertEqual(self.cli("execution_plan.py", "validate", plan_path, "--task-contract", contract_path, "--json")["gate"], "PASS")
        change = self.json_file("covered-change", {"changed_paths": ["scripts/[id]/feature.py"]})
        self.assertEqual(self.cli("execution_plan.py", "drift", plan_path, change, "--json")["gate"], "CONTINUE")
        first["scope"] = ["./scripts/backend"]
        plan["workstreams"].append(dict(copy.deepcopy(first), id="frontend", owner="agent-b", scope=["scripts/frontend"]))
        plan["coordination"]["recommended_parallelism"] = 2
        self.assertEqual(self.cli("execution_plan.py", "validate", self.json_file("disjoint", plan),
                                 "--task-contract", contract_path, "--json")["gate"], "PASS")

    def test_light_route_preserves_legacy_claims_without_forcing_receipts_or_plans(self):
        (self.product / "settings.txt").write_text("accepted", encoding="utf-8")
        self.git("add", ".")
        self.git("commit", "-qm", "light fixture")
        contract = dict(self.contract(), objective="Correct a typo in the fixture label")
        contract_path = self.json_file("contract", contract)
        plan = self.cli("execution_plan.py", "draft", "--root", self.product, "--task-contract", contract_path, "--json")
        self.assertFalse(plan["execution_plan_required"])
        self.assertEqual(plan["task_contract"], contract)
        self.assertEqual(plan["workstreams"][0]["criterion_ids"], ["label"])
        self.assertEqual(self.cli("execution_plan.py", "validate", self.json_file("plan", plan),
                                 "--task-contract", contract_path, "--json")["gate"], "PASS")
        legacy = {"schema_version": 2, "status": "Done", "risk_tier": 0, "blockers": [],
                  "acceptance_criteria": [dict(contract["acceptance_criteria"][0], met=True, evidence_ids=["read"])],
                  "evidence": [{"id": "read", "kind": "manual-check", "required": True, "result": "pass"}]}
        result = self.cli("completion_gate.py", self.json_file("legacy", legacy), "--json")
        self.assertFalse(result["receipt_verified"])
        # Seed an in-flight pre-receipt snapshot. Fresh structured tasks must
        # not acquire legacy eligibility from omitting the activation flag.
        saved = self.cli("project_state.py", "capture", "--root", self.product, "--task-contract", contract_path, "--json")
        self.assertEqual(saved["completion_schema"], 3)
        saved.pop("completion_schema")
        Path(saved["state_path"]).write_text(json.dumps(saved), encoding="utf-8")
        Path(saved["state_path"]).with_name("project-state-retained.json").unlink()
        handoff = self.cli("project_state.py", "handoff", "--root", self.product, "--task-contract", contract_path,
                           "--completion-report", self.json_file("legacy", legacy), "--write-local", "--json")
        self.assertEqual(handoff["state"]["acceptance"]["outcomes"][0]["status"], "reported-met")
        self.assertFalse(Path(handoff["handoff_path"]).is_relative_to(self.product))
        resumed = self.cli("resume_context.py", "--root", self.product, "--json")
        self.assertEqual(resumed["local_state"]["project_state"]["task_contract"], contract)
        self.assertEqual(sorted(p.name for p in self.product.iterdir()), [".git", "settings.txt"])

    def test_bound_route_reuses_stage_evidence_without_quotas_and_rejects_failed_stale_or_expanded_claims(self):
        relative = "src/[id]/settings.txt"
        source = self.product / relative
        source.parent.mkdir(parents=True)
        source.write_text("original", encoding="utf-8")
        (self.product / "check.py").write_text("from pathlib import Path\nassert Path(" + repr(relative) + ").read_text() == 'accepted'\n", encoding="utf-8")
        self.git("add", ".")
        self.git("commit", "-qm", "bound fixture")
        contract = self.contract(2, "collected", "integration")
        contract["schema_version"] = 2
        contract["verification_baseline"] = {"revision": self.git("rev-parse", "HEAD").stdout.decode().strip(), "paths": ["check.py"]}
        contract["scope"] = ["src", "check.py"]
        contract["evidence_requirements"][0]["input_paths"] = [relative, "check.py"]
        contract_path = self.json_file("contract", contract)
        args = ["run", "--root", self.product, "--task-contract", contract_path, "--requirement", "check", "--", sys.executable, "check.py"]
        failed = self.cli("evidence_capture.py", *args, expected=2)
        self.assertEqual(failed["receipt"]["result"], "fail")
        self.assertTrue(failed["receipt"]["process_started"])
        diagnostics = Path(failed["diagnostics_path"])
        self.assertFalse(diagnostics.is_relative_to(self.product))
        self.assertIn("AssertionError", json.loads(diagnostics.read_text(encoding="utf-8"))["stderr"]["text"])
        self.assertNotIn("AssertionError", json.dumps(failed))
        self.cli("completion_gate.py", self.json_file("failed", self.report(contract, failed)), "--task-contract", contract_path,
                 "--root", self.product, "--json", expected=2)
        source.write_text("accepted", encoding="utf-8")
        passed = self.cli("evidence_capture.py", *args)
        boundary = args.index("--")
        private = self.cli("evidence_capture.py", *args[:boundary], "--no-diagnostics", *args[boundary:])
        self.assertNotIn("log", private["receipt"])
        self.assertNotIn("diagnostics_path", private)
        report_path = self.json_file("report", self.report(contract, passed))
        complete_args = [report_path, "--task-contract", contract_path, "--root", self.product, "--json"]
        self.assertTrue(self.cli("completion_gate.py", *complete_args)["receipt_verified"])
        state = self.cli("project_state.py", "capture", "--root", self.product, "--task-contract", contract_path,
                         "--completion-report", report_path, "--json")
        self.assertEqual(state["completion_schema"], 3)
        self.assertTrue(state["acceptance"]["receipt_verified"])
        self.assertEqual(state["acceptance"]["verification_policy"], "outcome-and-obligation-v1")
        self.assertEqual(state["acceptance"]["completion_scope"], "retained-task-contract")
        receipt_bytes = Path(passed["receipt_path"]).read_bytes()
        for stage in ("build", "verify", "review"):
            plan = self.cli("execution_plan.py", "draft", "--root", self.product, "--task-contract", contract_path,
                            "--stage", stage, "--json")
            self.assertEqual(plan["task_contract"], contract)
            self.assertTrue(self.cli("project_state.py", "capture", "--root", self.product, "--json")["acceptance"]["receipt_verified"])
        self.assertEqual(Path(passed["receipt_path"]).read_bytes(), receipt_bytes)
        # Publication is an expanded outcome, not a relabeling of Build success.
        publication = copy.deepcopy(contract)
        publication["acceptance_criteria"].append({"id": "release", "description": "Final artifact passes required publication security checks", "required": True})
        publication["evidence_requirements"].append({"id": "release-scan", "criterion_ids": ["release"], "kind": "security-scan",
                                                   "origin": "collected", "required": True, "input_paths": [relative]})
        self.cli("completion_gate.py", report_path, "--task-contract", self.json_file("publication", publication),
                 "--root", self.product, "--json", expected=2)
        self.git("remote", "add", "origin", "https://example.invalid/owner/product.git")
        Path(state["state_path"]).write_text("{broken", encoding="utf-8")
        restored = self.cli("state_recovery.py", "repair", "--root", self.product, "--apply", "--json")
        self.assertEqual(restored["status"], "PASS")
        resumed = self.cli("resume_context.py", "--root", self.product, "--json")
        self.assertEqual(resumed["local_state"]["project_state"]["task_contract"], contract)
        self.assertTrue(resumed["local_state"]["project_state"]["acceptance"]["receipt_verified"])
        (self.product / "README.md").write_text("unrelated fixture note", encoding="utf-8")
        self.assertTrue(self.cli("completion_gate.py", *complete_args)["receipt_verified"])
        legacy = self.report(contract, passed)
        legacy["schema_version"] = 2
        self.cli("completion_gate.py", self.json_file("downgrade", legacy), "--task-contract", contract_path,
                 "--root", self.product, "--json", expected=2)
        source.write_text("stale", encoding="utf-8")
        self.cli("completion_gate.py", *complete_args, expected=2)
        resumed = self.cli("resume_context.py", "--root", self.product, "--json")
        self.assertFalse(resumed["local_state"]["project_state"]["acceptance"]["receipt_verified"])
        self.assertFalse(Path(passed["receipt_path"]).is_relative_to(self.product))
        (self.product / "check.py").write_text("assert True\n", encoding="utf-8")
        weakened = self.cli("evidence_capture.py", *args)
        rejected = self.cli("completion_gate.py", self.json_file("weakened", self.report(contract, weakened)),
                            "--task-contract", contract_path, "--root", self.product, "--json", expected=2)
        self.assertIn("integrity review", str(rejected["failures"]))

    def test_cross_boundary_specialist_uses_packed_runtime_and_separate_head_acceptance(self):
        # Reuse the existing offline specialist fixture, but preload every runtime
        # module from the extracted ZIP. No live freshness/model claims are made.
        program = textwrap.dedent('''
            import copy, importlib, json, os, subprocess, sys
            from pathlib import Path
            installed, tests = map(Path, sys.argv[1:])
            sys.path.insert(0, str(installed / "scripts"))
            names = ("behavior_contract", "completion_gate", "evidence_capture", "receipt_validation",
                     "specialist_manager", "specialist_handoff", "execution_plan", "local_workspace", "project_state")
            modules = [importlib.import_module(name) for name in names]
            assert all(Path(module.__file__).resolve().is_relative_to(installed) for module in modules)
            sys.path.append(str(tests))
            import test_handoffs as fixtures
            fixtures.ROOT = installed
            case = fixtures.HandoffTests()
            try:
                case.setUp()
                case.spec["shared_contracts"] = [{"id": "setting-response", "description": "Usage documentation preserves the setting response"}]
                start = case.start()
                returned = case.output(start)
                (case.root / "docs").mkdir()
                (case.root / "docs/usage.md").write_text("The setting response stays unchanged", encoding="utf-8")
                returned["changed_surfaces"].append({"path": "docs/usage.md", "action": "add"})
                returned["decisions"] = [{"description": "Preserve the documented response", "criterion_ids": ["setting"],
                                          "contract_refs": ["setting-response"], "rationale": "Inspected fixture documentation and setting check"}]
                def write(name, value):
                    path = case.base / (name + ".json")
                    path.write_text(json.dumps(value), encoding="utf-8")
                    return str(path)
                contract = write("contract", case.contract)
                report = write("report", case.report())
                def cli(script, args, expected):
                    process = subprocess.run([sys.executable, "-X", "utf8", str(installed / "scripts" / script), *args],
                                             cwd=case.root, env=dict(os.environ, PYTHONPATH=""), capture_output=True, text=True,
                                             encoding="utf-8", timeout=60)
                    assert process.returncode == expected, process.stdout + process.stderr
                    return json.loads(process.stdout)
                plan = cli("execution_plan.py", ["draft", "--root", str(case.root), "--task-contract", contract,
                           "--stage", "build", "--specialist-assignment", write("assignment", case.spec), "--json"], 0)
                assert plan["bound_specialist_assignments"][0]["criterion_ids"] == ["setting"]
                assert cli("execution_plan.py", ["validate", write("plan", plan), "--task-contract", contract, "--json"], 0)["gate"] == "PASS"
                dropped = copy.deepcopy(plan)
                dropped["bound_specialist_assignments"] = []
                assert cli("execution_plan.py", ["validate", write("dropped", dropped), "--task-contract", contract, "--json"], 2)["gate"] == "BLOCK"
                gate_args = [report, "--task-contract", contract, "--root", str(case.root), "--json"]
                assert cli("completion_gate.py", gate_args, 2)["gate"] == "BLOCK"
                review_args = ["review", "--root", str(case.root), "--task-contract", contract, "--assignment-id", "ui-build",
                               "--return", write("return", returned), "--evidence", write("evidence", case.evidence)]
                inspected = cli("specialist_handoff.py", review_args, 2)
                assert inspected["gate"] == "UNVERIFIED" and not inspected["accepted"]
                assert inspected["review"]["scope_reconciliation_paths"] == ["docs/usage.md"]
                decision = case.decision(returned, inspected)
                assert cli("specialist_handoff.py", review_args + ["--decision", write("decision", decision)], 2)["gate"] == "BLOCK"
                decision["scope_reconciliations"] = [{"path": "docs/usage.md", "reason": "Documentation is within the retained task and existing authority"}]
                decision["contract_decisions"] = [{"id": "setting-response", "status": "compatible", "reason": "Fixture documentation preserves the checked response"}]
                assert cli("specialist_handoff.py", review_args + ["--decision", write("decision", decision)], 0)["accepted"]
                assert cli("completion_gate.py", gate_args, 0)["receipt_verified"]
                (case.root / "src/value.txt").write_text("stale", encoding="utf-8")
                assert cli("completion_gate.py", gate_args, 2)["gate"] == "BLOCK"
                revision_case = fixtures.HandoffTests()
                try:
                    revision_case.setUp()
                    revision_case.test_accepted_specialist_reopens_after_revision_with_new_receipts_and_acceptance()
                finally:
                    revision_case.doCleanups()
                reassessment_case = fixtures.HandoffTests()
                try:
                    reassessment_case.setUp()
                    reassessment_case.test_same_contract_reassessment_requires_fresh_evidence_and_preserves_history()
                finally:
                    reassessment_case.doCleanups()
                print(json.dumps({"installed_runtime": True, "head_acceptance": True, "stale_blocked": True}))
            finally:
                case.doCleanups()
        ''')
        process = subprocess.run([sys.executable, "-X", "utf8", "-c", program, str(self.installed), str(ROOT / "tests")],
                                 cwd=self.product, env=self.env, capture_output=True, text=True, encoding="utf-8", timeout=90)
        self.assertEqual(process.returncode, 0, process.stdout + process.stderr)
        self.assertEqual(json.loads(process.stdout), {"installed_runtime": True, "head_acceptance": True, "stale_blocked": True})


if __name__ == "__main__":
    unittest.main()
