"""Shared helpers: path safety, workspace state, hashing. Standard library only."""
from __future__ import annotations

import datetime as _dt
import hashlib
import json
import os
import re
import sys
import tempfile
from pathlib import Path
from typing import Any, Dict, Iterator, Optional

PLUGIN_ROOT = Path(__file__).resolve().parent.parent
TEMPLATES = PLUGIN_ROOT / "templates"
SCHEMA_VERSION = "1.0"
PLUGIN_NAME = "visual-design-workbench"

EXIT_OK, EXIT_INVALID, EXIT_USAGE, EXIT_UNSAFE, EXIT_CONFLICT = 0, 1, 2, 3, 4

STATES = [
    "initialized",
    "references-ingested",
    "analyzed",
    "design-system-ready",
    "preview-ready",
    "under-review",
    "approved",
    "handoff-ready",
]

WORKSPACE_DIRS = {
    "input": "Reference material you provide. Originals are never modified.",
    "input/screenshots": "Screenshots of the visual references (the primary input).",
    "input/assets": "Logos, icons, illustrations, fonts and images.",
    "input/documents": "Briefs, brand guides, PDFs, HTML/CSS/Markdown.",
    "analysis": "Inventories and evidence-classified visual analysis.",
    "design-system": "Design tokens, component specifications and rules.",
    "preview": "Static HTML/CSS preview of the current candidate design.",
    "review": "Feedback, revision log, known issues and review reports.",
    "review/user-captures": "Your own browser screenshots of the preview, used as feedback.",
    "review/revisions": "Snapshots preserved before each revision.",
    "approved": "Immutable approved releases (approved/releases/<version>/).",
    "handoff": "Implementation-ready specification built from one approved release.",
}

IGNORED_NAMES = {".DS_Store", ".gitkeep", "Thumbs.db"}


class VDWError(Exception):
    """An expected failure with a process exit code."""

    def __init__(self, message: str, code: int = EXIT_INVALID) -> None:
        super().__init__(message)
        self.code = code


def run_cli(func) -> None:
    """Run a script entry point and translate expected errors into exit codes."""
    try:
        sys.exit(func() or EXIT_OK)
    except VDWError as exc:
        print(f"error: {exc}", file=sys.stderr)
        sys.exit(exc.code)
    except OSError as exc:
        print(f"error: {exc}", file=sys.stderr)
        sys.exit(EXIT_INVALID)


def now_iso() -> str:
    return _dt.datetime.now(_dt.timezone.utc).replace(microsecond=0).isoformat()


# ---------------------------------------------------------------- path safety

def default_workspaces_root() -> Path:
    return Path.home() / "Documents" / "design-workspaces"


def _same(a: Path, b: Path) -> bool:
    try:
        return os.path.samefile(a, b)
    except OSError:
        return False


def is_inside_plugin(path: Path) -> bool:
    """True if path is in this plugin or any other copy of it (clone, cache); symlink and case aware."""
    resolved = Path(os.path.realpath(path))
    return any(p == PLUGIN_ROOT or _same(p, PLUGIN_ROOT) or _is_plugin_copy(p)
               for p in [resolved, *resolved.parents])


def _is_plugin_copy(path: Path) -> bool:
    try:
        manifest = json.loads((path / ".claude-plugin" / "plugin.json").read_text(encoding="utf-8"))
        return manifest.get("name") == PLUGIN_NAME
    except (OSError, ValueError, AttributeError):
        return False


def assert_writable_location(path: Path) -> Path:
    """Refuse to write inside the plugin installation directory."""
    resolved = Path(os.path.realpath(Path(path).expanduser()))
    if is_inside_plugin(resolved):
        raise VDWError(f"refusing to write inside the plugin directory: {resolved}", EXIT_UNSAFE)
    return resolved


def safe_join(base: Path, relative: str) -> Path:
    """Join base/relative and refuse anything that escapes base (including via symlinks)."""
    base_real = Path(os.path.realpath(base))
    target = Path(os.path.realpath(base_real / relative))
    if target != base_real and base_real not in target.parents:
        raise VDWError(f"path escapes {base_real}: {relative}", EXIT_UNSAFE)
    return target


def assert_no_escaping_symlinks(workspace: Path) -> None:
    """Workspace directories must not be symlinks that point elsewhere."""
    for rel in WORKSPACE_DIRS:
        safe_join(workspace, rel)


# ---------------------------------------------------------------- files

def atomic_write_text(path: Path, text: str) -> None:
    path = assert_writable_location(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=str(path.parent), prefix=".tmp-")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            handle.write(text)
        os.chmod(tmp, 0o644)
        os.replace(tmp, path)
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)


def write_json(path: Path, data: Any) -> None:
    atomic_write_text(path, json.dumps(data, indent=2, ensure_ascii=False) + "\n")


def read_json(path: Path) -> Any:
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except FileNotFoundError:
        raise VDWError(f"missing file: {path}")
    except (ValueError, UnicodeDecodeError) as exc:
        raise VDWError(f"invalid JSON in {path}: {exc}")


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def iter_files(root: Path) -> Iterator[Path]:
    """Regular files below root in stable order. Symlinks are never followed."""
    if not root.is_dir():
        return
    for current, dirs, files in os.walk(root):
        dirs[:] = sorted(d for d in dirs if not os.path.islink(os.path.join(current, d)))
        for name in sorted(files):
            path = Path(current) / name
            if name not in IGNORED_NAMES and not path.is_symlink():
                yield path


def hash_tree(root: Path) -> Dict[str, str]:
    return {p.relative_to(root).as_posix(): sha256_file(p) for p in iter_files(root)}


def md_cell(value: Any) -> str:
    return str(value).replace("\\", "\\\\").replace("|", "\\|").replace("\n", " ").replace("<", "&lt;")


def render_template(relative: str, values: Dict[str, str]) -> str:
    text = (TEMPLATES / relative).read_text(encoding="utf-8")
    for key, value in values.items():
        text = text.replace("{{" + key + "}}", value)
    return text


# ---------------------------------------------------------------- workspace

def slugify(name: str) -> str:
    slug = re.sub(r"[^\w]+", "-", name.strip().lower(), flags=re.UNICODE).strip("-_")
    if not slug:
        raise VDWError("project name must contain letters or digits", EXIT_USAGE)
    return slug[:64]


def resolve_workspace(value: str, for_write: bool = True) -> Path:
    """Accept a workspace path, or a bare project slug under the default root."""
    path = Path(value).expanduser()
    if not (path / "workspace.json").is_file() and os.sep not in value:
        candidate = default_workspaces_root() / value
        if (candidate / "workspace.json").is_file():
            path = candidate
    if not (path / "workspace.json").is_file():
        raise VDWError(f"not a design workspace (no workspace.json): {path}", EXIT_USAGE)
    if (path / "workspace.json").is_symlink():
        raise VDWError("workspace.json must not be a symlink", EXIT_UNSAFE)
    if for_write:
        resolved = assert_writable_location(path)
        assert_no_escaping_symlinks(resolved)
        return resolved
    return Path(os.path.realpath(path))


def load_workspace(workspace: Path) -> Dict[str, Any]:
    data = read_json(workspace / "workspace.json")
    if not isinstance(data, dict) or data.get("status") not in STATES:
        raise VDWError("workspace.json is not a valid workspace manifest")
    return data


def save_workspace(workspace: Path, data: Dict[str, Any]) -> None:
    data["updated_at"] = now_iso()
    write_json(workspace / "workspace.json", data)


def check_transition(current: str, target: str) -> None:
    """Raise unless current -> target is allowed. 'approved' is reserved for create_release."""
    if target not in STATES:
        raise VDWError(f"unknown state: {target}", EXIT_USAGE)
    if target == current:
        return
    ci, ti = STATES.index(current), STATES.index(target)
    if current in ("approved", "handoff-ready"):
        allowed = target == "under-review" or (current, target) == ("approved", "handoff-ready")
    elif target in ("approved", "handoff-ready"):
        allowed = (current, target) == ("under-review", "approved")
    else:
        # One step forward. Going back to redo a stage is only possible before a preview
        # exists; afterwards changes go through revision.py so the design is preserved.
        allowed = ti == ci + 1 or 0 < ti < ci < STATES.index("preview-ready")
    if not allowed:
        raise VDWError(f"transition not allowed: {current} -> {target}", EXIT_CONFLICT)


def apply_transition(data: Dict[str, Any], target: str, note: str) -> None:
    """Mutate the manifest in memory: state, revision number and history."""
    current = data["status"]
    check_transition(current, target)
    if target == "preview-ready" and data.get("current_revision", 0) == 0:
        data["current_revision"] = 1
    data["status"] = target
    if target not in ("approved", "handoff-ready"):
        data["approval"] = empty_approval()
    data.setdefault("history", []).append(
        {"at": now_iso(), "from": current, "to": target,
         "revision": data.get("current_revision", 0), "note": note}
    )


def empty_approval() -> Dict[str, Optional[str]]:
    return {"status": "not-approved", "version": None, "approved_at": None,
            "release_path": None, "manifest_sha256": None}
