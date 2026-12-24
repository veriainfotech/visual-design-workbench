---
name: init
description: "Initialize a new independent visual design workspace (folders, workspace.json, revision history) outside the plugin directory. Use once per design project."
argument-hint: "<project name> [workspace path] [en|fa]"
allowed-tools:
  - Read(/${CLAUDE_PLUGIN_ROOT}/references/**)
  - Read(/${CLAUDE_PLUGIN_ROOT}/templates/**)
disable-model-invocation: true
---

# Visual Design Workbench: init

Arguments: `$ARGUMENTS`

## Steps

1. From the arguments take the project name, an optional workspace path and an optional output language (default `en`; `fa` for Persian). Ask for the name if it is missing.
2. Run (omit `--path` for the default `~/Documents/design-workspaces/<project-slug>/`):
   `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/init_workspace.py" "<name>" [--path <dir>] [--language en|fa]`
   The script refuses a non-empty target and any location inside the plugin. Report that; do not delete or reuse the folder.
3. Validate: `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/validate_workspace.py" <workspace>`
4. If the user listed the screens to design first, record stable kebab-case ids (not those of later steps): `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/workspace_state.py" require-screens <workspace> <id> [<id> ...]`
5. Tell the user the absolute workspace path and the purpose of each directory (the script prints them), and that the status is `initialized` and approval is `not-approved`.
6. Ask them to fill in `input/project-brief.md` (project, screens, abilities, design plan), then add screenshots to `input/screenshots/`, assets to `input/assets/`, documents to `input/documents/`, optional URLs to `input/sources.md`, then run `/visual-design-workbench:ingest`.

Do not create any design, tokens or preview files. Do not copy anything else into the workspace.
