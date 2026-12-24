# Plugin validation

Run from the repository root.

| # | Command | Expected |
|---|---|---|
| 1 | `claude plugin validate . --strict` | `Validation passed` (checks the marketplace manifest) |
| 2 | `claude plugin validate .claude-plugin/plugin.json --strict` | `Validation passed` (plugin manifest and components) |
| 3 | `python3 tests/check_structure.py` | `structure OK` |
| 4 | `python3 tests/check_english_only.py` | `0 item(s) flagged` |
| 5 | `python3 -m unittest discover -s tests -p "test_*.py"` | `OK`; the PNG contact sheet test is skipped without Pillow |
| 6 | `claude --plugin-dir . plugin details visual-design-workbench` | 8 skills and 5 agents |

## Local marketplace install, without touching your own configuration

```sh
CLAUDE_CONFIG_DIR="$(mktemp -d)" sh -c '
  claude plugin marketplace add "$PWD" &&
  claude plugin install visual-design-workbench@veria-design --scope user &&
  claude plugin list'
```

## Not covered by automated checks

The behavior of the skills and agents in a real session, the appearance of generated previews, Linux, and Pillow-based features.
