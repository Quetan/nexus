---
name: research-wiki
compatibility: mcpvault MCP, or an existing local vault with requester consent.
description: >
  Use when extracting context from Obsidian LLM Wiki for a research task. Called
  by nexus during Phase 2a vault research. Delegates actual wiki queries to
  vault-query. Requires: vault-query.
  Standalone use: when structured wiki findings are needed; use vault-query for direct answers. Do NOT use for MemPalace queries (use
  research-mempalace) or code exploration.
---

# research-wiki

## Vault access

Reuse `vault_access` (mode, absolute wiki root, consent); otherwise use MCP without pings.
On missing tools or connection failure, read the bundled [local fallback](references/vault-access.md)
once per agent context. Inherited `local` reuses its approved root; `skip` records
the reason and skips vault operations. Under nexus, the parent owns local consent.

## What it does

Extract project context from Obsidian LLM Wiki by delegating to `vault-query`.
Returns wikilink-cited findings for the research task.

## Input

- **Task scope**: `entities[]` — process the full list in **one** invocation
  (never one Task/dispatch per entity)
- **External-source gate**: `allow_external` false unless requester authorizes
- **Invocation**: medium/full → one `nexus-wiki` agent with its runtime's
  configured research model; use a generic agent only under the nexus fallback
  rules;
  light → parent runs this skill inline
- **mcp-mode**: default `repo-bound` (`wiki/` MCP prefix)
- **vault_access**: optional shared backend/root/consent context from the parent;
  forward unchanged to vault-query, then return access changes to the parent

## Process

1. Call `vault-query` **once** (batch) for the full question list, forwarding
   `vault_access`. Let it discover and read the relevant notes. An
   approval-pending parent handoff may resume the same batch.
2. Pass the batch result through without rewriting claims. Use the evidenced claim date or an empty string when unknown.

## Output — structured contract (JSON)

```json
{
  "status": "success",
  "findings": [
    {"fact": "<plan-relevant fact>", "source": "wiki:<vault-relative-path>", "date": ""}
  ],
  "gaps": ["<topic>", "<topic2>"]
}
```

- `status`: success = completed MCP or local coverage; partial = constrained
  coverage; failed = wholly unavailable/skipped access, with reason in `gaps`.
  Empty results are `success` with topic gaps. Record local use and known
  freshness limitations in `gaps`. Return approval needs/access changes there
  for the parent to retain; keep the JSON shape unchanged.
- Hard cap: **10 findings**. Only facts that affect the implementation plan
  (schema, endpoints, configs, decisions).
- No prose, no narration. A "not found" entry only if it blocks a plan step.

## Constraints

- Vault-only by default. Use web, codegraph, or other external evidence only when
  `allow_external: true` was explicitly authorized by the requester.
- Keep the same per-entity depth as single-entity mode.
- For a within-wiki conflict, return both dated claims in `findings[]` and add a
  gap that requester resolution is required. Never select a newer winner.
- If topic has no record, note it internally as a gap.

## Gotchas

- Never one Task per entity — one track invocation batches the full scope
- vault-query is vault-only unless `allow_external: true`
