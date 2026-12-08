#!/usr/bin/env python3
"""Offline installation and portability validation for Vibe Coding Skill."""

from __future__ import annotations

import argparse
import json
import os
import platform
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any

MIN_PYTHON = (3, 10)

RUNTIME_SCRIPTS = [
    "doctor.py",
    "change_budget.py",
    "bootstrap_project.py",
    "project_documents.py",
    "dependency_guard.py",
    "risk_classifier.py",
    "integration_guard.py",
    "context_router.py",
    "specialist_manager.py",
    "specialist_handoff.py",
    "assignment_runtime.py",
    "execution_plan.py",
    "behavior_contract.py",
    "evidence_capture.py",
    "receipt_validation.py",
    "completion_gate.py",
    "release_readiness.py",
    "local_workspace.py",
    "repository_purity.py",
    "graph_provider.py",
    "toolchain_resolution.py",
    "toolchain_runtime.py",
    "graphify_compat.py",
    "trivy_compat.py",
    "wordpress_artifact.py",
    "github_traceability.py",
    "project_state.py",
    "resume_context.py",
    "state_recovery.py",
    "skill_lifecycle.py",
    "evaluate_agent_output.py",
]

REQUIRED_REFS = [
    "skill-feedback.md",
    "shared-improvement-contracts.md",
    "specialist-authority.md",
    "operating-model.md",
    "product-installation-and-runtime.md",
    "risk-and-autonomy.md",
    "project-intelligence.md",
    "security-and-dependencies.md",
    "project-state-and-traceability.md",
    "project-documentation.md",
    "execution-and-verification.md",
    "execution-receipts.md",
    "bootstrap-and-evals.md",
    "risk-classifier-and-integrations.md",
    "validation-and-benchmarking.md",
    "local-workspace-and-repository-purity.md",
    "graph-provider-contract.md",
    "github-traceability-automation.md",
    "project-state-automation.md",
    "recovery-and-resume.md",
    "installation-and-lifecycle.md",
    "context-routing-and-execution.md",
    "toolchain-version-resolution.md",
    "version-matched-documentation.md",
    "wordpress-delivery.md",
    "specialist-composition.md",
]

REQUIRED_RUNTIME_FILES = [
    "config/specialists.json",
    "config/toolchain.json",
    "config/context-routing.json",
    "evals/scenarios.json",
    "evals/agent-output.schema.json",
    "evals/AGENT_OUTPUT_SCHEMA.md",
    "agents/openai.yaml",
    "assets/templates/AGENTS.md",
    "assets/templates/ARCHITECTURE.md",
    "assets/templates/PROJECT.md",
    "assets/templates/PROJECT_GRAPH.md",
    "assets/templates/ROADMAP.md",
    "assets/templates/STATUS.md",
    "packs/README.md",
    "packs/php.md",
    "packs/wordpress.md",
    "packs/woocommerce.md",
    "packs/browser-js.md",
    "packs/wordpress-rest.md",
    "packs/external-http.md",
    "packs/payments.md",
    "packs/security-web.md",
    "packs/performance-web.md",
]

JSON_RUNTIME_FILES = [
    "config/specialists.json",
    "config/toolchain.json",
    "config/context-routing.json",
    "evals/scenarios.json",
    "evals/agent-output.schema.json",
]


def skill_metadata(root: Path) -> dict[str, str]:
    skill = root / "SKILL.md"
    if not skill.exists():
        return {}
    text = skill.read_text(encoding="utf-8")
    parts = text.split("---", 2)
    if len(parts) != 3:
        return {}
    fields: dict[str, str] = {}
    for line in parts[1].splitlines():
        if ":" in line and not line.startswith((" ", "\t")):
            key, value = line.split(":", 1)
            fields[key.strip()] = value.strip().strip('"')
    version_match = re.search(r'(?m)^  version:\s*"([^"]+)"\s*$', parts[1])
    if version_match:
        fields["version"] = version_match.group(1)
    return fields


def required_path_failures(root: Path) -> list[str]:
    failures: list[str] = []

    for name in RUNTIME_SCRIPTS:
        path = root / "scripts" / name
        if not path.exists():
            failures.append(f"missing runtime script: scripts/{name}")

    for name in REQUIRED_REFS:
        path = root / "references" / name
        if not path.exists():
            failures.append(f"missing reference: references/{name}")

    for rel in REQUIRED_RUNTIME_FILES:
        path = root / rel
        if not path.exists():
            failures.append(f"missing runtime file: {rel}")

    return failures


def run(
    cmd: list[str],
    cwd: Path,
    env: dict[str, str] | None = None,
) -> tuple[int, str]:
    effective_env = os.environ.copy()
    if env:
        effective_env.update(env)
    effective_env["PYTHONDONTWRITEBYTECODE"] = "1"
    p = subprocess.run(
        cmd,
        cwd=cwd,
        text=True,
        capture_output=True,
        env=effective_env,
    )
    return p.returncode, ((p.stdout or "") + "\n" + (p.stderr or "")).strip()


def validate(root: Path) -> dict[str, Any]:
    root = root.resolve()
    failures: list[str] = []
    warnings: list[str] = []

    python_ok = sys.version_info >= MIN_PYTHON
    if not python_ok:
        failures.append(
            f"Python {MIN_PYTHON[0]}.{MIN_PYTHON[1]}+ is required"
        )
    if not shutil.which("git"):
        failures.append("Git is required")

    metadata = skill_metadata(root)
    if metadata.get("name") != "vibe-coding-skill":
        failures.append("SKILL.md name must be vibe-coding-skill")
    if not metadata.get("version"):
        failures.append("SKILL.md version metadata is missing")

    skill_path = root / "SKILL.md"
    if skill_path.exists():
        skill_text = skill_path.read_text(encoding="utf-8")
        parts = skill_text.split("---", 2)
        body = parts[2] if len(parts) == 3 else ""
        if "\\n" in body:
            failures.append(
                "SKILL.md contains literal escaped newline sequences"
            )

    version_path = root / "VERSION"
    if version_path.exists() and metadata.get("version"):
        declared = version_path.read_text(encoding="utf-8").strip()
        if declared != metadata["version"]:
            failures.append(
                f"VERSION {declared!r} does not match "
                f"SKILL.md {metadata['version']!r}"
            )

    plugin_path = root / "plugin.json"
    if plugin_path.exists() and metadata.get("version"):
        try:
            plugin = json.loads(plugin_path.read_text(encoding="utf-8"))
            if plugin.get("version") != metadata["version"]:
                failures.append(
                    "plugin.json version does not match SKILL.md"
                )
            if plugin.get("name") != metadata.get("name"):
                failures.append("plugin.json name does not match SKILL.md")
        except json.JSONDecodeError as exc:
            failures.append(f"plugin.json is invalid JSON: {exc}")

    failures.extend(required_path_failures(root))

    for name in RUNTIME_SCRIPTS:
        path = root / "scripts" / name
        if not path.exists():
            continue
        try:
            compile(path.read_text(encoding="utf-8"), str(path), "exec")
        except Exception as exc:
            failures.append(f"cannot compile scripts/{name}: {exc}")

    for rel in JSON_RUNTIME_FILES:
        path = root / rel
        if not path.exists():
            continue
        try:
            value = json.loads(path.read_text(encoding="utf-8"))
        except json.JSONDecodeError as exc:
            failures.append(f"invalid runtime JSON {rel}: {exc}")
            continue
        if not isinstance(value, dict):
            failures.append(f"runtime JSON must be an object: {rel}")

    for name in RUNTIME_SCRIPTS:
        path = root / "scripts" / name
        if not path.exists():
            continue
        rc, out = run([sys.executable, str(path), "--help"], root)
        if rc != 0:
            failures.append(
                f"runtime import/help smoke failed: {name}: {out[-300:]}"
            )

    workspace_smoke: dict[str, Any] = {"ok": False}
    if (
        shutil.which("git")
        and (root / "scripts" / "local_workspace.py").exists()
        and (root / "scripts" / "repository_purity.py").exists()
    ):
        with (
            tempfile.TemporaryDirectory(
                prefix="vibe-install-project-"
            ) as td,
            tempfile.TemporaryDirectory(
                prefix="vibe-install-home-"
            ) as hd,
        ):
            project = Path(td)
            env = os.environ.copy()
            env["VIBE_CODING_HOME"] = hd
            rc, out = run(["git", "init", "-q"], project)
            if rc == 0:
                rc1, out1 = run(
                    [
                        sys.executable,
                        str(root / "scripts" / "local_workspace.py"),
                        "init",
                        "--root",
                        str(project),
                        "--json",
                    ],
                    root,
                    env,
                )
                rc2, out2 = run(
                    [
                        sys.executable,
                        str(root / "scripts" / "repository_purity.py"),
                        "--root",
                        str(project),
                        "--strict-excludes",
                        "--json",
                    ],
                    root,
                    env,
                )
                workspace_smoke = {
                    "ok": (
                        rc1 == 0
                        and rc2 == 0
                        and not (project / ".gitignore").exists()
                    ),
                    "workspace_output": out1[-1000:],
                    "purity_output": out2[-1000:],
                }
                if not workspace_smoke["ok"]:
                    failures.append(
                        "local workspace/purity smoke test failed"
                    )
            else:
                failures.append(
                    "temporary Git repository initialization failed: "
                    + out
                )

    optional_tools = {
        "graphify": bool(shutil.which("graphify")),
        "trivy": bool(shutil.which("trivy")),
        "gh": bool(shutil.which("gh")),
    }
    for tool, present in optional_tools.items():
        if not present:
            warnings.append(f"optional tool not installed: {tool}")

    return {
        "status": (
            "BLOCK"
            if failures
            else ("WARN" if warnings else "PASS")
        ),
        "offline": True,
        "platform": {
            "system": platform.system(),
            "release": platform.release(),
            "machine": platform.machine(),
            "python": platform.python_version(),
        },
        "skill": metadata,
        "python_supported": python_ok,
        "git_installed": bool(shutil.which("git")),
        "optional_tools": optional_tools,
        "workspace_smoke": workspace_smoke,
        "failures": failures,
        "warnings": warnings,
    }


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument(
        "--skill-root",
        default=str(Path(__file__).resolve().parents[1]),
    )
    ap.add_argument("--json", action="store_true")
    ns = ap.parse_args()
    result = validate(Path(ns.skill_root))
    if ns.json:
        print(json.dumps(result, indent=2, ensure_ascii=False))
    else:
        print(f"Installation Check: {result['status']}")
        for failure in result["failures"]:
            print(f"ERROR: {failure}")
        for warning in result["warnings"]:
            print(f"WARN: {warning}")
    return 2 if result["failures"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
