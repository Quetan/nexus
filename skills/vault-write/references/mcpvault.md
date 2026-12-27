# mcpvault — Vault Operations

## Primary

Prefer mcpvault MCP tools; apply the shared access protocol below on unavailability:
- `search_notes` — full-text search
- `read_note` — read pages
- `write_note` — create/overwrite pages (mode="append" appends)
- `update_frontmatter` — update frontmatter
- `get_vault_stats` — vault information
- `list_directory` / `get_notes_info` — list pages
- `list_all_tags` — list tags

Backlinks: no dedicated tool. In MCP mode use
`search_notes(query="<title>", searchContent=true)`; in approved local mode
search `[[<basename>]]` under the selected local wiki root.

## Dual-root model

mcpvault is bound to the **vault repository root**, not to `wiki/` alone.
Obsidian wiki semantics use `wiki/` as the content root.

| Layer | Root | Used for | Example |
|-------|------|----------|---------|
| MCP (`repo-bound`) | vault **repo** | `write_note`, `read_note`, `patch_note` | `wiki/projects/surgut/Tasks/foo.md` |
| Local filesystem | approved absolute **wiki** root | file I/O | `<local_root>/projects/surgut/Tasks/foo.md` |
| Wiki semantic | `wiki/` | wikilinks, Dataview, drafts shown to user | `[[projects/surgut/Tasks/foo]]` |

**Hard rule for default `repo-bound` MCP tool paths:**
- Wiki pages → path **must** start with `wiki/`
- Never call `write_note` with bare `projects/...` — that creates files at
  repo root (`<repo>/projects/...`) instead of `<repo>/wiki/projects/...`

Default live mode is **`repo-bound`**. Assume it unless a binding probe (or
optional `onboarding-harness` diagnostic) reports `wiki-bound` — then omit the
`wiki/` prefix. Use `list_directory(path="/")` after a path error or before
writing when binding is unknown. A repo root contains `wiki/`; a wiki root
contains the wiki's own children. If the result is ambiguous, stop writes
until the binding is confirmed. Do not probe on every research run.

<!-- vault-access:start -->
## Shared access protocol

Load only on MCP unavailability or an uncertain write. Package-local copies are
generated from this canonical source by `scripts/sync-vault-access.py`.

### Task context

Accept and forward an optional `vault_access` context through nested calls and
research dispatches. Initialize it once when absent:

```json
{"mode":"mcp","local_root":null,"local_consent":"pending"}
```

- `mode`: `mcp`, `local`, or `skip`.
- `local_root`: absolute path to the local **wiki content directory**, or null.
  Keep this distinct from the MCP binding (`mcp-mode`).
- `local_consent`: `pending`, `approved`, `declined`, or `unavailable`.

Retain the selected backend, root, consent, and failure/skip reason for the
current task. Forward them to every downstream call, including vault-index.
Reuse existing requester authorization for the same local vault and task;
approval is not inferred from the vault's mere existence. Honor an existing
`skip` decision without retrying MCP or asking again. A later explicit requester
instruction can change the decision. An existing `mode=local` with approved
consent uses that root directly, without another MCP attempt or consent question.

### Select access

1. Prefer MCP and start with a real task operation. Do not issue availability
   probes. Missing MCP tools or a connection/service failure triggers fallback.
   Empty search results do not. A missing note/path or invalid tool argument
   alone is not evidence that MCP is down; resolve it within the selected backend.
2. On MCP unavailability, use the task root, then `NEXUS_WIKI_ROOT` (absolute
   wiki content directory), then `~/Development/obsidian-vault/wiki/`. An invalid
   configured root is a gap, not consent to another root. Expand `~` in the default.
   A known vault repository path maps to its `wiki/` child; an explicit wiki
   root is used directly. Check directory existence/access metadata only at
   this point; do not read note content or write anything before consent.
3. If a usable local wiki directory exists and consent is pending, the
   user-facing agent asks once, in the requester's language:
   "mcpvault is unavailable. Use the local vault `<absolute-wiki-root>` for
   the current task?" Wait for the answer before local content access.
   Under nexus, the parent asks; a child returns the candidate absolute path
   and a request for parent-mediated approval in `gaps`, then waits for/resumes
   with the parent's updated context. This is not a final skip while the
   parent's question is pending. Do not independently ask from nested calls.
4. On agreement, select `mode=local`, `local_consent=approved` and the absolute
   `local_root`. Run searches with `rg`/file listing under this root, read notes
   from it, and apply approved writes to it. Keep the same backend for pages,
   indexes, log entries, and verification; do not switch back silently.
5. On refusal, select `mode=skip`, `local_consent=declined`. If no usable copy
   exists or it is inaccessible, select `mode=skip`, `local_consent=unavailable`.
   Record the reason and skip vault operations; continue independent work.
   Do not clone/create a vault, scan unrelated directories, or repeatedly ask
   for a path. If approved local access later fails, report the limitation and
   skip affected operations rather than restarting the consent loop.

Local fallback remains vault evidence; it does not open the external-source
gate. Explicitly disclose local use and any known freshness limitation without
claiming it is synchronized with the remote vault. For JSON-only research,
record access mode/limitations in `gaps` while preserving the existing output
shape. Successful local coverage can be `success`; limited coverage is
`partial`; wholly unavailable/skipped access is `failed` with the reason.
An approval-pending child retains findings already gathered and returns
`partial` if coverage exists, otherwise `failed`, with an actionable gap so its
parent can obtain the answer and resume only that track. Empty results remain
`success` with topic gaps.

### Local paths

Local path = `<absolute-local-wiki-root>/<wiki-semantic-path>` (include `.md`
for files). Never append a second `wiki/` component or write cwd-relative
`projects/...`. The local root is independent of MCP `repo-bound`/`wiki-bound`.
Do not use remote server paths such as `/srv/cloud/obsidian` as Mac file paths.
Resolve local paths within the approved root and reject traversal or symlinks
that escape it. Do not create missing vault roots.

Local-access consent does not approve draft contents or override filesystem
permissions. Preserve draft approval, Wiki Purity, read-before-update,
duplicate checks, index maintenance, and read-back verification on both backends.

## Write recovery

Only explicit `save` authorizes the displayed package and its exact targets.
`edit` shows a revised draft and `skip` cancels it. Local access consent,
implementation approval, query and lint never authorize capture. Do not add
targets or infer permission to create, move, delete or reindex other pages.

After a failed/timeout write, first account for completed, pending, and uncertain
page/index/log mutations. Read the same target through the same backend before
any retry. Compare with the approved result and preserved content. For a log
entry, check the original timestamp, command, description and page paths as one
event before appending anything. Never generate a new timestamp for a retry.
A local clone is not proof of the remote write's outcome.
Do not replay uncertain remote mutations locally or synchronize backends
automatically. If completion cannot be established, report partial/unverified
state and skip affected mutations while independent work continues. Confirm
the target and intended approved contents before repairing a misplaced page;
do not blindly delete/rewrite. A patch must match exactly once. On a patch miss,
stop and revise the draft from the current target. Never fall back to a full
overwrite. The page writer verifies pages before indexing; vault-index verifies
index/log updates and returns its result. Reuse verified results until another
mutation; report success only when all affected targets are verified.

Recheck each target against its displayed base immediately before writing,
including absence for a new file. Stop on a changed base and show a revised
draft for approval. Serialize writes to shared indexes and log through one
writer. The tools do not provide atomic compare-and-swap, so a concurrent edit
can still race the check. Read back each target and preserve unrelated content.

<!-- vault-access:end -->

## Path table

| Scope | Wikilink / draft path | MCP / filesystem path |
|-------|----------------------|------------------------|
| Home navigation | `index` | `wiki/index.md` |
| Log | `log.md` | `wiki/log.md` |
| Project index | `projects/<p>/00_Index` | `wiki/projects/<p>/00_Index.md` |
| Library topic index | `library/<Topic>/00_Index` | `wiki/library/<Topic>/00_Index.md` |
| Project Entity | `projects/<p>/Entities/<name>` | `wiki/projects/<p>/Entities/<name>.md` |
| Project Concept | `projects/<p>/Concepts/<name>` | `wiki/projects/<p>/Concepts/<name>.md` |
| Project Decision | `projects/<p>/Decisions/<slug-DD-MM-YYYY>` | `wiki/projects/<p>/Decisions/<slug-DD-MM-YYYY>.md` |
| Project Task | `projects/<p>/Tasks/<slug-DD-MM-YYYY>` | `wiki/projects/<p>/Tasks/<slug-DD-MM-YYYY>.md` |
`<project>` mapping: `surgut` → `projects/surgut/`, `infrastructure` →
`projects/infrastructure/`, `library/<topic>` → `library/<Topic>/`.

Wikilinks in page content: wiki-semantic, no `.md`, no `wiki/` prefix.
