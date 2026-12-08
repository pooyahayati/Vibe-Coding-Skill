"""Resolve the durable documents used by project tooling, relative to one product."""

import json
import ntpath
from pathlib import Path, PureWindowsPath


ROLES = ("STATUS.md", "PROJECT.md", "ROADMAP.md", "ARCHITECTURE.md", "DESIGN.md",
         "PROJECT_GRAPH.md", "AGENTS.md", "README.md")
ROOT_DEFAULTS = {"AGENTS.md", "README.md"}
PATH_MAP = "docs/document-paths.json"


class DocumentLayoutError(ValueError):
    pass


def checked_path(root: Path, relative: str) -> Path:
    parts = relative.split("/")
    if (PureWindowsPath(relative).drive or any(char in '<>:"\\|?*' or ord(char) < 32 for char in relative)
            or any(not part or part in {".", ".."} or part.casefold() == ".git"
                   or part.endswith((" ", ".")) for part in parts)):
        raise DocumentLayoutError(f"Expected a portable project-relative path: {relative!r}")
    # ntpath.isreserved replaces PureWindowsPath.is_reserved in newer Python versions.
    if any((ntpath.isreserved(part) if hasattr(ntpath, "isreserved") else PureWindowsPath(part).is_reserved())
           for part in parts):
        raise DocumentLayoutError(f"Reserved document path: {relative!r}")
    path = root / relative
    resolved = path.resolve()
    base = root.resolve()
    if (not resolved.is_relative_to(base) or any(p.casefold() == ".git" for p in resolved.relative_to(base).parts)
            or ((path.exists() or path.is_symlink()) and not path.is_file())):
        raise DocumentLayoutError(f"Document path must be a regular project file: {relative}")
    return path


def paths(root: Path, conflicts: list[str] | None = None) -> dict[str, str | None]:
    """Keep stable role keys across old root layouts, new docs and explicit overrides."""
    manifest = root / PATH_MAP
    overrides = {}
    if manifest.exists() or manifest.is_symlink():
        try:
            with checked_path(root, PATH_MAP).open("rb") as stream:
                data = stream.read(65537)
            if len(data) > 65536:
                raise ValueError("document path map exceeds 64 KiB")
            overrides = json.loads(data)
        except (ValueError, OSError) as exc:
            raise DocumentLayoutError(f"Cannot read {PATH_MAP}: {exc}") from exc
        if not isinstance(overrides, dict) or set(overrides) - (set(ROLES) - {"AGENTS.md"}):
            raise DocumentLayoutError(f"Unknown or fixed document role in {PATH_MAP}")

    result = {}
    for role in ROLES:
        candidates = [role] if role in ROOT_DEFAULTS else [role, f"docs/{role}"]
        target = overrides.get(role)
        if role in overrides:
            if target is None:
                result[role] = None
                continue
            if not isinstance(target, str) or not target.lower().endswith(".md"):
                raise DocumentLayoutError(f"{PATH_MAP}: {role} needs a Markdown path or null")
            if checked_path(root, target).is_file():
                result[role] = target
                continue
        existing = [p for p in candidates if checked_path(root, p).is_file()]
        if role == "README.md" and not existing:
            for fallback in (".github/README.md", "docs/README.md"):
                if checked_path(root, fallback).is_file():
                    existing = [fallback]
                    break
        if role == "PROJECT.md" and not existing:
            existing = [p for p in ("PRD.md", "docs/PRD.md") if checked_path(root, p).is_file()]
        if role in overrides and existing:
            message = f"Missing bound {role} at {target}; existing source: {', '.join(existing)}."
        elif len(existing) > 1:
            message = f"Ambiguous {role}: {', '.join(existing)}. Select its path in {PATH_MAP}."
        else:
            result[role] = overrides.get(role, existing[0] if existing else candidates[-1])
            continue
        if conflicts is None:
            raise DocumentLayoutError(message)
        conflicts.append(message)
        result[role] = None
    return result
