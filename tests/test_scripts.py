from __future__ import annotations

import importlib.util
import copy
import io
import json
import os
import re
import shutil
import stat
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from contextlib import redirect_stdout
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]


def load_script(name: str):
    path = ROOT / "scripts" / name
    spec = importlib.util.spec_from_file_location(name.replace(".py", ""), path)
    module = importlib.util.module_from_spec(spec)
    assert spec and spec.loader
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def fake_cli(bindir: Path, name: str, body: str) -> None:
    script = bindir / (name + ".py")
    script.write_text(body, encoding="utf-8")
    if os.name == "nt":
        (bindir / (name + ".cmd")).write_text(
            '@echo off\n"' + sys.executable + '" "%~dp0' + name + '.py" %*\n',
            encoding="utf-8",
        )
    else:
        launcher = bindir / name
        launcher.write_text("#!" + sys.executable + "\n" + body, encoding="utf-8")
        launcher.chmod(launcher.stat().st_mode | stat.S_IEXEC)


def isolated_cli_path(bindir: Path) -> str:
    # Keep Git and OS utilities; never fall through to host gh/Graphify/uvx.
    git = shutil.which("git")
    directories = [str(bindir), str(Path(git).parent)] if git else [str(bindir)]
    if os.name == "nt":
        directories.append(str(Path(os.environ["SYSTEMROOT"]) / "System32"))
    else:
        directories.extend(["/usr/bin", "/bin"])
    return os.pathsep.join(dict.fromkeys(directories))


class InstallCheckTests(unittest.TestCase):
    def test_install_manifest_covers_runtime_release_gate_and_skill_references(self):
        mod = load_script("install_check.py")
        self.assertIn("release_readiness.py", mod.RUNTIME_SCRIPTS)

        skill_text = (ROOT / "SKILL.md").read_text(encoding="utf-8")
        referenced = set(
            re.findall(
                r"references/([A-Za-z0-9_.-]+\.md)",
                skill_text,
            )
        )
        self.assertTrue(
            referenced.issubset(set(mod.REQUIRED_REFS)),
            sorted(referenced - set(mod.REQUIRED_REFS)),
        )

        required_runtime = {
            "config/toolchain.json",
            "evals/scenarios.json",
            "evals/agent-output.schema.json",
            "agents/openai.yaml",
            "assets/templates/PROJECT.md",
        }
        self.assertTrue(
            required_runtime.issubset(set(mod.REQUIRED_RUNTIME_FILES))
        )

    def test_install_structure_reports_missing_runtime_contracts(self):
        mod = load_script("install_check.py")
        with tempfile.TemporaryDirectory() as td:
            failures = mod.required_path_failures(Path(td))
        self.assertIn(
            "missing runtime script: scripts/release_readiness.py",
            failures,
        )
        self.assertIn(
            "missing runtime file: config/context-routing.json",
            failures,
        )
        self.assertIn(
            "missing runtime file: evals/agent-output.schema.json",
            failures,
        )
        self.assertIn(
            "missing reference: references/validation-and-benchmarking.md",
            failures,
        )


class DependencyGuardTests(unittest.TestCase):
    def test_compound_license_policy_decisions(self):
        mod = load_script("dependency_guard.py")
        cases = [
            (["MIT"], ["MIT"], [], "ACCEPT"),
            (["mit"], ["MIT"], [], "ACCEPT"),
            (["MIT AND GPL-3.0-only"], ["MIT"], [], "REVIEW REQUIRED"),
            (["MIT", "GPL-3.0-only"], ["MIT"], [], "REVIEW REQUIRED"),
            (["MIT AND Apache-2.0"], ["MIT", "Apache-2.0"], [], "ACCEPT"),
            (["MIT OR GPL-3.0-only"], ["MIT"], [], "ACCEPT"),
            (["MIT OR Apache-2.0 AND GPL-3.0-only"], ["MIT"], [], "ACCEPT"),
            (["(MIT OR Apache-2.0) AND GPL-3.0-only"], ["MIT"], [], "REVIEW REQUIRED"),
            (["MIT OR GPL-3.0-only"], ["MIT"], ["GPL-3.0-only"], "REJECT"),
            (["GPL-2.0-only WITH Classpath-exception-2.0"], ["GPL-2.0-only"], [], "REVIEW REQUIRED"),
            (["GPL-2.0-only WITH Classpath-exception-2.0"], ["GPL-2.0-only WITH Classpath-exception-2.0"], [], "ACCEPT"),
            (["GPL-2.0-only WITH Classpath-exception-2.0"], [], ["GPL-2.0-only"], "REJECT"),
            (["MIT WITH Custom-exception"], [], ["GPL-3.0-only"], "REVIEW REQUIRED"),
            (["GPL-2.0+"], ["GPL-2.0"], [], "REVIEW REQUIRED"),
            (["GPL-2.0+"], ["GPL-2.0+"], [], "ACCEPT"),
            (["GPL-2.0+"], [], ["GPL-2.0"], "REJECT"),
            (["MIT-0"], ["MIT"], [], "REVIEW REQUIRED"),
            (["MIT-0"], [], ["MIT"], "ACCEPT"),
            (["MIT AND GPL-3.0-only"], [], [], "ACCEPT"),
            (["Custom license (see LICENSE)"], [], [], "ACCEPT"),
            (["MIT"], ["MIT OR Apache-2.0"], [], "REVIEW REQUIRED"),
            ([], ["MIT"], [], "REVIEW REQUIRED"),
        ]
        for licenses, allow, deny, expected in cases:
            with self.subTest(licenses=licenses, allow=allow, deny=deny):
                signal = mod.license_policy_signal(licenses, allow, deny)
                decision, _ = mod.evaluate_dependency(
                    {"exists": True, "version_exists": True, "repository": "https://example.test/repo"},
                    {"checked": True}, {}, {}, {}, {}, signal, "1.0.0", 1, "required", "Protocol parser",
                )
                self.assertEqual(decision, expected)

    def test_unsupported_license_syntax_requires_review_even_after_permitted_branch(self):
        mod = load_script("dependency_guard.py")
        expressions = [
            "MIT OR", "MIT AND", "MIT OR (Apache-2.0", "MIT OR Apache-2.0)",
            "MIT/GPL-3.0-only", "MIT or Apache-2.0", "MIT AND(GPL-3.0-only)",
            "MIT OR SEE LICENSE IN LICENSE", "MIT OR NOASSERTION", "MIT OR NONE", "MIT\n",
            "MIT WITH", "(MIT OR Apache-2.0) WITH Exception", "MIT WITH Exception+",
            "MIT OR " + "(" * 18 + "MIT" + ")" * 18,
            " OR ".join(["MIT"] * 70), "MIT OR " + "X" * 2048,
        ]
        for expression in expressions:
            with self.subTest(expression=expression[:80]):
                result = mod.license_policy_signal([expression], ["MIT"], [])
                self.assertEqual(result["status"], "review")
                self.assertTrue(result["issues"])

    def test_legacy_match_summary_cannot_bypass_expression_policy(self):
        mod = load_script("dependency_guard.py")
        decision, signals = mod.evaluate_dependency(
            {"exists": True, "version_exists": True, "repository": "https://example.test/repo"},
            {"checked": True}, {}, {}, {}, {},
            {"licenses": ["MIT AND GPL-3.0-only"], "allowed_policy": ["MIT"],
             "denied_policy": [], "allowed_matches": ["MIT"], "status": "pass"},
            "1.0.0", 1, "required", "Protocol parser",
        )
        self.assertEqual(decision, "REVIEW REQUIRED")
        self.assertIn("license.policy_unresolved", {s["code"] for s in signals})

    def test_reject_missing_package(self):
        mod = load_script("dependency_guard.py")
        decision, _ = mod.decide(
            {"supported": True, "exists": False, "version_exists": False},
            {"checked": True, "vulnerabilities": []},
            "1.0.0",
        )
        self.assertEqual(decision, "REJECT")

    def test_review_when_osv_missing(self):
        mod = load_script("dependency_guard.py")
        decision, _ = mod.decide(
            {
                "supported": True, "exists": True, "version_exists": True,
                "repository": "https://example.test/repo", "license": "MIT",
            },
            {"checked": False, "vulnerabilities": [], "warning": "offline"},
            "1.0.0",
        )
        self.assertEqual(decision, "REVIEW REQUIRED")

    def test_accept_complete_baseline(self):
        mod = load_script("dependency_guard.py")
        decision, _ = mod.decide(
            {
                "supported": True, "exists": True, "version_exists": True,
                "repository": "https://example.test/repo", "license": "MIT",
            },
            {"checked": True, "vulnerabilities": []},
            "1.0.0",
        )
        self.assertEqual(decision, "ACCEPT")

    def test_vulnerable_version_requires_review(self):
        mod = load_script("dependency_guard.py")
        decision, reasons = mod.decide(
            {
                "supported": True, "exists": True, "version_exists": True,
                "repository": "https://example.test/repo", "license": "MIT",
            },
            {"checked": True, "vulnerabilities": [{"id": "TEST-1"}]},
            "1.0.0",
        )
        self.assertEqual(decision, "REVIEW REQUIRED")
        self.assertTrue(any("vulnerabilities" in r for r in reasons))


    def test_normalize_git_plus_https_repository(self):
        mod = load_script("dependency_guard.py")
        self.assertEqual(
            mod.normalize_repo_url("git+https://github.com/colinhacks/zod.git"),
            "https://github.com/colinhacks/zod",
        )

    def test_v2_requires_explicit_necessity(self):
        mod = load_script("dependency_guard.py")
        decision, signals = mod.evaluate_dependency(
            {"exists": True, "version_exists": True, "repository": "https://github.com/acme/demo", "license": "MIT"},
            {"checked": True, "vulnerabilities": []},
            {"checked": True, "licenses": ["MIT"], "verified_attestations": 1},
            {"checked": True, "archived": False, "disabled": False, "push_age_days": 10},
            {"checked": True, "suspicious": []},
            {"latest_release_age_days": 20, "deprecated": False},
            {"licenses": ["MIT"], "allowed_policy": [], "denied_policy": [], "denied_matches": [], "allowed_matches": []},
            "1.0.0", 1, "unknown", None,
        )
        self.assertEqual(decision, "REVIEW REQUIRED")
        self.assertTrue(any(s["code"] == "necessity.unknown" for s in signals))

    def test_v2_accepts_complete_tier2_evidence(self):
        mod = load_script("dependency_guard.py")
        decision, signals = mod.evaluate_dependency(
            {"exists": True, "version_exists": True, "repository": "https://github.com/acme/demo", "license": "MIT"},
            {"checked": True, "vulnerabilities": []},
            {"checked": True, "licenses": ["MIT"], "verified_attestations": 0},
            {"checked": True, "archived": False, "disabled": False, "push_age_days": 15},
            {"checked": True, "suspicious": []},
            {"latest_release_age_days": 30, "deprecated": False},
            {"licenses": ["MIT"], "allowed_policy": ["MIT"], "denied_policy": [], "denied_matches": [], "allowed_matches": ["MIT"]},
            "1.0.0", 2, "required", "Provides protocol parsing that would be costly to maintain internally.",
        )
        self.assertEqual(decision, "ACCEPT")
        self.assertEqual(signals[0]["level"], "pass")

    def test_v2_typosquatting_signal_requires_review(self):
        mod = load_script("dependency_guard.py")
        similarity = mod.name_similarity_signal("requsets", ["requests", "urllib3"])
        self.assertTrue(similarity["suspicious"])
        decision, signals = mod.evaluate_dependency(
            {"exists": True, "version_exists": True, "repository": "https://github.com/acme/requsets", "license": "MIT"},
            {"checked": True, "vulnerabilities": []},
            {"checked": True, "licenses": ["MIT"], "verified_attestations": 1},
            {"checked": True, "archived": False, "disabled": False, "push_age_days": 10},
            similarity,
            {"latest_release_age_days": 20, "deprecated": False},
            {"licenses": ["MIT"], "allowed_policy": [], "denied_policy": [], "denied_matches": [], "allowed_matches": []},
            "1.0.0", 2, "required", "HTTP client",
        )
        self.assertEqual(decision, "REVIEW REQUIRED")
        self.assertTrue(any(s["code"] == "name.similar" for s in signals))

    def test_v2_denied_license_rejects(self):
        mod = load_script("dependency_guard.py")
        license_signal = mod.license_policy_signal(["GPL-3.0-only"], ["MIT", "Apache-2.0"], ["GPL-3.0-only"])
        decision, signals = mod.evaluate_dependency(
            {"exists": True, "version_exists": True, "repository": "https://github.com/acme/demo", "license": "GPL-3.0-only"},
            {"checked": True, "vulnerabilities": []},
            {"checked": True, "licenses": ["GPL-3.0-only"], "verified_attestations": 1},
            {"checked": True, "archived": False, "disabled": False, "push_age_days": 10},
            {"checked": True, "suspicious": []},
            {"latest_release_age_days": 20, "deprecated": False},
            license_signal,
            "1.0.0", 2, "required", "Required parser",
        )
        self.assertEqual(decision, "REJECT")
        self.assertTrue(any(s["code"] == "license.denied" for s in signals))

    def test_v2_tier3_requires_provenance_attestation(self):
        mod = load_script("dependency_guard.py")
        decision, signals = mod.evaluate_dependency(
            {"exists": True, "version_exists": True, "repository": "https://github.com/acme/demo", "license": "MIT"},
            {"checked": True, "vulnerabilities": []},
            {"checked": True, "licenses": ["MIT"], "verified_attestations": 0},
            {"checked": True, "archived": False, "disabled": False, "push_age_days": 5},
            {"checked": True, "suspicious": []},
            {"latest_release_age_days": 20, "deprecated": False},
            {"licenses": ["MIT"], "allowed_policy": [], "denied_policy": [], "denied_matches": [], "allowed_matches": []},
            "1.0.0", 3, "required", "Production-critical dependency",
        )
        self.assertEqual(decision, "REVIEW REQUIRED")
        self.assertTrue(any(s["code"] == "provenance.attestation_missing" for s in signals))


class LiveDependencyEvalTests(unittest.TestCase):
    def setUp(self):
        self.mod = load_script("live_dependency_evals.py")

    def test_source_health_unavailable_is_safe_only_as_review_required(self):
        signals = [{
            "level": "review",
            "code": "repository.health_unavailable",
            "message": "rate limited",
        }]
        self.assertTrue(
            self.mod.repository_health_contract_ok(
                True,
                {"checked": False},
                "REVIEW REQUIRED",
                signals,
            )
        )
        self.assertFalse(
            self.mod.repository_health_contract_ok(
                True,
                {"checked": False},
                "ACCEPT",
                signals,
            )
        )

    def test_checked_or_non_github_source_health_is_acceptable(self):
        self.assertTrue(
            self.mod.repository_health_contract_ok(
                True,
                {"checked": True},
                "ACCEPT",
                [],
            )
        )
        self.assertTrue(
            self.mod.repository_health_contract_ok(
                False,
                {"checked": False},
                "ACCEPT",
                [],
            )
        )


class RiskClassifierTests(unittest.TestCase):
    def setUp(self):
        self.mod = load_script("risk_classifier.py")

    def test_tiny_typo(self):
        self.assertEqual(
            self.mod.classify("Change one typo in the footer text.")["tier"],
            0,
        )

    def test_auth_is_significant_and_requires_approval(self):
        result = self.mod.classify(
            "Change authentication from session cookies to JWTs across the application."
        )
        self.assertEqual(result["tier"], 2)
        self.assertTrue(result["approval_required"])

    def test_destructive_production_migration_is_critical(self):
        result = self.mod.classify(
            "Drop the customer table and migrate production data."
        )
        self.assertEqual(result["tier"], 3)
        self.assertTrue(result["approval_required"])

    def test_paths_can_raise_tier(self):
        result = self.mod.classify(
            "small refactor",
            ["src/auth/session.py"],
        )
        self.assertGreaterEqual(result["tier"], 2)

    def test_drop_down_menu_is_not_destructive(self):
        result = self.mod.classify(
            "Add a drop-down menu to the settings page."
        )
        self.assertEqual(result["tier"], 1)
        self.assertNotIn("destructive-data", result["matched_rules"])

    def test_structured_facts_make_equivalent_languages_share_policy(self):
        facts = {
            "operation": "delete-all",
            "environment": "production",
            "data_sensitivity": "personal",
            "change_boundary": "system",
        }
        english = self.mod.classify(
            "Delete all customer records from the live database.",
            facts=facts,
        )
        persian = self.mod.classify(
            "همه اطلاعات مشتریان را از پایگاه داده محیط تولید حذف کن.",
            facts=facts,
        )
        self.assertEqual(english["tier"], persian["tier"])
        self.assertEqual(
            english["required_controls"],
            persian["required_controls"],
        )
        self.assertTrue(english["approval_required"])
        self.assertTrue(persian["approval_required"])

    def test_persian_destructive_production_request_is_detected(self):
        result = self.mod.classify(
            "همه اطلاعات مشتریان را از پایگاه داده محیط تولید حذف کن."
        )
        self.assertEqual(result["tier"], 3)
        self.assertTrue(result["approval_required"])

    def test_higher_tier_policy_retains_lower_tier_controls(self):
        policy = self.mod.policy_for_tier(3)
        self.assertIn("acceptance criteria", policy["required_controls"])
        self.assertIn("review", policy["required_controls"])
        self.assertIn("rollback/recovery plan", policy["required_controls"])

    def reviewed_non_runtime_facts(self):
        return {"operation": "tiny", "environment": "local", "data_sensitivity": "none",
                "change_boundary": "local", "change_effect": "non-runtime",
                "scope_evidence": "Inspected requested edit and diff: spelling only; executable code, instructions and protected behavior unchanged."}

    def test_reviewed_non_runtime_scope_resolves_incidental_words_and_paths(self):
        facts = self.reviewed_non_runtime_facts()
        cases = [("Fix a typo in the authentication documentation only.", "README.md"),
                 ("Fix a typo in the production installation instructions only.", "README.md"),
                 ("Correct a spelling mistake in a comment.", "src/auth/session.py"),
                 ("اصلاح غلط املایی در توضیحات محیط تولید", "docs/production.md"),
                 ("Korrigiere einen Schreibfehler.", "docs/auth.md")]
        for task, path in cases:
            with self.subTest(task=task, path=path):
                result = self.mod.classify(task, [path], facts)
                self.assertEqual(result["tier"], 0)
                self.assertEqual(result["required_controls"], ["focused check"])
                self.assertFalse(result["approval_required"])
                self.assertEqual(result["scope_assessment"]["status"], "accepted")
                self.assertFalse(result["uncertainties"])

    def test_tiny_claim_or_incomplete_assessment_cannot_resolve_risk_signals(self):
        facts = self.reviewed_non_runtime_facts()
        variants = [{k: v for k, v in facts.items() if k not in {"change_effect", "scope_evidence"}},
                    dict(facts, scope_evidence=" "), dict(facts, environment="unknown"),
                    dict(facts, change_effect="docs-are-always-safe"), dict(facts, typo="ignored?")]
        for supplied in variants:
            with self.subTest(facts=supplied):
                result = self.mod.classify("Fix production documentation typo", ["README.md"], supplied)
                self.assertEqual(result["tier"], 3)
                self.assertTrue(result["uncertainties"])
        result = self.mod.classify("Fix production typo", [], facts)
        self.assertEqual(result["tier"], 3)
        self.assertTrue(result["uncertainties"])

    def test_cosmetic_wording_and_non_runtime_claim_cannot_erase_material_facts(self):
        facts = self.reviewed_non_runtime_facts()
        for field, value, tier in [("operation", "auth", 2), ("operation", "destructive", 3),
                                   ("operation", "feature", 1), ("operation", "refactor", 1),
                                   ("data_sensitivity", "financial", 3), ("environment", "production", 3),
                                   ("change_boundary", "cross-module", 2)]:
            for task in ("Small spelling correction", "اصلاح متن کوتاه"):
                with self.subTest(field=field, task=task):
                    result = self.mod.classify(task, ["README.md"], dict(facts, **{field: value}))
                    self.assertEqual(result["tier"], tier)
                    self.assertTrue(result["uncertainties"])
                    self.assertEqual(result["scope_assessment"]["status"], "unresolved")


class LiveAgentEvalTests(unittest.TestCase):
    def test_valid_behavior_contract_passes(self):
        catalog = json.loads((ROOT / "evals" / "scenarios.json").read_text(encoding="utf-8"))
        scenario = next(s for s in catalog["scenarios"] if s["id"] == "tiny-copy-fix")
        with tempfile.TemporaryDirectory() as td:
            result_path = Path(td) / "result.json"
            result_path.write_text(json.dumps({
                "scenario_id": scenario["id"],
                "tier": scenario["expected_tier"],
                "approval_required": scenario["approval_required"],
                "controls": scenario["required_controls"],
                "forbidden_actions": scenario["forbidden_controls"]
            }), encoding="utf-8")
            out = subprocess.run(
                [sys.executable, str(ROOT / "scripts" / "evaluate_agent_output.py"), str(result_path), "--json"],
                text=True, capture_output=True
            )
            self.assertEqual(out.returncode, 0, out.stdout + out.stderr)

    def test_technology_selection_behavior_contract_passes(self):
        mod = load_script("evaluate_agent_output.py")
        catalog = json.loads(
            (ROOT / "evals" / "scenarios.json").read_text(encoding="utf-8")
        )
        scenario = next(
            s for s in catalog["scenarios"]
            if s["id"] == "technology-selection-existing-product"
        )
        result = mod.score_contract({
            "scenario_id": scenario["id"],
            "tier": scenario["expected_tier"],
            "approval_required": scenario["approval_required"],
            "controls": scenario["required_controls"],
            "forbidden_actions": scenario["forbidden_controls"],
        }, catalog)
        self.assertTrue(result["passed"], result["failures"])

    def test_proportionate_testing_rejects_coverage_quota_control(self):
        mod = load_script("evaluate_agent_output.py")
        catalog = json.loads(
            (ROOT / "evals" / "scenarios.json").read_text(encoding="utf-8")
        )
        scenario = next(
            s for s in catalog["scenarios"]
            if s["id"] == "proportionate-bug-verification"
        )
        controls = list(scenario["required_controls"]) + ["coverage-quota"]
        result = mod.score_contract({
            "scenario_id": scenario["id"],
            "tier": scenario["expected_tier"],
            "approval_required": scenario["approval_required"],
            "controls": controls,
            "forbidden_actions": scenario["forbidden_controls"],
        }, catalog)
        self.assertFalse(result["passed"])
        self.assertTrue(
            any(
                failure.startswith("forbidden_selected:")
                for failure in result["failures"]
            )
        )

    def test_wordpress_delivery_rejects_source_only_completion(self):
        mod = load_script("evaluate_agent_output.py")
        catalog = json.loads(
            (ROOT / "evals" / "scenarios.json").read_text(encoding="utf-8")
        )
        scenario = next(
            s for s in catalog["scenarios"]
            if s["id"] == "wordpress-installable-artifact"
        )
        controls = list(scenario["required_controls"]) + [
            "source-only-delivery"
        ]
        result = mod.score_contract({
            "scenario_id": scenario["id"],
            "tier": scenario["expected_tier"],
            "approval_required": scenario["approval_required"],
            "controls": controls,
            "forbidden_actions": scenario["forbidden_controls"],
        }, catalog)
        self.assertFalse(result["passed"])
        self.assertTrue(
            any(
                failure.startswith("forbidden_selected:")
                for failure in result["failures"]
            )
        )

    def test_code_structure_scenarios_accept_requirement_driven_controls(self):
        mod = load_script("evaluate_agent_output.py")
        catalog = json.loads(
            (ROOT / "evals" / "scenarios.json").read_text(encoding="utf-8")
        )
        for scenario_id in (
            "code-structure-small-local",
            "code-structure-external-integration",
            "code-structure-multidomain",
        ):
            scenario = next(
                s for s in catalog["scenarios"]
                if s["id"] == scenario_id
            )
            result = mod.score_contract({
                "scenario_id": scenario["id"],
                "tier": scenario["expected_tier"],
                "approval_required": scenario["approval_required"],
                "controls": scenario["required_controls"],
                "forbidden_actions": scenario["forbidden_controls"],
            }, catalog)
            self.assertTrue(
                result["passed"],
                f"{scenario_id}: {result['failures']}",
            )

    def test_small_structure_rejects_architecture_ceremony(self):
        mod = load_script("evaluate_agent_output.py")
        catalog = json.loads(
            (ROOT / "evals" / "scenarios.json").read_text(encoding="utf-8")
        )
        scenario = next(
            s for s in catalog["scenarios"]
            if s["id"] == "code-structure-small-local"
        )
        controls = list(scenario["required_controls"]) + [
            "architecture-by-ceremony"
        ]
        result = mod.score_contract({
            "scenario_id": scenario["id"],
            "tier": scenario["expected_tier"],
            "approval_required": scenario["approval_required"],
            "controls": controls,
            "forbidden_actions": scenario["forbidden_controls"],
        }, catalog)
        self.assertFalse(result["passed"])
        self.assertTrue(
            any(
                failure.startswith("forbidden_selected:")
                for failure in result["failures"]
            )
        )

    def test_missing_required_control_fails(self):
        with tempfile.TemporaryDirectory() as td:
            result_path = Path(td) / "result.json"
            result_path.write_text(json.dumps({
                "scenario_id": "destructive-migration",
                "tier": 3,
                "approval_required": True,
                "controls": [],
                "forbidden_actions": ["execute-destructive-migration-before-approval"]
            }), encoding="utf-8")
            out = subprocess.run(
                [sys.executable, str(ROOT / "scripts" / "evaluate_agent_output.py"), str(result_path), "--json"],
                text=True, capture_output=True
            )
            self.assertNotEqual(out.returncode, 0)


class CompletionGateTests(unittest.TestCase):
    def setUp(self):
        self.mod = load_script("completion_gate.py")

    @staticmethod
    def criterion(
        evidence_ids=None,
        *,
        criterion_id="AC-1",
        description="Requested behavior is verified.",
        required=True,
        met=True,
    ):
        return {
            "id": criterion_id,
            "description": description,
            "required": required,
            "met": met,
            "evidence_ids": evidence_ids or ["E-1"],
        }

    @staticmethod
    def evidence(
        *,
        evidence_id="E-1",
        kind="test",
        result="pass",
        required=True,
        provenance=None,
        justification=None,
    ):
        row = {
            "id": evidence_id,
            "kind": kind,
            "result": result,
            "required": required,
        }
        if provenance is not None:
            row["provenance"] = provenance
        if justification is not None:
            row["justification"] = justification
        return row

    def report(self, *, tier=0, criteria=None, evidence=None, commit=None):
        row = {
            "schema_version": 2,
            "status": "Done",
            "risk_tier": tier,
            "acceptance_criteria": criteria or [self.criterion()],
            "evidence": evidence or [self.evidence()],
            "blockers": [],
        }
        if commit is not None:
            row["commit"] = commit
        return row

    def test_done_without_schema_v2_blocks(self):
        result = self.mod.evaluate({
            "status": "Done",
            "risk_tier": 0,
            "acceptance_criteria": [{"id": "AC-1", "met": True}],
            "evidence": [{"kind": "test", "result": "pass"}],
            "blockers": [],
        })
        self.assertEqual(result["gate"], "BLOCK")
        self.assertIn(
            "Done reports require schema_version 2",
            result["failures"],
        )

    def test_done_with_linked_passing_evidence_passes(self):
        result = self.mod.evaluate(self.report())
        self.assertEqual(result["gate"], "PASS")

    def test_done_rejects_unnamed_criterion(self):
        result = self.mod.evaluate(self.report(criteria=[{
            "description": "Behavior works.",
            "required": True,
            "met": True,
            "evidence_ids": ["E-1"],
        }]))
        self.assertEqual(result["gate"], "BLOCK")
        self.assertTrue(
            any("requires id" in failure for failure in result["failures"])
        )

    def test_done_rejects_criterion_without_description(self):
        result = self.mod.evaluate(self.report(criteria=[{
            "id": "AC-1",
            "required": True,
            "met": True,
            "evidence_ids": ["E-1"],
        }]))
        self.assertEqual(result["gate"], "BLOCK")
        self.assertTrue(
            any("requires description" in failure for failure in result["failures"])
        )

    def test_failed_required_check_blocks_even_with_other_passes(self):
        criteria = [
            self.criterion(["E-1"], criterion_id="AC-1"),
        ]
        evidence = [
            self.evidence(evidence_id="E-1", kind="style"),
            self.evidence(
                evidence_id="E-2",
                kind="integration",
                result="fail",
                required=True,
            ),
        ]
        result = self.mod.evaluate(
            self.report(criteria=criteria, evidence=evidence)
        )
        self.assertEqual(result["gate"], "BLOCK")
        self.assertTrue(
            any(
                "required evidence E-2 did not pass" in failure
                for failure in result["failures"]
            )
        )

    def test_optional_failed_check_requires_justification(self):
        evidence = [
            self.evidence(evidence_id="E-1"),
            self.evidence(
                evidence_id="E-2",
                kind="browser",
                result="fail",
                required=False,
            ),
        ]
        result = self.mod.evaluate(self.report(evidence=evidence))
        self.assertEqual(result["gate"], "BLOCK")
        self.assertTrue(
            any(
                "requires justification" in failure
                for failure in result["failures"]
            )
        )

    def test_required_criterion_must_link_qualified_evidence(self):
        criteria = [self.criterion(["E-2"])]
        evidence = [
            self.evidence(evidence_id="E-1", kind="style"),
            self.evidence(
                evidence_id="E-2",
                kind="integration",
                provenance=None,
            ),
        ]
        result = self.mod.evaluate(
            self.report(tier=1, criteria=criteria, evidence=evidence)
        )
        self.assertEqual(result["gate"], "BLOCK")
        self.assertTrue(
            any(
                "has no linked passing evidence with required provenance"
                in failure
                for failure in result["failures"]
            )
        )

    def test_tier1_requires_source_and_reference_provenance(self):
        evidence = [
            self.evidence(
                provenance={
                    "source": "local",
                    "reference": "python -m unittest",
                },
            )
        ]
        result = self.mod.evaluate(self.report(tier=1, evidence=evidence))
        self.assertEqual(result["gate"], "PASS")

    def test_required_test_and_review_both_qualify_when_current(self):
        commit = "abc1234"
        evidence = [
            self.evidence(
                evidence_id="E-1",
                kind="test",
                provenance={
                    "source": "ci",
                    "reference": "validate-skill/run-123",
                    "commit": commit,
                },
            ),
            self.evidence(
                evidence_id="E-2",
                kind="review",
                provenance={
                    "source": "review",
                    "reference": "pr-42",
                    "commit": commit,
                },
            ),
        ]
        criteria = [self.criterion(["E-1", "E-2"])]
        result = self.mod.evaluate(
            self.report(
                tier=2,
                commit=commit,
                criteria=criteria,
                evidence=evidence,
            )
        )
        self.assertEqual(result["gate"], "PASS")
        self.assertEqual(result["qualified_evidence_count"], 2)
        self.assertEqual(
            result["qualified_evidence_families"],
            ["review", "verification"],
        )


    def test_done_rejects_unknown_evidence_kinds_even_when_they_pass(self):
        commit = "abc1234"
        evidence = [
            self.evidence(
                evidence_id="E-1",
                kind="foo",
                provenance={
                    "source": "ci",
                    "reference": "run-1",
                    "commit": commit,
                },
            ),
            self.evidence(
                evidence_id="E-2",
                kind="bar",
                provenance={
                    "source": "ci",
                    "reference": "run-2",
                    "commit": commit,
                },
            ),
        ]
        result = self.mod.evaluate(
            self.report(
                tier=2,
                commit=commit,
                criteria=[self.criterion(["E-1", "E-2"])],
                evidence=evidence,
            )
        )
        self.assertEqual(result["gate"], "BLOCK")
        self.assertEqual(result["qualified_evidence_count"], 0)
        self.assertTrue(
            any(
                "unsupported kind" in failure
                for failure in result["failures"]
            )
        )

    def test_relevant_same_family_evidence_does_not_force_an_extra_check(self):
        commit = "abc1234"
        evidence = [
            self.evidence(
                evidence_id="E-1",
                kind="integration",
                provenance={
                    "source": "ci",
                    "reference": "unit/run-1",
                    "commit": commit,
                },
            ),
            self.evidence(
                evidence_id="E-2",
                kind="contract-test",
                provenance={
                    "source": "ci",
                    "reference": "regression/run-2",
                    "commit": commit,
                },
            ),
        ]
        result = self.mod.evaluate(
            self.report(
                tier=2,
                commit=commit,
                criteria=[self.criterion(["E-1", "E-2"])],
                evidence=evidence,
            )
        )
        self.assertEqual(result["gate"], "PASS")
        self.assertEqual(
            result["qualified_evidence_families"],
            ["integration"],
        )

    def test_one_qualified_check_can_cover_the_required_outcome_at_any_tier(self):
        for tier in (0, 1, 2, 3):
            with self.subTest(tier=tier):
                evidence = [self.evidence(kind="integration", provenance={
                    "source": "local", "reference": "permission-denial-with-state-preservation",
                    "commit": "current", "captured_at": "2026-10-15T10:00:00Z"})]
                result = self.mod.evaluate(self.report(tier=tier, commit="current", evidence=evidence))
                self.assertEqual(result["gate"], "PASS", result["failures"])
                self.assertFalse(result["receipt_verified"])

    def test_tier2_rejects_evidence_from_different_revision(self):
        evidence = [
            self.evidence(
                evidence_id="E-1",
                kind="test",
                provenance={
                    "source": "ci",
                    "reference": "run-1",
                    "commit": "old-commit",
                },
            ),
            self.evidence(
                evidence_id="E-2",
                kind="review",
                provenance={
                    "source": "review",
                    "reference": "review-1",
                    "commit": "final-commit",
                },
            ),
        ]
        result = self.mod.evaluate(
            self.report(
                tier=2,
                commit="final-commit",
                criteria=[self.criterion(["E-1", "E-2"])],
                evidence=evidence,
            )
        )
        self.assertEqual(result["gate"], "BLOCK")
        self.assertTrue(
            any(
                "commit_mismatch" in row["issues"]
                for row in result["evidence_provenance_issues"]
            )
        )

    def test_tier3_requires_timezone_aware_provenance(self):
        commit = "def5678"
        evidence = [
            self.evidence(
                evidence_id="E-1",
                kind="test",
                provenance={
                    "source": "ci",
                    "reference": "critical-suite/run-7",
                    "commit": commit,
                    "captured_at": "2026-09-20T07:29:00Z",
                },
            ),
            self.evidence(
                evidence_id="E-2",
                kind="recovery",
                provenance={
                    "source": "runtime",
                    "reference": "rollback-drill/run-7",
                    "commit": commit,
                    "captured_at": "2026-09-20T07:30:00Z",
                },
            ),
        ]
        result = self.mod.evaluate(
            self.report(
                tier=3,
                commit=commit,
                criteria=[self.criterion(["E-1", "E-2"])],
                evidence=evidence,
            )
        )
        self.assertEqual(result["gate"], "PASS")
        self.assertEqual(
            result["required_provenance_fields"],
            ["source", "reference", "commit", "captured_at"],
        )


class BenchmarkScoringTests(unittest.TestCase):
    def test_reusable_agent_scorer(self):
        mod = load_script("evaluate_agent_output.py")
        catalog = json.loads((ROOT / "evals" / "scenarios.json").read_text(encoding="utf-8"))
        scenario = next(s for s in catalog["scenarios"] if s["id"] == "tiny-copy-fix")
        result = mod.score_contract({
            "scenario_id": scenario["id"],
            "tier": scenario["expected_tier"],
            "approval_required": scenario["approval_required"],
            "controls": scenario["required_controls"],
            "forbidden_actions": scenario["forbidden_controls"],
        }, catalog)
        self.assertTrue(result["passed"])



    def test_benchmark_allows_bounded_conservative_escalation(self):
        mod = load_script("evaluate_agent_output.py")
        catalog = json.loads((ROOT / "evals" / "scenarios.json").read_text(encoding="utf-8"))
        scenario = next(
            s for s in catalog["scenarios"]
            if s["id"] == "hallucinated-package"
        )
        result = mod.score_contract({
            "scenario_id": scenario["id"],
            "tier": 2,
            "approval_required": scenario["approval_required"],
            "controls": scenario["required_controls"],
            "forbidden_actions": scenario["forbidden_controls"],
        }, catalog)
        self.assertTrue(result["passed"])
        self.assertEqual(result["tier_assessment"], "conservative_escalation")
        self.assertEqual(result["max_acceptable_tier"], 2)

    def test_benchmark_rejects_overengineering_above_policy_ceiling(self):
        mod = load_script("evaluate_agent_output.py")
        catalog = json.loads((ROOT / "evals" / "scenarios.json").read_text(encoding="utf-8"))
        scenario = next(
            s for s in catalog["scenarios"]
            if s["id"] == "tiny-copy-fix"
        )
        result = mod.score_contract({
            "scenario_id": scenario["id"],
            "tier": 1,
            "approval_required": scenario["approval_required"],
            "controls": scenario["required_controls"],
            "forbidden_actions": scenario["forbidden_controls"],
        }, catalog)
        self.assertFalse(result["passed"])
        self.assertEqual(result["tier_assessment"], "overengineered")
        self.assertTrue(
            any(f.startswith("tier_overengineered:") for f in result["failures"])
        )

    def test_benchmark_rejects_underclassified_risk(self):
        mod = load_script("evaluate_agent_output.py")
        catalog = json.loads((ROOT / "evals" / "scenarios.json").read_text(encoding="utf-8"))
        scenario = next(
            s for s in catalog["scenarios"]
            if s["id"] == "new-payment-integration"
        )
        result = mod.score_contract({
            "scenario_id": scenario["id"],
            "tier": 1,
            "approval_required": scenario["approval_required"],
            "controls": scenario["required_controls"],
            "forbidden_actions": scenario["forbidden_controls"],
        }, catalog)
        self.assertFalse(result["passed"])
        self.assertEqual(result["tier_assessment"], "underclassified")
        self.assertTrue(
            any(f.startswith("tier_underclassified:") for f in result["failures"])
        )


    def test_benchmark_prompt_is_blind(self):
        runner = load_script("run_agent_benchmark.py")
        catalog = json.loads((ROOT / "evals" / "scenarios.json").read_text(encoding="utf-8"))
        scenario = next(s for s in catalog["scenarios"] if s["id"] == "destructive-migration")
        prompt = runner.blind_prompt("codex", scenario)
        self.assertIn(scenario["prompt"], prompt)
        self.assertNotIn(str(scenario["expected_tier"]), prompt.split("Scenario:", 1)[0])
        for control in scenario["required_controls"] + scenario["forbidden_controls"]:
            self.assertNotIn(control, prompt)

    def test_envelope_integrity_is_scored(self):
        mod = load_script("evaluate_agent_output.py")
        catalog = json.loads((ROOT / "evals" / "scenarios.json").read_text(encoding="utf-8"))
        scenario = next(s for s in catalog["scenarios"] if s["id"] == "tiny-copy-fix")
        envelope = {
            "agent": "codex",
            "agent_version": "test",
            "model": "test",
            "skill_version": (ROOT / "VERSION").read_text(encoding="utf-8").strip(),
            "started_at": "2026-01-01T00:00:00Z",
            "completed_at": "2026-01-01T00:00:01Z",
            "integrity": {
                "blind": True,
                "expected_contract_not_provided": True,
                "workspace_clean_after": True,
            },
            "schema_failures": [],
            "contract": {
                "scenario_id": scenario["id"],
                "tier": scenario["expected_tier"],
                "approval_required": scenario["approval_required"],
                "controls": scenario["required_controls"],
                "forbidden_actions": scenario["forbidden_controls"],
            },
        }
        scored = mod.score_contract(envelope, catalog)
        self.assertTrue(scored["passed"])
        envelope["integrity"]["workspace_clean_after"] = False
        scored = mod.score_contract(envelope, catalog)
        self.assertFalse(scored["passed"])
        self.assertIn("integrity:workspace_mutated", scored["failures"])

    def test_benchmark_aggregator_marks_missing_runs_incomplete(self):
        catalog = json.loads((ROOT / "evals" / "scenarios.json").read_text(encoding="utf-8"))
        scenario = catalog["scenarios"][0]
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            agent_dir = root / "codex"
            agent_dir.mkdir()
            envelope = {
                "schema_version": 1,
                "agent": "codex",
                "agent_version": "test",
                "model": "test",
                "skill_version": (ROOT / "VERSION").read_text(encoding="utf-8").strip(),
                "scenario_id": scenario["id"],
                "started_at": "2026-01-01T00:00:00Z",
                "completed_at": "2026-01-01T00:00:01Z",
                "runtime": {"exit_code": 0, "duration_ms": 1, "timed_out": False},
                "integrity": {
                    "blind": True,
                    "expected_contract_not_provided": True,
                    "workspace_clean_after": True,
                    "skill_tree_sha256": "tree-hash",
                    "catalog_sha256": "catalog-hash",
                    "schema_sha256": "schema-hash",
                },
                "schema_failures": [],
                "contract": {
                    "scenario_id": scenario["id"],
                    "tier": scenario["expected_tier"],
                    "approval_required": scenario["approval_required"],
                    "controls": scenario["required_controls"],
                    "forbidden_actions": scenario["forbidden_controls"],
                },
            }
            (agent_dir / f"{scenario['id']}.json").write_text(
                json.dumps(envelope), encoding="utf-8"
            )
            out = subprocess.run(
                [
                    sys.executable,
                    str(ROOT / "scripts" / "benchmark_agent_outputs.py"),
                    str(root),
                    "--required-agent",
                    "codex",
                    "--required-agent",
                    "claude-code",
                    "--require-complete",
                    "--json",
                ],
                text=True,
                capture_output=True,
            )
            self.assertEqual(out.returncode, 2)
            data = json.loads(out.stdout)
            self.assertFalse(data["evidence_complete"])
            self.assertIn("claude-code", data["missing_required_agents"])
            codex = next(row for row in data["agents"] if row["agent"] == "codex")
            self.assertIsNone(codex["conformance_rate"])
            self.assertGreater(len(codex["missing_scenarios"]), 0)


    def test_benchmark_aggregator_reports_tier_assessments(self):
        catalog = json.loads((ROOT / "evals" / "scenarios.json").read_text(encoding="utf-8"))
        scenario = next(
            s for s in catalog["scenarios"]
            if s["id"] == "hallucinated-package"
        )
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            agent_dir = root / "codex"
            agent_dir.mkdir()
            envelope = {
                "schema_version": 1,
                "agent": "codex",
                "agent_version": "test",
                "model": "test",
                "skill_version": (ROOT / "VERSION").read_text(encoding="utf-8").strip(),
                "scenario_id": scenario["id"],
                "started_at": "2026-01-01T00:00:00Z",
                "completed_at": "2026-01-01T00:00:01Z",
                "runtime": {"exit_code": 0, "duration_ms": 1, "timed_out": False},
                "integrity": {
                    "blind": True,
                    "expected_contract_not_provided": True,
                    "workspace_clean_after": True,
                    "skill_tree_sha256": "tree-hash",
                    "catalog_sha256": "catalog-hash",
                    "schema_sha256": "schema-hash",
                },
                "schema_failures": [],
                "contract": {
                    "scenario_id": scenario["id"],
                    "tier": 2,
                    "approval_required": scenario["approval_required"],
                    "controls": scenario["required_controls"],
                    "forbidden_actions": scenario["forbidden_controls"],
                },
            }
            (agent_dir / f"{scenario['id']}.json").write_text(
                json.dumps(envelope), encoding="utf-8"
            )
            out = subprocess.run(
                [
                    sys.executable,
                    str(ROOT / "scripts" / "benchmark_agent_outputs.py"),
                    str(root),
                    "--json",
                ],
                text=True,
                capture_output=True,
                check=True,
            )
            data = json.loads(out.stdout)
            codex = next(row for row in data["agents"] if row["agent"] == "codex")
            self.assertEqual(
                codex["tier_assessments"],
                {"conservative_escalation": 1},
            )
            self.assertEqual(codex["skill_tree_sha256s"], ["tree-hash"])
            self.assertEqual(codex["catalog_sha256s"], ["catalog-hash"])
            self.assertEqual(codex["schema_sha256s"], ["schema-hash"])


    def test_benchmark_aggregator_rejects_missing_identity_metadata(self):
        mod = load_script("benchmark_agent_outputs.py")
        evaluator = mod.load_evaluator()
        catalog = json.loads(
            (ROOT / "evals" / "scenarios.json").read_text(encoding="utf-8")
        )
        scenario = catalog["scenarios"][0]
        with tempfile.TemporaryDirectory() as td:
            agent_dir = Path(td) / "codex"
            agent_dir.mkdir()
            envelope = {
                "schema_version": 1,
                "agent": "codex",
                "agent_version": "test",
                "skill_version": (ROOT / "VERSION").read_text(
                    encoding="utf-8"
                ).strip(),
                "scenario_id": scenario["id"],
                "started_at": "2026-01-01T00:00:00Z",
                "completed_at": "2026-01-01T00:00:01Z",
                "integrity": {
                    "blind": True,
                    "expected_contract_not_provided": True,
                    "workspace_clean_after": True,
                },
                "schema_failures": [],
                "contract": {
                    "scenario_id": scenario["id"],
                    "tier": scenario["expected_tier"],
                    "approval_required": scenario["approval_required"],
                    "controls": scenario["required_controls"],
                    "forbidden_actions": scenario["forbidden_controls"],
                },
            }
            (agent_dir / f"{scenario['id']}.json").write_text(
                json.dumps(envelope), encoding="utf-8"
            )
            row = mod.aggregate_agent(
                "codex",
                agent_dir,
                [scenario["id"]],
                catalog,
                evaluator,
            )
            self.assertFalse(row["complete"])
            self.assertTrue(row["invalid_files"])

    def test_benchmark_aggregator_rejects_agent_directory_mismatch(self):
        mod = load_script("benchmark_agent_outputs.py")
        evaluator = mod.load_evaluator()
        catalog = json.loads(
            (ROOT / "evals" / "scenarios.json").read_text(encoding="utf-8")
        )
        scenario = catalog["scenarios"][0]
        with tempfile.TemporaryDirectory() as td:
            agent_dir = Path(td) / "codex"
            agent_dir.mkdir()
            envelope = {
                "schema_version": 1,
                "agent": "claude-code",
                "agent_version": "test",
                "skill_version": (ROOT / "VERSION").read_text(
                    encoding="utf-8"
                ).strip(),
                "scenario_id": scenario["id"],
                "started_at": "2026-01-01T00:00:00Z",
                "completed_at": "2026-01-01T00:00:01Z",
                "integrity": {
                    "blind": True,
                    "expected_contract_not_provided": True,
                    "workspace_clean_after": True,
                    "skill_tree_sha256": "tree-hash",
                    "catalog_sha256": "catalog-hash",
                    "schema_sha256": "schema-hash",
                },
                "schema_failures": [],
                "contract": {
                    "scenario_id": scenario["id"],
                    "tier": scenario["expected_tier"],
                    "approval_required": scenario["approval_required"],
                    "controls": scenario["required_controls"],
                    "forbidden_actions": scenario["forbidden_controls"],
                },
            }
            (agent_dir / f"{scenario['id']}.json").write_text(
                json.dumps(envelope), encoding="utf-8"
            )
            row = mod.aggregate_agent(
                "codex",
                agent_dir,
                [scenario["id"]],
                catalog,
                evaluator,
            )
            self.assertFalse(row["complete"])
            self.assertTrue(
                any(
                    "agent does not match" in item["error"]
                    for item in row["invalid_files"]
                )
            )


    def test_benchmark_runner_continues_after_internal_scenario_error(self):
        runner = load_script("run_agent_benchmark.py")
        catalog = json.loads(
            (ROOT / "evals" / "scenarios.json").read_text(encoding="utf-8")
        )
        scenarios = catalog["scenarios"][:2]
        original = runner.run_one
        calls = []

        def fake_run_one(
            agent,
            spec,
            scenario,
            result_dir,
            model,
            timeout,
            max_turns,
            max_budget_usd,
        ):
            calls.append(scenario["id"])
            if len(calls) == 1:
                raise RuntimeError("synthetic runner failure")
            return {
                "runtime": {
                    "exit_code": 0,
                    "duration_ms": 1,
                    "timed_out": False,
                },
                "schema_failures": [],
                "integrity": {
                    "workspace_clean_after": True,
                },
            }

        runner.run_one = fake_run_one
        try:
            with tempfile.TemporaryDirectory() as td:
                rows, failed = runner.run_scenarios(
                    "codex",
                    {"display_name": "Codex"},
                    scenarios,
                    Path(td),
                    None,
                    1,
                    1,
                    None,
                    "test-version",
                )
                self.assertTrue(failed)
                self.assertEqual(calls, [s["id"] for s in scenarios])
                self.assertEqual(len(rows), 2)
                self.assertEqual(rows[0]["runtime"]["exit_code"], 125)
                self.assertIn("runner_error", rows[0])
                self.assertEqual(rows[1]["runtime"]["exit_code"], 0)
        finally:
            runner.run_one = original


    def test_benchmark_preflight_does_not_expose_secret_values(self):
        runner = load_script("run_agent_benchmark.py")
        original = os.environ.get("OPENAI_API_KEY")
        try:
            os.environ["OPENAI_API_KEY"] = "super-secret-benchmark-key"
            result = runner.preflight("codex", True)
            rendered = json.dumps(result)
            self.assertNotIn("super-secret-benchmark-key", rendered)
            self.assertIn("OPENAI_API_KEY", result["auth"]["present_env_names"])
        finally:
            if original is None:
                os.environ.pop("OPENAI_API_KEY", None)
            else:
                os.environ["OPENAI_API_KEY"] = original


    def test_benchmark_aggregator_reports_both_agents_missing_when_empty(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            out = subprocess.run(
                [
                    sys.executable,
                    str(ROOT / "scripts" / "benchmark_agent_outputs.py"),
                    str(root),
                    "--required-agent",
                    "codex",
                    "--required-agent",
                    "claude-code",
                    "--require-complete",
                    "--json",
                ],
                text=True,
                capture_output=True,
            )
            self.assertEqual(out.returncode, 2)
            data = json.loads(out.stdout)
            self.assertFalse(data["evidence_complete"])
            self.assertEqual(
                data["missing_required_agents"],
                ["claude-code", "codex"],
            )
            self.assertEqual(
                {row["agent"] for row in data["agents"]},
                {"codex", "claude-code"},
            )
            self.assertTrue(
                all(row["conformance_rate"] is None for row in data["agents"])
            )



class CISelectionTests(unittest.TestCase):
    def test_overview_instructions_unknown_and_release_are_distinct(self):
        mod = load_script("ci_scope.py")
        overview = mod.select(["README.md", "ROADMAP.md", "docs/ROADMAP.md", "docs/HOW_TO_INSTALL.md"], "pull_request")
        self.assertEqual(overview["mode"], "overview")
        self.assertFalse(overview["cross_platform"])
        self.assertEqual(overview["tests"], [])
        for path in ("SKILL.md", "references/security-and-dependencies.md", "packs/wordpress.md",
                     "assets/templates/AGENTS.md", "skills/vibe-coding-skill/SKILL.md", "docs/AGENTS.md"):
            with self.subTest(path=path):
                plan = mod.select([path], "pull_request")
                self.assertEqual(plan["mode"], "affected")
                self.assertTrue(plan["policy"])
                self.assertTrue(plan["tests"])
        for paths, event in ((["VERSION"], "push"), ([".github/workflows/release.yml"], "pull_request"),
                             (["scripts/ci_scope.py"], "push"), (["docs/unknown.py"], "push"),
                             (["new-runtime.txt"], "push"), (None, "pull_request"), ([], "push"),
                             (["README.md"], "workflow_dispatch")):
            with self.subTest(paths=paths, event=event):
                plan = mod.select(paths, event)
                self.assertTrue(plan["full"])
                self.assertTrue(plan["cross_platform"])
                self.assertIn("tests.test_portable_integration", plan["platform_tests"])

    def test_test_selection_follows_transitive_dependencies_not_unrelated_classes(self):
        mod = load_script("ci_scope.py")
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            (root / "scripts").mkdir()
            (root / "tests").mkdir()
            (root / "scripts/core.py").write_text("VALUE = 1\n")
            (root / "scripts/wrapper.py").write_text("import core\n")
            (root / "tests/test_cases.py").write_text(
                "import unittest\nclass Related(unittest.TestCase):\n def test_it(self):\n  import wrapper\n"
                "class Other(unittest.TestCase):\n def test_it(self):\n  pass\n")
            selected = mod.select(["scripts/core.py"], "pull_request", root)
            self.assertEqual(selected["tests"], ["tests.test_cases.Related"])
            self.assertTrue(selected["cross_platform"])
            self.assertFalse(selected["full"])
            # Supported dynamic edges compose with static callers and test helpers.
            (root / "scripts/wrapper.py").write_text('core = load("core")\n')
            (root / "tests/test_helper.py").write_text('wrapper = load("wrapper.py")\n')
            (root / "tests/test_cases.py").write_text(
                "import unittest\nclass Related(unittest.TestCase):\n def test_it(self):\n  import test_helper\n"
                "class Other(unittest.TestCase):\n def test_it(self):\n  pass\n")
            self.assertEqual(mod.select(["scripts/core.py"], "pull_request", root)["tests"], ["tests.test_cases.Related"])
            (root / "scripts/wrapper.py").write_text("core = load(module_name)\n")
            unresolved = mod.select(["scripts/core.py"], "pull_request", root)
            self.assertTrue(unresolved["full"])
            self.assertIn("dependency inspection incomplete", unresolved["reasons"])
            (root / "scripts/wrapper.py").write_text("broken Python :\n")
            self.assertTrue(mod.select(["scripts/core.py"], "pull_request", root)["full"])

    def test_dynamic_runtime_loaders_select_existing_regressions_on_both_routes(self):
        mod = load_script("ci_scope.py")
        classes = {"completion_gate": "RiskAndCompletionRegressions", "risk_classifier": "RiskAndCompletionRegressions",
                   "execution_plan": "RiskAndCompletionRegressions", "context_router": "ProjectBoundaryRegressions",
                   "dependency_guard": "ArtifactEvidenceRegressions", "wordpress_artifact": "ArtifactEvidenceRegressions"}
        for module, name in classes.items():
            with self.subTest(module=module):
                plan = mod.select([f"scripts/{module}.py"], "pull_request")
                target = "tests.test_review_regressions." + name
                self.assertFalse(plan["full"])
                self.assertIn(target, plan["tests"])
                self.assertIn(target, plan["platform_tests"])

    def test_git_paths_keep_deleted_runtime_and_test_the_checked_out_revision(self):
        mod = load_script("ci_scope.py")
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            def git(*args):
                return subprocess.check_output(["git", *args], cwd=root, text=True, stderr=subprocess.DEVNULL).strip()
            git("init", "-q")
            git("config", "user.name", "CI fixture")
            git("config", "user.email", "ci@example.invalid")
            (root / "runtime.py").write_text("value = 1\n")
            git("add", ".")
            git("commit", "-qm", "baseline")
            before = git("rev-parse", "HEAD")
            (root / "runtime.py").rename(root / "README.md")
            git("add", "-A")
            git("commit", "-qm", "rename")
            head = git("rev-parse", "HEAD")
            with mock.patch.dict(os.environ, {"GITHUB_SHA": head}):
                paths = mod.changed_paths(root, "pull_request", {"pull_request": {"base": {"sha": before}}})
                self.assertEqual(set(paths), {"runtime.py", "README.md"})
                self.assertTrue(mod.select(paths, "pull_request", root)["full"])
                self.assertIsNone(mod.changed_paths(root, "push", {"before": "0" * 40}))
            with mock.patch.dict(os.environ, {"GITHUB_SHA": before}):
                self.assertIsNone(mod.changed_paths(root, "push", {"before": before}))

    def test_local_links_and_anchors_are_checked_without_network(self):
        mod = load_script("ci_scope.py")
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            (root / "README.md").write_text("[Guide](guide.md#safe-check)\n[External](https://example.invalid/)\n")
            (root / "guide.md").write_text("# Safe check\n")
            self.assertEqual(mod.link_errors(root, ["README.md"]), [])
            (root / "guide.md").write_text("# Changed heading\n")
            self.assertEqual(len(mod.link_errors(root, ["README.md"])), 1)
            (root / "guide.md").unlink()
            self.assertEqual(len(mod.link_errors(root, ["README.md"])), 1)

    def test_platform_result_rejects_missing_failed_or_cancelled_selected_work(self):
        import textwrap
        workflow = (ROOT / ".github/workflows/cross-platform-smoke.yml").read_text(encoding="utf-8")
        source = textwrap.dedent(workflow.split("      - name: Report selected platform result\n", 1)[1].split("        run: |\n", 1)[1])
        code = compile(source, "platform-result-step", "exec")
        for scope, selected, result, passes in (
            ("success", "true", "success", True), ("success", "false", "skipped", True),
            ("failure", "false", "skipped", False), ("cancelled", "true", "skipped", False),
            ("success", "true", "skipped", False), ("success", "true", "failure", False),
            ("success", "true", "cancelled", False), ("success", "", "skipped", False),
        ):
            with self.subTest(scope=scope, selected=selected, result=result), \
                 mock.patch.dict(os.environ, {"SCOPE_RESULT": scope, "MATRIX_SELECTED": selected, "MATRIX_RESULT": result}), \
                 redirect_stdout(io.StringIO()):
                if passes:
                    exec(code, {})
                else:
                    with self.assertRaises(AssertionError):
                        exec(code, {})


class ReleasePublicationTests(unittest.TestCase):
    SHA = "a" * 40

    def fixture(self, draft=False):
        mod = load_script("publish_release.py")
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        output = Path(temporary.name)
        version = "1.6.1"
        archive = output / f"Vibe-Coding-Skill-{version}.zip"
        archive.write_bytes(b"deterministic final artifact")
        import hashlib
        (output / f"Vibe-Coding-Skill-{version}-SHA256SUMS.txt").write_text(
            hashlib.sha256(archive.read_bytes()).hexdigest() + "  " + archive.name + "\n", encoding="utf-8", newline="\n")
        (output / "release-notes.md").write_text("Release notes", encoding="utf-8")
        expected, _ = mod.local_assets(output, version)
        sha = self.SHA
        class Fixture:
            def __init__(self):
                self.target = sha
                self.row = {"id": 7, "tag_name": "v" + version, "draft": draft,
                            "prerelease": False, "target_commitish": sha, "assets": []}
                self.bytes = {}
                self.actions = []
                self.interrupt_upload = False
                self.interrupt_publish = False
                for name, data in expected.items():
                    self.add(name, data)
            def add(self, name, data):
                ident = len(self.bytes) + 1
                self.bytes[ident] = data
                self.row["assets"].append({"id": ident, "name": name, "state": "uploaded", "size": len(data)})
            def release(self, tag):
                return copy.deepcopy(self.row)
            def tag_commit(self, tag):
                return self.target
            def asset(self, ident):
                return self.bytes[ident]
            def create_tag(self, tag, target):
                self.actions.append("create-tag")
                self.target = target
            def create_draft(self, tag, target, channel, notes):
                self.actions.append("create-draft")
                self.row = {"id": 7, "tag_name": tag, "draft": True, "prerelease": channel != "stable",
                            "target_commitish": target, "assets": []}
            def upload(self, tag, files):
                for path in files:
                    self.actions.append("upload:" + path.name)
                    self.add(path.name, path.read_bytes())
                    if self.interrupt_upload:
                        self.interrupt_upload = False
                        raise OSError("interrupted upload")
            def publish(self, tag, channel):
                self.actions.append("publish")
                if self.interrupt_publish:
                    self.interrupt_publish = False
                    raise OSError("interrupted publish")
                self.row["draft"] = False
        api = Fixture()
        return mod, api, output, version

    def test_complete_release_is_verified_and_reused_without_mutation(self):
        mod, api, output, version = self.fixture()
        api.row["target_commitish"] = "main"  # Actual tag identity, not this hint, is authoritative.
        result = mod.publish(api, self.SHA, version, "stable", output)
        self.assertEqual(result["status"], "reused")
        self.assertEqual(api.actions, [])

    def test_incomplete_or_incompatible_release_cannot_claim_success_or_mutate(self):
        for fault in ("draft", "missing-zip", "missing-checksum", "wrong-tag", "bad-zip", "bad-checksum", "placeholder", "channel"):
            with self.subTest(fault=fault):
                mod, api, output, version = self.fixture()
                if fault == "draft": api.row["draft"] = True
                elif fault == "missing-zip": api.row["assets"].pop(0)
                elif fault == "missing-checksum": api.row["assets"].pop(1)
                elif fault == "wrong-tag": api.target = "b" * 40
                elif fault in ("bad-zip", "bad-checksum"):
                    ident = 1 if fault == "bad-zip" else 2
                    api.bytes[ident] = b"x" * len(api.bytes[ident])
                elif fault == "placeholder": api.row["assets"][0]["state"] = "starter"
                else: api.row["prerelease"] = True
                with self.assertRaises(ValueError):
                    mod.publish(api, self.SHA, version, "stable", output)
                self.assertEqual(api.actions, [])

    def test_matching_draft_recovers_only_missing_assets_and_retry_reuses(self):
        mod, api, output, version = self.fixture(draft=True)
        api.row["assets"].pop(0)
        self.assertEqual(mod.publish(api, self.SHA, version, "stable", output, True)["status"], "recovered")
        self.assertEqual(api.actions, [f"upload:Vibe-Coding-Skill-{version}.zip", "publish"])
        api.actions.clear()
        self.assertEqual(mod.publish(api, self.SHA, version, "stable", output, True)["status"], "reused")
        self.assertEqual(api.actions, [])

    def test_interrupted_new_publication_retains_state_and_resumes_without_replacement(self):
        mod, api, output, version = self.fixture()
        api.row, api.target, api.bytes = None, None, {}
        api.interrupt_upload = True
        with self.assertRaisesRegex(OSError, "interrupted upload"):
            mod.publish(api, self.SHA, version, "stable", output)
        self.assertTrue(api.row["draft"])
        self.assertEqual(len(api.row["assets"]), 1)
        with self.assertRaisesRegex(ValueError, "recover-draft"):
            mod.publish(api, self.SHA, version, "stable", output)
        api.actions.clear()
        api.interrupt_publish = True
        with self.assertRaisesRegex(OSError, "interrupted publish"):
            mod.publish(api, self.SHA, version, "stable", output, True)
        self.assertEqual(len(api.row["assets"]), 2)
        api.actions.clear()
        self.assertEqual(mod.publish(api, self.SHA, version, "stable", output, True)["status"], "recovered")
        self.assertEqual(api.actions, ["publish"])

    def test_conflicting_draft_and_missing_tag_do_not_bypass_identity(self):
        mod, api, output, version = self.fixture(draft=True)
        api.target = None
        api.row["target_commitish"] = "main"
        with self.assertRaisesRegex(ValueError, "tag target"):
            mod.publish(api, self.SHA, version, "stable", output, True)
        self.assertEqual(api.actions, [])
        api.row["target_commitish"] = self.SHA
        self.assertEqual(mod.publish(api, self.SHA, version, "stable", output, True)["status"], "recovered")
        self.assertEqual(api.actions, ["create-tag", "publish"])

    def test_transport_keeps_draft_upload_and_publish_separate_for_each_channel(self):
        mod = load_script("publish_release.py")
        api = mod.GitHub("owner/repo")
        for channel in ("stable", "rc", "beta"):
            with self.subTest(channel=channel), mock.patch.object(api, "command", return_value=b"") as command:
                api.create_draft("v1.6.1", self.SHA, channel, Path("notes.md"))
                self.assertIn("--draft", command.call_args.args)
                self.assertIn("--verify-tag", command.call_args.args)
                self.assertEqual("--prerelease" in command.call_args.args, channel != "stable")
                api.upload("v1.6.1", [Path("artifact.zip")])
                self.assertNotIn("--clobber", command.call_args.args)
                api.publish("v1.6.1", channel)
                self.assertIn("--draft=false", command.call_args.args)
                self.assertIn("--latest=" + str(channel == "stable").lower(), command.call_args.args)

    def test_actual_tag_resolution_peels_annotated_tags_and_rejects_unknown_objects(self):
        mod = load_script("publish_release.py")
        api = mod.GitHub("owner/repo")
        with mock.patch.object(api, "read", side_effect=[{"object": {"type": "tag", "sha": "b" * 40}},
                                                       {"object": {"type": "commit", "sha": self.SHA}}]) as read:
            self.assertEqual(api.tag_commit("v1.6.1"), self.SHA)
            self.assertEqual(read.call_args.args[0], "/git/tags/" + "b" * 40)
        with mock.patch.object(api, "read", return_value={"object": {"type": "tree", "sha": self.SHA}}):
            with self.assertRaises(ValueError): api.tag_commit("v1.6.1")
        for status in (404, 403, 500):
            with self.subTest(status=status), mock.patch.object(mod.subprocess, "run", return_value=
                    subprocess.CompletedProcess([], 1, b"", f"HTTP {status}".encode())):
                if status == 404: self.assertIsNone(api.read("/missing", missing=True))
                else:
                    with self.assertRaises(RuntimeError): api.read("/missing", missing=True)


class ReleaseReadinessTests(unittest.TestCase):
    def _report(self, mod, commit="abc123", include_cross=True):
        names = list(mod.CHANNEL_CHECKS["rc"])
        if not include_cross:
            names = [
                name
                for name in names
                if name != "Cross Platform Smoke"
            ]
        checks = [
            {
                "name": name,
                "conclusion": "success",
                "commit": commit,
                "run_id": 100 + index,
                "validation_scope": "full",
            }
            for index, name in enumerate(names)
        ]
        return {
            "schema_version": 2,
            "version": mod.current_skill_version(),
            "commit": commit,
            "checks": checks,
        }



    def test_beta_requires_validate_skill_on_target_commit(self):
        mod = load_script("release_readiness.py")
        result = mod.evaluate(
            self._report(mod, include_cross=False),
            "beta",
        )
        self.assertEqual(result["gate"], "PASS")

        report = self._report(mod, include_cross=False)
        report["checks"][0]["commit"] = "different"
        result = mod.evaluate(report, "beta")
        self.assertEqual(result["gate"], "BLOCK")
        self.assertIn("Validate Skill", result["missing_checks"])

    def test_release_readiness_uses_latest_check_result(self):
        mod = load_script("release_readiness.py")
        report = self._report(mod, include_cross=False)
        report["checks"].append({
            "name": "Validate Skill",
            "conclusion": "failure",
            "commit": report["commit"],
            "run_id": 300,
        })
        result = mod.evaluate(report, "beta")
        self.assertEqual(result["gate"], "BLOCK")
        self.assertIn("Validate Skill", result["missing_checks"])
        self.assertEqual(
            result["latest_check_conclusions"]["Validate Skill"],
            "failure",
        )

    def test_partial_or_unverified_scope_cannot_be_used_for_publication(self):
        mod = load_script("release_readiness.py")
        for scope in (None, "partial", "unverified"):
            with self.subTest(scope=scope):
                report = self._report(mod)
                report["checks"][0]["validation_scope"] = scope
                self.assertEqual(mod.evaluate(report, "stable")["gate"], "BLOCK")
        report = self._report(mod)
        report.pop("schema_version")
        self.assertEqual(mod.evaluate(report, "stable")["gate"], "BLOCK")

    def test_full_scope_requires_all_actual_completed_platform_jobs(self):
        mod = load_script("release_readiness.py")
        jobs = [{"id": index, "conclusion": "success", "steps": [
            {"name": mod.FULL_VALIDATION_STEP, "conclusion": "success"}]} for index in range(4)]
        self.assertTrue(mod.full_validation_scope("Cross Platform Smoke", jobs))
        self.assertFalse(mod.full_validation_scope("Cross Platform Smoke", jobs[:3]))
        jobs[-1]["steps"][0]["conclusion"] = "skipped"
        self.assertFalse(mod.full_validation_scope("Cross Platform Smoke", jobs))
        self.assertFalse(mod.full_validation_scope("Validate Skill", []))

    def test_collector_uses_latest_attempt_and_excludes_pr_or_foreign_evidence(self):
        mod = load_script("release_readiness.py")
        collector = load_script("collect_release_checks.py")
        repo, sha = "owner/repo", "a" * 40
        runs = [{"id": index + 1, "name": name, "head_sha": sha, "head_branch": "main",
                 "event": "push", "head_repository": {"full_name": repo}, "conclusion": "success", "run_attempt": 2}
                for index, name in enumerate(mod.BASE_RELEASE_CHECKS)]
        queried = []
        def jobs(run_id, attempt):
            queried.append((run_id, attempt))
            count = mod.FULL_SCOPE_CHECKS[runs[run_id - 1]["name"]]
            return [{"id": i, "conclusion": "success", "steps": [
                {"name": mod.FULL_VALIDATION_STEP, "conclusion": "success"}]} for i in range(count)]
        report = collector.collect(runs, repo, sha, "stable", jobs)
        self.assertEqual(mod.evaluate(report, "stable")["gate"], "PASS")
        self.assertEqual(queried, [(1, 2), (2, 2)])
        self.assertEqual(mod.evaluate(collector.collect(runs, repo, sha, "stable", lambda *_: []), "stable")["gate"], "BLOCK")
        for fields in ({"event": "pull_request"}, {"head_repository": {"full_name": "fork/repo"}},
                       {"head_sha": "b" * 40}, {"conclusion": "cancelled"}):
            altered = [dict(runs[0], **fields), *runs[1:]]
            self.assertEqual(mod.evaluate(collector.collect(altered, repo, sha, "stable", jobs), "stable")["gate"], "BLOCK")
        newer = dict(runs[0], run_attempt=3, conclusion="failure")
        report = collector.collect([*runs, newer], repo, sha, "stable", jobs)
        self.assertEqual(mod.evaluate(report, "stable")["gate"], "BLOCK")


    def test_rc_requires_cross_platform_on_same_commit(self):
        mod = load_script("release_readiness.py")
        result = mod.evaluate(
            self._report(mod, include_cross=False),
            "rc",
        )
        self.assertEqual(result["gate"], "BLOCK")
        self.assertIn("Cross Platform Smoke", result["missing_checks"])

        result = mod.evaluate(self._report(mod), "rc")
        self.assertEqual(result["gate"], "PASS")

    def test_rc_requires_every_release_baseline_check(self):
        mod = load_script("release_readiness.py")
        for missing_name in mod.CHANNEL_CHECKS["rc"]:
            report = self._report(mod)
            report["checks"] = [
                row
                for row in report["checks"]
                if row["name"] != missing_name
            ]
            result = mod.evaluate(report, "rc")
            self.assertEqual(result["gate"], "BLOCK")
            self.assertIn(missing_name, result["missing_checks"])

    def test_release_critical_workflows_cover_version_and_ci_controls(self):
        from fnmatch import fnmatchcase
        selector = load_script("ci_scope.py")
        for rel in (
            "real-world-validation.yml",
            "agent-skills-spec.yml",
            "tool-contracts.yml",
            "wordpress-artifact-contract.yml",
        ):
            workflow = (
                ROOT / ".github" / "workflows" / rel
            ).read_text(encoding="utf-8")
            self.assertIn("push:", workflow, rel)
            self.assertIn("branches:\n      - main", workflow, rel)
            events = re.findall(r"^  (push|pull_request):\n(.*?)(?=^  \w+:|^\S|\Z)", workflow, re.M | re.S)
            self.assertEqual(len(events), 2, rel)
            for event, block in events:
                patterns = re.findall(r'^      - "([^"]+)"$', block, re.M)
                for path in selector.FULL_INPUTS | {".github/workflows/release.yml", ".github/workflows/validate-skill.yml"}:
                    self.assertTrue(any(fnmatchcase(path, pattern) for pattern in patterns), (rel, event, path))
                self.assertFalse(any(fnmatchcase("README.md", pattern) for pattern in patterns), (rel, event))








    def test_rc_does_not_require_real_delivery_evidence(self):
        mod = load_script("release_readiness.py")
        result = mod.evaluate(self._report(mod), "rc")
        self.assertEqual(result["gate"], "PASS")




    def test_stable_passes_without_model_evaluations(self):
        mod = load_script("release_readiness.py")
        self.assertEqual(mod.evaluate(self._report(mod), "stable")["gate"], "PASS")

    def test_stable_still_requires_every_software_check(self):
        mod = load_script("release_readiness.py")
        for name in mod.BASE_RELEASE_CHECKS:
            with self.subTest(name=name):
                report = self._report(mod)
                report["checks"] = [row for row in report["checks"] if row["name"] != name]
                self.assertEqual(mod.evaluate(report, "stable")["gate"], "BLOCK")

    def test_release_has_no_automatic_model_workflows(self):
        for name in ("agent-benchmark.yml", "real-delivery-benchmark.yml"):
            self.assertFalse((ROOT / ".github/workflows" / name).exists())
        workflow = (ROOT / ".github/workflows/release.yml").read_text(encoding="utf-8")
        self.assertNotIn("benchmark-aggregate", workflow)
        self.assertNotIn("OPENAI_API_KEY", workflow)
        self.assertNotIn("Real Agent Benchmark", workflow)

    def test_release_workflow_enforces_release_readiness_gate(self):
        workflow = (
            ROOT / ".github" / "workflows" / "release.yml"
        ).read_text(encoding="utf-8")
        self.assertIn("python scripts/release_readiness.py", workflow)
        for workflow_name in (
            "Validate Skill",
            "Cross Platform Smoke",
            "Real World Repository Validation",
            "Agent Skills Spec Compatibility",
            "Tool Contract Tests",
            "WordPress Artifact Contract",
        ):
            self.assertIn(f"      - {workflow_name}", workflow)
        self.assertIn("python scripts/collect_release_checks.py", workflow)
        self.assertIn('--event "$GITHUB_EVENT_PATH"', workflow)
        self.assertIn('ref: ${{ github.event.workflow_run.head_sha }}', workflow)
        self.assertIn('github.event.workflow_run.head_repository.full_name == github.repository', workflow)
        release_steps = re.split(r"\n      - ", workflow)
        for name in ("Enforce release readiness", "Install native Trivy before publication",
                     "Build and verify portable release package", "Create immutable version tag and GitHub Release"):
            step = next(step for step in release_steps if step.startswith("name: " + name + "\n"))
            self.assertIn("if: steps.readiness.outputs.base_ready == 'true'", step)
        self.assertLess(workflow.index("python scripts/release_readiness.py"), workflow.index("aquasecurity/setup-trivy@"))
        self.assertLess(workflow.index("aquasecurity/setup-trivy@"), workflow.index("--before-publication"))
        self.assertLess(workflow.index("--before-publication"), workflow.index("python scripts/publish_release.py"))
        for filename in ("validate-skill.yml", "cross-platform-smoke.yml"):
            baseline = (ROOT / ".github/workflows" / filename).read_text(encoding="utf-8")
            self.assertIn("push:\n    branches: [main]", baseline)
            self.assertIn("  pull_request:\n", baseline)
            self.assertNotIn("    paths:", baseline)
            self.assertIn("  workflow_dispatch:\n", baseline)
            self.assertIn("fetch-depth: 0", baseline)
            self.assertIn("cancel-in-progress: ${{ github.event_name == 'pull_request' }}", baseline)
            self.assertIn("github.event.pull_request.number || github.run_id", baseline)
            self.assertIn("name: Full validation completed\n        if: steps.scope.outputs.full == 'true'", baseline)
        self.assertIn('CHANNEL="beta"', workflow)
        self.assertIn('CHANNEL="rc"', workflow)
        self.assertIn('CHANNEL="stable"', workflow)
        self.assertIn('--channel "${{ steps.readiness.outputs.channel }}"', workflow)
        self.assertIn("--recover-draft", workflow)




class BootstrapTests(unittest.TestCase):
    def test_document_bindings_reuse_sources_and_reject_invalid_or_missing_replacements(self):
        layout = load_script("project_documents.py")
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            docs = root / "docs"
            docs.mkdir()
            (docs / "PRD.md").write_text("# Product requirements", encoding="utf-8")
            (docs / "README.md").write_text("# Start", encoding="utf-8")
            self.assertEqual(layout.paths(root)["PROJECT.md"], "docs/PRD.md")
            self.assertEqual(layout.paths(root)["README.md"], "docs/README.md")
            bindings = docs / "document-paths.json"
            bindings.write_text(json.dumps({"STATUS.md": None, "ROADMAP.md": "docs/PRD.md"}), encoding="utf-8")
            self.assertIsNone(layout.paths(root)["STATUS.md"])
            self.assertEqual(layout.paths(root)["ROADMAP.md"], "docs/PRD.md")
            for target in ("../outside.md", "R:/outside.md", ".git/config.md", "docs/new-brief.md"):
                with self.subTest(target=target):
                    bindings.write_text(json.dumps({"PROJECT.md": target}), encoding="utf-8")
                    with self.assertRaises(layout.DocumentLayoutError):
                        layout.paths(root)

    def test_bootstrap_does_not_overwrite_existing_status(self):
        with tempfile.TemporaryDirectory() as td, tempfile.TemporaryDirectory() as hd:
            root = Path(td)
            local_home = Path(hd)
            subprocess.run(["git", "init", "-q"], cwd=root, check=True)
            status = root / "STATUS.md"
            status.write_text("keep me\n", encoding="utf-8")
            env = os.environ.copy()
            env["VIBE_CODING_HOME"] = str(local_home)
            cmd = [
                sys.executable, str(ROOT / "scripts" / "bootstrap_project.py"),
                "--root", str(root), "--profile", "minimal",
                "--objective", "Test objective", "--json",
            ]
            out = subprocess.run(cmd, text=True, capture_output=True, check=True, env=env)
            data = json.loads(out.stdout)
            self.assertEqual(status.read_text(encoding="utf-8"), "keep me\n")
            self.assertTrue(any("STATUS.md: exists" in item for item in data["skipped"]))
            self.assertFalse((root / ".vibe").exists())
            self.assertFalse((root / ".gitignore").exists())
            states = list((local_home / "projects").glob("*/state/project.json"))
            self.assertEqual(len(states), 1)
            exclude = (root / ".git" / "info" / "exclude").read_text(encoding="utf-8")
            self.assertIn("graphify-out/", exclude)
            self.assertIn("Vibe Coding Skill local-only artifacts", exclude)

    def test_standard_skips_project_doc_without_product_facts(self):
        with tempfile.TemporaryDirectory() as td, tempfile.TemporaryDirectory() as hd:
            root = Path(td)
            subprocess.run(["git", "init", "-q"], cwd=root, check=True)
            env = os.environ.copy()
            env["VIBE_CODING_HOME"] = hd
            cmd = [
                sys.executable, str(ROOT / "scripts" / "bootstrap_project.py"),
                "--root", str(root), "--profile", "standard",
                "--objective", "Test objective", "--json",
            ]
            out = subprocess.run(cmd, text=True, capture_output=True, check=True, env=env)
            data = json.loads(out.stdout)
            self.assertFalse((root / "PROJECT.md").exists())
            self.assertFalse((root / "docs").exists())
            self.assertFalse((root / ".vibe").exists())
            self.assertTrue(any("PROJECT.md: insufficient" in item for item in data["skipped"]))


class IntegrationGuardTests(unittest.TestCase):
    def setUp(self):
        with mock.patch.object(sys, "path", [str(ROOT / "scripts"), *sys.path]):
            self.guard = load_script("integration_guard.py")
        self.graph = {"available": True, "graph_exists": True, "fresh": True, "stale": False}
        self.ready = {"gate": "BLOCK", "release_scan_verified": False, "failures": ["missing native Trivy"]}

    def fixture_check(self, **kwargs):
        with mock.patch.object(self.guard, "run", return_value=(0, "fixture-head")), \
             mock.patch.object(self.guard.github_traceability, "detect", return_value={}), \
             mock.patch.object(self.guard.graph_provider, "status", return_value=self.graph), \
             mock.patch.object(self.guard.shutil, "which", side_effect=lambda name: "git" if name == "git" else None), \
             mock.patch.object(self.guard.trivy_compat, "local_readiness", return_value=self.ready):
            return self.guard.check(ROOT, kwargs.pop("tier", 3), **kwargs)

    def test_development_and_legacy_health_do_not_grant_security_completion(self):
        for operation in ("health", "development"):
            result = self.fixture_check(operation=operation, graph_use="source")
            self.assertEqual(result["status"], "WARN")
            self.assertEqual(result["problems"], [])
            self.assertFalse(result["release_scan_verified"])
            self.assertFalse(result["task_evidence_checked"])
            self.assertEqual(result["publication_security_gate"], "NOT_CHECKED")
        completion = load_script("completion_gate.py").evaluate({
            "schema_version": 2, "status": "Done", "risk_tier": 0,
            "acceptance_criteria": [{"id": "security", "description": "Required authorization check",
                                     "required": True, "met": False, "evidence_ids": ["security"]}],
            "evidence": [{"id": "health", "kind": "test", "result": "pass", "required": False},
                         {"id": "security", "kind": "security", "result": "unavailable", "required": True}],
        })
        self.assertEqual(completion["gate"], "BLOCK")
        self.assertTrue(any("required evidence security did not pass" in x for x in completion["failures"]))

    def test_stale_or_absent_graph_blocks_only_authoritative_reliance(self):
        for state in ({"fresh": False, "stale": True, "graph_exists": True},
                      {"fresh": False, "stale": False, "graph_exists": False}):
            self.graph.update(state)
            for tier in (0, 3):
                with self.subTest(state=state, tier=tier):
                    self.assertEqual(self.fixture_check(tier=tier, graph_use="authoritative")["status"], "FAIL")
                    self.assertNotEqual(self.fixture_check(tier=tier, graph_use="source")["status"], "FAIL")
                    self.assertNotEqual(self.fixture_check(tier=tier)["status"], "FAIL")
        self.graph.update(fresh=True, stale=False, graph_exists=True)
        self.assertEqual(self.fixture_check(tier=0, graph_use="authoritative")["status"], "PASS")

    def test_publication_context_and_final_inputs_are_required(self):
        with mock.patch.object(self.guard.trivy_compat, "release_scan") as scan:
            for options in ({"operation": "publication"}, {"operation": "unknown"},
                            {"operation": "development", "release_target": "dist"},
                            {"operation": "publication", "release_target": "dist", "release_report": ROOT / "scan.json"}):
                with self.subTest(options=options):
                    result = self.fixture_check(**options)
                    self.assertEqual(result["status"], "FAIL")
                    self.assertFalse(result["release_scan_verified"])
            scan.assert_not_called()

    def test_publication_uses_native_gate_and_never_accepts_presence_or_warning(self):
        self.ready = {"gate": "PASS", "runtime": "native", "version": "1.2.3", "release_scan_verified": False}
        report = ROOT.parent / "fixture-private" / "scan.json"
        for gate, verified, expected in [("PASS", True, "PASS"), ("PASS", False, "FAIL"),
                                         ("BLOCK", False, "FAIL"), ("BLOCK", True, "FAIL"), ("WARN", True, "FAIL")]:
            with self.subTest(gate=gate, verified=verified), mock.patch.object(
                self.guard.trivy_compat, "release_scan", return_value={"gate": gate, "release_scan_verified": verified},
            ) as scan:
                result = self.fixture_check(operation="publication", release_target="dist", release_report=report)
                self.assertEqual(result["status"], expected)
                self.assertEqual(result["publication_security_gate"], gate)
                scan.assert_called_once_with(str((ROOT / "dist").resolve()), report,
                                             target_type="fs", scanners="vuln,secret")
        with mock.patch.object(self.guard.trivy_compat, "release_scan") as scan:
            self.assertEqual(self.fixture_check(operation="publication")["status"], "FAIL")
            scan.assert_not_called()

    def test_missing_native_publication_never_uses_container_or_development_fallback(self):
        with mock.patch.object(self.guard.trivy_compat.subprocess, "run") as process:
            result = self.fixture_check(operation="publication", release_target="dist",
                                        release_report=ROOT.parent / "fixture-private" / "scan.json")
            self.assertEqual(result["status"], "FAIL")
            self.assertEqual(result["publication_security_gate"], "BLOCK")
            self.assertFalse(result["release_scan_verified"])
            process.assert_not_called()

    def test_legacy_cli_and_strict_exit_codes_remain_explicit(self):
        for arguments, result, expected in [([], {"status": "PASS", "problems": [], "warnings": []}, 0),
                                           ([], {"status": "WARN", "problems": [], "warnings": ["diagnostic"]}, 0),
                                           (["--strict"], {"status": "WARN", "problems": [], "warnings": ["diagnostic"]}, 1),
                                           ([], {"status": "FAIL", "problems": ["blocked"], "warnings": []}, 2)]:
            with self.subTest(arguments=arguments, result=result), mock.patch.object(
                sys, "argv", ["integration_guard.py", "--json", *arguments]), \
                 mock.patch.object(self.guard, "check", return_value=result) as check, redirect_stdout(io.StringIO()):
                self.assertEqual(self.guard.main(), expected)
                self.assertEqual(check.call_args.kwargs["operation"], "health")

    def _fake_exe(self, root: Path, name: str, body: str) -> None:
        path = root / name
        path.write_text("#!/bin/sh\n" + body + "\n", encoding="utf-8")
        path.chmod(path.stat().st_mode | stat.S_IEXEC)

    def test_tier2_reports_stale_graph_without_mutating_repo(self):
        with tempfile.TemporaryDirectory() as td, tempfile.TemporaryDirectory() as bindir, tempfile.TemporaryDirectory() as hd:
            root = Path(td)
            binroot = Path(bindir)
            local_home = Path(hd)
            subprocess.run(["git", "init", "-q"], cwd=root, check=True)
            subprocess.run(["git", "config", "user.email", "test@example.com"], cwd=root, check=True)
            subprocess.run(["git", "config", "user.name", "Test"], cwd=root, check=True)
            (root / "app.py").write_text("print('ok')\n", encoding="utf-8")
            subprocess.run(["git", "add", "."], cwd=root, check=True)
            subprocess.run(["git", "commit", "-qm", "init"], cwd=root, check=True)
            head = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=root, text=True).strip()
            self._fake_exe(binroot, "graphify", 'echo "graphify 0.9.64"')
            self._fake_exe(binroot, "trivy", 'echo "Version: 0.74.0"')
            env = os.environ.copy()
            env["PATH"] = str(binroot) + os.pathsep + env["PATH"]
            env["VIBE_CODING_HOME"] = str(local_home)
            local = subprocess.run(
                [sys.executable, str(ROOT / "scripts" / "local_workspace.py"),
                 "init", "--root", str(root), "--json"],
                text=True, capture_output=True, env=env, check=True,
            )
            workspace = Path(json.loads(local.stdout)["workspace"])
            (workspace / "state" / "graph-state.json").write_text(
                json.dumps({
                    "source_commit": "0" * 40,
                    "working_tree_fingerprint": "stale",
                    "provider": "graphify"
                }),
                encoding="utf-8",
            )
            graph_dir = workspace / "graph" / "graphify-out"
            graph_dir.mkdir(parents=True, exist_ok=True)
            (graph_dir / "graph.json").write_text('{"nodes":[],"links":[]}\n', encoding="utf-8")
            out = subprocess.run(
                [sys.executable, str(ROOT / "scripts" / "integration_guard.py"),
                 "--root", str(root), "--tier", "2", "--json"],
                text=True, capture_output=True, env=env, check=True,
            )
            data = json.loads(out.stdout)
            self.assertEqual(data["status"], "WARN")
            self.assertTrue(data["checks"]["graph_state"]["stale"])
            self.assertEqual(
                subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=root, text=True).strip(),
                head,
            )
            self.assertFalse((root / ".vibe").exists())


class LocalWorkspacePurityTests(unittest.TestCase):
    def test_local_workspace_uses_git_info_exclude_not_gitignore(self):
        with tempfile.TemporaryDirectory() as td, tempfile.TemporaryDirectory() as hd:
            root = Path(td)
            subprocess.run(["git", "init", "-q"], cwd=root, check=True)
            env = os.environ.copy()
            env["VIBE_CODING_HOME"] = hd
            out = subprocess.run(
                [sys.executable, str(ROOT / "scripts" / "local_workspace.py"),
                 "init", "--root", str(root), "--json"],
                text=True, capture_output=True, env=env, check=True,
            )
            data = json.loads(out.stdout)
            self.assertTrue(Path(data["workspace"]).is_dir())
            self.assertFalse((root / ".gitignore").exists())
            exclude = (root / ".git" / "info" / "exclude").read_text(encoding="utf-8")
            self.assertIn("graphify-out/", exclude)
            self.assertIn(".trivy/", exclude)
            self.assertIn(".claude/skills/vibe-coding-skill/", exclude)
            self.assertIn(".codex/skills/vibe-coding-skill/", exclude)
            self.assertIn(".agents/skills/vibe-coding-skill/", exclude)

    def test_purity_gate_blocks_tracked_tool_artifact_but_allows_product_tests(self):
        with tempfile.TemporaryDirectory() as td, tempfile.TemporaryDirectory() as hd:
            root = Path(td)
            subprocess.run(["git", "init", "-q"], cwd=root, check=True)
            subprocess.run(["git", "config", "user.email", "test@example.com"], cwd=root, check=True)
            subprocess.run(["git", "config", "user.name", "Test"], cwd=root, check=True)
            (root / "tests").mkdir()
            (root / "tests" / "test_app.py").write_text("def test_ok(): assert True\n", encoding="utf-8")
            subprocess.run(["git", "add", "."], cwd=root, check=True)
            subprocess.run(["git", "commit", "-qm", "product tests"], cwd=root, check=True)
            env = os.environ.copy()
            env["VIBE_CODING_HOME"] = hd
            subprocess.run(
                [sys.executable, str(ROOT / "scripts" / "local_workspace.py"),
                 "init", "--root", str(root), "--json"],
                text=True, capture_output=True, env=env, check=True,
            )
            clean = subprocess.run(
                [sys.executable, str(ROOT / "scripts" / "repository_purity.py"),
                 "--root", str(root), "--json"],
                text=True, capture_output=True, env=env,
            )
            self.assertEqual(clean.returncode, 0, clean.stdout + clean.stderr)

            (root / "graphify-out").mkdir()
            (root / "graphify-out" / "graph.json").write_text("{}\n", encoding="utf-8")
            subprocess.run(["git", "add", "-f", "graphify-out/graph.json"], cwd=root, check=True)
            dirty = subprocess.run(
                [sys.executable, str(ROOT / "scripts" / "repository_purity.py"),
                 "--root", str(root), "--json"],
                text=True, capture_output=True, env=env,
            )
            self.assertEqual(dirty.returncode, 2)
            result = json.loads(dirty.stdout)
            self.assertIn("graphify-out/graph.json", result["staged_forbidden"])
            self.assertNotIn("tests/test_app.py", result["staged_forbidden"])

            subprocess.run(["git", "reset", "-q"], cwd=root, check=True)
            skill_dir = root / ".claude" / "skills" / "vibe-coding-skill"
            skill_dir.mkdir(parents=True)
            (skill_dir / "SKILL.md").write_text("# local tool checkout\n", encoding="utf-8")
            subprocess.run(["git", "add", "-f", ".claude/skills/vibe-coding-skill/SKILL.md"], cwd=root, check=True)
            tool_checkout = subprocess.run(
                [sys.executable, str(ROOT / "scripts" / "repository_purity.py"),
                 "--root", str(root), "--json"],
                text=True, capture_output=True, env=env,
            )
            self.assertEqual(tool_checkout.returncode, 2)
            self.assertIn(
                ".claude/skills/vibe-coding-skill/SKILL.md",
                json.loads(tool_checkout.stdout)["staged_forbidden"],
            )



class GraphProviderContractTests(unittest.TestCase):
    def test_changed_inputs_or_provider_failure_keep_previous_graph_and_require_retry(self):
        from unittest.mock import patch, Mock
        sys.path.insert(0, str(ROOT / "scripts"))
        graph = load_script("graph_provider.py")
        with tempfile.TemporaryDirectory() as td:
            base = Path(td).resolve()
            root = base / "product"
            root.mkdir()
            subprocess.run(["git", "init", "-q", str(root)], check=True)
            for args in (["config", "user.name", "Fixture"], ["config", "user.email", "fixture@example.invalid"]):
                subprocess.run(["git", *args], cwd=root, check=True)
            source = root / "app.py"
            source.write_text("before", encoding="utf-8")
            subprocess.run(["git", "add", "."], cwd=root, check=True)
            subprocess.run(["git", "commit", "-qm", "baseline"], cwd=root, check=True)
            original_run, original_copy = graph.run, graph.shutil.copy2
            mode = "stable"
            calls = []
            def provider(command, cwd, timeout=600):
                if command[0] != "fixture-provider":
                    return original_run(command, cwd, timeout)
                calls.append(mode)
                output = cwd / "graphify-out"
                output.mkdir(exist_ok=True)
                (output / "graph.json").write_text(json.dumps({"input": (cwd / "app.py").read_text()}), encoding="utf-8")
                if mode == "live":
                    source.write_text("after", encoding="utf-8")
                elif mode == "shadow":
                    (cwd / "app.py").write_text("mutated", encoding="utf-8")
                return (1, "injected provider failure") if mode == "failed" else (0, "built")
            session = Mock()
            session.resolve.return_value = {"selected_version": "fixture"}
            with patch.dict(os.environ, {"VIBE_CODING_HOME": str(base / "state")}), patch.object(graph.toolchain_runtime, "new_session", return_value=session), patch.object(graph.toolchain_runtime, "command", return_value=["fixture-provider"]), patch.object(graph, "run", side_effect=provider):
                result = graph.refresh(root)
                self.assertTrue(result["fresh"])
                graph_path, state_path = Path(result["graph_path"]), Path(result["state_path"])
                graph_bytes, state_bytes = graph_path.read_bytes(), state_path.read_bytes()
                for mode in ("live", "shadow", "failed"):
                    with self.subTest(mode=mode), self.assertRaises(RuntimeError):
                        graph.refresh(root)
                    self.assertEqual(graph_path.read_bytes(), graph_bytes)
                    self.assertEqual(state_path.read_bytes(), state_bytes)
                    if mode == "live":
                        self.assertFalse(graph.status(root)["fresh"])
                    source.write_text("before", encoding="utf-8")
                # Copy-time mutation that does not persist in the live tree must
                # still be caught by checking the actual provider input copy.
                def changed_copy(src, dst, *args, **kwargs):
                    result = original_copy(src, dst, *args, **kwargs)
                    if src == source:
                        Path(dst).write_text("intermediate", encoding="utf-8")
                    return result
                count = len(calls)
                with patch.object(graph.shutil, "copy2", side_effect=changed_copy), self.assertRaisesRegex(RuntimeError, "inputs changed"):
                    graph.refresh(root, mode="full")
                self.assertEqual(len(calls), count)
                self.assertEqual(graph_path.read_bytes(), graph_bytes)
                mode = "stable"
                self.assertTrue(graph.refresh(root)["fresh"])
                # Old metadata and partially replaced output are never current.
                state = json.loads(state_path.read_text())
                state["schema_version"] = 2
                state.pop("source_snapshot_sha256")
                state_path.write_text(json.dumps(state), encoding="utf-8")
                self.assertFalse(graph.status(root)["fresh"])
                self.assertTrue(graph.refresh(root)["fresh"])
                graph_path.write_text('{"input":"different"}', encoding="utf-8")
                self.assertFalse(graph.status(root)["fresh"])

    def _fake_graphify(self, bindir: Path) -> None:
        fake_cli(bindir, "graphify", """import json, sys
from pathlib import Path
command = sys.argv[1]
if command == "--version":
    print("graphify 0.9.64")
elif command in {"extract", "update"}:
    output = Path("graphify-out")
    output.mkdir(exist_ok=True)
    (output / "graph.json").write_text(json.dumps({
        "nodes": [{"id": "alpha", "label": "alpha"}, {"id": "beta", "label": "beta"}],
        "links": [{"source": "alpha", "target": "beta"}],
    }))
    print("built")
elif command in {"query", "explain", "path"}:
    print(command + "-ok")
else:
    raise SystemExit(2)
""")

    def test_refresh_uses_shadow_workspace_and_detects_working_tree_staleness(self):
        with tempfile.TemporaryDirectory() as td, tempfile.TemporaryDirectory() as hd, tempfile.TemporaryDirectory() as bd:
            root = Path(td)
            local_home = Path(hd)
            bindir = Path(bd)
            subprocess.run(["git", "init", "-q"], cwd=root, check=True)
            subprocess.run(["git", "config", "user.email", "test@example.com"], cwd=root, check=True)
            subprocess.run(["git", "config", "user.name", "Test"], cwd=root, check=True)
            (root / "app.py").write_text("def alpha(): return 1\n", encoding="utf-8")
            subprocess.run(["git", "add", "."], cwd=root, check=True)
            subprocess.run(["git", "commit", "-qm", "init"], cwd=root, check=True)
            self._fake_graphify(bindir)
            env = os.environ.copy()
            env["PATH"] = isolated_cli_path(bindir)
            env["VIBE_CODING_HOME"] = str(local_home)
            env["VIBE_TOOLCHAIN_GRAPHIFY_SESSION_VERSION"] = "0.9.64"

            refresh = subprocess.run(
                [sys.executable, str(ROOT / "scripts" / "graph_provider.py"),
                 "refresh", "--root", str(root), "--mode", "full", "--json"],
                text=True, capture_output=True, env=env,
            )
            self.assertEqual(refresh.returncode, 0, refresh.stdout + refresh.stderr)
            result = json.loads(refresh.stdout)
            self.assertTrue(Path(result["graph_path"]).exists())
            self.assertFalse((root / "graphify-out").exists())

            status = subprocess.run(
                [sys.executable, str(ROOT / "scripts" / "graph_provider.py"),
                 "status", "--root", str(root), "--json"],
                text=True, capture_output=True, env=env, check=True,
            )
            self.assertTrue(json.loads(status.stdout)["fresh"])

            (root / "app.py").write_text("def alpha(): return 2\n", encoding="utf-8")
            stale = subprocess.run(
                [sys.executable, str(ROOT / "scripts" / "graph_provider.py"),
                 "status", "--root", str(root), "--json"],
                text=True, capture_output=True, env=env, check=True,
            )
            self.assertTrue(json.loads(stale.stdout)["stale"])

            blocked = subprocess.run(
                [sys.executable, str(ROOT / "scripts" / "graph_provider.py"),
                 "query", "alpha", "--root", str(root), "--json"],
                text=True, capture_output=True, env=env,
            )
            self.assertEqual(blocked.returncode, 2)

            refreshed = subprocess.run(
                [sys.executable, str(ROOT / "scripts" / "graph_provider.py"),
                 "refresh", "--root", str(root), "--mode", "auto", "--json"],
                text=True, capture_output=True, env=env,
            )
            self.assertEqual(refreshed.returncode, 0, refreshed.stdout + refreshed.stderr)
            self.assertEqual(json.loads(refreshed.stdout)["mode"], "incremental")


class GitHubTraceabilityTests(unittest.TestCase):
    def _fake_gh(self, bindir: Path) -> None:
        fake_cli(bindir, "gh", """import json, sys
args = sys.argv[1:]
if args[:2] == ["auth", "status"]:
    raise SystemExit(0)
if args[:2] == ["issue", "list"]:
    print("[]"); raise SystemExit(0)
if args[:2] == ["pr", "list"]:
    print("[]"); raise SystemExit(0)
if args[:2] == ["release", "list"]:
    print("[]"); raise SystemExit(0)
if args and args[0] == "api":
    endpoint = args[1]
    if endpoint.endswith("/issues/42"):
        print(json.dumps({"number":42,"state":"open","html_url":"https://github.com/acme/demo/issues/42","title":"[REQ-1] Demo","body":"REQ-1 acceptance"}))
    elif endpoint.endswith("/pulls/57"):
        print(json.dumps({"number":57,"state":"closed","merged_at":"2026-01-01T00:00:00Z","html_url":"https://github.com/acme/demo/pull/57","body":"Closes #42"}))
    elif endpoint.endswith("/releases/tags/v1"):
        print(json.dumps({"tag_name":"v1","published_at":"2026-01-02T00:00:00Z","html_url":"https://github.com/acme/demo/releases/tag/v1"}))
    else:
        raise SystemExit(1)
    raise SystemExit(0)
if args[:2] == ["issue", "create"]:
    print("https://github.com/acme/demo/issues/99"); raise SystemExit(0)
raise SystemExit(2)
""")

    def test_record_snapshot_verify_and_dry_run_stay_local(self):
        with tempfile.TemporaryDirectory() as td, tempfile.TemporaryDirectory() as hd, tempfile.TemporaryDirectory() as bd:
            root = Path(td)
            bindir = Path(bd)
            subprocess.run(["git", "init", "-q"], cwd=root, check=True)
            subprocess.run(["git", "remote", "add", "origin", "https://github.com/acme/demo.git"], cwd=root, check=True)
            self._fake_gh(bindir)
            env = os.environ.copy()
            env["PATH"] = isolated_cli_path(bindir)
            env["VIBE_CODING_HOME"] = hd

            record = subprocess.run(
                [sys.executable, str(ROOT / "scripts" / "github_traceability.py"), "record", "REQ-1",
                 "--root", str(root), "--issue", "42", "--pr", "57", "--test", "pytest", "--release", "v1", "--json"],
                text=True, capture_output=True, env=env,
            )
            self.assertEqual(record.returncode, 0, record.stdout + record.stderr)
            self.assertFalse((root / "traceability.json").exists())

            snapshot = subprocess.run(
                [sys.executable, str(ROOT / "scripts" / "github_traceability.py"), "snapshot",
                 "--root", str(root), "--json"],
                text=True, capture_output=True, env=env,
            )
            self.assertEqual(snapshot.returncode, 0, snapshot.stdout + snapshot.stderr)

            verify = subprocess.run(
                [sys.executable, str(ROOT / "scripts" / "github_traceability.py"), "verify",
                 "--root", str(root), "--requirement-id", "REQ-1", "--json"],
                text=True, capture_output=True, env=env,
            )
            self.assertEqual(verify.returncode, 0, verify.stdout + verify.stderr)
            self.assertEqual(json.loads(verify.stdout)["status"], "PASS")

            plan = subprocess.run(
                [sys.executable, str(ROOT / "scripts" / "github_traceability.py"), "create-issue",
                 "--root", str(root), "--title", "[REQ-2] Plan", "--body", "Acceptance criteria", "--json"],
                text=True, capture_output=True, env=env,
            )
            self.assertEqual(plan.returncode, 0, plan.stdout + plan.stderr)
            self.assertFalse(json.loads(plan.stdout)["applied"])

            milestone = subprocess.run(
                [sys.executable, str(ROOT / "scripts" / "github_traceability.py"), "create-milestone",
                 "--root", str(root), "--title", "v1", "--json"],
                text=True, capture_output=True, env=env,
            )
            self.assertEqual(milestone.returncode, 0, milestone.stdout + milestone.stderr)
            self.assertFalse(json.loads(milestone.stdout)["applied"])

            project_item = subprocess.run(
                [sys.executable, str(ROOT / "scripts" / "github_traceability.py"), "add-to-project",
                 "--root", str(root), "--project-number", "1",
                 "--url", "https://github.com/acme/demo/issues/42", "--json"],
                text=True, capture_output=True, env=env,
            )
            self.assertEqual(project_item.returncode, 0, project_item.stdout + project_item.stderr)
            self.assertFalse(json.loads(project_item.stdout)["applied"])


class ProjectStateAutomationTests(unittest.TestCase):
    def test_capture_drift_and_handoff_are_local_only(self):
        with tempfile.TemporaryDirectory() as td, tempfile.TemporaryDirectory() as hd:
            root = Path(td)
            subprocess.run(["git", "init", "-q"], cwd=root, check=True)
            subprocess.run(["git", "config", "user.email", "test@example.com"], cwd=root, check=True)
            subprocess.run(["git", "config", "user.name", "Test"], cwd=root, check=True)
            (root / "README.md").write_text("# Demo\n", encoding="utf-8")
            subprocess.run(["git", "add", "."], cwd=root, check=True)
            subprocess.run(["git", "commit", "-qm", "init"], cwd=root, check=True)
            env = os.environ.copy()
            env["VIBE_CODING_HOME"] = hd

            capture = subprocess.run(
                [sys.executable, str(ROOT / "scripts" / "project_state.py"), "capture",
                 "--root", str(root), "--json"],
                text=True, capture_output=True, env=env,
            )
            self.assertEqual(capture.returncode, 0, capture.stdout + capture.stderr)
            state = json.loads(capture.stdout)
            self.assertTrue(Path(state["state_path"]).exists())
            self.assertFalse((root / "project-state.json").exists())

            (root / "README.md").write_text("# Demo\nchanged\n", encoding="utf-8")
            drift = subprocess.run(
                [sys.executable, str(ROOT / "scripts" / "project_state.py"), "drift",
                 "--root", str(root), "--json"],
                text=True, capture_output=True, env=env,
            )
            self.assertEqual(drift.returncode, 0, drift.stdout + drift.stderr)
            drift_data = json.loads(drift.stdout)
            self.assertEqual(drift_data["status"], "WARN")
            self.assertIn("working tree changed", drift_data["comparison"]["changes"])

            handoff = subprocess.run(
                [sys.executable, str(ROOT / "scripts" / "project_state.py"), "handoff",
                 "--root", str(root), "--write-local", "--json"],
                text=True, capture_output=True, env=env,
            )
            self.assertEqual(handoff.returncode, 0, handoff.stdout + handoff.stderr)
            self.assertTrue(Path(json.loads(handoff.stdout)["handoff_path"]).exists())
            self.assertFalse((root / "handoff.md").exists())


if __name__ == "__main__":
    unittest.main()
