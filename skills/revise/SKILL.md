---
name: revise
description: "Apply natural-language design feedback: snapshot the current design, update tokens, components and screens, revalidate and log the revision. Repeatable; never alters approved releases."
argument-hint: "[workspace] <feedback>"
allowed-tools:
  - Read(/${CLAUDE_PLUGIN_ROOT}/references/**)
  - Read(/${CLAUDE_PLUGIN_ROOT}/templates/**)
disable-model-invocation: true
---

# Visual Design Workbench: revise

Arguments: `$ARGUMENTS`

Read `${CLAUDE_PLUGIN_ROOT}/references/methodology/ground-rules.md` before doing anything else. It is binding. If it cannot be read, stop and say so.

Precondition: a preview exists (`preview-ready`, `under-review`, `approved` or `handoff-ready`).

## Steps

1. Get the feedback from the arguments or ask for it. Also view any new image in `review/user-captures/` with Read; these show the user's actual rendering and are the best visual evidence available.
2. Restate what you understood. Identify the affected tokens, components and screens and whether each change is global (token or component) or local (one screen). Ask only if two readings would give materially different designs.
3. **Before editing anything**: `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/revision.py" start W --feedback "<user feedback, verbatim>"`
   This saves `preview/` and `design-system/` to `review/revisions/revision-<n>/`, opens a new revision and returns the workspace to `under-review`. After an approval this starts a new candidate; `approved/releases/` stays untouched.
4. If the feedback starts the next design step, read its screens in `input/project-brief.md`, add them to `preview/screens/` and `manifest.json`, and record them with `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/workspace_state.py" require-screens W <all screen ids so far>`.
5. Make the changes. Preserve everything the feedback does not concern. Update `tokens.json`, `design-tokens.md`, component specifications and rules first, then regenerate CSS variables: `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/generate_tokens_css.py" W`, then update affected pages and `manifest.json`.
   For "compare two alternatives", add `screens/<id>-alt.html` as its own manifest screen; remove the rejected one in a later revision, before approval.
6. Validate: `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/validate_design.py" W --report`; fix all errors.
7. For changes that touch tokens, components or several screens, have the `visual-design-workbench:preview-quality-reviewer` agent check the result against the feedback; fix what you confirm and revalidate.
8. Log it, one decision per material change with its reason:
   `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/revision.py" finish W --decision "<change — reason>" [--decision ...] [--issue "<known issue>"]`
9. Never edit or delete earlier snapshots. To return to an earlier look, start a revision and copy files back from the snapshot.

## Report

Revision number, what changed and why, what you did not change or could not do, known issues, and the absolute path to `preview/index.html`.
