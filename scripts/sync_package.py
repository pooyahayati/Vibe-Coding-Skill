#!/usr/bin/env python3
"""Generate/check the portable Agent Plugin skill mirror from canonical root files."""

from __future__ import annotations

import argparse
import filecmp
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TARGET = ROOT / "skills" / "vibe-coding-skill"

RUNTIME_FILES = [
    Path("SKILL.md"),
    Path("config/toolchain.json"),
    Path("config/context-routing.json"),
    Path("config/specialists.json"),
    Path("evals/scenarios.json"),
    Path("evals/agent-output.schema.json"),
    Path("evals/AGENT_OUTPUT_SCHEMA.md"),
    Path("agents/openai.yaml"),
    Path("scripts/doctor.py"),
    Path("scripts/change_budget.py"),
    Path("scripts/bootstrap_project.py"),
    Path("scripts/project_documents.py"),
    Path("scripts/dependency_guard.py"),
    Path("scripts/risk_classifier.py"),
    Path("scripts/integration_guard.py"),
    Path("scripts/context_router.py"),
    Path("scripts/specialist_manager.py"),
    Path("scripts/specialist_handoff.py"),
    Path("scripts/assignment_runtime.py"),
    Path("scripts/execution_plan.py"),
    Path("scripts/behavior_contract.py"),
    Path("scripts/evidence_capture.py"),
    Path("scripts/receipt_validation.py"),
    Path("scripts/completion_gate.py"),
    Path("scripts/local_workspace.py"),
    Path("scripts/repository_purity.py"),
    Path("scripts/graph_provider.py"),
    Path("scripts/toolchain_resolution.py"),
    Path("scripts/toolchain_runtime.py"),
    Path("scripts/graphify_compat.py"),
    Path("scripts/trivy_compat.py"),
    Path("scripts/wordpress_artifact.py"),
    Path("scripts/github_traceability.py"),
    Path("scripts/project_state.py"),
    Path("scripts/resume_context.py"),
    Path("scripts/state_recovery.py"),
    Path("scripts/install_check.py"),
    Path("scripts/skill_lifecycle.py"),
    Path("scripts/evaluate_agent_output.py"),
    Path("scripts/release_readiness.py"),
]

RUNTIME_DIRS = [
    Path("references"),
    Path("assets/templates"),
    Path("packs"),
]


def expected_files() -> list[Path]:
    paths = list(RUNTIME_FILES)
    for directory in RUNTIME_DIRS:
        paths.extend(
            p.relative_to(ROOT)
            for p in sorted((ROOT / directory).rglob("*"))
            if p.is_file()
        )
    return paths


def check() -> int:
    problems: list[str] = []
    expected = set(expected_files())
    actual = {
        p.relative_to(TARGET)
        for p in TARGET.rglob("*")
        if p.is_file()
    } if TARGET.exists() else set()
    for extra in sorted(actual - expected):
        problems.append(f"unexpected: {TARGET.relative_to(ROOT) / extra}")
    for rel in expected:
        src = ROOT / rel
        dst = TARGET / rel
        if not dst.exists():
            problems.append(f"missing: {dst.relative_to(ROOT)}")
        elif not filecmp.cmp(src, dst, shallow=False):
            problems.append(f"drift: {dst.relative_to(ROOT)}")
    if problems:
        print("Portable package is out of sync:")
        for problem in problems:
            print(f"- {problem}")
        print("Run: python scripts/sync_package.py --write")
        return 1
    print("Portable package is synchronized.")
    return 0


def write() -> int:
    if TARGET.exists():
        shutil.rmtree(TARGET)
    for rel in expected_files():
        src = ROOT / rel
        dst = TARGET / rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(src, dst)
    print(f"Synchronized {len(expected_files())} files into {TARGET.relative_to(ROOT)}")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser()
    group = ap.add_mutually_exclusive_group(required=True)
    group.add_argument("--check", action="store_true")
    group.add_argument("--write", action="store_true")
    ns = ap.parse_args()
    return check() if ns.check else write()


if __name__ == "__main__":
    raise SystemExit(main())
