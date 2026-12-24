---
name: ingest
description: "Collect and inventory visual references (screenshots, assets, documents, optional URLs) in a design workspace: hashes, dimensions, duplicates, contact sheet, static URL retrieval."
argument-hint: "[workspace] [URL ...]"
allowed-tools:
  - Read(/${CLAUDE_PLUGIN_ROOT}/references/**)
  - Read(/${CLAUDE_PLUGIN_ROOT}/templates/**)
disable-model-invocation: true
---

# Visual Design Workbench: ingest

Arguments: `$ARGUMENTS`

Read `${CLAUDE_PLUGIN_ROOT}/references/methodology/ground-rules.md` before doing anything else. It is binding. If it cannot be read, stop and say so.

## Steps

1. If the user pointed at files outside the workspace, copy them (never move) into the matching `input/` subfolder without overwriting existing names.
2. Inventory: `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/inventory_assets.py" W`. It writes `analysis/input-inventory.md`, `analysis/asset-inventory.md` and `.json`. Originals are not modified.
3. Contact sheet, if there are screenshots: `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/create_contact_sheet.py" W/input/screenshots --output W/analysis/contact-sheet`. Without Pillow this produces an SVG for the user to open; you still view each screenshot with Read.
4. URLs: only those the user gave, in the arguments or `input/sources.md`.
   `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/fetch_reference.py" W --from-sources [--url <url>] [--include-images]`
   It accepts public HTTP(S) only, records HTML and linked CSS under `input/retrieved/`, runs no JavaScript and writes `analysis/source-register.md`. Do not fetch a rejected URL by any other means.
   With no URLs, run the same command anyway so the register exists. Then add the local sources (files, their origin if the user said) to the register under a "Local sources" heading.
5. If anything was retrieved, run step 2 again so it is inventoried.
6. Append to `analysis/input-inventory.md` anything missing or unreadable: absent screens or viewports, corrupted files, inaccessible URLs, pages needing screenshots. Downloading HTML is not seeing the page.
7. Have the `visual-design-workbench:reference-inventory` agent check the inputs for gaps and unreadable files; add what you confirm to `analysis/input-inventory.md`.
8. Advance: `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/workspace_state.py" transition W references-ingested --note "<summary>"`
   Skip this once a preview exists (see "Changing an existing design" in the ground rules).

## Report

Counts, duplicates, retrieval status per URL, missing inputs, and the next command `/visual-design-workbench:analyze`.
