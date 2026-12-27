---
name: vault-index
compatibility: mcpvault MCP, or an existing local vault with requester consent.
description: >
  Use when updating vault index.md, log.md, or projects/{project}/00_Index.md after
  vault-write operations. Called after verified page writes. Standalone use:
  only with an explicitly approved change package. Wikilinks omit `wiki/`
  prefix; MCP paths use `wiki/log.md`, `wiki/index.md`,
  `wiki/projects/{project}/00_Index.md`.
---

# vault-index

## Vault access

Reuse `vault_access` (mode, absolute wiki root, consent); otherwise use MCP without pings.
On missing tools or connection failure, read the bundled [local fallback](references/vault-access.md)
once per agent context. Inherited `local` reuses its approved root; `skip` records
the reason and skips vault operations. Under nexus, the parent owns local consent.

## Process

1. Require explicit `save` for the displayed package, including each index and
   log target, its base, operation and content. Query, lint, `edit` and
   `skip` never authorize writes. Standalone use requires its own approved
   package. Access consent alone grants no write permission.
2. Index only verified pages. Resolve each wiki-semantic path to its owning
   `projects/<project>/00_Index.md` or `library/<Topic>/00_Index.md`.
   Check full targets for duplicates and preserve unrelated sections. Propose
   links in the matching type section such as Tasks or Задачи, with archived
   pages in a separate archive section. Never link an index to itself. A project
   index belongs in home `index.md` and a Topic index in
   `library/00_Index.md`. Check the parent link even when the Topic index
   already exists. Create an index, move an entry or change parent navigation
   only when the exact change is in the approved package.
3. Use one writer for shared indexes and `log.md`. Re-read each target through
   the inherited backend immediately before its change and compare the exact
   approved base, including absence for creation. Stop on a mismatch or merge
   conflict markers and request a revised draft. Apply only the approved exact
   delta or final content. Use a unique exact patch for existing text. Never
   replace the whole note after a patch miss.
4. Before appending to `log.md`, check for the original event by timestamp,
   command, description and sorted page paths. Append only a missing approved
   event. Keep the same tuple on retry. Use repo-bound `wiki/` paths or
   confirmed wiki-bound paths as appropriate. Local writes require the
   inherited approved absolute wiki root.
5. Read each changed index and log back through the same backend and compare
   with the approved result. Return verified paths and failed or unverified
   updates. On timeout follow [write recovery](references/vault-access.md#write-recovery)
   before any retry. Stop affected writes and report partial if uncertain.

### Profile index entry

```markdown
- [[projects/<p>/Tasks/<slug>|TICKET — Task title]] — Outcome or subject in one line
```

Use a full wiki-semantic target without `wiki/`, `.md`, or `../`.
Include the ticket ID if present, and a short description supported by
the note. Keep separate links to different notes about the same ticket.
Archived pages, when indexed, go in a separate archive section.

### Log entry

Append one heading per event and include only wiki page links:

```markdown
## [YYYY-MM-DD] HH:MM — <command> — <description>
  - [[full/wiki/semantic/path|Display Name]]
```

Use the original approved time of the event, and avoid adding a duplicate entry
on retry.

## Input

Approved write package with exact targets, bases, operations and content,
original event tuple, verified created or updated wiki-semantic page paths and
titles, and inherited `vault_access`. Keep existing legacy source material intact. Reject new index
entries containing external staging links, `Raw Sources`, or ingest-status
markers.
