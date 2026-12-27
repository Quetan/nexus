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

| Track         | Named role and model profile | Generic fallback | Forbidden |
| ------------- | ---------------------------- | ---------------- | --------- |
| A — MemPalace | `nexus-mempalace`             | `generalPurpose` | `explore` |
| B — Wiki      | `nexus-wiki`                  | `generalPurpose` | `explore` |

- Launch **two** named research agents in parallel for medium/full tiers.
- The bundled profile under `skills/nexus/agents/<client>/` is the source of truth
  for each role's model; do not restate model ids in prompts.
- Keep synthesis, research brief, and final plan in the parent session so they
  use the model selected for the task.
- One Task per track; batch all entities inside that Task.
- Custom agents already know the skill contract — send **scope payload only**
  (below). Do not paste the full skill body into the Task prompt.
- If the named role is unavailable, use a generic agent only when the runtime
  lets the parent select a separate model. If no separate model can be selected
  or the launch fails, run only that missing track inline/on the parent model.
  Keep the completed track and record the fallback in the internal handoff.
- If the runtime reports that it substituted a model, keep usable findings and
  record the actual model in the internal handoff. Do not rerun that track.
- For generic fallback, send the compact prompt for that track.
- Never use `explore` for MCP research.

## Preflight (required, before every Phase 2a dispatch)

Locate `scripts/sync-agents.py` relative to the active nexus SKILL.md. Run its
read-only `check --client <client> --scope <global|project>` for the active scope.
Use `--project-root <path>` when needed. Never install or
repair profiles during research. On failure run only the affected track inline
and record the fallback. Report configured and confirmed models separately;
mention only confirmed substitutions in the final plan.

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

Use the [fallback prompts](fallback-prompts.md) only when dispatching a generic
agent with a separately selectable model. For Codex the generic agent is
`default`; for Claude Code it is `general-purpose`; Cursor uses its available
general-purpose role. Validate the returned JSON and retry formatting once on
the same agent. Preserve completed tracks on failure and report gaps.
