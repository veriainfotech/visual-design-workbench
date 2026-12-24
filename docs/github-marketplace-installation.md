# Installation from GitHub through a local marketplace

This repository is a single-plugin marketplace.

| | |
|---|---|
| Marketplace | `veria-design` |
| Plugin | `visual-design-workbench` |
| Repository | `https://github.com/veriainfotech/visual-design-workbench` |

The model is: clone the repository, register the clone as a local marketplace, install the plugin from it at user scope. It does not depend on any other Veria plugin.

## Install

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

## Verify

```bash
claude plugin marketplace list
claude plugin list
```

Expected: the marketplace `veria-design`, and the plugin `visual-design-workbench@veria-design`, enabled. In a session, typing `/visual-design-workbench:` should offer the eight commands.

## Update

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

Observed on Claude Code 2.1.358: `claude plugin list` reports the plugin as read from the clone, and a skill added to the clone appeared without reinstalling. A version increment is not required for changes to be picked up.

## Remove

```bash
claude plugin uninstall visual-design-workbench@veria-design
claude plugin marketplace remove veria-design
```

Your design workspaces are not affected.
