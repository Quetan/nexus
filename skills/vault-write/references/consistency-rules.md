# Consistency Rules

## Date Format

⚠️ **Note:** Decision/Task pages use **two formats**:
- Frontmatter `date` field: `YYYY-MM-DD` (example: `"2026-07-12"`)
- Filename suffix: `DD-MM-YYYY` (example: `db-schema-12-07-2026.md`)

This is intentional — Entity/Concept/Topic don't use date in filename at all.

| Page type | Format | Example |
|-----------|--------|---------|
| Wiki pages (frontmatter) | `YYYY-MM-DD` | `2026-07-12` |

## File Naming

| Page type | Pattern | Example |
|-----------|---------|---------|
| Entity | `<entity-name>.md` | `FavoriteDir.md` |
| Concept | `<concept-name>.md` | `ServiceMesh.md` |
| Decision | `<slug-DD-MM-YYYY>.md` | `db-schema-v2-12-07-2026.md` |
| Topic | `library/<Topic>/00_Index.md` for new library Topics | `library/Payments/00_Index.md` |
| Task | `<slug-DD-MM-YYYY>.md` | `server-audit-04-07-2026.md` |
| Index | `00_Index.md` | `00_Index.md` |
| Log | `log.md` | `log.md` |

## Frontmatter

### Entity
```yaml
---
title: "<name>"
date: "YYYY-MM-DD"
updated: "YYYY-MM-DD"
aliases: []             # known alternate names only
project: <project-slug>
type: entity
entity_type: service | person | tool | team | library
status: active
lifecycle: living
tags: [entity, project/<slug>]
related: []
---
```

### Concept
```yaml
---
title: "<name>"
date: "YYYY-MM-DD"
updated: "YYYY-MM-DD"
aliases: []
project: <project-slug>
type: concept
parent: "[[library/Payments/00_Index]]"
status: active
lifecycle: frozen   # default for dated concepts
tags: [concept, project/<slug>]
related: []
---
```

### Decision
```yaml
---
title: "<decision title>"
date: "YYYY-MM-DD"
updated: "YYYY-MM-DD"
aliases: []
project: <project-slug>
type: decision
status: active
lifecycle: frozen   # always for decisions
tags: [decision, project/<slug>]
related: []
---
```

### Topic
```yaml
---
title: "<topic name>"
updated: "YYYY-MM-DD"
aliases: []
project: <project-slug>
type: topic
status: active
lifecycle: living   # always for topics
tags: [topic, project/<slug>]
---
```

Note: Topic frontmatter has **no `date` field** (convention 0.1).

### Task
```yaml
---
title: "<task title>"
date: "YYYY-MM-DD"
updated: "YYYY-MM-DD"
aliases: []
project: <project-slug>
type: task
status: active
lifecycle: living
tags: [task, project/<slug>]
related: []
---
```

There is no `type: source` template. Curate external material into typed pages.

## General Rules
- `updated`: quoted date of meaningful change, distinct from claim date.
- `aliases`: list of known alternate names when useful.
- `title`: always quoted, required
- `date`: always quoted, format per page type
- `project`: lowercase-dashes slug, required
- `type`: entity/concept/decision/task/index/topic
- `lifecycle`: frozen|living — defaults per convention 0.2
- A Concept needs a resolvable parent Topic. Ask when ambiguous.
  Preserve existing standalone Topic files and links.

## Path Mapping

Dual-root details: [mcpvault.md](mcpvault.md). Summary:
- Wikilinks / drafts: `projects/<s>/...` (no `wiki/` prefix)
- MCP wiki paths: `wiki/projects/<s>/...`
- `library/<topic>` → `library/<Topic>/`

**Wikilink examples:**
- ✓ `[[projects/surgut/Entities/cc-api-sng]]`
- ✓ `[[library/MLOps/Concepts/prometheus-setup]]`
- ✗ `[[wiki/projects/...]]` in content
- ✗ MCP `projects/...` without `wiki/` (repo-root misplace)
