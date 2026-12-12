#!/usr/bin/env python3
"""Preserve observable task contracts; this module does not verify execution."""
from __future__ import annotations

import argparse
import copy
import hashlib
import importlib.util
import json
import re
import sys
from pathlib import Path
from typing import Any

_spec = importlib.util.spec_from_file_location("_behavior_completion", Path(__file__).with_name("completion_gate.py"))
_gate = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_gate)

_risk_spec = importlib.util.spec_from_file_location("_behavior_risk", Path(__file__).with_name("risk_classifier.py"))
_risk = importlib.util.module_from_spec(_risk_spec)
sys.modules[_risk_spec.name] = _risk
_risk_spec.loader.exec_module(_risk)


def text(value: Any) -> bool:
    return isinstance(value, str) and bool(value.strip())


def configure_output() -> None:
    """Keep non-ASCII task/handoff output readable through Windows pipes."""
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")


def strings(value: Any, nonempty: bool = False) -> bool:
    return isinstance(value, list) and (bool(value) or not nonempty) and all(text(v) for v in value)


def digest(value: Any) -> str:
    raw = json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False)
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def normalize_scope(value: str) -> str:
    scope = value.replace("\\", "/").strip().strip("/")
    if not scope:
        return ""
    # Normalize whole dot components without changing hidden or bracket names.
    return "/".join(part for part in scope.split("/") if part and part != ".") or "."


def path_covered(path: str, scopes: list[str]) -> bool:
    value = normalize_scope(path)
    relative = path.replace("\\", "/").strip()
    if not value or relative.startswith("/") or re.match(r"^[A-Za-z]:", relative) or ".." in value.split("/"):
        return False
    return any(scope == "." or value == scope or value.startswith(scope + "/")
               for scope in map(normalize_scope, scopes) if scope)


def overlaps(paths: list[str], scope: list[str]) -> bool:
    return any(path_covered(p, scope) for p in paths) or any(path_covered(p, paths) for p in scope)


def owner_decisions(rows: Any) -> dict[str, dict]:
    """Validate recorded product decisions. A source reference cannot authenticate its author."""
    if not isinstance(rows, list):
        raise ValueError("owner_decisions must be an array")
    result = {}
    for row in rows:
        if (not isinstance(row, dict) or not text(row.get("id")) or row["id"] in result
                or not text(row.get("question")) or not strings(row.get("scope"), True)
                or any(not path_covered(p, ["."]) for p in row["scope"])
                or row.get("status") not in ("pending", "proposed", "confirmed", "delegated")):
            raise ValueError("invalid or duplicate owner decision")
        status = row["status"]
        keys = {"id", "question", "scope", "status"}
        if status != "pending":
            keys.add("choice")
            if not text(row.get("choice")):
                raise ValueError("owner decision needs a concrete choice")
        if status in ("confirmed", "delegated"):
            keys.add("authority")
            grant = row.get("authority")
            allowed = ("delegation",) if status == "delegated" else ("user", "project")
            if (not isinstance(grant, dict) or set(grant) != {"kind", "reference", "statement"}
                    or grant["kind"] not in allowed or not all(text(v) for v in grant.values())):
                raise ValueError("settled owner decision needs a scoped source and statement")
        if set(row) != keys:
            raise ValueError("unexpected owner decision fields or authority on an unresolved choice")
        result[row["id"]] = row
    return result


def scoped_owners(contract: dict, scope: list[str], *, pending=False) -> dict[str, dict]:
    return {key: row for key, row in owner_decisions(contract.get("owner_decisions", [])).items()
            if overlaps(row["scope"], scope) and (not pending or row["status"] in ("pending", "proposed"))}


def inherit_owners(previous: dict, current: dict, *, recorded=False) -> list[dict]:
    """Carry relevant choices into a validated contract, archiving displaced rows in the existing snapshot."""
    retained = previous.get("task_contract") or {}
    history = list(previous.get("owner_decision_history", []))
    old = owner_decisions(retained.get("owner_decisions", []))
    latest = {row["id"]: row for row in history}
    latest.update(old)
    supplied = owner_decisions(current.get("owner_decisions", []))
    for key, row in latest.items():
        if overlaps(row["scope"], current["scope"]):
            supplied.setdefault(key, row)
        new = supplied.get(key)
        if new and (new["question"] != row["question"] or set(new["scope"]) != set(row["scope"])):
            raise ValueError("preserve the owner decision question and scope: " + key)
    if supplied and current["schema_version"] != 2:
        raise ValueError("use task-contract version 2 to retain applicable owner decisions")
    for row in [*history, *old.values()]:
        new = supplied.get(row["id"])
        if (new and "authority" in row and "authority" in new
                and row["authority"]["reference"].strip() == new["authority"]["reference"].strip()
                and (row != new or latest[row["id"]] != new)):
            raise ValueError("changed owner decision needs fresh authority: " + row["id"])
    if recorded and any(latest.get(k) != row for k, row in supplied.items()):
        raise ValueError("capture the current owner decisions before assignment or delivery")
    if supplied:
        current["owner_decisions"] = list(supplied.values())
    return history + [row for key, row in old.items() if supplied.get(key) != row]


def design_decisions(value: Any) -> dict[str, dict]:
    """Validate recorded authority, not conversation authenticity or visual quality."""
    if not isinstance(value, list):
        raise ValueError("design_decisions must be an array")
    result = {}
    fields = {"id", "kind", "description", "scope", "status", "basis", "authority"}
    for row in value:
        if (not isinstance(row, dict) or set(row) != fields
                or not text(row.get("id")) or row["id"] in result
                or not text(row.get("kind")) or row["kind"] not in {"choice", "sample"}
                or not text(row.get("description")) or not strings(row.get("scope"), True)
                or len(set(row["scope"])) != len(row["scope"])
                or any(not path_covered(p, ["."]) for p in row["scope"])
                or not text(row.get("status")) or row["status"] not in {"proposed", "unknown", "delegated", "approved"}):
            raise ValueError("invalid or duplicate design decision")
        basis, authority = row["basis"], row["authority"]
        if basis is not None and (not isinstance(basis, dict) or set(basis) != {"reference", "revision"}
                                  or not all(text(v) for v in basis.values())):
            raise ValueError("design basis needs a reference and revision")
        if basis is None and row["status"] != "unknown":
            raise ValueError("known design decision needs a revision-bound basis")
        if row["status"] in {"approved", "delegated"}:
            kind = "visual-approval" if row["status"] == "approved" else "design-delegation"
            if (not isinstance(authority, dict) or set(authority) != {"kind", "reference", "actor", "statement"}
                    or authority["kind"] != kind or not all(text(v) for v in authority.values())):
                raise ValueError("settled design needs scoped owner authority; implementation permission is insufficient")
        elif authority is not None:
            raise ValueError("proposed or unknown design cannot carry active owner authority")
        result[row["id"]] = row
    return result


def same_design_choice(old: dict, new: dict) -> bool:
    return (all(new[k] == old[k] for k in ("kind", "description", "basis"))
            and set(new["scope"]) == set(old["scope"]))


def design_changes(baseline: dict, current: dict, history=()) -> list[str]:
    """Keep known choices and prevent reuse of authority for a different choice."""
    before = design_decisions(baseline.get("design_decisions", []))
    after = design_decisions(current.get("design_decisions", []))
    failures = []
    for key, old in before.items():
        new = after.get(key)
        if new is None:
            failures.append("retained design decision removed: " + key)
            continue
        if new["kind"] != old["kind"]:
            failures.append("design decision kind changed: " + key)
        if old["authority"] and not new["authority"] and same_design_choice(old, new):
            failures.append("unchanged settled design cannot silently lose authority: " + key)
    # A proposed intermediate revision has no authority of its own. Still
    # compare the new grant with earlier uses for this particular decision.
    for old in [*before.values(), *(record["decision"] for record in history)]:
        new = after.get(old["id"])
        if (new and old["authority"] and new["authority"]
                and old["authority"]["reference"].strip() == new["authority"]["reference"].strip()
                and (old["status"] != new["status"] or not same_design_choice(old, new))):
            failures.append("changed design cannot reuse previous owner authority: " + old["id"])
    return failures


def inherit_design_decisions(baseline: dict | None, current: dict, history=()) -> dict:
    """Carry project choices into a successor contract; omitted rows are not deletion."""
    result = validate(current)
    if not baseline:
        return result
    old = design_decisions(validate(baseline).get("design_decisions", []))
    supplied = design_decisions(result.get("design_decisions", []))
    if old:
        result["design_decisions"] = list({**copy.deepcopy(old), **supplied}.values())
    failures = design_changes(baseline, result, history)
    if failures:
        raise ValueError("; ".join(failures))
    return validate(result)


def related_design_ids(contract: dict, scope: list[str]) -> set[str]:
    return {key for key, row in design_decisions(contract.get("design_decisions", [])).items()
            if overlaps(row["scope"], scope)}


def validate_design_delivery(contract: dict) -> None:
    """Bind delivery intent to existing decisions, criteria and rendered evidence."""
    if "design_delivery" not in contract:
        return  # Legacy records stay readable; applicable completion fails closed below.
    binding = contract["design_delivery"]
    if (not isinstance(binding, dict) or set(binding) != {"mode", "decision_ids", "criterion_ids"}
            or not text(binding.get("mode")) or binding["mode"] not in {"accepted-ui", "provisional-ui", "functional-only"}
            or any(not strings(binding.get(k), True) or len(set(binding[k])) != len(binding[k])
                   for k in ("decision_ids", "criterion_ids"))):
        raise ValueError("invalid scoped design_delivery binding")
    relevant = related_design_ids(contract, contract["scope"])
    required = {c["id"] for c in contract["acceptance_criteria"] if c["required"]}
    if set(binding["decision_ids"]) != relevant or not set(binding["criterion_ids"]) <= required:
        raise ValueError("design delivery omitted applicable decisions or required outcome links")
    if binding["mode"] != "accepted-ui":
        return
    decisions = design_decisions(contract["design_decisions"])
    if not any(decisions[key]["kind"] == "sample" for key in relevant):
        raise ValueError("accepted UI delivery needs its applicable sample decision")
    reviews = [e for e in contract["evidence_requirements"]
               if e["required"] and e["kind"] == "visual-check" and e["origin"] == "manual"
               and set(e["criterion_ids"]) & set(binding["criterion_ids"])]
    if not set(binding["criterion_ids"]) <= {c for e in reviews for c in e["criterion_ids"]}:
        raise ValueError("accepted UI delivery needs a linked rendered-review obligation")
    for key in relevant:
        affected = [p for p in contract["scope"] if path_covered(p, decisions[key]["scope"])]
        affected += [p for p in decisions[key]["scope"] if path_covered(p, contract["scope"])]
        if not any(all(path_covered(p, e.get("input_paths") or contract["scope"]) for p in affected)
                   and not any(path_covered(p, [x]) or path_covered(x, [p])
                               for p in affected for x in e.get("input_excludes", [])) for e in reviews):
            raise ValueError("rendered review does not cover affected design scope: " + key)


def design_completion(contract: dict, root=None) -> dict:
    """Check known owner obligations, never infer consent from a technical pass."""
    effective = validate(contract)
    if root is not None:
        import project_state
        effective = project_state.inherit_contract(Path(root), effective, recorded=True)
    relevant = related_design_ids(effective, effective["scope"])
    result = {"state": "not-applicable", "decision_ids": sorted(relevant), "pending_ids": [],
              "owner_approved": False, "rollout_design_ready": False, "failures": []}
    if not relevant:
        return result
    decisions = design_decisions(effective["design_decisions"])
    result["pending_ids"] = sorted(key for key in relevant if decisions[key]["status"] in {"proposed", "unknown"})
    result["state"] = "unverified"
    if not relevant <= design_decisions(contract.get("design_decisions", [])).keys():
        result["failures"].append("retained owner design decisions omitted from delivery: " + ", ".join(sorted(relevant)))
    binding = effective.get("design_delivery")
    if binding is None:
        result["failures"].append("applicable owner decisions need a scoped design_delivery binding: " + ", ".join(sorted(relevant)))
        return result
    # Inheritance may reveal decisions not known by the supplied delivery binding.
    validate_design_delivery(effective)
    if binding["mode"] != "accepted-ui":
        result["state"] = binding["mode"]
        return result
    result["failures"].extend("owner design decision unresolved: " + key for key in result["pending_ids"])
    if not result["failures"]:
        result["owner_approved"] = all(decisions[key]["status"] == "approved" for key in relevant)
        result["state"] = "approved" if result["owner_approved"] else "delegated"
        # Receipt-backed rendered review must still qualify before this becomes ready.
    return result


def validate(value: Any) -> dict[str, Any]:
    if not isinstance(value, dict) or value.get("format") != "vibe-task-contract":
        raise ValueError("expected vibe-task-contract object")
    if type(value.get("schema_version")) is not int or value["schema_version"] not in {1, 2}:
        raise ValueError("unsupported task-contract schema_version")
    if value["schema_version"] == 1 and ("verification_baseline" in value or (
            isinstance(value.get("acceptance_criteria"), list) and any(
                isinstance(c, dict) and "security_boundary" in c for c in value["acceptance_criteria"]))):
        raise ValueError("integrity/security bindings require task-contract schema 2; explicitly reconcile legacy state")
    if value["schema_version"] == 2 and set(value) - {
            "format", "schema_version", "task_id", "objective", "scope", "risk_tier", "risk_facts",
            "specialist_assignment_ids", "verification_baseline", "acceptance_criteria", "evidence_requirements",
            "design_decisions", "design_delivery", "owner_decisions"}:
        raise ValueError("unsupported task-contract schema 2 fields")
    if not all(text(value.get(k)) for k in ("task_id", "objective")) or not strings(value.get("scope"), True):
        raise ValueError("task contract requires task_id, objective and scope")
    if not _gate.valid_risk_tier(value.get("risk_tier")):
        raise ValueError("task contract requires risk_tier 0-3")
    design_decisions(value.get("design_decisions", []))
    if "owner_decisions" in value:
        if value["schema_version"] != 2:
            raise ValueError("owner decisions require task-contract version 2")
        for row in owner_decisions(value["owner_decisions"]).values():
            if not overlaps(row["scope"], value["scope"]):
                raise ValueError("owner decision outside task scope: " + row["id"])
    if "risk_facts" in value:
        if not isinstance(value["risk_facts"], dict):
            raise ValueError("task contract risk_facts must be an object")
        assessment = _risk.classify(value["objective"], value["scope"], value["risk_facts"])
        if value["risk_tier"] < assessment["tier"]:
            raise ValueError("task contract is below its assessed risk floor")
    if "specialist_assignment_ids" in value and (not strings(value["specialist_assignment_ids"]) or len(set(value["specialist_assignment_ids"])) != len(value["specialist_assignment_ids"])):
        raise ValueError("invalid retained specialist assignment IDs")
    if "verification_baseline" in value:
        baseline = value["verification_baseline"]
        if (not isinstance(baseline, dict) or set(baseline) != {"revision", "paths"}
                or not re.fullmatch(r"[0-9a-f]{40}|[0-9a-f]{64}", str(baseline.get("revision", "")))
                or not strings(baseline.get("paths"), True)
                or any(not path_covered(p, ["."]) for p in baseline["paths"])):
            raise ValueError("invalid pre-change verification baseline")
    criteria = value.get("acceptance_criteria")
    obligations = value.get("evidence_requirements")
    if not isinstance(criteria, list) or not criteria or not isinstance(obligations, list) or not obligations:
        raise ValueError("task contract requires criteria and evidence requirements")
    ids: set[str] = set()
    for row in criteria:
        if value["schema_version"] == 2 and isinstance(row, dict) and set(row) - {"id", "description", "required", "behavior", "security_boundary"}:
            raise ValueError("unsupported schema 2 criterion fields")
        if (not isinstance(row, dict) or not text(row.get("id")) or row["id"] in ids
                or not text(row.get("description")) or type(row.get("required")) is not bool):
            raise ValueError("invalid or duplicate acceptance criterion")
        ids.add(row["id"])
        if "met" in row or "evidence_ids" in row:
            raise ValueError("task snapshot must not contain completion outcome fields")
        if "security_boundary" in row:
            b = row.get("behavior", {})
            if (row["security_boundary"] is not True or not row["required"]
                    or not isinstance(b, dict) or not text(b.get("failure_expectation"))
                    or not strings(b.get("protected_invariants"), True)):
                raise ValueError("confirmed security boundary needs a required protective outcome and failure/state expectation")
        if "behavior" in row:
            b = row["behavior"]
            allowed = {"user_action", "expected_result", "starting_state", "failure_expectation", "protected_invariants"}
            if (not isinstance(b, dict) or set(b) - allowed
                    or not all(text(b.get(k)) for k in ("user_action", "expected_result"))
                    or any(k in b and not text(b[k]) for k in ("starting_state", "failure_expectation"))
                    or ("protected_invariants" in b and not strings(b["protected_invariants"]))):
                raise ValueError("invalid behavior: preserve action/result and relevant constraints")
    required_ids = {c["id"] for c in criteria if c["required"]}
    if not required_ids:
        raise ValueError("task contract requires a required outcome")
    seen: set[str] = set()
    covered: set[str] = set()
    for row in obligations:
        if value["schema_version"] == 2 and isinstance(row, dict) and set(row) - {"id", "criterion_ids", "kind", "origin", "required", "input_paths", "input_excludes", "artifact_paths", "description", "context_keys"}:
            raise ValueError("unsupported schema 2 requirement fields")
        if (not isinstance(row, dict) or not text(row.get("id")) or row["id"] in seen
                or not strings(row.get("criterion_ids"), True) or set(row["criterion_ids"]) - ids
                or not _gate.evidence_family(row.get("kind")) or not text(row.get("origin")) or row["origin"] not in {"collected", "reported", "manual"}
                or type(row.get("required")) is not bool):
            raise ValueError("invalid or unlinked evidence requirement")
        seen.add(row["id"])
        for field in ("input_paths", "input_excludes", "artifact_paths"):
            if field in row and not strings(row[field]):
                raise ValueError("invalid requirement " + field)
        if "context_keys" in row:
            if (value["schema_version"] != 2 or not strings(row["context_keys"], True)
                    or len(set(row["context_keys"])) != len(row["context_keys"])):
                raise ValueError("explicit context_keys require task-contract schema 2 and unique keys")
        if value["schema_version"] == 2 and row["required"] and _gate.evidence_family(row["kind"]) in {"performance", "recovery"} and not row.get("context_keys"):
            raise ValueError("operational evidence requires relevant environment/workload context_keys")
        if row["origin"] == "collected" and not strings(row.get("input_paths"), True):
            raise ValueError("collected requirement needs meaningful input_paths")
        if row["required"]:
            covered.update(row["criterion_ids"])
    if required_ids - covered:
        raise ValueError("required outcomes lack required evidence obligations")
    for criterion in criteria:
        if criterion.get("security_boundary"):
            if not any(e["required"] and criterion["id"] in e["criterion_ids"]
                       and _gate.evidence_family(e["kind"]) in {"verification", "integration", "runtime", "data", "manual"}
                       for e in obligations):
                raise ValueError("security outcome needs behavioral evidence; a scan or design review alone is insufficient")
    validate_design_delivery(value)
    digest(value)  # Reject non-JSON/non-finite extensions before persistence.
    return copy.deepcopy(value)


def read(path: str | Path) -> dict[str, Any]:
    return validate(json.loads(Path(path).read_text(encoding="utf-8")))


def evidence_context(requirement: dict, context: Any) -> dict:
    """Bind only explicitly accepted relevant context; legacy scopes stay intact."""
    if not isinstance(context, dict):
        raise ValueError("evidence context must be an object")
    keys = requirement.get("context_keys")
    if keys is None:
        return context
    if any(k not in context or context[k] is None or context[k] == "" or context[k] == {} or context[k] == [] for k in keys):
        raise ValueError("required evidence context is missing or empty")
    return {k: context[k] for k in keys}


def compare(baseline: dict[str, Any], current: dict[str, Any]) -> list[str]:
    baseline, current = validate(baseline), validate(current)
    failures = []
    if current["schema_version"] != baseline["schema_version"]:
        failures.append("task-contract version transition requires explicit reconciliation")
    for field in ("task_id", "objective", "scope"):
        if baseline[field] != current[field]:
            failures.append("retained task " + field + " changed")
    if current["risk_tier"] < baseline["risk_tier"]:
        failures.append("retained risk floor lowered")
    failures.extend(material_risk_losses(baseline, current))
    failures.extend(design_changes(baseline, current))
    before = owner_decisions(baseline.get("owner_decisions", []))
    after = owner_decisions(current.get("owner_decisions", []))
    for key, row in before.items():
        if key not in after:
            failures.append("retained owner decision removed: " + key)
        elif "authority" in row and row != after[key]:
            failures.append("changed settled owner decision needs explicit reconciliation: " + key)
    if "design_delivery" in baseline and current.get("design_delivery") != baseline["design_delivery"]:
        failures.append("retained design delivery target or outcome binding changed; reconcile explicitly")
    if "verification_baseline" in baseline and current.get("verification_baseline") != baseline["verification_baseline"]:
        failures.append("retained verification baseline changed or removed")
    for field in ("acceptance_criteria", "evidence_requirements"):
        actual = {r["id"]: r for r in current[field]}
        for row in baseline[field]:
            if row["required"] and actual.get(row["id"]) != row:
                failures.append("required " + field + " changed or removed: " + row["id"])
    missing_assignments = set(baseline.get("specialist_assignment_ids", [])) - set(current.get("specialist_assignment_ids", []))
    for assignment_id in sorted(missing_assignments):
        failures.append("required specialist assignment removed: " + assignment_id)
    return failures


def material_risk_losses(baseline: dict[str, Any], current: dict[str, Any]) -> list[str]:
    """Keep known material facts even through an explicit contract revision."""
    if current.get("schema_version", 1) < baseline.get("schema_version", 1):
        return ["retained task-contract schema cannot downgrade"]
    if "risk_facts" in baseline and "risk_facts" not in current:
        return ["retained risk facts removed; provide an explicit reassessment"]
    old = _risk.normalized_facts(baseline.get("risk_facts"))
    new = _risk.normalized_facts(current.get("risk_facts"))
    failures = []
    for field in _risk.FACT_FIELDS:
        before = _risk.structured_fact_signals({field: old[field]})
        after = _risk.structured_fact_signals({field: new[field]})
        if (max((s["tier"] for s in before), default=0) > max((s["tier"] for s in after), default=0)
                or (any(s["approval"] for s in before) and not any(s["approval"] for s in after))):
            failures.append("known material risk fact removed or weakened: " + field)
    return failures


def reconcile_risk(baseline: dict[str, Any], current: dict[str, Any]) -> None:
    """Allow only an explicit correction of an incidental-signal floor."""
    baseline, current = validate(baseline), validate(current)
    if current["risk_tier"] >= baseline["risk_tier"]:
        raise ValueError("risk reclassification requires a lower replacement tier")
    fields = {"risk_tier", "risk_facts"}
    if ({k: v for k, v in baseline.items() if k not in fields}
            != {k: v for k, v in current.items() if k not in fields}):
        raise ValueError("risk reclassification cannot change task scope, outcomes, evidence or specialist commitments")
    assessment = _risk.classify(current["objective"], current["scope"], current.get("risk_facts"))
    if assessment["scope_assessment"]["status"] != "accepted":
        raise ValueError("risk reclassification needs a consistent non-runtime scope assessment with inspection evidence")
    failures = material_risk_losses(baseline, current)
    if failures:
        raise ValueError("; ".join(failures))


def routed_assignment_id(specialist: str, stage: str) -> str:
    """Reserve a stable identity for an active formal route before assignment."""
    return f"vibe-route/{stage}/{specialist}"


def plan_failures(plan: dict[str, Any], baseline: dict[str, Any] | None = None) -> list[str]:
    if "task_contract" not in plan:
        return ["retained task contract missing from plan"] if baseline is not None or "task_contract_sha256" in plan else []
    try:
        contract = validate(plan["task_contract"])
        failures = compare(baseline, contract) if baseline is not None else []
        if contract.get("owner_decisions") and (not baseline or
                owner_decisions(baseline.get("owner_decisions", [])) != owner_decisions(contract["owner_decisions"])):
            failures.append("validate owner decisions against the independently retained contract")
        if baseline is not None and (
                contract["risk_tier"] > baseline["risk_tier"]
                or contract.get("risk_facts") != baseline.get("risk_facts")
                or set(contract.get("specialist_assignment_ids", [])) - set(baseline.get("specialist_assignment_ids", []))):
            failures.append("retain the effective routed contract before validating the plan")
    except ValueError as exc:
        return [str(exc)]
    if plan.get("task_contract_sha256") != digest(contract):
        failures.append("task contract fingerprint mismatch")
    if related_design_ids(contract, contract["scope"]) and "design_delivery" not in contract:
        failures.append("applicable owner decisions need a scoped design_delivery binding")
    if plan.get("objective") != contract["objective"]:
        failures.append("plan objective differs from task contract")
    basis = plan.get("planning_basis") or {}
    risk = (plan.get("context_plan") or {}).get("task", {}).get("risk", {})
    routed = risk.get("tier", contract["risk_tier"])
    if (not _gate.valid_risk_tier(routed) or contract["risk_tier"] < routed
            or contract["risk_tier"] != basis.get("risk_tier")):
        failures.append("retain the effective plan risk floor in the task contract")
    if risk.get("structured_facts") and _risk.classify(
            contract["objective"], contract["scope"], contract.get("risk_facts"))["structured_facts"] != risk["structured_facts"]:
        failures.append("plan lost routed risk facts")
    policy = plan.get("risk_policy") or {}
    if (not _gate.valid_risk_tier(basis.get("risk_tier")) or policy.get("tier") != contract["risk_tier"]
            or ((risk.get("approval_required") or contract["risk_tier"] == 3) and policy.get("approval_required") is not True)):
        failures.append("plan lost effective risk policy")
    if contract["risk_tier"] >= 2 and plan.get("execution_plan_required") is not True:
        failures.append("retained high-risk task requires execution plan")
    ids = {c["id"] for c in contract["acceptance_criteria"]}
    obligations = {e["id"] for e in contract["evidence_requirements"]}
    covered: set[str] = set()
    streams = plan.get("workstreams")
    for row in (streams if isinstance(streams, list) else []):
        if not isinstance(row, dict):
            continue
        links, evidence = row.get("criterion_ids"), row.get("evidence_requirement_ids")
        if not strings(links) or not strings(evidence) or set(links) - ids or set(evidence) - obligations:
            failures.append("workstream has missing or unknown acceptance links")
            continue
        covered.update(links)
        for path in (row.get("scope") or []):
            if text(path) and not path_covered(path, contract["scope"]):
                failures.append("workstream exceeds retained task scope: " + path)
        for item in contract["evidence_requirements"]:
            if item["required"] and set(item["criterion_ids"]) & set(links) and item["id"] not in evidence:
                failures.append("workstream lost required evidence obligation: " + item["id"])
    if {c["id"] for c in contract["acceptance_criteria"] if c["required"]} - covered:
        failures.append("required acceptance outcomes lost from workstreams")
    return failures


def completion(contract: dict[str, Any], report: dict[str, Any] | None, stale: bool = False,
               *, root=None, expected_schema=2, context=None) -> dict[str, Any]:
    if contract.get("schema_version") == 2 and expected_schema != 3:
        return {"gate": "BLOCK", "outcomes": [], "execution_verified": False,
                "reason": "task-contract schema 2 requires receipt completion; explicitly migrate retained workflow"}
    outcomes = [{"id": c["id"], "description": c["description"], "behavior": c.get("behavior"),
                 "required": c["required"], "status": "unverified", "evidence_ids": []}
                for c in contract["acceptance_criteria"]]
    if report is None or (stale and expected_schema != 3):
        return {"gate": "UNVERIFIED", "verification_policy": _gate.VERIFICATION_POLICY,
                "completion_scope": "retained-task-contract", "outcomes": outcomes, "execution_verified": False,
                "reason": "source/contract context changed" if stale else "no completion report"}
    if not isinstance(report, dict):
        raise ValueError("completion report must be an object")
    if expected_schema == 3:
        result = _gate.evaluate(report, task_contract=contract, root=root, context=context)
        criteria = report.get("acceptance_criteria")
        rows = {r.get("id"): r for r in (criteria if isinstance(criteria, list) else []) if isinstance(r, dict) and text(r.get("id"))}
        for outcome in outcomes:
            row = rows.get(outcome["id"], {})
            linked = result.get("qualified_criterion_evidence", {}).get(outcome["id"])
            if row.get("met") is False:
                outcome["status"] = "unmet"
            elif result.get("receipt_verified") and linked:
                outcome["status"] = "receipt-qualified"
                outcome["evidence_ids"] = linked
        collected_only = bool(result.get("receipt_resolution")) and all(r.get("qualified") and r.get("origin") == "collected" for r in result["receipt_resolution"])
        return {"gate": result["gate"], "verification_policy": _gate.VERIFICATION_POLICY,
                "completion_scope": result.get("completion_scope", "retained-task-contract"), "outcomes": outcomes, "failures": result["failures"],
                "receipt_verified": result.get("receipt_verified", False),
                "receipt_resolution": result.get("receipt_resolution", []),
                **({"pending_owner_decisions": result["pending_owner_decisions"]} if result.get("pending_owner_decisions") else {}),
                "execution_verified": result.get("receipt_verified", False) and collected_only,
                **({"design_acceptance": result["design_acceptance"]} if "design_acceptance" in result else {}),
                "reason": ("required receipts resolved against retained obligations and scoped delivery inputs"
                           if result.get("receipt_verified") else "required receipt-backed completion not established")}
    result = _gate.evaluate(report, contract["acceptance_criteria"])
    if related_design_ids(contract, contract["scope"]):
        result["failures"].append("scoped design delivery requires receipt-backed completion; legacy claims cannot accept UI")
    if type(report.get("schema_version")) is not int or report["schema_version"] != 2 or _gate.normalized_status(report) != "done":
        result["failures"].append("B2 outcome import requires a schema-2 Done report")
    if not _gate.valid_risk_tier(report.get("risk_tier")) or report["risk_tier"] < contract["risk_tier"]:
        result["failures"].append("completion report lowered retained risk floor")
    if report.get("task_id", contract["task_id"]) != contract["task_id"]:
        result["failures"].append("completion report task_id mismatch")
    criteria = report.get("acceptance_criteria")
    rows = {c["id"]: c for c in (criteria if isinstance(criteria, list) else []) if isinstance(c, dict) and text(c.get("id"))}
    for criterion in contract["acceptance_criteria"]:
        row = rows.get(criterion["id"], {})
        if "behavior" in row and row["behavior"] != criterion.get("behavior"):
            result["failures"].append("reported behavior differs from retained criterion: " + criterion["id"])
    result["gate"] = "BLOCK" if result["failures"] else result["gate"]
    for outcome in outcomes:
        row = rows.get(outcome["id"], {})
        if row.get("met") is False:
            outcome["status"] = "unmet"
        elif result["gate"] in {"PASS", "WARN"} and row.get("met") is True:
            outcome["status"] = "reported-met"
            outcome["evidence_ids"] = row.get("evidence_ids", [])
    return {"gate": result["gate"], "verification_policy": _gate.VERIFICATION_POLICY,
            "completion_scope": "retained-task-contract", "outcomes": outcomes, "failures": result["failures"],
            "execution_verified": False,
            "reason": "schema-2 declared evidence; execution receipts not verified"}


def handoff_lines(state: dict[str, Any]) -> list[str]:
    contract = state.get("task_contract")
    lines = []
    if contract:
        if contract.get("owner_decisions"):
            lines += ["", "## Owner decisions", "",
                      "Check the cited source. Pending and proposed choices hold only dependent work."]
            lines.extend("- " + json.dumps(row, ensure_ascii=False) for row in contract["owner_decisions"])
        if contract.get("design_decisions"):
            lines += ["", "## Owner design decisions", "",
                      "Recorded authority is not independently authenticated. Pending choices remain pending across tasks."]
            for row in contract["design_decisions"]:
                lines.append("- " + json.dumps(row, ensure_ascii=False))
            lines.append("Design delivery: " + json.dumps(contract.get("design_delivery"), ensure_ascii=False))
            lines.append("Provisional/functional completion is not accepted UI or permission for dependent rollout.")
        lines += ["", "## Task behavior and reported outcomes", "",
                  "Task: " + contract["task_id"], "Objective: " + contract["objective"],
                  "Contract SHA-256: " + state["task_contract_sha256"],
                  "Risk tier: " + str(contract["risk_tier"]),
                  "Acceptance: " + state["acceptance"]["gate"], state["acceptance"]["reason"], ""]
        if contract.get("risk_facts"):
            lines.append("Risk facts (Head assessment, not semantic proof): " + json.dumps(contract["risk_facts"], ensure_ascii=False))
        if state.get("contract_reconciliation", {}).get("kind") == "incidental-risk-reclassification":
            lines.append("Risk reclassification: " + state["contract_reconciliation"]["reason"])
        if contract.get("specialist_assignment_ids"):
            lines.append("Required specialist assignments: " + ", ".join(contract["specialist_assignment_ids"]))
        if state.get("delivery_context_status") == "historical":
            lines.append("Stored delivery context is historical. Supply current context for dependent checks.")
        for row in state["acceptance"]["outcomes"]:
            lines.append(f"- {row['id']} ({'required' if row['required'] else 'optional'}): {row['description']} — {row['status']}")
            for key, value in (row.get("behavior") or {}).items():
                lines.append(f"  {key}: {json.dumps(value, ensure_ascii=False)}")
            if row["evidence_ids"]:
                lines.append("  Reported evidence: " + ", ".join(row["evidence_ids"]))
        lines += ["- " + failure for failure in state["acceptance"].get("failures", [])]
    notes = state.get("delivery") or {}
    if contract or notes:
        lines += ["", "## Use, check and next action", "",
                  "How to use: " + (notes.get("how_to_use") or "Not supplied; inspect current product setup/requirements."),
                  "How to check: " + (notes.get("how_to_check") or "Not supplied; select relevant checks for the retained outcomes."),
                  "Next action: " + (notes.get("next_action") or "Resolve unverified outcomes before claiming completion.")]
        lines += ["Limitation: " + item for item in notes.get("limitations", [])]
    return lines + ([""] if lines else [])


def main() -> int:
    configure_output()
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("contract_json")
    ap.add_argument("--json", action="store_true")
    ns = ap.parse_args()
    try:
        contract = read(ns.contract_json)
        print(json.dumps({"gate": "PASS", "task_id": contract["task_id"], "sha256": digest(contract),
                          "execution_verified": False}, indent=2))
        return 0
    except (ValueError, OSError) as exc:
        print(json.dumps({"gate": "BLOCK", "error": str(exc)}))
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
