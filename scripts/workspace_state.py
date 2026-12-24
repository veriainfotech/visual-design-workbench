#!/usr/bin/env python3
"""Show or change workspace state. Every change is recorded in workspace.json history.

'approved' can only be set by create_release.py and 'handoff-ready' only by handoff.py.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import List

import vdw_common as c
import validate_design

ANALYSIS_DOCS = ["reference-analysis", "color-analysis", "typography-analysis", "layout-analysis",
                 "component-analysis", "visual-patterns", "uncertainties-and-assumptions"]


def _missing_docs(workspace: Path, paths: List[str]) -> List[str]:
    problems = []
    for rel in paths:
        path = workspace / rel
        if not path.is_file() or not path.read_text(encoding="utf-8", errors="replace").strip():
            problems.append(f"{rel} is missing or empty")
        elif "{{" in path.read_text(encoding="utf-8", errors="replace"):
            problems.append(f"{rel} still contains template placeholders")
    return problems


def gate(workspace: Path, target: str) -> List[str]:
    """Return the reasons a stage is not complete enough to enter target."""
    if target == "references-ingested":
        inventory = workspace / "analysis/asset-inventory.json"
        if not inventory.is_file():
            return ["run inventory_assets.py first"]
        if not c.read_json(inventory).get("reference_count"):
            return ["no reference material found in input/"]
    if target == "analyzed":
        return _missing_docs(workspace, [f"analysis/{n}.md" for n in ANALYSIS_DOCS])
    if target == "design-system-ready":
        problems = _missing_docs(workspace, [
            "design-system/tokens.json", "design-system/design-tokens.md",
            "design-system/component-library.md", "design-system/component-specifications.md",
            "design-system/design-rules.md", "design-system/asset-mapping.json"])
        if not problems:
            problems = validate_design.validate_tokens(workspace / "design-system/tokens.json")[0]
        return problems
    if target == "preview-ready":
        return validate_design.validate(workspace).errors
    return []


def transition(workspace: Path, target: str, note: str) -> None:
    if target in ("approved", "handoff-ready"):
        raise c.VDWError(f"'{target}' cannot be set manually", c.EXIT_CONFLICT)
    data = c.load_workspace(workspace)
    c.check_transition(data["status"], target)
    if data["status"] in ("approved", "handoff-ready"):
        raise c.VDWError("an approved workspace is reopened with revision.py start", c.EXIT_CONFLICT)
    problems = gate(workspace, target)
    if problems:
        raise c.VDWError(f"cannot enter '{target}':\n  - " + "\n  - ".join(problems))
    c.apply_transition(data, target, note)
    c.save_workspace(workspace, data)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="command", required=True)
    for name, text in [("status", "print the manifest"), ("transition", "move to another state"),
                       ("require-screens", "set the list of required screen ids"),
                       ("add-source", "record a reference source")]:
        p = sub.add_parser(name, help=text)
        p.add_argument("workspace", help="workspace path or project slug")
        if name == "transition":
            p.add_argument("target", choices=c.STATES)
            p.add_argument("--note", default="")
        if name == "require-screens":
            p.add_argument("screens", nargs="+", help="screen ids, e.g. home checkout")
        if name == "add-source":
            p.add_argument("source", help="file path or URL")
    args = parser.parse_args()
    workspace = c.resolve_workspace(args.workspace, for_write=args.command != "status")
    if args.command == "status":
        print(f"Workspace: {workspace}")
        print(json.dumps(c.load_workspace(workspace), indent=2, ensure_ascii=False))
    elif args.command == "transition":
        transition(workspace, args.target, args.note)
        print(f"State: {args.target}")
    else:
        data = c.load_workspace(workspace)
        if args.command == "require-screens":
            data["required_screens"] = list(dict.fromkeys(args.screens))
        elif args.source not in data["reference_sources"]:
            data["reference_sources"].append(args.source)
        c.save_workspace(workspace, data)
        print("Updated workspace.json")
    return c.EXIT_OK


if __name__ == "__main__":
    c.run_cli(main)
