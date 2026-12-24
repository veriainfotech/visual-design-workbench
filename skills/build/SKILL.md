---
name: build
description: "Generate the static graphical preview (HTML, CSS, SVG) from the design tokens: design system showcase, component library and screen gallery that opens directly from disk."
argument-hint: "[workspace] [screens to include]"
allowed-tools:
  - Read(/${CLAUDE_PLUGIN_ROOT}/references/**)
  - Read(/${CLAUDE_PLUGIN_ROOT}/templates/**)
disable-model-invocation: true
---

# Visual Design Workbench: build

Arguments: `$ARGUMENTS`

Read `${CLAUDE_PLUGIN_ROOT}/references/methodology/ground-rules.md` before doing anything else. It is binding. If it cannot be read, stop and say so.

Precondition: status is `design-system-ready`, or `preview-ready` / `under-review` to complete an unfinished preview. If a complete preview already exists and the user wants changes, or the workspace is approved, use `/visual-design-workbench:revise` so the current state is preserved first.

Read `${CLAUDE_PLUGIN_ROOT}/references/preview/static-preview-guidelines.md` and `${CLAUDE_PLUGIN_ROOT}/references/visual-quality/visual-quality-criteria.md`.

## Steps

1. Settle the screen list of the current design step (see the ground rules) from the arguments, `input/project-brief.md`, `input/sources.md` and the references. Ask if it is unclear. Record it: `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/workspace_state.py" require-screens W <id> ...`
2. Generate variables: `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/generate_tokens_css.py" W`
3. Using the skeletons in `${CLAUDE_PLUGIN_ROOT}/templates/preview/`, write into `preview/`:
   `index.html`, `design-system.html`, `components.html`, `styles.css`, `screens/<id>.html` (from `screen.html`) and `manifest.json`.
   - Showcase: color palette, type scale, spacing, borders, shadows, buttons, form elements, cards, navigation, badges, tables, modals, and other relevant components. Keep each `data-showcase` section; where the references have no such element, design it from the tokens and label it "Assumed".
   - Every component appears in `components.html` with its variants and states (show hover/focus as static classes).
   - Screens are complete, realistic compositions with real proportions for mobile and/or desktop as relevant, coherent with each other, using only tokens and local assets. No lorem-only blocks or grey placeholder boxes where the design calls for content.
   - `manifest.json` lists every screen (`id`, `name`, `file`, `viewports`) and component (`id`, `name`).
4. Copy used assets (never move) into `preview/assets/` and record each in `design-system/asset-mapping.json` with name, path, source, usage, screens and components. Do not invent a logo and present it as the brand's; mark substitutes as placeholders and Assumed.
5. No backend, business logic, CDN or remote font. Controls are visual only.
6. Validate and write the report: `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/validate_design.py" W --report`. Fix all errors, address warnings or explain them in `review/known-issues.md`, and re-run until it passes.
7. Have the `visual-design-workbench:preview-quality-reviewer` agent review the preview. Fix what you confirm, then run step 6 again.
8. Advance: `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/workspace_state.py" transition W preview-ready --note "<summary>"` (skip both transitions if already `under-review`), then `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/workspace_state.py" transition W under-review --note "preview presented"`

## Report

Give the exact absolute path to `preview/index.html` for the user to open in their browser. State that only static checks ran and appearance is unverified. Invite feedback (`/visual-design-workbench:revise`; screenshots of their browser go in `review/user-captures/`) or, when satisfied, `/visual-design-workbench:approve`.
