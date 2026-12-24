#!/usr/bin/env python3
"""Statically validate tokens, preview files, references and inventories.

This is not visual validation: nothing is rendered in a browser.
"""
from __future__ import annotations

import argparse
import re
from html.parser import HTMLParser
from pathlib import Path
from typing import Any, Dict, List, Set, Tuple
from urllib.parse import unquote, urlsplit

import vdw_common as c
import generate_tokens_css as tokens_css

TOKEN_GROUPS = ["color", "fontFamily", "fontSize", "fontWeight", "lineHeight", "spacing",
                "borderRadius", "borderWidth", "shadow", "zIndex", "breakpoint",
                "containerWidth", "component"]
CLASSES = {"observed", "measured", "estimated", "assumed", "unknown"}
REQUIRED_PAGES = ["index.html", "design-system.html", "components.html", "styles.css",
                  "tokens.css", "manifest.json"]
INDEX_SECTIONS = ["overview", "design-system", "components", "screens", "references"]
SHOWCASE = ["colors", "typography", "spacing", "borders", "shadows", "buttons", "forms", "cards",
            "navigation", "badges", "tables", "modals"]
VOID = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "source", "track", "wbr"}
OPTIONAL_END = {"p", "li", "dt", "dd", "tr", "td", "th", "thead", "tbody", "tfoot", "option", "optgroup"}


class Result:
    def __init__(self) -> None:
        self.errors: List[str] = []
        self.warnings: List[str] = []
        self.checked: Dict[str, int] = {"html": 0, "css": 0, "references": 0}


class Page(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.refs: List[Tuple[str, str]] = []
        self.ids: List[str] = []
        self.data: Dict[str, Set[str]] = {}
        self.stack: List[str] = []
        self.problems: List[str] = []
        self.css: List[str] = []
        self.tags: Set[str] = set()
        self.lang = self.viewport = self.doctype = False

    def handle_decl(self, decl: str) -> None:
        self.doctype = self.doctype or decl.lower() == "doctype html"

    def handle_starttag(self, tag, attrs, closed: bool = False) -> None:
        a = {k: v or "" for k, v in attrs}
        self.tags.add(tag)
        if tag == "html" and a.get("lang"):
            self.lang = True
        if tag == "meta" and a.get("name") == "viewport":
            self.viewport = True
        if tag == "img" and "alt" not in a:
            self.problems.append(f"<img> without alt: {a.get('src', '?')}")
        if "id" in a:
            self.ids.append(a["id"])
        for key, value in a.items():
            if key.startswith("data-"):
                self.data.setdefault(key, set()).add(value)
            if key.startswith("on"):
                self.problems.append(f"inline event handler '{key}' on <{tag}>")
            if key in ("href", "src", "poster", "xlink:href", "data", "action", "formaction"):
                self.refs.append((tag, value))
            if key == "srcset":
                self.refs += [(tag, part.split()[0]) for part in value.split(",") if part.split()]
            if key == "style":
                self.css.append(value)
        if tag in ("base", "iframe", "object", "embed"):
            self.problems.append(f"<{tag}> is not allowed in a static preview")
        if tag not in VOID and not closed:
            self.stack.append(tag)

    def handle_startendtag(self, tag, attrs) -> None:
        self.handle_starttag(tag, attrs, closed=True)

    def handle_endtag(self, tag) -> None:
        if tag in VOID:
            return
        if tag not in self.stack:
            self.problems.append(f"stray </{tag}>")
            return
        while self.stack:
            top = self.stack.pop()
            if top == tag:
                return
            if top not in OPTIONAL_END:
                self.problems.append(f"unclosed <{top}> before </{tag}>")

    def handle_data(self, data) -> None:
        if self.stack and self.stack[-1] == "style":
            self.css.append(data)


def validate_tokens(path: Path) -> Tuple[List[str], List[str]]:
    try:
        tokens = c.read_json(path)
    except c.VDWError as exc:
        return [str(exc)], []
    if not isinstance(tokens, dict):
        return ["tokens.json must be an object"], []
    errors = [f"tokens.json: missing or empty group '{g}'" for g in TOKEN_GROUPS
              if not isinstance(tokens.get(g), dict) or not tokens_css.flatten(tokens.get(g))]
    for required in ("color.primary.main", "color.background.default"):
        if required not in tokens_css.flatten(tokens):
            errors.append(f"tokens.json: missing {required}")
    try:
        tokens_css.to_css(tokens)
    except c.VDWError as exc:
        errors.append(str(exc))
    warnings = []
    provenance = tokens.get("$provenance")
    if not isinstance(provenance, dict):
        errors.append("tokens.json: missing '$provenance' (token path -> evidence class)")
    else:
        for key, value in provenance.items():
            if str(value).lower() not in CLASSES:
                errors.append(f"tokens.json: invalid evidence class for {key}: {value}")
        uncovered = [p for p in tokens_css.flatten(tokens)
                     if not any(p == k or p.startswith(k + ".") for k in provenance)]
        if uncovered:
            warnings.append(f"{len(uncovered)} token(s) without provenance, e.g. {uncovered[0]}")
    return errors, warnings


def _check_ref(res: Result, preview: Path, source: Path, ref: str, tag: str,
               ids: Dict[Path, Set[str]]) -> Path | None:
    """Verify one local reference; return the target file if it is an HTML page."""
    ref = ref.strip()
    name = source.relative_to(preview).as_posix()
    if not ref or ref.startswith("data:image/") or ref.startswith("data:font/"):
        return None
    parts = urlsplit(ref)
    if parts.scheme or parts.netloc:
        # Ordinary links out are allowed; loading anything remote is not.
        if tag == "a" and parts.scheme in ("http", "https", "mailto"):
            return None
        res.errors.append(f"{name}: external or unsafe reference: {ref[:80]}")
        return None
    if parts.path.startswith("/"):
        res.errors.append(f"{name}: root-absolute path breaks file:// viewing: {ref}")
        return None
    res.checked["references"] += 1
    target = (source.parent / unquote(parts.path)).resolve() if parts.path else source
    if target != preview and preview not in target.parents:
        res.errors.append(f"{name}: reference leaves preview/ (copy the asset into preview/assets/): {ref}")
        return None
    if not target.is_file():
        res.errors.append(f"{name}: missing file: {ref}")
        return None
    if parts.fragment and target.suffix == ".html" and parts.fragment not in ids.get(target, set()):
        res.warnings.append(f"{name}: anchor not found: {ref}")
    return target if target.suffix == ".html" else None


def _css_refs(text: str) -> List[str]:
    text = re.sub(r"/\*.*?\*/", "", text, flags=re.S)
    refs = [m[1] for m in re.findall(r"url\(\s*(['\"]?)(.*?)\1\s*\)", text)]
    return refs + re.findall(r"@import\s+['\"]([^'\"]+)['\"]", text)


def validate_preview(workspace: Path, res: Result) -> Dict[str, Any]:
    preview = (workspace / "preview").resolve()
    for rel in REQUIRED_PAGES:
        if not (preview / rel).is_file():
            res.errors.append(f"missing preview/{rel}")
    for path in preview.rglob("*"):
        if path.is_symlink():
            res.errors.append(f"symlinks are not allowed in preview/: {path.name}")

    files = list(c.iter_files(preview))
    pages: Dict[Path, Page] = {}
    css_texts: Dict[str, str] = {}
    for path in files:
        rel = path.relative_to(preview).as_posix()
        if path.suffix.lower() in (".html", ".css", ".svg", ".js"):
            text = path.read_text(encoding="utf-8", errors="replace")
            if "{{" in text:
                res.errors.append(f"{rel}: unfilled template placeholder")
        if path.suffix == ".html":
            page = Page()
            page.feed(text)
            page.close()
            pages[path] = page
        elif path.suffix == ".css":
            css_texts[rel] = text
        elif path.suffix == ".svg" and re.search(r"<script|\son\w+\s*=|(?:href|src)\s*=\s*['\"]\s*(?:https?:|//)",
                                                 text, re.I):
            res.errors.append(f"{rel}: SVG contains script or remote references")
        elif path.suffix == ".js":
            res.warnings.append(f"{rel}: scripts should be presentation-only and are rarely needed")

    ids = {p: set(page.ids) for p, page in pages.items()}
    links: Dict[Path, Set[Path]] = {}
    for path, page in pages.items():
        res.checked["html"] += 1
        rel = path.relative_to(preview).as_posix()
        if not page.doctype:
            res.errors.append(f"{rel}: missing <!DOCTYPE html>")
        if not page.lang:
            res.warnings.append(f"{rel}: <html> has no lang attribute")
        if not page.viewport:
            res.warnings.append(f"{rel}: no viewport meta tag")
        leftover = [t for t in page.stack if t not in OPTIONAL_END]
        if leftover:
            res.errors.append(f"{rel}: unclosed element(s): {', '.join(leftover)}")
        res.errors += [f"{rel}: {p}" for p in page.problems]
        if len(page.ids) != len(set(page.ids)):
            res.errors.append(f"{rel}: duplicate id attributes")
        if "script" in page.tags:
            res.warnings.append(f"{rel}: contains <script>; keep it presentation-only")
        links[path] = set()
        for tag, ref in page.refs:
            target = _check_ref(res, preview, path, ref, tag, ids)
            if target and tag == "a":
                links[path].add(target)
        for ref in (r for block in page.css for r in _css_refs(block)):
            _check_ref(res, preview, path, ref, "css", ids)

    defined: Dict[str, Set[str]] = {}
    for rel, text in css_texts.items():
        res.checked["css"] += 1
        clean = re.sub(r"/\*.*?\*/", "", text, flags=re.S)
        if clean.count("{") != clean.count("}"):
            res.errors.append(f"{rel}: unbalanced braces")
        for ref in _css_refs(text):
            _check_ref(res, preview, preview / rel, ref, "css", ids)
        defined[rel] = set(re.findall(r"(--[\w-]+)\s*:", clean))

    token_names = defined.get("tokens.css", set())
    all_css = list(css_texts.items()) + [(p.relative_to(preview).as_posix(), "\n".join(pg.css))
                                         for p, pg in pages.items()]
    everything = set().union(*defined.values()) if defined else set()
    for _, text in all_css:
        everything |= set(re.findall(r"(--[\w-]+)\s*:", text))
    for rel, text in all_css:
        if rel == "tokens.css":
            continue
        for name in sorted(set(re.findall(r"var\(\s*(--[\w-]+)\s*\)", text)) - everything):
            res.errors.append(f"{rel}: undefined custom property {name}")
        for name in sorted(set(re.findall(r"(--[\w-]+)\s*:", text)) & token_names):
            res.errors.append(f"{rel}: redefines token {name}")
        raw = re.findall(r"(?<![\w&])#(?:[0-9a-fA-F]{6}|[0-9a-fA-F]{3})\b(?=[\s;,)!])", text)
        if raw:
            res.warnings.append(f"{rel}: {len(raw)} hard-coded color(s) instead of tokens, e.g. {raw[0]}")
    if css_texts and not any("@media" in t or "@container" in t for t in css_texts.values()):
        res.warnings.append("no responsive (@media/@container) rules found")

    tokens_path = workspace / "design-system/tokens.json"
    if (preview / "tokens.css").is_file() and tokens_path.is_file():
        try:
            if css_texts.get("tokens.css") != tokens_css.to_css(c.read_json(tokens_path)):
                res.errors.append("preview/tokens.css is out of date; run generate_tokens_css.py")
        except c.VDWError:
            pass  # reported by validate_tokens

    for path, page in pages.items():
        linked = {(path.parent / unquote(urlsplit(r).path)).resolve() for t, r in page.refs
                  if t == "link" and r and not urlsplit(r).scheme}
        for sheet in ("tokens.css", "styles.css"):
            if preview / sheet not in linked:
                res.errors.append(f"{path.relative_to(preview).as_posix()}: does not link {sheet}")

    index = preview / "index.html"
    if index in pages:
        missing = set(INDEX_SECTIONS) - pages[index].data.get("data-section", set())
        if missing:
            res.errors.append(f"index.html: missing data-section: {', '.join(sorted(missing))}")
        reached, queue = {index}, [index]
        while queue:
            for target in links.get(queue.pop(), set()):
                if target not in reached:
                    reached.add(target)
                    queue.append(target)
        for path in pages:
            if path not in reached:
                res.errors.append(f"not reachable from index.html: {path.relative_to(preview).as_posix()}")
    showcase = pages.get(preview / "design-system.html")
    if showcase:
        missing = [s for s in SHOWCASE if s not in showcase.data.get("data-showcase", set())]
        if missing:
            res.warnings.append(f"design-system.html: showcase sections not present: {', '.join(missing)}")
    return {"preview": preview, "pages": pages}


def validate_inventories(workspace: Path, context: Dict[str, Any], res: Result) -> None:
    preview, pages = context["preview"], context["pages"]
    try:
        manifest = c.read_json(preview / "manifest.json")
        screens, components = manifest["screens"], manifest["components"]
        assert screens and components and all(isinstance(x, dict) for x in screens + components)
    except (c.VDWError, KeyError, TypeError, AssertionError):
        res.errors.append("preview/manifest.json needs non-empty 'screens' and 'components' lists")
        return
    seen: Set[str] = set()
    for screen in screens:
        sid, file, viewports = screen.get("id"), screen.get("file"), screen.get("viewports")
        if not (isinstance(sid, str) and sid and screen.get("name") and isinstance(file, str)
                and isinstance(viewports, list) and viewports
                and all(isinstance(v, int) and v > 0 for v in viewports)):
            res.errors.append(f"manifest screen needs id, name, file, viewports[]: {sid or screen}")
            continue
        if sid in seen:
            res.errors.append(f"duplicate screen id: {sid}")
        seen.add(sid)
        page = pages.get((preview / file).resolve())
        if page is None:
            res.errors.append(f"screen '{sid}': file not found: {file}")
        elif sid not in page.data.get("data-screen", set()):
            res.errors.append(f"screen '{sid}': {file} lacks data-screen=\"{sid}\"")
    for sid in c.load_workspace(workspace).get("required_screens", []):
        if sid not in seen:
            res.errors.append(f"required screen is missing: {sid}")

    showcase = pages.get(preview / "components.html")
    shown = showcase.data.get("data-component", set()) if showcase else set()
    spec_path = workspace / "design-system/component-specifications.md"
    spec = spec_path.read_text(encoding="utf-8", errors="replace") if spec_path.is_file() else ""
    ids = [x.get("id") for x in components]
    if len(ids) != len(set(ids)):
        res.errors.append("duplicate component ids in manifest")
    for comp in components:
        cid = comp.get("id")
        if not isinstance(cid, str) or not cid or not comp.get("name"):
            res.errors.append(f"manifest component needs id and name: {comp}")
            continue
        if cid not in shown:
            res.errors.append(f"component '{cid}' is not shown in components.html (data-component)")
        if not re.search(rf"^#+ .*`{re.escape(cid)}`", spec, re.M):
            res.errors.append(f"component '{cid}' has no '`{cid}`' heading in component-specifications.md")
    used = set().union(*[p.data.get("data-component", set()) for p in pages.values()]) if pages else set()
    for cid in sorted(used - set(ids)):
        res.errors.append(f"component '{cid}' is used but not listed in manifest.json")

    try:
        mapping = c.read_json(workspace / "design-system/asset-mapping.json")
        mapped = set()
        for asset in mapping["assets"]:
            rel = asset["path"]
            if not (asset.get("name") and asset.get("source")):
                res.errors.append(f"asset-mapping: name and source required for {rel}")
            if not rel.startswith("preview/assets/") or not c.safe_join(workspace, rel).is_file():
                res.errors.append(f"asset-mapping: must be an existing file under preview/assets/: {rel}")
            mapped.add(rel)
        for path in c.iter_files(preview / "assets"):
            rel = "preview/" + path.relative_to(preview).as_posix()
            if rel not in mapped:
                res.errors.append(f"asset not listed in asset-mapping.json: {rel}")
    except (c.VDWError, KeyError, TypeError, AttributeError) as exc:
        res.errors.append(f"design-system/asset-mapping.json invalid or missing: {exc}")


def validate(workspace: Path) -> Result:
    res = Result()
    errors, warnings = validate_tokens(workspace / "design-system/tokens.json")
    res.errors += errors
    res.warnings += warnings
    context = validate_preview(workspace, res)
    validate_inventories(workspace, context, res)
    return res


def report(workspace: Path, res: Result) -> str:
    lines = ["# Static preview report", "", f"Generated: {c.now_iso()}",
             f"Result: **{'FAIL' if res.errors else 'PASS'}** (static checks only)", "",
             "Nothing was rendered in a browser; layout and appearance have **not** been visually validated.",
             "", f"Checked: {res.checked['html']} HTML file(s), {res.checked['css']} CSS file(s), "
             f"{res.checked['references']} local reference(s).", "",
             f"Preview entry point: `{workspace / 'preview/index.html'}`", "", "## Errors", ""]
    lines += [f"- {c.md_cell(e)}" for e in res.errors] or ["None."]
    lines += ["", "## Warnings", ""] + ([f"- {c.md_cell(w)}" for w in res.warnings] or ["None."])
    return "\n".join(lines) + "\n"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("workspace", help="workspace path or project slug")
    parser.add_argument("--tokens-only", action="store_true", help="validate only design-system/tokens.json")
    parser.add_argument("--report", action="store_true", help="write analysis/static-preview-report.md")
    args = parser.parse_args()
    workspace = c.resolve_workspace(args.workspace, for_write=args.report)
    if args.tokens_only:
        res = Result()
        res.errors, res.warnings = validate_tokens(workspace / "design-system/tokens.json")
    else:
        res = validate(workspace)
    if args.report:
        c.atomic_write_text(workspace / "analysis/static-preview-report.md", report(workspace, res))
    for item in res.errors:
        print(f"ERROR   {item}")
    for item in res.warnings:
        print(f"WARNING {item}")
    print(f"{'FAIL' if res.errors else 'PASS'}: {len(res.errors)} error(s), {len(res.warnings)} warning(s)")
    return c.EXIT_INVALID if res.errors else c.EXIT_OK


if __name__ == "__main__":
    c.run_cli(main)
