#!/usr/bin/env python3
"""Generate preview/tokens.css (CSS custom properties) from design-system/tokens.json."""
from __future__ import annotations

import argparse
import re
from pathlib import Path
from typing import Any, Dict

import vdw_common as c

HEADER = "/* Generated from design-system/tokens.json by generate_tokens_css.py. Do not edit. */\n"


def _kebab(name: str) -> str:
    return re.sub(r"(?<=[a-z0-9])([A-Z])", r"-\1", name).lower()


def flatten(node: Any, path: tuple = ()) -> Dict[str, Any]:
    """Map 'a.b.c' token paths to values. Keys starting with '$' are metadata."""
    out: Dict[str, Any] = {}
    if isinstance(node, dict):
        for key, value in node.items():
            if not str(key).startswith("$"):
                out.update(flatten(value, path + (str(key),)))
    else:
        out[".".join(path)] = node
    return out


def css_name(path: str) -> str:
    return "--" + "-".join(_kebab(p) for p in path.split("."))


def to_css(tokens: Dict[str, Any]) -> str:
    lines, seen = [], {}
    for path, value in flatten(tokens).items():
        name = css_name(path)
        if not re.fullmatch(r"--[\w-]+", name):
            raise c.VDWError(f"token name not usable in CSS: {path}")
        if name in seen:
            raise c.VDWError(f"tokens '{seen[name]}' and '{path}' both map to {name}")
        if isinstance(value, bool) or not isinstance(value, (str, int, float)) or \
                re.search(r"[;{}<>\n\\]|/\*|url\(|@import", str(value), re.I) or str(value).strip() == "":
            raise c.VDWError(f"invalid token value at {path}: {value!r}")
        seen[name] = path
        lines.append(f"  {name}: {value};")
    return HEADER + ":root {\n" + "\n".join(lines) + "\n}\n"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("workspace", help="workspace path or project slug")
    args = parser.parse_args()
    workspace = c.resolve_workspace(args.workspace)
    css = to_css(c.read_json(workspace / "design-system/tokens.json"))
    c.atomic_write_text(workspace / "preview/tokens.css", css)
    print(f"Written: {workspace}/preview/tokens.css")
    return c.EXIT_OK


if __name__ == "__main__":
    c.run_cli(main)
