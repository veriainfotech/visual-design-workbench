# Workflow

```text
Reference input
  -> Ingestion                  ingest
  -> Visual analysis            analyze
  -> Design system extraction   extract
  -> Static preview             build
  -> User revision              revise (repeat as needed)
  -> Design approval            approve
  -> Implementation handoff     handoff
```

| Step | You provide or decide | You get |
|---|---|---|
| Input | Screenshots, assets, documents, optional URLs | - |
| Ingestion | - | Inventory and gaps |
| Analysis | Answers to open questions | Classified findings |
| Extraction | - | Tokens, components, rules |
| Preview | Which screens | HTML files to open in your browser |
| Revision | Feedback | New revision, previous one preserved |
| Approval | An explicit yes | Immutable release |
| Handoff | Which release, if not the current one | Implementation specification |

## State transitions

```text
initialized -> references-ingested -> analyzed -> design-system-ready -> preview-ready
  -> under-review -> approved -> handoff-ready
```

| From | Allowed to |
|---|---|
| `initialized` | `references-ingested` |
| `references-ingested` | `analyzed` |
| `analyzed` | `design-system-ready`, `references-ingested` |
| `design-system-ready` | `preview-ready`, `references-ingested`, `analyzed` |
| `preview-ready` | `under-review` |
| `under-review` | `approved` (release script only) |
| `approved` | `handoff-ready` (handoff validation only), `under-review` (revision) |
| `handoff-ready` | `under-review` (revision) |

Staying in the same state is allowed. Once a preview exists there is no going back to an earlier stage; changes are revisions, which snapshot the design first. Every change is recorded in `workspace.json`, and each stage is checked before it is entered.
