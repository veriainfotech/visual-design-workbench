#!/usr/bin/env python3
"""Create a new, empty design workspace outside the plugin directory."""
from __future__ import annotations

import argparse
import uuid
from pathlib import Path

import vdw_common as c


def init_workspace(name: str, path: str | None = None, language: str = "en") -> Path:
    slug = c.slugify(name)
    raw = Path(path).expanduser() if path else c.default_workspaces_root() / slug
    target = c.assert_writable_location(raw)
    if target in c.PLUGIN_ROOT.parents:
        raise c.VDWError("workspace must not contain the plugin directory", c.EXIT_UNSAFE)
    if target.exists() and (not target.is_dir() or any(p.name != ".DS_Store" for p in target.iterdir())):
        raise c.VDWError(f"target exists and is not empty, nothing was changed: {target}", c.EXIT_CONFLICT)

    for rel in c.WORKSPACE_DIRS:
        (target / rel).mkdir(parents=True, exist_ok=True)
    created = c.now_iso()
    values = {"PROJECT_NAME": name, "CREATED_AT": created}
    for template, destination in [
        ("workspace/sources.md", "input/sources.md"),
        ("workspace/project-brief.md", "input/project-brief.md"),
        ("workspace/feedback.md", "review/feedback.md"),
        ("workspace/revision-log.md", "review/revision-log.md"),
        ("workspace/known-issues.md", "review/known-issues.md"),
    ]:
        c.atomic_write_text(target / destination, c.render_template(template, values))
    c.write_json(target / "workspace.json", {
        "schema_version": c.SCHEMA_VERSION,
        "workspace_id": str(uuid.uuid4()),
        "project_name": name,
        "project_slug": slug,
        "created_at": created,
        "updated_at": created,
        "output_language": language,
        "status": "initialized",
        "current_revision": 0,
        "open_revision": None,
        "approval": c.empty_approval(),
        "releases": [],
        "required_screens": [],
        "reference_sources": [],
        "history": [{"at": created, "from": None, "to": "initialized", "revision": 0,
                     "note": "workspace created"}],
    })
    return target


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("name", help="project name")
    parser.add_argument("--path", help="workspace directory (default: ~/Documents/design-workspaces/<slug>/)")
    parser.add_argument("--language", choices=["en", "fa"], default="en", help="output language (default: en)")
    args = parser.parse_args()
    target = init_workspace(args.name, args.path, args.language)
    print(f"Workspace created: {target}")
    for rel, purpose in c.WORKSPACE_DIRS.items():
        print(f"  {rel + '/':24} {purpose}")
    return c.EXIT_OK


if __name__ == "__main__":
    c.run_cli(main)
