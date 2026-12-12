#!/usr/bin/env python3
"""Local project-state capture, drift detection, and handoff summary."""

from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import graph_provider
import github_traceability
import local_workspace
import behavior_contract
import context_router
import project_documents

DOCS = project_documents.ROLES


def run_git(root: Path, *args: str) -> tuple[int, str]:
    p = subprocess.run(["git", *args], cwd=root, text=True, capture_output=True)
    return p.returncode, (p.stdout or p.stderr).strip()


def file_hash(path: Path) -> str | None:
    if not path.exists() or not path.is_file():
        return None
    return hashlib.sha256(path.read_bytes()).hexdigest()


def delivery_inputs(state: dict, supplied: dict | None) -> dict:
    """Keep the last observation for handoff, never attest it as current by default."""
    if supplied is not None and not isinstance(supplied, dict):
        raise ValueError("delivery context must be an object")
    if supplied is not None:
        state["delivery_context"] = supplied
    state["delivery_context_status"] = ("supplied" if supplied is not None else
                                        "historical" if state.get("delivery_context") else "not-supplied")
    return supplied or {}


def current_state(root: Path, task_contract=None, completion_report=None, delivery_notes=None,
                  new_task: bool = False, accept_contract_change: str | None = None,
                  receipt_completion: bool = False, delivery_context=None,
                  reconcile_recovery: str | None = None,
                  reclassify_risk: str | None = None) -> dict[str, Any]:
    root = root.resolve()
    local_workspace.ensure_git_repo(root)
    _, head = run_git(root, "rev-parse", "HEAD")
    _, branch = run_git(root, "branch", "--show-current")
    _, status = run_git(root, "status", "--porcelain")
    _, origin = run_git(root, "remote", "get-url", "origin")

    project_meta_path = local_workspace.state_path(root, "project.json", create=False)
    project_meta = None
    if project_meta_path.exists():
        try:
            project_meta = json.loads(project_meta_path.read_text(encoding="utf-8"))
        except Exception:
            project_meta = None

    current = {
        "schema_version": 1,
        "captured_at": datetime.now(timezone.utc).isoformat(),
        "project_id": local_workspace.project_id(root),
        "root": str(root),
        "git": {
            "head": head or None,
            "branch": branch or None,
            "dirty": bool(status),
            "origin": origin or None,
            "working_tree_fingerprint": graph_provider.working_tree_fingerprint(root),
        },
        "graph": graph_provider.status(root),
        "github": github_traceability.detect(root),
        "project": project_meta,
        "documents": {
            role: {"path": rel, "present": bool(rel and (root / rel).is_file()),
                   "sha256": file_hash(root / rel) if rel else None}
            for role, rel in project_documents.paths(root).items()
        },
    }
    if reconcile_recovery is not None:
        if not behavior_contract.text(reconcile_recovery) or task_contract is None or not recovery_path(root).exists():
            raise ValueError("recovery reconciliation needs an explicit verified contract, reason and pending recovery")
        current["recovery_reconciliation"] = {"reason": reconcile_recovery, "authorization_verified": False}
    previous = load_previous(root, allow_reconstruction=reconcile_recovery is not None) or {}
    retained = previous.get("task_contract")
    if retained is not None:
        retained = behavior_contract.validate(retained)
        if previous.get("task_contract_sha256") != behavior_contract.digest(retained):
            raise ValueError("retained task contract fingerprint mismatch")
    contract = behavior_contract.validate(task_contract) if task_contract is not None else retained
    design_history = list(previous.get("design_decision_history", []))
    if contract is not None:
        contract = behavior_contract.inherit_design_decisions(retained, contract, design_history)
        owner_history = behavior_contract.inherit_owners(previous, contract)
        if owner_history:
            current["owner_decision_history"] = owner_history
    if retained and contract:
        old_design = behavior_contract.design_decisions(retained.get("design_decisions", []))
        new_design = behavior_contract.design_decisions(contract.get("design_decisions", []))
        for key, row in old_design.items():
            if row != new_design[key]:
                design_history.append({"task_id": retained["task_id"], "decision": row})
    if design_history:
        current["design_decision_history"] = design_history
    if sum((new_task, accept_contract_change is not None, reclassify_risk is not None)) > 1:
        raise ValueError("choose a new task, contract reconciliation or risk reclassification, not multiple")
    if new_task and (task_contract is None or (retained and contract["task_id"] == retained["task_id"])):
        raise ValueError("--new-task needs an explicit contract with a different task_id")
    if reclassify_risk is not None:
        if not behavior_contract.text(reclassify_risk) or task_contract is None or retained is None:
            raise ValueError("risk reclassification needs a retained and explicit replacement contract plus reason")
        behavior_contract.reconcile_risk(retained, contract)
        routed = context_router.plan(root, contract["objective"], contract["scope"], risk_facts=contract["risk_facts"])["task"]["risk"]
        if routed["scope_assessment"]["status"] != "accepted" or routed["tier"] > contract["risk_tier"]:
            raise ValueError("current routing does not support the proposed risk reclassification; inspect unresolved scope/effects")
    if retained and contract and not new_task:
        failures = behavior_contract.material_risk_losses(retained, contract)
        if failures:
            raise ValueError("; ".join(failures))
    if retained and contract and not new_task and accept_contract_change is None and reclassify_risk is None:
        failures = behavior_contract.compare(retained, contract)
        if failures:
            raise ValueError("; ".join(failures))
    if retained and contract and not new_task and reclassify_risk is None and contract["risk_tier"] < retained["risk_tier"]:
        raise ValueError("contract reconciliation cannot lower the retained risk floor")
    reconciliation_reason = reclassify_risk if reclassify_risk is not None else accept_contract_change
    if new_task:
        previous = {}
    elif reconciliation_reason is not None:
        if not behavior_contract.text(reconciliation_reason) or task_contract is None or retained is None:
            raise ValueError("contract reconciliation needs a retained and explicit replacement contract plus reason")
        if contract["task_id"] != retained["task_id"]:
            raise ValueError("a different task_id requires --new-task")
        current["contract_reconciliation"] = {"reason": reconciliation_reason,
            "previous_contract": retained, "previous_sha256": behavior_contract.digest(retained),
            "authorization_verified": False}
        if reclassify_risk is not None:
            current["contract_reconciliation"]["kind"] = "incidental-risk-reclassification"
    elif previous.get("contract_reconciliation"):
        current["contract_reconciliation"] = previous["contract_reconciliation"]
    if previous.get("recovery_reconciliation"):
        current["recovery_reconciliation"] = previous["recovery_reconciliation"]
    history = list(previous.get("contract_revisions", []))
    if retained and contract and not new_task and behavior_contract.digest(retained) != behavior_contract.digest(contract):
        history.append({"previous_contract": retained, "previous_sha256": behavior_contract.digest(retained),
                        "next_sha256": behavior_contract.digest(contract),
                        "reason": reconciliation_reason or "Compatible extension of retained obligations",
                        "authorization_verified": False})
    if history and not new_task:
        current["contract_revisions"] = history
    notes = dict(previous.get("delivery") or {})
    if delivery_notes:
        notes.update(delivery_notes)
    for field in ("how_to_use", "how_to_check", "next_action"):
        if field in notes and not behavior_contract.text(notes[field]):
            raise ValueError("delivery " + field + " must be a nonempty string")
    if "limitations" in notes and not behavior_contract.strings(notes["limitations"]):
        raise ValueError("delivery limitations must be a string array")
    if notes:
        current["delivery"] = notes
    if contract is not None:
        current["task_contract"] = contract
        current["task_contract_sha256"] = behavior_contract.digest(contract)
        # Only an independently retained task can carry the legacy workflow.
        # Fresh contracts and --new-task must not depend on an activation flag.
        expected_schema = 3 if receipt_completion or not previous.get("task_contract") else previous.get("completion_schema", 2)
        if type(expected_schema) is not int or expected_schema not in (2, 3):
            raise ValueError("unsupported retained completion workflow")
        current["completion_schema"] = expected_schema
        current["delivery_context"] = previous.get("delivery_context", {})
        supplied = delivery_inputs(current, delivery_context)
        context = {"head": current["git"]["head"], "working_tree_fingerprint": current["git"]["working_tree_fingerprint"],
                   "contract_sha256": current["task_contract_sha256"]}
        report = completion_report if completion_report is not None else previous.get("completion_report")
        report_context = context if completion_report is not None else previous.get("completion_context")
        current["acceptance"] = behavior_contract.completion(contract, report, report is not None and context != report_context,
            root=root, expected_schema=expected_schema, context=supplied)
        if report is not None:
            current["completion_report"] = report
            current["completion_context"] = report_context
    elif completion_report is not None:
        raise ValueError("completion report needs a task contract")
    return current


def state_path(root: Path, create: bool = False) -> Path:
    return local_workspace.state_path(root, "project-state.json", create=create)


def inherit_contract(root: Path, contract: dict, *, recorded=False) -> dict:
    """Read-only preparation: return the effective contract for planning/assignment."""
    rc, _ = run_git(root, "rev-parse", "--show-toplevel")
    previous = (load_previous(root) or {}) if rc == 0 else {}
    retained = previous.get("task_contract")
    current = behavior_contract.inherit_design_decisions(retained, contract, previous.get("design_decision_history", []))
    behavior_contract.inherit_owners(previous, current, recorded=recorded)
    if recorded and current.get("owner_decisions") != contract.get("owner_decisions"):
        raise ValueError("use the effective contract with retained owner decisions")
    if retained and retained["task_id"] == current["task_id"]:
        losses = behavior_contract.compare(retained, current)
        if losses:
            raise ValueError("reconcile retained task first: " + "; ".join(losses))
    return current


def backup_path(root: Path) -> Path:
    return local_workspace.state_path(root, "project-state-retained.json")


def recovery_path(root: Path) -> Path:
    return local_workspace.state_path(root, "project-state-recovery.json")


def read_snapshot(path: Path, root: Path) -> dict[str, Any]:
    value = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(value, dict) or value.get("recovery_required"):
        raise ValueError("state requires obligation reconstruction")
    if value.get("root") != str(root.resolve()):
        raise ValueError("state belongs to another root")
    if type(value.get("schema_version")) is not int or value["schema_version"] != 1:
        raise ValueError("unsupported project state version")
    if not isinstance(value.get("git"), dict) or not all(behavior_contract.text(value.get(k)) for k in ("project_id", "captured_at")):
        raise ValueError("incomplete retained project snapshot")
    if not isinstance(value.get("contract_revisions", []), list):
        raise ValueError("invalid contract revision history")
    if not isinstance(value.get("design_decision_history", []), list):
        raise ValueError("invalid design decision history")
    if not isinstance(value.get("owner_decision_history", []), list):
        raise ValueError("invalid owner decision history")
    for row in value.get("owner_decision_history", []):
        behavior_contract.owner_decisions([row])
    for record in value.get("design_decision_history", []):
        if not isinstance(record, dict) or set(record) != {"task_id", "decision"} or not behavior_contract.text(record["task_id"]):
            raise ValueError("invalid design decision history record")
        behavior_contract.design_decisions([record["decision"]])
    for revision in value.get("contract_revisions", []):
        if not isinstance(revision, dict) or not behavior_contract.text(revision.get("reason")) or not behavior_contract.text(revision.get("next_sha256")):
            raise ValueError("invalid contract revision record")
        if behavior_contract.digest(behavior_contract.validate(revision.get("previous_contract"))) != revision.get("previous_sha256"):
            raise ValueError("invalid prior contract fingerprint")
    if value.get("task_contract") is not None:
        contract = behavior_contract.validate(value["task_contract"])
        if behavior_contract.digest(contract) != value.get("task_contract_sha256"):
            raise ValueError("retained task contract fingerprint mismatch")
        ids = behavior_contract.design_decisions(contract.get("design_decisions", []))
        if any(record["decision"]["id"] not in ids for record in value.get("design_decision_history", [])):
            raise ValueError("retained design history lost its current decision")
        if type(value.get("completion_schema", 2)) is not int or value.get("completion_schema", 2) not in (2, 3):
            raise ValueError("unsupported retained completion workflow")
    elif any(key in value for key in ("task_contract_sha256", "completion_report", "contract_revisions", "design_decision_history", "owner_decision_history")):
        raise ValueError("retained task context is missing its contract")
    value.pop("state_path", None)  # CLI presentation, never a retained binding.
    return value


def load_previous(root: Path, *, allow_reconstruction: bool = False) -> dict[str, Any] | None:
    path = state_path(root, create=False)
    backup = backup_path(root)
    if recovery_path(root).exists():
        if allow_reconstruction:
            # A recovery interruption must not let explicit reconstruction
            # erase a still-readable accepted risk/obligation baseline.
            for candidate in (backup, path):
                try:
                    return read_snapshot(candidate, root)
                except (ValueError, OSError):
                    continue
            return None
        raise RuntimeError("retained obligations need explicit recovery reconciliation before continuing")
    if not path.exists() and not backup.exists():
        return None
    try:
        value = read_snapshot(path, root)
        if backup.exists() and value != read_snapshot(backup, root):
            raise ValueError("interrupted state capture; retained copy differs")
        return value
    except (ValueError, OSError) as exc:
        raise RuntimeError("local project state is unreadable; repair before replacing it") from exc


def compare(previous: dict[str, Any] | None, current: dict[str, Any]) -> dict[str, Any]:
    if not previous:
        return {"baseline_exists": False, "changes": ["no previous local state snapshot"]}
    changes: list[str] = []
    if previous.get("task_contract_sha256") != current.get("task_contract_sha256"):
        changes.append("task acceptance contract changed")
    if previous.get("git", {}).get("head") != current.get("git", {}).get("head"):
        changes.append("git head changed")
    if previous.get("git", {}).get("branch") != current.get("git", {}).get("branch"):
        changes.append("git branch changed")
    if previous.get("git", {}).get("working_tree_fingerprint") != current.get("git", {}).get("working_tree_fingerprint"):
        changes.append("working tree changed")
    if previous.get("graph", {}).get("fresh") != current.get("graph", {}).get("fresh"):
        changes.append("graph freshness changed")
    if previous.get("github", {}).get("repository") != current.get("github", {}).get("repository"):
        changes.append("GitHub repository identity changed")
    previous_docs = previous.get("documents", {})
    current_docs = current.get("documents", {})
    for name in DOCS:
        old, new = previous_docs.get(name, {}), current_docs.get(name, {})
        if (old.get("sha256") != new.get("sha256")
                or (old.get("present") and new.get("present") and old.get("path", name) != new.get("path", name))):
            changes.append(f"{name} changed")
    return {"baseline_exists": True, "changes": changes}


def capture(root: Path, **task_options) -> dict[str, Any]:
    previous = load_previous(root, allow_reconstruction=task_options.get("reconcile_recovery") is not None)
    current = current_state(root, **task_options)
    local_workspace.initialize(root)
    current["drift_from_previous"] = compare(previous, current)
    path = state_path(root, create=True)
    # Write the recoverable accepted snapshot first. A crash between replacements
    # is detected by load_previous and repair uses this validated pending copy.
    local_workspace.atomic_json(backup_path(root), current)
    local_workspace.atomic_json(path, current)
    recovery_path(root).unlink(missing_ok=True)
    current["state_path"] = str(path)
    return current


def drift(root: Path, **task_options) -> dict[str, Any]:
    previous = load_previous(root)
    current = current_state(root, **task_options)
    comparison = compare(previous, current)
    status = "WARN" if comparison["changes"] else "PASS"
    if not comparison["baseline_exists"]:
        status = "WARN"
    return {"status": status, "comparison": comparison, "current": current}


def handoff_markdown(state: dict[str, Any]) -> str:
    project = state.get("project") or {}
    objective = project.get("current_objective") or "Read the available project documents below."
    graph = state.get("graph") or {}
    github = state.get("github") or {}
    git_state = state.get("git") or {}
    lines = [
        "# Local Handoff Snapshot",
        "",
        f"- Objective: {objective}",
        f"- Branch: {git_state.get('branch')}",
        f"- HEAD: {git_state.get('head')}",
        f"- Working tree dirty: {git_state.get('dirty')}",
        f"- Graph fresh: {graph.get('fresh')}",
        f"- Graph path: {graph.get('graph_path')}",
        f"- GitHub repository: {github.get('repository')}",
        "",
        "Resume order:",
        " -> ".join(dict.fromkeys([row.get("path", role) for role, row in state.get("documents", {}).items()
                                  if row.get("present")] + ["GitHub", "source/tests"])),
        "",
        "This file is local operational state. Do not commit it to the project repository.",
        "",
    ]
    lines.extend(behavior_contract.handoff_lines(state))
    return "\n".join(lines)


def handoff(root: Path, write_local: bool, **task_options) -> dict[str, Any]:
    import specialist_handoff
    runtimes = specialist_handoff.runtime_context(root)
    state = capture(root, **task_options)
    markdown = handoff_markdown(state)
    if runtimes:
        markdown += "\n\n## Assignment resources for continuation\n\n" + "\n".join(json.dumps(row, ensure_ascii=False) for row in runtimes)
    result = {"state": state, "markdown": markdown}
    result["specialist_runtimes"] = runtimes
    if write_local:
        path = local_workspace.state_path(root, "handoff.md", create=True)
        path.write_text(markdown, encoding="utf-8")
        result["handoff_path"] = str(path)
    return result


def main() -> int:
    behavior_contract.configure_output()
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="command", required=True)

    for command in ("capture", "drift", "handoff"):
        p = sub.add_parser(command)
        p.add_argument("--root", default=".")
        p.add_argument("--json", action="store_true")
        p.add_argument("--task-contract", help="optional retained behavior contract JSON")
        p.add_argument("--completion-report", help="completion JSON for the retained schema-2 or schema-3 workflow")
        p.add_argument("--receipt-completion", action="store_true", help="migrate a retained legacy task to schema 3; new structured tasks use it automatically")
        p.add_argument("--delivery-context", help="independent relevant runtime/dataset JSON for receipt freshness")
        p.add_argument("--new-task", action="store_true", help="begin a different explicitly supplied task, within existing authorization")
        p.add_argument("--accept-contract-change", metavar="REASON", help="record a Head-reconciled material change; does not grant authorization")
        p.add_argument("--reclassify-risk", metavar="REASON", help="correct an incidental risk floor using reviewed non-runtime facts; preserve all other commitments")
        p.add_argument("--reconcile-recovery", metavar="REASON", help="reconstruct lost obligations from an independently verified explicit task contract")
        for field in ("how-to-use", "how-to-check", "next-action"):
            p.add_argument("--" + field)
        p.add_argument("--limitation", action="append", default=None)
        if command == "handoff":
            p.add_argument("--write-local", action="store_true")

    ns = ap.parse_args()
    root = Path(ns.root).resolve()
    try:
        options = {
            "task_contract": behavior_contract.read(ns.task_contract) if ns.task_contract else None,
            "completion_report": json.loads(Path(ns.completion_report).read_text(encoding="utf-8")) if ns.completion_report else None,
            "new_task": ns.new_task,
            "accept_contract_change": ns.accept_contract_change,
            "reclassify_risk": ns.reclassify_risk,
            "reconcile_recovery": ns.reconcile_recovery,
            "receipt_completion": ns.receipt_completion,
            "delivery_context": json.loads(ns.delivery_context) if ns.delivery_context else None,
            "delivery_notes": {k: v for k, v in {
                "how_to_use": ns.how_to_use, "how_to_check": ns.how_to_check,
                "next_action": ns.next_action, "limitations": ns.limitation,
            }.items() if v is not None},
        }
        if ns.command == "capture":
            result = capture(root, **options)
        elif ns.command == "drift":
            result = drift(root, **options)
        else:
            result = handoff(root, ns.write_local, **options)
    except (RuntimeError, ValueError, OSError) as exc:
        if ns.json:
            print(json.dumps({"ok": False, "error": str(exc)}, indent=2))
        else:
            print(f"ERROR: {exc}")
        return 2

    if ns.json:
        print(json.dumps(result, indent=2, ensure_ascii=False))
    elif ns.command == "handoff":
        print(result["markdown"])
    else:
        print(json.dumps(result, indent=2, ensure_ascii=False))
    state = result.get("state", result.get("current", result))
    return 2 if state.get("acceptance", {}).get("gate") == "BLOCK" else 0


if __name__ == "__main__":
    raise SystemExit(main())
