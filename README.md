# nexus — Atomic Skills for Institutional Memory

`nexus` is an eleven-skill system that gathers institutional context before
implementation and captures approved, durable knowledge in an Obsidian wiki.
It combines MemPalace with a wiki-backed research flow.

## Skills

| Skill | Purpose |
| --- | --- |
| `nexus` | Orchestrate research and the final plan |
| `onboarding-harness` | Optional diagnostic for MCP / vault binding |
| `research-mempalace` | Extract MemPalace findings |
| `research-wiki` | Extract wiki findings through `vault-query` |
| `research-synthesize` | Merge findings and expose material conflicts |
| `research-brief` | Produce internal plan context |
| `research-plan` | Emit one requester-localized plan |
| `vault-query` | Perform focused wiki research |
| `vault-write` | Curate approved typed wiki pages |
| `vault-index` | Maintain indexes and the log |
| `vault-lint` | Report wiki health issues |

## Research Flow

```mermaid
graph TD
  N[nexus] --> M[research-mempalace]
  N --> W[research-wiki]
  W --> Q[vault-query]
  N --> S[research-synthesize]
  N --> B[research-brief]
  N --> P[research-plan]
  N -.->|diagnostic only| O[onboarding-harness]
```

Session start assumes MCP is available and defaults to `mcp-mode=repo-bound`.
No mandatory availability ping. Manifest lookup runs only when project/rooms are
ambiguous. Medium/full Phase 2a uses the parallel `nexus-mempalace` and
`nexus-wiki` agents, each on the model declared in its client agent profile
(Codex: GPT-6 Luna High, Cursor: standard Composer 2.5, Claude Code: Haiku at
default effort). The parent session model performs synthesis and writes the
final plan. A preflight verifies both profiles are installed with a `model` and
names the model used per track in the answer; a missing profile would otherwise
run that track silently on the parent model. If a named agent cannot launch, run
only its missing track on the parent model and note the fallback. Phase 3 uses
the runtime's code-exploration agent. Light runs one research track inline on
the parent.
`research-plan` emits the only final user-facing response — plain language in the
requester's locale, with verified file paths and required edits for implementation
subtasks, without source citations or shell commands.
Instruction prose and inter-skill handoffs remain English with full technical
detail. Light requests receive 3–5 concise lines. Medium and full requests
receive Context, 3–7 steps, and verification — all human-readable.
After approval, independent implementation subtasks run through
`nexus-implementer` profiles using the same client models as wiki research.
The parent coordinates dependencies and verifies diffs and checks without
editing files. Corrections go back to the owning worker. The
profile sync script already discovers all bundled profiles.

## Wiki Capture

```text
session work, pasted material, files, or URLs
                  │
                  ▼
          vault-write (draft + approval)
                  │
                  ▼
        wiki/<typed page> ──▶ vault-index
```

`vault-write` is the only capture path. It drafts typed Entity, Concept,
Decision, Task, or Topic pages, records evidence, and writes only after the
requester approves. New wiki content must pass Wiki Purity: do not add
external-staging links, source queues, or lifecycle markers. Existing
historical artifacts remain lint-only `[LEGACY]` findings.

Every created or updated page includes a FAQ. Read-back verifies the FAQ
and the approved file entries for session Tasks.

Session captures include changed files (repository, relative path, change and
purpose), adopted decisions with rationale, and work results with checks actually
run, limitations, and remaining work. Keep these details in a Task page; link
independently significant Decision pages. Direct file/diff/command observations
use `tool:` evidence. The save reply contains status and page links only.

Wikilinks are wiki-semantic (`[[projects/<p>/Entities/<name>]]`); in
repo-bound mode MCP file paths start with `wiki/`.

If mcpvault tools are missing or the connection fails, check for an existing local
vault and ask before reading its contents or writing to it. The parent handles
this question once per task and shares the selected backend, absolute wiki root,
and consent through `vault_access`. On refusal or no usable local copy, record
the reason, skip vault operations, and continue independent work. No clone or
vault creation is automatic. Detailed fallback instructions load only on MCP
unavailability. Each affected skill bundles its own copy so selective installs
remain portable; the [canonical protocol](skills/vault-write/references/mcpvault.md)
is maintained in one place. After editing it, run
`python3 scripts/sync-vault-access.py`; use `--check` to detect stale copies.
`vault-index` verifies index/log writes once and returns the result to the page
writer, which verifies only its pages.

## Install

```bash
# Inspect the eleven discoverable skills
npx skills add /Users/quetan/Development/nexus --list

# Install globally for Claude Code
npx skills add /Users/quetan/Development/nexus -g -a claude-code -y

# Install globally for Cursor
npx skills add /Users/quetan/Development/nexus -g -a cursor -y

# Install globally for Codex
npx skills add /Users/quetan/Development/nexus -g -a codex -y

# Install the Phase 2a agent profiles for your client, then verify them
python3 ~/.agents/skills/nexus/scripts/sync-agents.py --client codex
python3 ~/.agents/skills/nexus/scripts/sync-agents.py --check --client codex
```

Repeat the two commands with `--client cursor` or `--client claude` for every
other client you use. The research tracks run on the model declared in a client
agent profile, so the profiles are a required install step, not a nicety: a client
that finds no profile silently runs that track on the parent model instead.
Profiles ship inside the skill (`skills/nexus/agents/<client>/`), which makes the
commands above the whole install for Codex, Cursor, and Claude Code. `--check`
fails on a missing profile, a profile without `model`, or a stale copy; without
`--client` it only inspects clients already present, so a fresh device needs the
explicit flag.

## Usage

```text
/nexus "What does the project record say about favorite-dirs?"
"Save these approved session results"     # vault-write
"Ask the wiki about the API"              # vault-query
"Check wiki health"                       # vault-lint
```

## Requirements

- A `mempalace` MCP server for MemPalace research.
- An `mcpvault` MCP server for wiki operations, or an existing local vault
  explicitly approved for the task when MCP is unavailable.
- An Obsidian vault whose semantic content root is `wiki/`, for example
  `~/Development/obsidian-vault/wiki/`.

See the [design specification](docs/superpowers/specs/2026-08-19-nexus-atomic-skills-design.md)
and [agent contract](AGENTS.md) for the full architecture.
