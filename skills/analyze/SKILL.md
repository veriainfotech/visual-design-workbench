---
name: analyze
description: "Perform evidence-classified visual analysis of the references: identity, color, typography, layout, components, effects and patterns. Produces analysis documents only, no design."
argument-hint: "[workspace]"
allowed-tools:
  - Read(/${CLAUDE_PLUGIN_ROOT}/references/**)
  - Read(/${CLAUDE_PLUGIN_ROOT}/templates/**)
disable-model-invocation: true
---

# Visual Design Workbench: analyze

Arguments: `$ARGUMENTS`

Read `${CLAUDE_PLUGIN_ROOT}/references/methodology/ground-rules.md` before doing anything else. It is binding. If it cannot be read, stop and say so.

Precondition: status is `references-ingested` or later. Otherwise ask the user to run ingest. Tell the user before replacing existing analysis files.

Read `${CLAUDE_PLUGIN_ROOT}/references/methodology/design-analysis-methodology.md` first and follow it.

## Steps

1. Read `analysis/input-inventory.md`, `analysis/source-register.md`, `input/sources.md` and `input/project-brief.md` (if present).
2. View **every** screenshot and relevant image with Read, one by one. Read documents (PDF with `pages`), CSS and HTML. If there is no screenshot, say that visual findings will be very limited and ask whether to continue.
3. Measure colors instead of guessing:
   `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/sample_colors.py" <files> [--region x,y,w,h] [--point x,y]`
   A measured pixel is Measured; choosing it as "the brand primary" is Observed or Estimated judgment. If sampling is impossible, the color is Estimated.
4. Create these files in `analysis/`, using the matching skeletons in `${CLAUDE_PLUGIN_ROOT}/templates/documentation/`:
   - `reference-analysis.md`
   - `color-analysis.md`
   - `typography-analysis.md`
   - `layout-analysis.md`
   - `component-analysis.md`
   - `visual-patterns.md`
   - `uncertainties-and-assumptions.md`
   Give each finding an id, a class (Observed, Measured, Estimated, Assumed, Unknown) and its source file. Cover: visual language, style, personality, hierarchy, density, imagery, composition; primary/secondary/accent/background/surface/border/text/semantic colors; font families and alternatives, hierarchy, weight, line height, letter spacing, alignment; grid, margins, padding, spacing, proportions, responsive behavior (only when several viewports exist, otherwise Unknown); headers, navigation, sidebars, buttons, cards, inputs, forms, tabs, dialogs, modals, badges, tables, lists, pagination, search, menus, tooltips and other reusable elements; borders, radius, shadows, gradients, opacity, overlays, patterns, masks, decoration; recurring patterns and inconsistencies.
   For an element that does not appear, write "not present in references" once. Do not invent it. Replace every `{{...}}` placeholder and remove unused rows.
5. Have the `visual-design-workbench:visual-reference-analyst` agent independently analyze the screenshots (do not give it your documents first). Compare: check every disagreement against the image, correct your files, and record what stays unresolved as an uncertainty.
6. Advance: `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/workspace_state.py" transition W analyzed --note "<summary>"`

Do not create tokens, mockups or previews here.

## Report

The main findings, the most consequential unknowns and assumptions, questions only the user can answer, and the next command `/visual-design-workbench:extract`.
