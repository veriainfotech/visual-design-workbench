#!/usr/bin/env python3
"""Checks the plugin layout, identifiers, frontmatter and internal references.

Python 3.9+, stdlib only, offline. Usage: python3 tests/check_structure.py
"""
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
errors = []

SKILLS = ["analyze", "approve", "build", "extract", "handoff", "ingest", "init", "revise"]
AGENTS = ["design-system-reviewer", "handoff-validator", "preview-quality-reviewer",
          "reference-inventory", "visual-reference-analyst"]
REQUIRED = """
.claude-plugin/plugin.json .claude-plugin/marketplace.json .gitignore README.md CHANGELOG.md
docs/architecture.md docs/usage.md docs/workflow.md docs/github-marketplace-installation.md
references/methodology/ground-rules.md references/methodology/design-analysis-methodology.md
references/design-system/design-system-guidelines.md references/visual-quality/visual-quality-criteria.md
references/preview/static-preview-guidelines.md references/handoff/implementation-handoff-guidelines.md
scripts/init_workspace.py scripts/inventory_assets.py scripts/create_contact_sheet.py
scripts/fetch_reference.py scripts/validate_workspace.py scripts/validate_design.py
scripts/create_release.py scripts/workspace_state.py scripts/revision.py scripts/handoff.py
scripts/generate_tokens_css.py scripts/sample_colors.py scripts/vdw_common.py scripts/vdw_images.py
tests/check_structure.py tests/check_english_only.py tests/test_scripts.py tests/plugin-validation.md
examples/sample-workspace/workspace.json
templates/workspace/project-brief.md
""".split()

for rel in REQUIRED:
    path = ROOT / rel
    if not path.is_file() or path.stat().st_size == 0:
        errors.append(f"missing or empty: {rel}")
for folder in ("templates/workspace", "templates/documentation", "templates/design-system",
               "templates/preview", "templates/handoff"):
    if not any((ROOT / folder).glob("*.*")):
        errors.append(f"no templates in {folder}")


def load(rel):
    try:
        return json.loads((ROOT / rel).read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        errors.append(f"{rel}: {exc}")
        return {}


plugin = load(".claude-plugin/plugin.json")
market = load(".claude-plugin/marketplace.json")
if list(plugin) != ["name", "displayName", "version", "description", "author", "keywords"]:
    errors.append(f"plugin.json keys differ from the standard: {list(plugin)}")
if plugin.get("name") != "visual-design-workbench" or plugin.get("displayName") != "Visual Design Workbench":
    errors.append("wrong plugin name or displayName")
if plugin.get("author") != {"name": "veria"}:
    errors.append("plugin author must be veria")
if not re.fullmatch(r"\d+\.\d+\.\d+", str(plugin.get("version"))):
    errors.append("version is not MAJOR.MINOR.PATCH")
entries = market.get("plugins", [])
if market.get("name") != "veria-design" or market.get("owner") != {"name": "veria"}:
    errors.append("wrong marketplace name or owner")
if len(entries) != 1 or entries[0].get("name") != plugin.get("name") or entries[0].get("source") != "./":
    errors.append("marketplace must list exactly this plugin with source ./")
extra = sorted(p.name for p in (ROOT / ".claude-plugin").iterdir() if p.name != ".DS_Store")
if extra != ["marketplace.json", "plugin.json"]:
    errors.append(f".claude-plugin/ holds more than the manifests: {extra}")


def frontmatter(path):
    match = re.match(r"---\n(.*?)\n---\n", path.read_text(encoding="utf-8"), re.S)
    if not match:
        errors.append(f"{path.relative_to(ROOT)}: no frontmatter")
        return {}
    return dict(re.findall(r"^([\w-]+):[ \t]*(.*)$", match.group(1), re.M))


skills = sorted(p.name for p in (ROOT / "skills").iterdir() if p.is_dir())
if skills != SKILLS:
    errors.append(f"skills are {skills}, expected {SKILLS}")
for name in skills:
    meta = frontmatter(ROOT / "skills" / name / "SKILL.md")
    if meta.get("name") != name or not meta.get("description"):
        errors.append(f"skills/{name}: name or description is wrong")
    if meta.get("disable-model-invocation") != "true":
        errors.append(f"skills/{name}: must set disable-model-invocation: true")

agents = sorted(p.stem for p in (ROOT / "agents").glob("*.md"))
if agents != AGENTS:
    errors.append(f"agents are {agents}, expected {AGENTS}")
for name in agents:
    meta = frontmatter(ROOT / "agents" / f"{name}.md")
    if list(meta) != ["name", "description", "tools", "omitClaudeMd"]:
        errors.append(f"agents/{name}: frontmatter keys are {list(meta)}")
    if meta.get("name") != name or meta.get("tools") != "Read, Grep, Glob":
        errors.append(f"agents/{name}: wrong name, or tools are not exactly Read, Grep, Glob")

documents = [ROOT / "README.md"]
for folder in ("skills", "agents", "references", "docs"):
    documents += (ROOT / folder).rglob("*.md")
used_agents = set()
for path in documents:
    text = path.read_text(encoding="utf-8")
    where = path.relative_to(ROOT)
    for ref in re.findall(r"\$\{CLAUDE_PLUGIN_ROOT\}/([A-Za-z0-9._/-]*[A-Za-z0-9_-])", text):
        if not (ROOT / ref).exists():
            errors.append(f"{where}: broken reference {ref}")
    for link in re.findall(r"\]\((?!https?:|#)([^)#\s]+)", text):
        if not (path.parent / link).exists():
            errors.append(f"{where}: broken link {link}")
    if where.parts[0] == "skills":
        used_agents |= set(re.findall(r"visual-design-workbench:([a-z-]+)` (?:agent|and)", text))
    if where.parts[0] in ("skills", "agents") and re.search(r"/Users/|/home/", text):
        errors.append(f"{where}: hardcoded absolute path")
for name in AGENTS:
    if name not in used_agents:
        errors.append(f"agent {name} is not used by any skill")

for error in errors:
    print("FAIL", error)
print("structure OK" if not errors else f"{len(errors)} problem(s)")
sys.exit(1 if errors else 0)
