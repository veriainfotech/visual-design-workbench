#!/usr/bin/env python3
"""Preserve the current design before a revision ('start') and log what changed ('finish')."""
from __future__ import annotations

import argparse
import os
import shutil
import tempfile
from pathlib import Path
from typing import Dict, List

import vdw_common as c

SNAPSHOT_DIRS = ["preview", "design-system"]


def _current_hashes(workspace: Path) -> Dict[str, str]:
    return {f"{d}/{k}": v for d in SNAPSHOT_DIRS for k, v in c.hash_tree(workspace / d).items()}


def _append(path: Path, text: str) -> None:
    old = path.read_text(encoding="utf-8") if path.is_file() else ""
    c.atomic_write_text(path, old.rstrip("\n") + "\n\n" + text)


def start(workspace: Path, feedback: str) -> int:
    data = c.load_workspace(workspace)
    if data["status"] not in ("preview-ready", "under-review", "approved", "handoff-ready"):
        raise c.VDWError(f"nothing to revise in state '{data['status']}'; run build first", c.EXIT_CONFLICT)
    if data.get("open_revision"):
        raise c.VDWError(f"revision {data['open_revision']['number']} is still open; finish it first", c.EXIT_CONFLICT)
    if not feedback.strip():
        raise c.VDWError("feedback must not be empty", c.EXIT_USAGE)
    previous = data["current_revision"]
    number = previous + 1
    parent = c.safe_join(workspace, "review/revisions")
    parent.mkdir(parents=True, exist_ok=True)
    target = parent / f"revision-{previous}"
    if target.exists():
        raise c.VDWError(f"{target} already exists; snapshots are never overwritten", c.EXIT_CONFLICT)
    staging = Path(tempfile.mkdtemp(prefix=".staging-", dir=str(parent)))
    try:
        for name in SNAPSHOT_DIRS:
            shutil.copytree(workspace / name, staging / name, symlinks=True)
        os.rename(staging, target)
    finally:
        if staging.exists():
            shutil.rmtree(staging)
    data["current_revision"] = number
    data["open_revision"] = {"number": number, "started_at": c.now_iso(), "feedback": feedback,
                             "snapshot": f"review/revisions/revision-{previous}"}
    c.apply_transition(data, "under-review", f"revision {number} started")
    c.save_workspace(workspace, data)
    _append(workspace / "review/feedback.md", f"## Revision {number} — {c.now_iso()}\n\n{feedback.strip()}\n")
    return number


def finish(workspace: Path, decisions: List[str], issues: List[str]) -> List[str]:
    data = c.load_workspace(workspace)
    open_rev = data.get("open_revision")
    if not open_rev:
        raise c.VDWError("no revision is open", c.EXIT_CONFLICT)
    if not decisions:
        raise c.VDWError("record at least one --decision with its reason", c.EXIT_USAGE)
    snapshot = c.safe_join(workspace, open_rev["snapshot"])
    before = {f"{d}/{k}": v for d in SNAPSHOT_DIRS for k, v in c.hash_tree(snapshot / d).items()}
    after = _current_hashes(workspace)
    changes = [f"added: {p}" for p in sorted(set(after) - set(before))]
    changes += [f"modified: {p}" for p in sorted(set(after) & set(before)) if after[p] != before[p]]
    changes += [f"removed: {p}" for p in sorted(set(before) - set(after))]
    entry = [f"## Revision {open_rev['number']} — {c.now_iso()}", "", "### User feedback", "",
             open_rev["feedback"].strip(), "", "### Files changed", ""]
    entry += [f"- {x}" for x in changes] or ["- none"]
    entry += ["", "### Design decisions and reasons", ""] + [f"- {x}" for x in decisions]
    entry += ["", "### Known issues", ""] + ([f"- {x}" for x in issues] or ["- none reported"])
    entry += ["", f"Previous state preserved in `{open_rev['snapshot']}/`.", ""]
    _append(workspace / "review/revision-log.md", "\n".join(entry))
    if issues:
        _append(workspace / "review/known-issues.md",
                f"## Revision {open_rev['number']}\n\n" + "".join(f"- {x}\n" for x in issues))
    data["open_revision"] = None
    c.save_workspace(workspace, data)
    return changes


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    p = sub.add_parser("start", help="snapshot the design and open a new revision")
    p.add_argument("workspace")
    p.add_argument("--feedback", required=True, help="the user's feedback, verbatim")
    p = sub.add_parser("finish", help="log changed files and decisions")
    p.add_argument("workspace")
    p.add_argument("--decision", action="append", default=[], help="change and reason (repeatable)")
    p.add_argument("--issue", action="append", default=[], help="known issue (repeatable)")
    args = parser.parse_args()
    workspace = c.resolve_workspace(args.workspace)
    if args.command == "start":
        number = start(workspace, args.feedback)
        print(f"Revision {number} opened; previous state saved to review/revisions/revision-{number - 1}/")
    else:
        changes = finish(workspace, args.decision, args.issue)
        print(f"Revision logged: {len(changes)} file change(s)")
        print(f"Preview: {workspace}/preview/index.html")
    return c.EXIT_OK


if __name__ == "__main__":
    c.run_cli(main)
