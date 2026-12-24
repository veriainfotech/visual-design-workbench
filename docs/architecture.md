# Plugin architecture

The layout and distribution model follow the Veria `source-code-security-audit` plugin.

## Directory structure

```text
.claude-plugin/          plugin.json and marketplace.json, nothing else
agents/                  read-only subagents
skills/                  one SKILL.md per command
scripts/                 Python 3.9+ tools, standard library only
references/              rules and methodology, loaded on demand
templates/               output skeletons
tests/                   unit tests, fixtures, structure and English-only checks
docs/                    architecture, usage, workflow, installation
examples/                synthetic sample workspace (input only)
```

Unlike the audit plugin, this one has `scripts/`: state changes, checksums and releases must be deterministic, so they are code rather than instructions.

## Skills

Skills hold orchestration only. All set `disable-model-invocation: true`.

| Skill | Responsibility |
|---|---|
| `init` | Create a workspace |
| `ingest` | Collect and inventory references |
| `analyze` | Evidence-classified visual analysis |
| `extract` | Design tokens, components and rules |
| `build` | Static preview |
| `revise` | Apply feedback with a snapshot and log |
| `approve` | Review, ask for approval, release |
| `handoff` | Implementation specification from one release |

## Agents

Each has exactly `tools: Read, Grep, Glob` and `omitClaudeMd: true`. They report; the skills write.

| Agent | Responsibility | Used by |
|---|---|---|
| `reference-inventory` | Missing or unreadable inputs | `ingest` |
| `visual-reference-analyst` | Second reading of the references | `analyze` |
| `design-system-reviewer` | Token and component consistency | `extract`, `approve` |
| `preview-quality-reviewer` | Preview source against specification and feedback | `build`, `revise`, `approve` |
| `handoff-validator` | Handoff against its release | `handoff` |

## Reference documents

| File under `references/` | Single source for |
|---|---|
| `methodology/ground-rules.md` | Rules shared by the skills, including use of agents |
| `methodology/design-analysis-methodology.md` | Evidence classes and analysis order |
| `design-system/design-system-guidelines.md` | Token naming and schema |
| `visual-quality/visual-quality-criteria.md` | Quality and accessibility criteria |
| `preview/static-preview-guidelines.md` | Preview constraints |
| `handoff/implementation-handoff-guidelines.md` | Handoff content rules |

Do not restate a rule in a second file; point to its source.

## Workspace separation

User data lives in workspaces, by default `~/Documents/design-workspaces/<project-slug>/`, never in the plugin. Scripts refuse to write into the running plugin or into any other directory whose `.claude-plugin/plugin.json` names this plugin, which covers both the registered clone and a cached copy. They also refuse workspace directories that are symlinks leading outside.

## Approval and release model

`create_release.py --check` returns a fingerprint of the candidate. After explicit approval, the release is staged, hashed, renamed into `approved/releases/<version>/` and only then recorded in `workspace.json`. It is read-only, never overwritten, and verified against its recorded manifest checksum.

## Handoff

`handoff.py` derives the JSON deliverables from a verified release, stamps every document with version and manifest checksum, archives files of another release, and validates coverage.

## Local marketplace loading

The repository root is both the marketplace and its only plugin (`"source": "./"`). Skills and agents reach plugin files through `${CLAUDE_PLUGIN_ROOT}`; no installation path is hardcoded. Each skill's `allowed-tools` grants reads of `references/` and `templates/`, including for the agents it starts.
