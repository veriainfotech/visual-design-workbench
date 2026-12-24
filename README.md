# visual-design-workbench

A Claude Code plugin that turns your project description and visual references into an approved, documented UI
design. It analyzes screenshots, extracts a design system, builds static HTML/CSS previews, tracks revisions, freezes
approved releases and writes an implementation handoff. It works locally, without a browser or browser automation.

It **designs only**. It never edits application code, API contracts, databases, authentication or production services,
and it builds no working features. Its output ends at the handoff package.

| | |
|---|---|
| Display name | Visual Design Workbench |
| Plugin | `visual-design-workbench` |
| Marketplace | `veria-design` |
| Author | veria |
| Repository | `https://github.com/veriainfotech/visual-design-workbench` |

## Contents

1. [Requirements and installation](#requirements-and-installation)
2. [Quick start](#quick-start)
3. [Where you put your information](#where-you-put-your-information)
4. [Input formats](#input-formats)
5. [The project brief](#the-project-brief)
6. [Designing step by step](#designing-step-by-step)
7. [Commands and options](#commands-and-options)
8. [What you get](#what-you-get)
9. [Security and limitations](#security-and-limitations)
10. [Troubleshooting](#troubleshooting)
11. [Development](#development)

## Requirements and installation

- Claude Code with plugin support (verified on 2.1.358), Git, and Python 3.9 or newer as `python3`.
- macOS. Linux is untested; Windows is not supported.
- Optional: [Pillow](https://pypi.org/project/pillow/) (`python3 -m pip install pillow`) for PNG contact sheets and
  color sampling from JPEG and WebP.

The commands in this section go in a **terminal**, not in a Claude Code conversation.

### Install

```bash
PLUGIN_HOME="$HOME/Documents/projects/ai-plugins"
mkdir -p "$PLUGIN_HOME"

git clone https://github.com/veriainfotech/visual-design-workbench.git \
  "$PLUGIN_HOME/visual-design-workbench"

claude plugin marketplace add "$PLUGIN_HOME/visual-design-workbench"
claude plugin install visual-design-workbench@veria-design --scope user
```

If you already have the folder, skip `git clone`. Keep it where you registered it, because Claude Code loads the
plugin from there. A user-scope installation works in every project. If you use `CLAUDE_CONFIG_DIR`, install with the
same value you work with. More in [docs/github-marketplace-installation.md](docs/github-marketplace-installation.md).

To try it for one session without installing:

```bash
claude --plugin-dir "$HOME/Documents/projects/ai-plugins/visual-design-workbench"
```

### Verify

```bash
claude plugin marketplace list
claude plugin list
```

You should see the marketplace `veria-design` and the enabled plugin `visual-design-workbench@veria-design`. In a
session, typing `/visual-design-workbench:` offers eight commands.

### Update

```bash
git -C "$HOME/Documents/projects/ai-plugins/visual-design-workbench" status --short
git -C "$HOME/Documents/projects/ai-plugins/visual-design-workbench" pull --ff-only
```

If the first command prints anything, review those changes before pulling. Then run `/reload-plugins` in Claude Code,
or restart it. There is nothing to reinstall.

### Uninstall

```bash
claude plugin uninstall visual-design-workbench@veria-design
claude plugin marketplace remove veria-design
```

Your design workspaces are not touched.

## Quick start

1. In Claude Code, create a workspace:

   ```text
   /visual-design-workbench:init "Coffee Shop"
   ```

2. Fill in `~/Documents/design-workspaces/coffee-shop/input/project-brief.md`.
3. Copy screenshots of designs you like into `input/screenshots/`, and logos or fonts into `input/assets/`.
4. Run the stages in order, reading each report before the next:

   ```text
   /visual-design-workbench:ingest coffee-shop
   /visual-design-workbench:analyze coffee-shop
   /visual-design-workbench:extract coffee-shop
   /visual-design-workbench:build coffee-shop
   ```

5. Open `preview/index.html` in your browser.
6. Ask for changes, then approve and hand off:

   ```text
   /visual-design-workbench:revise coffee-shop make the background warmer and reduce card radius
   /visual-design-workbench:approve coffee-shop
   /visual-design-workbench:handoff coffee-shop
   ```

Claude Code asks for permission to write outside the folder you started it in. To reduce prompts, start it with
`claude --add-dir ~/Documents/design-workspaces`.

## Where you put your information

Each project has its own workspace, by default `~/Documents/design-workspaces/<project-slug>/`.

```text
coffee-shop/
  input/                 <- everything YOU provide
    project-brief.md       the project, screens, abilities, design plan
    sources.md             reference URLs and short notes
    screenshots/           designs to learn from (most important)
    assets/                your logo, icons, images, fonts
    documents/             extra briefs, brand guides, PDF, Markdown, HTML, CSS
    retrieved/             created by the plugin when it downloads a URL
  analysis/              what the plugin found
  design-system/         tokens, components, rules
  preview/               the design you open in a browser
  review/                feedback, revision log, reports
    user-captures/         <- YOUR screenshots of the preview, as feedback
    revisions/             earlier versions
  approved/              frozen releases
  handoff/               specification for developers
  workspace.json         state and history; do not edit
```

You only write in `input/` and `review/user-captures/`. The plugin does not modify your original files.

## Input formats

| Kind | Formats | Folder |
|---|---|---|
| Screenshots | PNG, JPG/JPEG, WebP | `input/screenshots/` |
| Assets | SVG, PNG, JPG/JPEG, WebP, GIF, ICO, WOFF, WOFF2, TTF, OTF | `input/assets/` |
| Documents | PDF, Markdown, text, HTML, CSS | `input/documents/` |
| URLs | Public `http` or `https` | `input/sources.md` |

- DOCX files are listed but not read. Export them to PDF or Markdown.
- Give files descriptive names, such as `home-mobile.png` or `login-desktop.png`, so you can refer to them in the brief.
- Capture every screen you care about, at each viewport width that matters.
- At least one reference file is needed for `ingest` to move on: a screenshot, asset, document or retrieved page. The
  brief and `sources.md` do not count.
- Without screenshots you can still design from documents, but visual findings are very limited and more of the design
  is marked as assumed.

`sources.md` takes one URL per list item:

```markdown
## URLs (optional)

- https://example.com/pricing

## Notes

Use the spacing from this site, not its colors.
```

URL retrieval downloads static HTML and linked CSS (and same-origin images on request). It runs no JavaScript and takes
no screenshot, so add screenshots too.

## The project brief

`init` creates `input/project-brief.md`. It is where you describe the whole project: what it is, every section, and what
each part can do. Write in plain language, in as much detail as you like.

| Section | What to write |
|---|---|
| 1. Project | What it is, platform, viewport widths, languages, LTR or RTL |
| 2. Audience and roles | Who uses it and what differs per role |
| 3. Look and feel | Style, brand colors and fonts, likes and dislikes |
| 4. Shared parts | Header, navigation, buttons, cards, forms |
| 5. Screens | One block per screen: purpose, sections, abilities, data, states, navigation, references |
| 6. Design plan | The steps, in order, with their status |
| 7. Out of scope | What not to design, and constraints |

Example:

```markdown
## 1. Project

- What it is: a mobile app to order coffee ahead and pick it up
- Platform: mobile app
- Viewport widths that matter: 390
- Languages and text direction: English, LTR

## 3. Look and feel

- Style in a few words: warm, calm, rounded
- Brand colors and fonts: #6B4226 and #F5EDE3; logo in assets/logo.svg
- Likes: screenshots/menu-reference.png, the large product photos
- Dislikes: dark backgrounds

## 4. Shared parts

- Bottom navigation: Home, Menu, Orders, Profile
- Primary button, product card

## 5. Screens

### Screen: splash

- Purpose: first screen while the app opens
- Sections, top to bottom: logo, app name, short tagline
- Opens from / leads to: leads to home

### Screen: home

- Purpose: reorder quickly and see offers
- Sections, top to bottom: greeting, last order, offer banner, popular drinks, bottom navigation
- What the user can do here (abilities): reorder in one tap, open a drink, open an offer
- Data shown: "Flat white, 2 days ago, 4.50"
- States to show: signed out, no previous order
- Opens from / leads to: from splash, leads to product
- References (file names): home-reference.png

## 6. Design plan

| Step | Screen ids | Notes | Status |
|---|---|---|---|
| 1 | app-shell | General template: colors, type, components, shared parts | todo |
| 2 | home | Main page | todo |
| 3 | splash | | todo |
| 4 | menu, product | | todo |
```

Abilities are drawn as visible controls and states. They do not work in the preview, because nothing is implemented.

The plugin treats the brief as your description of the design. It is never treated as approval.

## Designing step by step

You do not have to design the whole app at once. Put the order in the **Design plan**; each step adds to the same
design, so later screens reuse the colors, components and shared parts you already accepted.

**Step 1: the general template.** After `ingest` and `analyze`:

```text
/visual-design-workbench:extract coffee-shop
/visual-design-workbench:build coffee-shop step 1 only: the general template
```

The preview needs at least one screen, so give step 1 one, such as `app-shell`: an empty page showing the header,
navigation and typical content blocks. Open `preview/index.html` and adjust until the style is right:

```text
/visual-design-workbench:revise coffee-shop larger titles and softer card shadows
```

**Step 2 and later: one step at a time.** `build` runs once. After that, every new screen is added with `revise`, which
first saves a snapshot of the current design:

```text
/visual-design-workbench:revise coffee-shop start step 2: design the home page from the brief
/visual-design-workbench:revise coffee-shop home: move the offer banner above the last order
/visual-design-workbench:revise coffee-shop start step 3: design the splash screen
/visual-design-workbench:revise coffee-shop start step 4: design the menu and product screens
```

After each step, set its Status in the brief to `done`. You can edit the brief between steps to add detail; the next
command reads it again.

**Optional checkpoints.** Run `approve` after any step to freeze what you have as `v1`, `v2` and so on. The next
`revise` continues from there, and earlier releases stay unchanged. Run `handoff` for whichever release developers
should build.

**Changing something shared** (a color, a button, the navigation) affects every screen that uses it. Say so when you
want only one screen changed, for example "only on home".

## Commands and options

All commands are typed in Claude Code and run only when you type them. `[workspace]` is a folder path or the project
slug under `~/Documents/design-workspaces/`. If you leave it out and there are several, Claude asks.

| Command | Options | Needs | Produces |
|---|---|---|---|
| `init` | `"<name>" [path] [en\|fa]` | A new or empty folder | Workspace and project brief |
| `ingest` | `[workspace] [URL ...]` | Reference files or URLs | Inventory, gaps, contact sheet |
| `analyze` | `[workspace]` | Ingested references | Seven analysis documents |
| `extract` | `[workspace]` | Analysis | Tokens, components, rules |
| `build` | `[workspace] [screens to include]` | Design system | First preview |
| `revise` | `[workspace] <feedback>` | A preview | Snapshot, changes, log entry |
| `approve` | `[workspace]` | A preview that passes checks | Report; a release only after your yes |
| `handoff` | `[workspace] [vN]` | An approved release | Implementation specification |

Each is written as `/visual-design-workbench:<command>`.

- **Language:** `en` (default) or `fa` for Persian documents, chosen at `init`. File names, ids and token names stay
  English.
- **Custom location:** `init "Coffee Shop" ~/Designs/coffee fa`. Later commands then need the path.
- **Alternatives:** ask `revise` to "compare two alternatives for home"; remove the rejected one before approving.
- **Going back:** ask `revise` to restore an earlier revision from `review/revisions/`.

More in [docs/usage.md](docs/usage.md).

### States

```text
initialized -> references-ingested -> analyzed -> design-system-ready -> preview-ready
  -> under-review -> approved -> handoff-ready
```

Each stage is checked before it is entered. Before a preview exists you can redo an earlier stage. After that, changes
are revisions. `approved` is set only by the release script and `handoff-ready` only by handoff validation. More in
[docs/workflow.md](docs/workflow.md).

### Specialist agents

The skills call these for a second opinion. They have only `Read`, `Grep` and `Glob`.

| Agent | Checks |
|---|---|
| `reference-inventory` | Missing or unreadable inputs |
| `visual-reference-analyst` | A second reading of screenshots |
| `design-system-reviewer` | Token and component consistency |
| `preview-quality-reviewer` | Preview source, without rendering |
| `handoff-validator` | Handoff against its approved release |

## What you get

**Analysis.** Each finding is classed as Observed, Measured, Estimated, Assumed or Unknown, so you can see what is
evidence and what is a guess.

**Preview.** `preview/index.html` opens straight from disk and links to the design system, component library and screen
gallery.

**Revisions.** Before every change, `preview/` and `design-system/` are copied to `review/revisions/`. The log records
your feedback, changed files, decisions and known issues. You can put browser screenshots in `review/user-captures/`
to show what looks wrong.

**Approval.** Running `approve` does not approve anything. You get a report and must answer clearly. The release is
written to `approved/releases/v1/` with SHA-256 checksums, is never overwritten, and its files are read-only. That
prevents accidents, not a determined user; verification detects changes:

```bash
python3 "$HOME/Documents/projects/ai-plugins/visual-design-workbench/scripts/create_release.py" coffee-shop --verify v1
```

**Handoff.** Five documents (implementation spec, screens, components, assets, acceptance criteria) and four JSON files
in `handoff/`, stamped with the release version and checksum. Files from another release move to `handoff/archive/`.

## Security and limitations

**Enforced by code or Claude Code**

- Agents have only `Read`, `Grep` and `Glob`.
- Skills cannot be started by the model on its own.
- Scripts refuse to write inside the plugin, refuse escaping symlinks, never overwrite a release or snapshot, and
  refuse unsafe URLs.

**Instructed, not sandboxed**

- The main session has its normal tools. Writing only inside the workspace and waiting for your approval are required by
  the skills; no hook or OS sandbox enforces them. Read permission prompts before approving them.
- The release script cannot know who typed the confirmation.
- Designing one step at a time is also an instruction to the model. Name the step in your command if it matters.

Screenshots and documents that Claude reads are sent to the model provider configured for your Claude Code. Do not add
private design material to this repository.

**Limitations**

- Nothing is rendered. Checks cover structure, references, tokens and inventories, not layout, overflow, fonts or
  appearance. Open the preview yourself.
- The preview is a picture of the design, not an application.
- Viewport widths (375, 390, 430, 1280, 1440, 1920) are preview targets, not facts about your references.
- Visual findings are only as good as the screenshots; fonts often cannot be identified.
- Contrast is calculated during `extract` but not by the validation scripts.
- The PNG decoder handles 8-bit non-interlaced files up to 40 megapixels. Without Pillow, other PNGs cannot be sampled
  and contact sheets are SVG.
- URL retrieval reaches public addresses only, with limits of 5 MB per file, 25 MB per page and a 15 s timeout. It
  sends no cookies and ignores system proxy settings.
- A crash during a release can leave a `.staging-*` folder or `.lock` in `approved/releases/`.
- Only `init`, `ingest` and the `reference-inventory` agent have been run in a real session, on synthetic input. The
  step-by-step flow has not been run in a real session yet.

## Troubleshooting

| Problem | What to do |
|---|---|
| Commands do not appear | `claude plugin list`; if listed, `/reload-plugins` or restart; if not, install again |
| Plugin fails after moving the folder | Put it back at the registered path, or register the new one |
| No `project-brief.md` in an older workspace | Copy `templates/workspace/project-brief.md` into its `input/` |
| `target exists and is not empty` | Choose a new name or path |
| `refusing to write inside the plugin directory` | Use a workspace outside the plugin |
| `no reference material found in input/` | Add a screenshot, asset or document, then run `ingest` again |
| `cannot enter '<state>'` | Complete the listed items |
| `transition not allowed` | Run the stages in order; after approval use `revise` |
| `required screen is missing` | Add the screen with `revise`, or ask to drop it from the required list |
| `reference leaves preview/` | Copy the asset into `preview/assets/` |
| `preview/tokens.css is out of date` | Run `generate_tokens_css.py` |
| `the design changed after it was reviewed` | Run `approve` again |
| `another release is in progress` | If nothing is running, delete `approved/releases/.lock` |
| `resolves to a non-public address` | Expected for internal hosts; provide screenshots |
| JPEG/WebP colors cannot be decoded | Install Pillow, or accept estimated colors |

## Development

```text
.claude-plugin/   plugin and marketplace manifests
skills/           init, ingest, analyze, extract, build, revise, approve, handoff
agents/           read-only subagents
scripts/          Python tools (state, inventory, validation, releases)
references/       methodology and guidelines the skills load
templates/        workspace, documentation, design-system, preview, handoff
tests/            unit tests, fixtures, structure and English-only checks
docs/             architecture, usage, workflow, installation
examples/         synthetic sample workspace
```

From the repository root:

```bash
claude plugin validate . --strict                            # marketplace manifest
claude plugin validate .claude-plugin/plugin.json --strict   # plugin manifest and components
python3 tests/check_structure.py                             # layout, frontmatter, references
python3 tests/check_english_only.py                          # flags non-Latin writing systems
python3 -m unittest discover -s tests -p "test_*.py"         # script tests
```

Scripts take `--help`. Exit codes: 0 success, 1 failed check or error, 2 usage, 3 unsafe path or URL refused, 4
conflict. See [docs/architecture.md](docs/architecture.md) and [tests/plugin-validation.md](tests/plugin-validation.md).

The plugin follows Semantic Versioning in [.claude-plugin/plugin.json](.claude-plugin/plugin.json), with changes in
[CHANGELOG.md](CHANGELOG.md). Design release versions (`v1`, `v2`) in a workspace are unrelated to the plugin version.
