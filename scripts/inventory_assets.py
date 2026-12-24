#!/usr/bin/env python3
"""Inventory reference files: size, dimensions, SHA-256, duplicates. Originals are not modified."""
from __future__ import annotations

import argparse
from pathlib import Path
from typing import Any, Dict, List

import vdw_common as c
from vdw_images import IMAGE_EXTS, image_size

CATEGORIES = {
    **{e: "image" for e in IMAGE_EXTS},
    **{e: "document" for e in (".pdf", ".md", ".txt", ".docx")},
    **{e: "web-source" for e in (".html", ".htm", ".css")},
    **{e: "font" for e in (".woff", ".woff2", ".ttf", ".otf")},
    ".json": "data",
}


def scan(root: Path) -> Dict[str, Any]:
    """Scan every file under root and return an inventory dictionary."""
    files: List[Dict[str, Any]] = []
    by_hash: Dict[str, List[str]] = {}
    for path in c.iter_files(root):
        rel = path.relative_to(root).as_posix()
        # Retrieved sources are stored with a .txt suffix so nothing executes them.
        name = path.name[:-4] if path.name.endswith((".html.txt", ".svg.txt")) else path.name
        category = CATEGORIES.get(Path(name).suffix.lower(), "unsupported")
        size = image_size(path) if category == "image" else None
        digest = c.sha256_file(path)
        by_hash.setdefault(digest, []).append(rel)
        note = ""
        if category == "image" and size is None:
            note = "unreadable, corrupted, or dimensions unknown"
        files.append({"path": rel, "category": category, "bytes": path.stat().st_size,
                      "width": size[0] if size else None, "height": size[1] if size else None,
                      "sha256": digest, "note": note})
    references = [f for f in files if f["path"] not in ("sources.md", "project-brief.md") and f["category"] != "unsupported"
                  and not f["path"].endswith("retrieval.json")]
    return {"generated_at": c.now_iso(), "root": str(root), "file_count": len(files),
            "reference_count": len(references),
            "screenshot_count": sum(f["path"].startswith("screenshots/") and f["category"] == "image"
                                    for f in files),
            "duplicates": [paths for paths in by_hash.values() if len(paths) > 1], "files": files}


def markdown(inventory: Dict[str, Any], title: str, only: tuple = ()) -> str:
    lines = [f"# {title}", "", f"Generated: {inventory['generated_at']}",
             "Sizes, dimensions and hashes are **Measured** from file contents.", "",
             "| File | Category | Bytes | Dimensions | SHA-256 (first 12) | Note |",
             "|---|---|---|---|---|---|"]
    for f in inventory["files"]:
        if only and f["category"] not in only:
            continue
        dims = f"{f['width']}×{f['height']}" if f["width"] is not None else "Unknown"
        if f["category"] not in ("image",):
            dims = "—"
        lines.append(f"| {c.md_cell(f['path'])} | {f['category']} | {f['bytes']} | {dims} "
                     f"| `{f['sha256'][:12]}` | {c.md_cell(f['note'])} |")
    lines += ["", "## Duplicate files", ""]
    lines += [f"- {', '.join(c.md_cell(p) for p in group)}" for group in inventory["duplicates"]] or ["None."]
    if not only:
        lines += ["", "## Missing inputs", ""]
        missing = []
        if not inventory["screenshot_count"]:
            missing.append("- No screenshots in `screenshots/`: rendered appearance cannot be analyzed reliably.")
        if not any(f["path"].startswith("assets/") for f in inventory["files"]):
            missing.append("- No files in `assets/`: logos, icons and imagery are unavailable for the preview.")
        lines += missing or ["None detected."]
    return "\n".join(lines) + "\n"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("workspace", help="workspace path or project slug")
    args = parser.parse_args()
    workspace = c.resolve_workspace(args.workspace)
    inventory = scan(workspace / "input")
    analysis = workspace / "analysis"
    c.write_json(analysis / "asset-inventory.json", inventory)
    c.atomic_write_text(analysis / "input-inventory.md", markdown(inventory, "Input inventory"))
    c.atomic_write_text(analysis / "asset-inventory.md",
                        markdown(inventory, "Asset inventory", ("image", "font")))
    print(f"{inventory['file_count']} file(s), {inventory['reference_count']} reference(s), "
          f"{inventory['screenshot_count']} screenshot(s), {len(inventory['duplicates'])} duplicate group(s)")
    print(f"Written: {analysis}/input-inventory.md, asset-inventory.md, asset-inventory.json")
    return c.EXIT_OK


if __name__ == "__main__":
    c.run_cli(main)
