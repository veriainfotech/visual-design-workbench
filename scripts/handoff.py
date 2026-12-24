#!/usr/bin/env python3
"""Prepare and validate the implementation handoff from ONE approved release.

prepare  writes the machine-readable JSON and document skeletons for a release.
validate checks the finished documents against that same release.
"""
from __future__ import annotations

import argparse
import os
import re
from pathlib import Path
from typing import Any, Dict, List

import vdw_common as c
import create_release as releases

DOCS = ["implementation-spec.md", "screen-specifications.md", "component-specifications.md",
        "asset-mapping.md", "acceptance-criteria.md"]
JSONS = ["design-tokens.json", "screen-manifest.json", "component-manifest.json", "asset-manifest.json"]


def _select(workspace: Path, version: str | None) -> str:
    data = c.load_workspace(workspace)
    if version:
        return version
    if data["approval"]["status"] == "approved":
        return data["approval"]["version"]
    if not data["releases"]:
        raise c.VDWError("no approved release exists. Run /visual-design-workbench:approve and give "
                         "explicit approval first.", c.EXIT_CONFLICT)
    latest = data["releases"][-1]["version"]
    raise c.VDWError(f"the current candidate is not approved. Approve it, or pass --version {latest} "
                     "to hand off that earlier approved release.", c.EXIT_CONFLICT)


def derive(workspace: Path, version: str) -> Dict[str, Any]:
    """The four JSON deliverables, computed only from the verified release."""
    manifest = releases.verify_release(workspace, version)
    root = releases.release_dir(workspace, version)
    design = root / "final-design"
    entry = next(r for r in c.load_workspace(workspace)["releases"] if r["version"] == version)
    stamp = {"release_version": version, "release_manifest_sha256": entry["manifest_sha256"]}
    preview = c.read_json(design / "preview/manifest.json")
    assets = c.read_json(design / "design-system/asset-mapping.json")["assets"]
    for asset in assets:
        asset["release_path"] = f"approved/releases/{version}/final-design/{asset['path']}"
        asset["sha256"] = manifest["files"][f"final-design/{asset['path']}"]
    return {
        "design-tokens.json": {**stamp, "tokens": c.read_json(design / "design-system/tokens.json")},
        "screen-manifest.json": {**stamp, "screens": preview["screens"]},
        "component-manifest.json": {**stamp, "components": preview["components"]},
        "asset-manifest.json": {**stamp, "assets": assets},
    }


def _header(version: str, sha: str) -> str:
    return f"Release: {version}\nManifest-SHA256: {sha}\n"


def prepare(workspace: Path, version: str | None = None) -> str:
    version = _select(workspace, version)
    derived = derive(workspace, version)
    sha = derived["design-tokens.json"]["release_manifest_sha256"]
    handoff = c.safe_join(workspace, "handoff")
    existing = [handoff / n for n in DOCS + JSONS + ["handoff-validation-report.md"] if (handoff / n).exists()]
    documents = [p for p in existing if p.name in DOCS]
    stale = any(_header(version, sha) not in p.read_text(encoding="utf-8", errors="replace") for p in documents)
    if existing and (stale or not documents):
        # Never mix releases and never delete earlier work.
        stamp = re.sub(r"\D", "", c.now_iso())[:14]
        for n in range(1, 1000):
            archive = handoff / "archive" / f"{stamp}-{n}"
            if not archive.exists():
                break
        archive.mkdir(parents=True)
        for path in existing:
            os.rename(path, archive / path.name)
    project = c.load_workspace(workspace)["project_name"]
    for name in DOCS:
        if not (handoff / name).exists():
            c.atomic_write_text(handoff / name, c.render_template(
                f"handoff/{name}", {"PROJECT_NAME": project, "RELEASE_HEADER": _header(version, sha)}))
    for name, content in derived.items():
        c.write_json(handoff / name, content)
    return version


def validate(workspace: Path, version: str | None = None) -> List[str]:
    version = _select(workspace, version)
    derived = derive(workspace, version)
    sha = derived["design-tokens.json"]["release_manifest_sha256"]
    handoff = c.safe_join(workspace, "handoff")
    errors: List[str] = []
    for name, content in derived.items():
        path = handoff / name
        if not path.is_file() or c.read_json(path) != content:
            errors.append(f"{name} is missing or does not match release {version}")
    texts: Dict[str, str] = {}
    for name in DOCS:
        path = handoff / name
        if not path.is_file():
            errors.append(f"missing {name}")
            continue
        texts[name] = path.read_text(encoding="utf-8", errors="replace")
        if _header(version, sha) not in texts[name]:
            errors.append(f"{name}: release header is missing or belongs to another release")
        if "{{" in texts[name]:
            errors.append(f"{name}: unfilled template placeholder")
        for other in c.load_workspace(workspace)["releases"]:
            if other["version"] != version and f"approved/releases/{other['version']}/" in texts[name]:
                errors.append(f"{name}: references another release ({other['version']})")
        for rel in re.findall(r"approved/releases/v[\d.]+/[^\s`)|\]]+", texts[name]):
            if not c.safe_join(workspace, rel.rstrip(".,:;")).exists():
                errors.append(f"{name}: referenced file does not exist: {rel}")
    for doc, kind, key in [("screen-specifications.md", "screen-manifest.json", "screens"),
                           ("component-specifications.md", "component-manifest.json", "components")]:
        for item in derived[kind][key]:
            if doc in texts and not re.search(rf"^#+ .*`{re.escape(item['id'])}`", texts[doc], re.M):
                errors.append(f"{doc}: no '`{item['id']}`' heading")
    for asset in derived["asset-manifest.json"]["assets"]:
        if "asset-mapping.md" in texts and asset["path"] not in texts["asset-mapping.md"]:
            errors.append(f"asset-mapping.md: asset not mapped: {asset['path']}")

    lines = ["# Handoff validation report", "", _header(version, sha), f"Generated: {c.now_iso()}",
             f"Result: **{'FAIL' if errors else 'PASS'}**", "",
             "Automated checks cover release integrity, JSON equality, headers, screen, component and asset "
             "coverage and referenced paths. They do not judge the quality or completeness of prose.", ""]
    lines += [f"- {c.md_cell(e)}" for e in errors]
    c.atomic_write_text(handoff / "handoff-validation-report.md", "\n".join(lines) + "\n")

    data = c.load_workspace(workspace)
    if not errors and data["status"] == "approved" and data["approval"]["version"] == version:
        approval = data["approval"]
        c.apply_transition(data, "handoff-ready", f"handoff for {version} validated")
        data["approval"] = approval
        c.save_workspace(workspace, data)
    return errors


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("command", choices=["prepare", "validate"])
    parser.add_argument("workspace", help="workspace path or project slug")
    parser.add_argument("--version", help="approved release (default: the currently approved one)")
    args = parser.parse_args()
    workspace = c.resolve_workspace(args.workspace)
    if args.command == "prepare":
        version = prepare(workspace, args.version)
        print(f"Handoff prepared from release {version}: {workspace}/handoff/")
        print(f"Read design files only from: {workspace}/approved/releases/{version}/final-design/")
        return c.EXIT_OK
    errors = validate(workspace, args.version)
    for error in errors:
        print(f"ERROR {error}")
    print(f"{'FAIL' if errors else 'PASS'}: {len(errors)} error(s). Report: {workspace}/handoff/handoff-validation-report.md")
    return c.EXIT_INVALID if errors else c.EXIT_OK


if __name__ == "__main__":
    c.run_cli(main)
