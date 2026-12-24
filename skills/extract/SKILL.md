---
name: extract
description: "Convert the visual analysis into a coherent design system: tokens.json, component library and specifications, design rules and asset mapping. No preview is created."
argument-hint: "[workspace]"
allowed-tools:
  - Read(/${CLAUDE_PLUGIN_ROOT}/references/**)
  - Read(/${CLAUDE_PLUGIN_ROOT}/templates/**)
disable-model-invocation: true
---

# Visual Design Workbench: extract

Arguments: `$ARGUMENTS`

Read `${CLAUDE_PLUGIN_ROOT}/references/methodology/ground-rules.md` before doing anything else. It is binding. If it cannot be read, stop and say so.

Precondition: status is `analyzed` or `design-system-ready`; tell the user before replacing existing design-system files. Read `${CLAUDE_PLUGIN_ROOT}/references/design-system/design-system-guidelines.md` and `${CLAUDE_PLUGIN_ROOT}/references/visual-quality/visual-quality-criteria.md`.

If the status is `preview-ready` or later, a design already exists: use `/visual-design-workbench:revise`, which snapshots it before anything is re-extracted.

## Steps

1. Read all of `analysis/` and `input/project-brief.md` (if present); cover the shared parts and components its screens need. Resolve contradictions deliberately and record the choice as Assumed.
2. Create `design-system/tokens.json` from `${CLAUDE_PLUGIN_ROOT}/templates/design-system/tokens.template.json`. Every value comes from the analysis or is a stated proposal. Cover colors, typography, font sizes, weights, line heights, spacing, radius, border widths, shadows, z-index, breakpoints, container widths and component dimensions, with semantic names. Fill `$provenance`.
3. Create, using the skeletons in `templates/design-system/`:
   - `design-tokens.md` (same values, with evidence)
   - `component-library.md` and `component-specifications.md`: for each component its name, purpose, anatomy, dimensions, colors, typography, spacing, variants, states, usage rules and accessibility. Each specification heading carries the id in backticks, e.g. ``## Button (`button`)``.
   - `design-rules.md`: layout, typography, color, composition, responsive and asset rules.
   - `asset-mapping.json`: `{"assets": []}` for now if no asset will be used; `path` is always under `preview/assets/` (build copies the files there).
4. Compute contrast ratios for text/background and control pairs (a short local Python calculation) and record them; flag failures of WCAG AA to the user rather than silently changing observed brand colors.
5. Have the `visual-design-workbench:design-system-reviewer` agent review `design-system/` against `analysis/`; fix what you confirm.
6. Validate: `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/validate_design.py" W --tokens-only`; fix every error.
7. Advance: `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/workspace_state.py" transition W design-system-ready --note "<summary>"`

Do not build a preview here.

## Report

Token and component overview, what is assumed, contrast problems, and the next command `/visual-design-workbench:build`.
