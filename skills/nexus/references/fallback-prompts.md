# Research fallback

## Compact prompts (generic agent fallback only)

### A — MemPalace

```
MemPalace research track. Batch the full scope in this one run. No code.

wing: {project}; question: {research question}; entities: [...]; repos: [...]; rooms: [...]

Choose the smallest fitting read: search short queries in the relevant room (limit=3
for an entity, 5 for a topic/ticket) for source text and decisions; KG (max 10
relations) for known relationships; diary
(last_n=3) only for recent continuity by a known agent. Do not call search and KG for
every entity. Search first; retry with candidate_strategy="union" for missed exact IDs,
filenames, or ticket numbers. If results are noisy, set max_distance explicitly; no
universal threshold is established. Verify manifest content before using it. Use the
confirmed source date only, and an empty date when unknown. For multiple known drawer
IDs, use mempalace_get_drawers when available. Make one extra targeted read only to
close a plan-relevant gap; if an optional parameter fails, retry default search once.

Return ONLY JSON:
{"status":"success","findings":[{"fact":"...","source":"drawer:<id>","date":""}],"gaps":["..."]}
MAX 10 plan-relevant findings. Empty=success+gaps. MCP down=failed.
```

### B — Wiki

```
Wiki research via vault-query (batch once). No code. Vault-only unless allow_external=true.
mcp-mode: repo-bound (wiki/ MCP prefix).

project: {project}; entities: [...]; topics: [...]; ticket_ids: [...]; allow_external: {true|false}
vault_access: {mode, local_root, local_consent} (forward to vault-query)

Run vault-query once for the full question list. It owns note discovery and reads.

Return ONLY JSON:
{"status":"success","findings":[{"fact":"...","source":"wiki:<path>","date":""}],"gaps":["..."]}
MAX 10. Within-wiki conflict: both dated claims + gap (no winner). Empty=success+gaps.
Follow shared vault access handling on MCP failure; parent asks about local use.
Approved local coverage can succeed. Limited coverage=partial; wholly unavailable/
skipped access=failed+reason in gaps. Return approval needs/access changes and
local-use/freshness limitations in gaps; never read local content before consent.
```

Choose status from success, partial, failed. Use an empty date when unknown.
