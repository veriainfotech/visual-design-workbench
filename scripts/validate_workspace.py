#!/usr/bin/env python3
"""Validate a design workspace: manifest, folders, state consistency, path safety. Read-only."""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
from typing import List, Tuple

import vdw_common as c

REQUIRED_KEYS = {
    "schema_version": str, "workspace_id": str, "project_name": str, "created_at": str,
    "updated_at": str, "output_language": str, "status": str, "current_revision": int,
    "approval": dict, "releases": list, "required_screens": list,
    "reference_sources": list, "history": list,
}
REQUIRED_FILES = ["workspace.json", "input/sources.md", "review/feedback.md", "review/revision-log.md"]


def validate(workspace: Path) -> Tuple[List[str], List[str]]:
    errors: List[str] = []
    warnings: List[str] = []
    data = c.read_json(workspace / "workspace.json")
    if not isinstance(data, dict):
        return ["workspace.json must be a JSON object"], warnings
    for key, kind in REQUIRED_KEYS.items():
        if not isinstance(data.get(key), kind):
            errors.append(f"workspace.json: '{key}' missing or not {kind.__name__}")
    if errors:
        return errors, warnings

    if c.is_inside_plugin(workspace):
        warnings.append("workspace is inside the plugin directory; scripts will refuse to write to it")
    if data["schema_version"] != c.SCHEMA_VERSION:
        errors.append(f"unsupported schema_version {data['schema_version']}")
    if data["output_language"] not in ("en", "fa"):
        errors.append("output_language must be 'en' or 'fa'")

    status, approval = data["status"], data["approval"]
    if status not in c.STATES:
        errors.append(f"unknown status: {status}")
    approved_state = status in ("approved", "handoff-ready")
    if approved_state != (approval.get("status") == "approved"):
        errors.append("status and approval.status disagree")
    history = data["history"]
    if not history or history[-1].get("to") != status:
        errors.append("history does not end in the current status")
    for entry in history[1:]:
        try:
            c.check_transition(entry.get("from"), entry.get("to"))
        except (c.VDWError, ValueError):
            errors.append(f"history contains an illegal transition: {entry.get('from')} -> {entry.get('to')}")
    if approved_state and not any(r.get("version") == approval.get("version") for r in data["releases"]):
        errors.append("approved version is not registered in releases")

    for rel in c.WORKSPACE_DIRS:
        if not (workspace / rel).is_dir():
            errors.append(f"missing directory: {rel}/")
    for rel in REQUIRED_FILES:
        if not (workspace / rel).is_file():
            errors.append(f"missing file: {rel}")
    for release in data["releases"]:
        rel = str(release.get("path", ""))
        try:
            if not (c.safe_join(workspace, rel) / "release-manifest.json").is_file():
                errors.append(f"registered release is missing: {rel}")
        except c.VDWError as exc:
            errors.append(str(exc))

    for current, dirs, files in os.walk(workspace):
        for name in dirs + files:
            path = Path(current) / name
            if path.is_symlink():
                try:
                    c.safe_join(workspace, str(path.relative_to(workspace)))
                except c.VDWError:
                    errors.append(f"symlink escapes the workspace: {path.relative_to(workspace)}")

    expected_top = {"workspace.json", "input", "analysis", "design-system", "preview",
                    "review", "approved", "handoff"} | c.IGNORED_NAMES
    for path in sorted(workspace.iterdir()):
        if path.name not in expected_top:
            warnings.append(f"unexpected item in workspace root: {path.name}")
    return errors, warnings


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("workspace", help="workspace path or project slug")
    parser.add_argument("--json", action="store_true", help="machine-readable output")
    args = parser.parse_args()
    errors, warnings = validate(c.resolve_workspace(args.workspace, for_write=False))
    if args.json:
        print(json.dumps({"ok": not errors, "errors": errors, "warnings": warnings}, indent=2))
    else:
        for item in errors:
            print(f"ERROR   {item}")
        for item in warnings:
            print(f"WARNING {item}")
        print(f"Workspace {'INVALID' if errors else 'valid'}: {len(errors)} error(s), {len(warnings)} warning(s)")
    return c.EXIT_INVALID if errors else c.EXIT_OK


if __name__ == "__main__":
    c.run_cli(main)
