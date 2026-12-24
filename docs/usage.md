# Usage

Installation is described in [github-marketplace-installation.md](github-marketplace-installation.md). State names are explained in [workflow.md](workflow.md).

`[workspace]` is a path or a project slug under `~/Documents/design-workspaces/`. Every command below is typed in a Claude Code session and runs only when you type it.

## init

```text
/visual-design-workbench:init "Coffee Shop" [workspace path] [en|fa]
```

- Needs: a project name. The target folder must be empty or absent and outside the plugin.
- Produces: the workspace folders, `workspace.json` and `input/project-brief.md` for you to fill in (see "Designing step by step" in the [README](../README.md)).
- State: `initialized`.

## ingest

```text
/visual-design-workbench:ingest [workspace] [URL ...]
```

- Needs: files in `input/` or URLs.
- Produces: `analysis/input-inventory.md`, `asset-inventory.md`, `asset-inventory.json`, `source-register.md`, a contact sheet.
- State: `references-ingested`.

## analyze

```text
/visual-design-workbench:analyze [workspace]
```

- Needs: `references-ingested`.
- Produces: seven analysis documents in `analysis/`.
- State: `analyzed`.

## extract

```text
/visual-design-workbench:extract [workspace]
```

- Needs: `analyzed`.
- Produces: `tokens.json`, `design-tokens.md`, `component-library.md`, `component-specifications.md`, `design-rules.md`, `asset-mapping.json` in `design-system/`.
- State: `design-system-ready`.

## build

```text
/visual-design-workbench:build [workspace] [screens]
```

- Needs: `design-system-ready`.
- Produces: `preview/` and `analysis/static-preview-report.md`.
- State: `preview-ready`, then `under-review`.

## revise

```text
/visual-design-workbench:revise [workspace] <feedback>
```

- Needs: a preview. Browser screenshots may be placed in `review/user-captures/`.
- Produces: a snapshot in `review/revisions/`, the changed design, entries in `review/feedback.md` and `revision-log.md`.
- State: `under-review`.

## approve

```text
/visual-design-workbench:approve [workspace]
```

- Needs: `under-review`, no open revision, a passing preview validation.
- Produces: `review/final-review-report.md`; after your explicit approval, `approved/releases/<version>/`.
- State: `approved`.

## handoff

```text
/visual-design-workbench:handoff [workspace] [vN]
```

- Needs: an approved release.
- Produces: five documents, four JSON files and a validation report in `handoff/`.
- State: `handoff-ready` for the currently approved release.

## Permissions

The skills run Python scripts and write into the workspace, which may be outside the directory Claude Code was started in. Expect permission prompts, or start Claude Code with `--add-dir ~/Documents/design-workspaces`.
