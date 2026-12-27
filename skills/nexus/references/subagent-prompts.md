# Subagent Prompts — Phase 2a Vault Research

Load when dispatching medium/full Phase 2a or Phase 6.

## Phase 6 implementation dispatch

After approval, send each `nexus-implementer` its goal, owned files, required
edits, dependencies, relevant context and checks. Tell workers they share the
workspace and must preserve others' edits. Launch only independent tasks in
parallel. Require changed paths, edits, check outcomes and remaining gaps in
each result. The parent reviews actual diffs and check results without editing
files. Return corrections to the owning worker. If dispatch is unavailable,
report the blocker. Never grant implementation permissions to research profiles.

## Dispatch rules

- Launch one named agent per track in parallel. Batch entities in each task.
  Send scope only, without copying the skill body. If capacity is limited,
  run tracks sequentially.
- If a wait times out, check the existing agent's state before launching
  anything. Reuse a running or completed agent. Launch a fallback only after
  confirmed unavailability or failure, preserving the other track's results.
- For a missing role, use the runtime's generic agent only if a separate model
  can be selected. Codex uses `default`, Cursor `generalPurpose`, Claude
  `general-purpose`. Otherwise run only the missing track inline on the parent
  model. Use the compact fallback prompt for a generic agent.
- Record configured and confirmed models separately. A missing profile does
  not confirm a substitution. Keep usable results and report only confirmed
  substitutions in the final plan.
- Validate the returned JSON object, status, findings, sources, dates, limits
  and gaps. Ask the same agent once to correct malformed output without
  repeating successful reads. Preserve valid partial results and record gaps
  if correction fails; never fabricate success. Never use a code explorer for
  MCP research.

## Preflight

Locate `scripts/sync-agents.py` relative to the active nexus SKILL.md. Run
`check --research-only --client <client> --scope <global|project> --project-root <path>`
for the active installation and project. Use the per-role result to dispatch
available profiles. Never install or repair during research.

## Scope payload (custom agents)

**A — nexus-mempalace**

```
wing: {project}
entities: [...]
question: {research question}
repos: [...]
rooms: [...]
allow_external: {true|false}   # record only; MemPalace-only track
```

**B — nexus-wiki**

```
project: {project}
entities: [...]
topics: [...]
ticket_ids: [...]
allow_external: {true|false}
mcp-mode: repo-bound
vault_access: {mode: mcp|local|skip, local_root: null|absolute-wiki-root, local_consent: pending|approved|declined|unavailable}
```

On MCP unavailability, load this skill's bundled fallback (linked from `SKILL.md`).
The parent owns the local-fallback question. Children forward access changes or
approval needs in `gaps`; the parent retains the context and resumes only the wiki
track after answering, preserving completed work from the other track.

Use the [fallback prompts](fallback-prompts.md) only for a generic agent
with a separately selectable model. Retain completed coverage when the parent
resolves local consent; resume only the wiki track.
