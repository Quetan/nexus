---
name: nexus
description: >
  Use when starting a new task that needs institutional context before
  implementation — any project with MemPalace + Obsidian LLM Wiki, even if the
  user doesn't name a specific project. Triggers on "/nexus", "nexus research",
  "собери контекст", "исследуй перед реализацией", when prior decisions or cross-service constraints matter. Skip routine edits. Do NOT use when only vault operations (write/query/lint) are needed
  without research flow. Requires: research-mempalace,
  research-wiki, research-synthesize, research-brief, research-plan, vault-query,
  vault-write, vault-lint, vault-index.
---

# nexus

## Vault access

Reuse `vault_access` (mode, absolute wiki root, consent); otherwise use MCP without pings.
On missing tools or connection failure, read the bundled [local fallback](references/vault-access.md)
once per agent context. Inherited `local` reuses its approved root; `skip` records
the reason and skips vault operations. Under nexus, the parent owns local consent.

## Why this exists

Research institutional memory before proposing implementation. Deliver one
requester-localized plan, then stop; do not write code without explicit approval.

## Language and output policy

- Keep all skill instructions, subagent prompts, and structured handoffs in English.
- Infer the requester's locale; if ambiguous, ask once before the final emission.
- Phase 5 (`research-plan`): localize labels and prose; write in plain, human-readable
  language. Include verified repository-relative file paths and required edits
  for each implementation subtask. Keep source citations, wikilinks, drawer IDs,
  and raw shell commands in internal handoffs.
- Phases 2–4 retain full technical detail (paths, sources, commands) in structured
  internal handoffs only.
- Phase 4 is internal input only. Phase 5 is the sole user-facing research emission.

## Workflow

| Phase | Owner |
| --- | --- |
| 1 | Parent: classify and checkpoint |
| 2a | Research tracks, inline for light or parallel agents for medium/full |
| 2b | Parent: synthesize and checkpoint |
| 3 | Client code explorer, then checkpoint; skip for light |
| 4–5 | Parent: brief and localized plan, then checkpoint |
| 6 | Approved implementation by workers |
| 7 | Approved vault capture, then checkpoint |

### Phase 1 — Session Bootstrap & Classify Request

- Start with real task operations; do **not** call `mempalace_status` or
  `get_vault_stats` for availability. MemPalace failure → `status: failed` / gap.
  On mcpvault unavailability, use bundled fallback; retain `vault_access` for later phases.
- Default **`mcp-mode=repo-bound`**. Probe `list_directory("/")` only after a path
  error or before `vault-write` when binding is unknown (or optional
  `onboarding-harness`).
- Resolve **project** from git/cwd (then ask if unclear). Use default rooms
  (`documentation`, `architecture`, `decisions`) unless already known.
  Call `mempalace_search(query="ONB manifest", ...)` **only** when project or
  rooms/searches are still ambiguous — not on every run.

Record entities (services, tables, features, ticket IDs), repositories, rooms,
task type (migration, bugfix, feature, cross-service), and complexity tier.

**Tier rules:**
- **light** — single fact lookup, 1-2 known entities, no schema/endpoint change
  → **one** relevant track **inline** (no Task; wiki **or** MemPalace), skip Phase 3;
  compact `research-plan` (3–5 plain-language lines; blockers only if blocked)
- **medium** — known entities → **both** tracks + code exploration under budget
- **full** — migration / new architecture / cross-service / unclear scope → both
  tracks + broader exploration; ask on unresolved blockers

Default **medium**. User may force full ("сделай полное исследование" / "full nexus").

### References

Load when needed:
- [Subagent prompts](references/subagent-prompts.md) — before Phase 2a dispatch (A+B only)
- [Code exploration prompt](references/code-exploration-prompt.md) — before Phase 3
- [Fallback prompts](references/fallback-prompts.md) — only if a generic research agent is needed
- [MemPalace logging](references/mempalace-logging.md) — before first checkpoint

### Phase 2a — Vault Research (parallel)

| Tier / phase | Mechanism | `subagent_type` |
| --- | --- | --- |
| light / one track | Parent skill inline — **no Task** | — |
| medium·full / 2a | 2× named research agent, parallel | `nexus-mempalace` + `nexus-wiki`; runtime-specific model profiles; never `explore` |
| medium·full / 3 | 1× read-only explorer | Codex `explorer`, Cursor `explore`, Claude `Explore` |
| 2b / 4 / 5 | Parent + skill — no Task | — |

If the Phase 3 explorer is unavailable or fails, record missing code coverage
and block edits that depend on unverified paths; never present an unchecked
path as verified. Keep completed research and resume only missing work.

Medium/full: dispatch A+B in one message. No code in Phase 2a. If capacity is limited, run tracks sequentially.
**Preflight required:** run the [subagent prompts](references/subagent-prompts.md)
preflight first. Check both research profiles in the active scope. Keep configured
and confirmed models separate in internal context. Report only confirmed
substitutions. Pass `vault_access` to the wiki track; the parent asks once about
local access, resumes only that track and reuses the decision for capture/lint/index.

All research and Phase 3 handoffs use:

```json
{"status":"success","findings":[],"gaps":[]}
```

Validate the object, status, source references, dates, limits and gaps. Ask the
same agent once to correct malformed output without repeating successful reads.
Preserve valid partial coverage and record gaps if correction fails. Completed
empty results are `success` with topic gaps; unavailable coverage is `failed`. Promote a
gap to a blocker only if it prevents a specific plan step; research-synthesize
retains the blocked step and requester question in its handoff.

### External-source gate

Set `allow_external: true` only when the requester explicitly authorizes external sources
for this task. Otherwise research-wiki and vault-query are vault-only: no web, codegraph,
or other external evidence. Record the gate value in every dispatched research prompt.

### Conflict policy

- Resolve contradictory records by newer date only across sources (MemPalace versus wiki).
- Never choose a winner for a conflict within the wiki. Preserve both dated claims,
  mark the relevant step blocked, and ask the requester to resolve it.
- Equal or missing claim dates are blockers; never infer a winner from filing or page dates.

### Phase 6 — Delegation and verification

Wait for explicit requester approval before writing code. On approval, implement
from the internal brief, synthesis, and code-exploration handoffs (Phases 2–4),
which retain technical paths and commands. Build subtasks with file ownership,
specific edits, dependencies and verification. Dispatch independent subtasks in
parallel to `nexus-implementer`; sequence dependent or overlapping edits. Use one
implementer for indivisible work. Review each result and run integrated checks.
Do not dispatch blocked steps or their dependents until the requester resolves
the blocker. Independent approved steps may proceed. Provide each worker the
approved scope and relevant internal context. Record
changed files and checks from observed results. If dispatch is unavailable,
report the blocked subtask and wait for an available implementer. The parent
must never edit files or run mutating commands. Delegate authorized writes,
including capture and checkpoints, to the appropriate worker. Review results read-only and send corrections back to the owner.

### Phase 7 — Wiki Capture

If session produced durable knowledge: call `vault-write` for direct wiki writing
with user approval, forwarding `vault_access`. Session captures include changed
files, adopted decisions, and work results in a Task page under the write
protocol; the save reply contains status and page links only. Skip routine
bugfixes with no new durable knowledge unless the requester asks for capture.

### MemPalace Logging (throughout)

After each completed checkpoint phase (1, 2b, 3, 5, 7), delegate to a write-capable worker and call `mempalace_checkpoint` —
decisions → `decisions` room, findings → `documentation` room, one diary entry
per checkpoint. MemPalace is the full work log; the wiki stays curated-only.
Reuse the worker when possible. On uncertain completion check for the matching entry before retrying; otherwise report the gap. See [MemPalace logging](references/mempalace-logging.md).

## Pre-delivery Validation

- [ ] Bootstrap done (default mcp-mode; no availability pings); vault before code
- [ ] Vault access propagated; parent resolves consent before local reads; skips/limits recorded
- [ ] Tracks and subagent types match tier matrix; Phase 3 uses the client explorer; profiles carry a model
- [ ] Medium/full: 2–3 plain-language Context paragraphs, 3–7 steps, verification with file paths and edits (no citations or commands in Phase 5)
- [ ] Light: 3–5 plain-language lines only; Phase 5 sole user-facing emission
- [ ] No code without approval; Phase 7 noted; completed checkpoints logged
