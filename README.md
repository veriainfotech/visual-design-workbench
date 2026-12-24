# visual-design-workbench

## Overview

A Claude Code plugin that turns visual references into an approved, documented design. It analyzes screenshots, extracts a design system, builds static HTML/CSS previews, tracks revisions, freezes approved releases and writes an implementation handoff. It works locally, without a browser or browser automation.

## Plugin and Marketplace Identity

| | |
|---|---|
| Display name | Visual Design Workbench |
| Plugin | `visual-design-workbench` (version 1.0.0) |
| Marketplace | `veria-design` |
| Author | veria |
| Repository | `https://github.com/veriainfotech/visual-design-workbench` |

## Purpose and Scope

Use it to agree on how an interface should look before anyone implements it. It designs only: it never edits application code, API contracts, database schemas, authentication or production services, and it builds no working application features. Its output ends at the handoff package.

## Features

- Evidence-classified analysis: Observed, Measured, Estimated, Assumed, Unknown.
- Design tokens as JSON, turned into CSS custom properties.
- Static preview that opens straight from disk: design system, component library, screen gallery.
- Revision snapshots and a revision log.
- Explicit approval, immutable versioned releases with SHA-256 checksums.
- Handoff tied to exactly one approved release.
- Five read-only specialist agents for second opinions.

## Architecture

```text
.claude-plugin/   plugin manifest and local marketplace manifest
skills/           init, ingest, analyze, extract, build, revise, approve, handoff
agents/           read-only subagents
scripts/          deterministic Python tools (state, inventory, validation, releases)
references/       methodology, design-system, visual-quality, preview, handoff
templates/        workspace, documentation, design-system, preview, handoff
tests/            unit tests, fixtures, structure and English-only checks
docs/             architecture, usage, workflow, installation
examples/         synthetic sample workspace
```

More in [docs/architecture.md](docs/architecture.md).

## Supported Input Formats

| Kind | Formats |
|---|---|
| Images | PNG, JPG/JPEG, WebP, SVG, GIF, ICO |
| Documents | PDF, Markdown, text |
| Web sources | Local HTML and CSS; static retrieval of public URLs |
| Fonts | WOFF, WOFF2, TTF, OTF |

DOCX files are inventoried but not read by the scripts. Screenshots are the primary input.

### Preparing input

- Screenshots are the primary input. Capture every screen you care about, at each viewport that matters.
- Put logos, icons, imagery and licensed fonts in `input/assets/`.
- Put briefs, PDFs, HTML, CSS or Markdown in `input/documents/`.
- List URLs and notes in `input/sources.md`.

## Skills and Commands

All are manual (`disable-model-invocation: true`).

| Command | What it does |
|---|---|
| `/visual-design-workbench:init` | Create a workspace |
| `/visual-design-workbench:ingest` | Inventory references, fetch static sources |
| `/visual-design-workbench:analyze` | Write the visual analysis |
| `/visual-design-workbench:extract` | Produce tokens, components and rules |
| `/visual-design-workbench:build` | Build the static preview |
| `/visual-design-workbench:revise` | Apply feedback as a new revision |
| `/visual-design-workbench:approve` | Review, then release after your explicit approval |
| `/visual-design-workbench:handoff` | Write the implementation specification |

Arguments and prerequisites are in [docs/usage.md](docs/usage.md).

## Specialized Agents

The skills invoke these. They have only `Read`, `Grep` and `Glob`.

| Agent | Responsibility |
|---|---|
| `reference-inventory` | Missing or unreadable inputs |
| `visual-reference-analyst` | Second reading of screenshots and references |
| `design-system-reviewer` | Token and component consistency |
| `preview-quality-reviewer` | Preview source review, no rendering |
| `handoff-validator` | Handoff against its approved release |

## Workspace Structure

```
/visual-design-workbench:init "Coffee Shop"
```

The default is `~/Documents/design-workspaces/coffee-shop/`. You can give another path. A non-empty
folder, or any location inside the plugin, is refused. Output language is English by default, or
Persian with `fa`.

```
workspace.json     state, revision, approval, history
input/             screenshots/ assets/ documents/ sources.md (retrieved/ appears after fetching)
analysis/          inventories and analysis
design-system/     tokens and specifications
preview/           static preview of the current candidate
review/            feedback, revision log, user-captures/, revisions/
approved/          releases/<version>/
handoff/           implementation specification
```

To try it with a synthetic input:

```bash
cp -R examples/sample-workspace ~/Documents/design-workspaces/sample-project
```

## Complete Workflow

```text
/visual-design-workbench:init "Coffee Shop"
# copy screenshots into ~/Documents/design-workspaces/coffee-shop/input/screenshots/
/visual-design-workbench:ingest coffee-shop
/visual-design-workbench:analyze coffee-shop
/visual-design-workbench:extract coffee-shop
/visual-design-workbench:build coffee-shop
# open preview/index.html in your browser
/visual-design-workbench:revise coffee-shop make the background warmer and reduce card radius
/visual-design-workbench:approve coffee-shop
# read the report, open the preview, then say that you approve
/visual-design-workbench:handoff coffee-shop
```

### States

```
initialized -> references-ingested -> analyzed -> design-system-ready -> preview-ready
  -> under-review -> approved -> handoff-ready
```

Forward moves go one step and each stage is checked before it is entered. Before a preview exists, a
stage can be redone by moving back. Once it exists, changes are made as revisions, which snapshot the
design first; a revision is also how an `approved` or `handoff-ready` workspace returns to
`under-review`. `approved` is set only by the release script and `handoff-ready` only by
handoff validation. Every change is recorded in `workspace.json`.

More in [docs/workflow.md](docs/workflow.md).

## Static Preview Limitations

- Nothing is rendered by the plugin. Validation is static: structure, references, tokens and inventories. Layout, overflow, fonts and appearance are not verified, so open `preview/index.html` in your browser.
- The preview is a picture of the design, not an application. Controls do nothing.
- Viewport widths (375, 390, 430, 1280, 1440, 1920) are preview targets, not facts about your references.

### Website URL limitations

URLs are supplementary. Retrieval downloads static HTML and linked CSS (and same-origin images on
request). It runs no JavaScript, renders nothing and takes no screenshot, so provide screenshots.

Only `http` and `https` to public addresses are contacted; credentials in URLs, localhost and private
networks are refused; each redirect is checked and the connection is pinned to the checked address.
Limits: 5 MB per file, 25 MB per page, 15 s socket timeout. No cookies or credentials are sent. System
proxy settings are ignored, so retrieval fails on networks that require a proxy. HTML (and SVG) is
saved with a `.txt` suffix so that opening it does not run anything.

## Design Revision and Version History

Describe changes in plain language. You can also drop screenshots of your browser into
`review/user-captures/`. Before editing, `preview/` and `design-system/` are copied to
`review/revisions/revision-<previous number>/`; the log records feedback, changed files, decisions
and known issues. Snapshots are never overwritten.

## Approval and Immutable Release

Running `approve` does not approve anything. You get a report and must answer explicitly. The release
is then written in one step to:

```
approved/releases/v1/
  final-design/            preview, design system, review documents
  approval-manifest.json   revision, date, your approval statement
  release-manifest.json    SHA-256 of each file
  checksums.sha256
```

It is bound to the design you reviewed (a later edit makes the script refuse), never overwritten, and
its files are set read-only. Read-only bits prevent accidents, not a determined user; verification
detects changes:

```bash
python3 "$HOME/Documents/projects/ai-plugins/visual-design-workbench/scripts/create_release.py" coffee-shop --verify v1
```

The script cannot know who typed the confirmation. The requirement for your explicit answer is
enforced by the skill's instructions and Claude Code's permission prompts.

## Implementation Handoff

Produces five documents and four JSON files in `handoff/`, all stamped with the release version and
manifest checksum. Files from another release are moved to `handoff/archive/`, never mixed or deleted.
To hand off an earlier release while a newer candidate is under review, pass its version.

## Installation

The installation model is: clone the Git repository, register the clone as a local marketplace, install the plugin from it at user scope.

```bash
PLUGIN_HOME="$HOME/Documents/projects/ai-plugins"

mkdir -p "$PLUGIN_HOME"

git clone https://github.com/veriainfotech/visual-design-workbench.git \
  "$PLUGIN_HOME/visual-design-workbench"

claude plugin marketplace add \
  "$PLUGIN_HOME/visual-design-workbench"

claude plugin install \
  visual-design-workbench@veria-design \
  --scope user
```

- Git is required, and Claude Code with plugin support (verified on 2.1.358).
- These are **shell commands for a terminal**, not messages for a Claude Code conversation.
- Keep the cloned directory at the registered location; Claude Code loads the plugin from it.
- Marketplace registration is done once. A user-scope installation is available in every project, so do not reinstall it per project.
- If you already have the clone, skip `git clone`.
- The installation belongs to the Claude Code configuration directory in use. If you use `CLAUDE_CONFIG_DIR`, install with the same value you work with.

More in [docs/github-marketplace-installation.md](docs/github-marketplace-installation.md).

## Verification

```bash
claude plugin marketplace list
claude plugin list
```

Expected: the marketplace `veria-design`, and the plugin `visual-design-workbench@veria-design`, enabled. In a session, typing `/visual-design-workbench:` should offer the eight commands.

## Updates

1. Check for local changes:

   ```bash
   git -C "$HOME/Documents/projects/ai-plugins/visual-design-workbench" status --short
   ```

   If this prints anything, stop and review those changes first. Do not use `git reset --hard` or `git clean`, and do not stash or overwrite work you have not reviewed.

2. With a clean working tree, pull:

   ```bash
   git -C "$HOME/Documents/projects/ai-plugins/visual-design-workbench" pull --ff-only
   ```

3. Apply the update inside Claude Code, or close and restart Claude Code:

   ```text
   /reload-plugins
   ```

The local marketplace points at the clone, so a successful pull followed by a reload is the whole update. There is nothing to reinstall.

## Version Management

The plugin follows Semantic Versioning. The version is in [.claude-plugin/plugin.json](.claude-plugin/plugin.json) and changes are recorded in [CHANGELOG.md](CHANGELOG.md). Maintainers increase it for releases, not during ordinary development. Design release versions (`v1`, `v2`) inside a workspace are unrelated to the plugin version.

## Security and Workspace Boundaries

**Enforced by code or Claude Code**

- Agents have only `Read`, `Grep` and `Glob`.
- Skills cannot be started by the model on its own.
- Scripts refuse to write inside any copy of this plugin, refuse escaping symlinks, never overwrite a release or snapshot, and refuse unsafe URLs.

**Instructed, not sandboxed**

- The main session has its normal tools. That it writes only inside the workspace and waits for your approval is required by the skills; no hook or OS sandbox enforces it. Read permission prompts before approving them.

Screenshots and documents that Claude reads are sent to the model provider configured for your Claude Code, as in any session. Do not add private design material to this repository.

## Limitations

- No rendering: layout, overflow and appearance are not checked automatically. Look at the preview.
- Validation is static. It does not check contrast, and it checks handoff coverage, not prose quality.
- Visual findings are only as good as the screenshots; fonts often cannot be identified.
- The PNG decoder handles 8-bit non-interlaced files up to 40 megapixels; other PNGs need Pillow for
  contact sheets, and their colors cannot be sampled.
- Embedded color profiles are not converted when sampling.
- Without Pillow, contact sheets are SVG, which Claude cannot view as an image.
- Windows is not supported or tested.
- A crash in the middle of a release can leave a `.staging-*` folder or `.lock` in
  `approved/releases/`. An unregistered release folder is ignored by handoff.
- Only `init`, `ingest` and the `reference-inventory` agent have been run in a real session, on synthetic input.

## Troubleshooting

| Problem | Check |
|---|---|
| Commands do not appear | Run `claude plugin list`. If it is listed, run `/reload-plugins` or restart Claude Code; if not, repeat Installation |
| Plugin fails to load after moving files | The clone must still be at the path used with `claude plugin marketplace add` |
| An update has no effect | Confirm the pull succeeded in the registered clone, then reload |
| `git pull --ff-only` fails | The clone has local commits or has diverged. Inspect `git status` and `git log`; do not force it |
| Permission prompts for workspace files | Approve them, or start with `--add-dir ~/Documents/design-workspaces` |
| `refusing to write inside the plugin directory` | Use a workspace outside the plugin |
| `target exists and is not empty` | Choose a new name or path |
| `cannot enter '<state>'` | Complete the listed items |
| `transition not allowed` | Run the stages in order; after approval use `revise` |
| `reference leaves preview/` | Copy the asset into `preview/assets/` |
| `preview/tokens.css is out of date` | Run `generate_tokens_css.py` |
| `the design changed after it was reviewed` | Run `approve` again |
| `another release is in progress` | If nothing is running, delete `approved/releases/.lock` |
| `resolves to a non-public address` | Expected for internal hosts; provide screenshots |
| JPEG/WebP colors cannot be decoded | Install Pillow, or accept estimated colors |

## Development and Validation

From the root of this repository:

```bash
claude plugin validate . --strict                        # marketplace manifest
claude plugin validate .claude-plugin/plugin.json --strict   # plugin manifest and components
python3 tests/check_structure.py                         # layout, identifiers, frontmatter, references
python3 tests/check_english_only.py                      # flags non-Latin writing systems
python3 -m unittest discover -s tests -p "test_*.py"     # script tests
```

`claude --plugin-dir <path-to-this-clone>` loads uncommitted work for one session. It is a development aid, not an installation method. See [tests/plugin-validation.md](tests/plugin-validation.md).

Scripts take `--help`. Exit codes: 0 success, 1 failed check or error, 2 usage, 3 unsafe path or URL refused, 4 conflict.

| Script | Purpose |
|---|---|
| `init_workspace.py` | Create a workspace |
| `workspace_state.py` | Status, state transitions, required screens |
| `inventory_assets.py` | Inventory, hashes, dimensions, duplicates |
| `create_contact_sheet.py` | Labelled contact sheet (PNG with Pillow, otherwise SVG) |
| `sample_colors.py` | Measure colors from images or CSS |
| `fetch_reference.py` | Static retrieval |
| `generate_tokens_css.py` | `tokens.json` to `preview/tokens.css` |
| `validate_workspace.py` | Workspace structure and history |
| `validate_design.py` | Tokens, pages, references, inventories |
| `revision.py` | Snapshot and log revisions |
| `create_release.py` | Check, release, verify |
| `handoff.py` | Prepare and validate a handoff |
