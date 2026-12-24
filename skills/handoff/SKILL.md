---
name: handoff
description: "Produce the implementation-ready specification package from one approved release only. Stops if there is no valid approval. Does not implement the application."
argument-hint: "[workspace] [release version]"
allowed-tools:
  - Read(/${CLAUDE_PLUGIN_ROOT}/references/**)
  - Read(/${CLAUDE_PLUGIN_ROOT}/templates/**)
disable-model-invocation: true
---

# Visual Design Workbench: handoff

Arguments: `$ARGUMENTS`

Read `${CLAUDE_PLUGIN_ROOT}/references/methodology/ground-rules.md` before doing anything else. It is binding. If it cannot be read, stop and say so.

## Steps

1. Run: `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/handoff.py" prepare W [--version vN]`
   If it fails because nothing is approved or verification failed, **stop**, explain that `/visual-design-workbench:approve` with explicit approval is required, and do not write handoff documents. Use `--version` for an older release only when the user asks for it.
2. Read `${CLAUDE_PLUGIN_ROOT}/references/handoff/implementation-handoff-guidelines.md`.
3. Read design information **only** from `approved/releases/<version>/final-design/`. Do not open the working `preview/`, `design-system/` or another release.
4. Complete the five documents in `handoff/`, replacing every `{{...}}` placeholder and keeping the release header:
   - `implementation-spec.md`: overview, objectives, principles, tokens, typography, layout, responsive behavior, component architecture, assets, constraints.
   - `screen-specifications.md`: one section per screen in `screen-manifest.json`, heading with the id in backticks: purpose, layout, header, navigation, sections, components, typography, colors, spacing, assets, dimensions, visual states, responsive behavior.
   - `component-specifications.md`: one section per component in `component-manifest.json`, with exact properties, variants and states.
   - `asset-mapping.md`: every asset in `asset-manifest.json`: name, `preview/assets/...` path, usage, screens, component, original source.
   - `acceptance-criteria.md`: measurable criteria with values and tolerances, covering every screen.
   Take exact values from the release's CSS and tokens. If the release does not define something, write that it is undefined; do not invent it.
5. Validate: `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/handoff.py" validate W [--version vN]`; fix and repeat until it passes. It writes `handoff/handoff-validation-report.md` and marks the current approved release `handoff-ready`.
6. Have the `visual-design-workbench:handoff-validator` agent compare the handoff documents with the release, which the script cannot judge. Fix what you confirm and run step 5 again.

## Report

Release version, manifest checksum, file list, validation result and what remains undefined. Do not implement the application.
