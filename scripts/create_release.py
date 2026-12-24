#!/usr/bin/env python3
"""Create an immutable approved release of the current candidate design.

Step 1:  create_release.py WORKSPACE --check
Step 2:  only after the user explicitly approves:
         create_release.py WORKSPACE --confirm-approval "APPROVE revision N" \\
             --candidate FINGERPRINT --user-statement "<the user's words>"
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shutil
import tempfile
from pathlib import Path
from typing import Any, Dict, List

import vdw_common as c
import validate_design
from workspace_state import ANALYSIS_DOCS

REQUIRED_REVIEW = ["review/revision-log.md", "review/known-issues.md", "review/feedback.md",
                   "review/final-review-report.md"]
EXTRA_FILES = ["analysis/uncertainties-and-assumptions.md", "analysis/static-preview-report.md"]


def candidate_files(workspace: Path) -> Dict[str, Path]:
    """The files that make up a release (relative path -> source)."""
    files: Dict[str, Path] = {}
    for folder in ("preview", "design-system"):
        for path in c.iter_files(workspace / folder):
            files[path.relative_to(workspace).as_posix()] = path
    for rel in EXTRA_FILES + REQUIRED_REVIEW:
        path = workspace / rel
        if path.is_file() and not path.is_symlink():
            files[rel] = path
    return files


def fingerprint(workspace: Path) -> str:
    """Hash of the design itself, so approval is bound to what the user reviewed."""
    digest = hashlib.sha256()
    for rel, path in sorted(candidate_files(workspace).items()):
        if rel.startswith(("preview/", "design-system/")):
            digest.update(f"{rel}\0{c.sha256_file(path)}\n".encode())
    return digest.hexdigest()[:16]


def check(workspace: Path, require_report: bool = True) -> List[str]:
    """All reasons the candidate cannot be released."""
    data = c.load_workspace(workspace)
    problems: List[str] = []
    if data["status"] != "under-review":
        problems.append(f"workspace status is '{data['status']}', must be 'under-review'")
    if data.get("open_revision"):
        problems.append("a revision is still open (requested changes may not be applied)")
    for rel in REQUIRED_REVIEW + [f"analysis/{n}.md" for n in ANALYSIS_DOCS[-1:]]:
        if rel == "review/final-review-report.md" and not require_report:
            continue
        if not (workspace / rel).is_file():
            problems.append(f"missing {rel}")
    for rel in ("design-system/design-tokens.md", "design-system/component-library.md",
                "design-system/component-specifications.md", "design-system/design-rules.md"):
        path = workspace / rel
        if not path.is_file() or "{{" in path.read_text(encoding="utf-8", errors="replace"):
            problems.append(f"{rel} is missing or unfinished")
    for folder in ("preview", "design-system"):
        if any(p.is_symlink() for p in (workspace / folder).rglob("*")):
            problems.append(f"symlinks are not allowed in {folder}/")
    return problems + validate_design.validate(workspace).errors


def release_dir(workspace: Path, version: str) -> Path:
    if not re.fullmatch(r"v\d+(\.\d+){0,2}", version):
        raise c.VDWError("version must look like v1 or v1.2", c.EXIT_USAGE)
    return c.safe_join(workspace, f"approved/releases/{version}")


def next_version(workspace: Path) -> str:
    n = 1
    while (workspace / f"approved/releases/v{n}").exists():
        n += 1
    return f"v{n}"


def verify_release(workspace: Path, version: str) -> Dict[str, Any]:
    """Check a release against the registry and its checksums; return its manifest."""
    data = c.load_workspace(workspace)
    entry = next((r for r in data["releases"] if r.get("version") == version), None)
    if not entry:
        raise c.VDWError(f"'{version}' is not an approved release of this workspace", c.EXIT_CONFLICT)
    root = release_dir(workspace, version)
    manifest_path = root / "release-manifest.json"
    if not manifest_path.is_file() or c.sha256_file(manifest_path) != entry["manifest_sha256"]:
        raise c.VDWError(f"release manifest of {version} is missing or was modified")
    manifest = c.read_json(manifest_path)
    actual = c.hash_tree(root)
    actual.pop("release-manifest.json", None)
    actual.pop("checksums.sha256", None)
    if actual != manifest["files"] or manifest["version"] != version:
        raise c.VDWError(f"release {version} failed checksum verification")
    return manifest


def create_release(workspace: Path, confirmation: str, candidate: str, statement: str,
                   version: str | None = None) -> str:
    data = c.load_workspace(workspace)
    expected = f"APPROVE revision {data['current_revision']}"
    if confirmation != expected:
        raise c.VDWError(f"explicit approval confirmation required: --confirm-approval \"{expected}\"",
                         c.EXIT_CONFLICT)
    if not statement.strip():
        raise c.VDWError("--user-statement must quote the user's approval", c.EXIT_USAGE)
    releases = c.safe_join(workspace, "approved/releases")
    releases.mkdir(parents=True, exist_ok=True)
    version = version or next_version(workspace)
    target = release_dir(workspace, version)
    if target.exists():
        raise c.VDWError(f"release {version} already exists and is never overwritten", c.EXIT_CONFLICT)
    lock = releases / ".lock"
    try:
        os.close(os.open(lock, os.O_CREAT | os.O_EXCL | os.O_WRONLY))
    except FileExistsError:
        raise c.VDWError(f"another release is in progress (remove {lock} if it is stale)", c.EXIT_CONFLICT)
    staging = None
    try:
        data = c.load_workspace(workspace)
        problems = check(workspace)
        if problems:
            raise c.VDWError("candidate is not releasable:\n  - " + "\n  - ".join(problems))
        if candidate != fingerprint(workspace):
            raise c.VDWError("the design changed after it was reviewed; run --check and ask for approval again",
                             c.EXIT_CONFLICT)
        approved_at = c.now_iso()
        staging = Path(tempfile.mkdtemp(prefix=".staging-", dir=str(releases)))
        os.chmod(staging, 0o755)
        for rel, source in candidate_files(workspace).items():
            destination = staging / "final-design" / rel
            destination.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(source, destination)
        c.write_json(staging / "approval-manifest.json", {
            "workspace_id": data["workspace_id"], "project_name": data["project_name"], "version": version,
            "revision": data["current_revision"], "approved_at": approved_at,
            "confirmation": confirmation, "user_statement": statement, "candidate_fingerprint": candidate})
        hashes = c.hash_tree(staging)
        if fingerprint(staging / "final-design") != candidate:
            raise c.VDWError("files changed while copying; nothing was released", c.EXIT_CONFLICT)
        c.write_json(staging / "release-manifest.json", {
            "schema_version": c.SCHEMA_VERSION, "workspace_id": data["workspace_id"], "version": version,
            "revision": data["current_revision"], "approved_at": approved_at, "files": hashes})
        manifest_sha = c.sha256_file(staging / "release-manifest.json")
        hashes["release-manifest.json"] = manifest_sha
        c.atomic_write_text(staging / "checksums.sha256",
                            "".join(f"{h}  {p}\n" for p, h in sorted(hashes.items())))
        for path in c.iter_files(staging):
            os.chmod(path, 0o444)
        os.rename(staging, target)
        staging = None
        try:
            entry = {"version": version, "revision": data["current_revision"], "approved_at": approved_at,
                     "path": f"approved/releases/{version}", "manifest_sha256": manifest_sha}
            data["releases"].append(entry)
            c.apply_transition(data, "approved", f"release {version} approved")
            data["approval"] = {"status": "approved", "version": version, "approved_at": approved_at,
                                "release_path": entry["path"], "manifest_sha256": manifest_sha}
            c.save_workspace(workspace, data)
        except BaseException:
            shutil.rmtree(target)  # created by this call and never registered
            raise
    finally:
        if staging and staging.exists():
            shutil.rmtree(staging)
        lock.unlink()
    return version


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("workspace", help="workspace path or project slug")
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--check", action="store_true", help="pre-approval checks; changes nothing")
    mode.add_argument("--verify", metavar="VERSION", help="verify checksums of an approved release")
    mode.add_argument("--confirm-approval", metavar="TEXT", help="'APPROVE revision N'")
    parser.add_argument("--candidate", help="fingerprint printed by --check")
    parser.add_argument("--user-statement", default="", help="the user's explicit approval, quoted")
    parser.add_argument("--version", help="release version (default: next vN)")
    args = parser.parse_args()
    workspace = c.resolve_workspace(args.workspace, for_write=bool(args.confirm_approval))
    if args.check:
        data = c.load_workspace(workspace)
        problems = check(workspace, require_report=False)
        print(json.dumps({"releasable": not problems, "problems": problems,
                          "revision": data["current_revision"], "candidate": fingerprint(workspace),
                          "next_version": next_version(workspace),
                          "preview": str(workspace / "preview/index.html")}, indent=2))
        return c.EXIT_INVALID if problems else c.EXIT_OK
    if args.verify:
        verify_release(workspace, args.verify)
        print(f"Release {args.verify} verified")
        return c.EXIT_OK
    if not args.candidate:
        raise c.VDWError("--candidate is required (from --check)", c.EXIT_USAGE)
    version = create_release(workspace, args.confirm_approval, args.candidate, args.user_statement, args.version)
    print(f"Approved release {version}: {workspace}/approved/releases/{version}/")
    return c.EXIT_OK


if __name__ == "__main__":
    c.run_cli(main)
