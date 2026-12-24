# Changelog

## Unreleased

- `init` creates `input/project-brief.md` for the project description, screens, abilities and design plan.
  It is not counted as reference material.
- Skills design one step of the plan at a time.
- README rewritten as a full user guide.

## 1.0.0 - 2026-12-24

First release.

- Eight manual skills: init, ingest, analyze, extract, build, revise, approve, handoff.
- Standard-library Python tools for workspaces, inventory, contact sheets, color sampling, static
  retrieval, token CSS, validation, revisions, atomic releases and handoff.
- Workflow state machine with history, immutable versioned releases with SHA-256 checksums.
- Distributed as the single-plugin local marketplace `veria-design`; author `veria`.
- Five read-only specialist agents.
- References grouped by topic, with shared skill rules in `references/methodology/ground-rules.md`.
- Documentation in `docs/`, structure and English-only checks in `tests/`.
- Scripts refuse to write into any copy of the plugin, not only the running one.
