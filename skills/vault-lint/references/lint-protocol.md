# Lint Protocol — Wiki Health Check

Wikilinks/Dataview: wiki-semantic (`projects/`, `library/`, …). MCP explicit
paths: `wiki/...`. Approved local file I/O: under `vault_access.local_root`.
Reuse task consent and the selected backend. On MCP unavailability, use the
bundled fallback linked from this skill's `SKILL.md`.

## Structural coverage

Run the bundled `scripts/lint.py --root <approved-wiki-root>` once for local
access. For MCP, pass already authorized `{relative_path: content}` JSON on
stdin only when a safe direct transfer is available. Do not fetch the whole
vault through the model to run it. Otherwise use the checks below and report
the limits of the available listing.

The checker reports issues, backlinks, and coverage including bytes read.
It supports simple scalar and list frontmatter. Unsupported YAML, skipped
paths, empty input, and unverified stdin enumeration leave coverage partial.
Treat missing links and backlinks in partial input as tentative. Do not mark
unverified checks PASS. Review semantic contradictions and coverage gaps
separately. Record model input usage separately when available.

## Checks

### Orphans
- Pages with 0 backlinks
- Exception: intentional stubs (e.g., `00_Index.md`)
- Method: check backlinks for each page in project/ dirs

### Staleness
- Living pages with `updated` older than 90 days. Without it, report unknown freshness.
- Frozen historical decisions do not expire based on their creation date.
- Mark as WARN (not FAIL — old pages may still be correct)

### Contradictions
- Two pages claiming conflicting facts about the same entity
- Requires semantic comparison — flag pairs for manual review

### Coverage Gaps
- Topics mentioned in log.md but no dedicated wiki page
- Scan log.md for topics, cross-reference with projects/

### Index Drift
- Check that the home index links to every project index and the library
  index, and that the library index links to every topic index.
- Compare actual note paths with the owning project or library topic
  index. Resolve short links and aliases before comparing. Exclude
  archived notes and nested indexes from the leaf-page completeness check.
- Check that each active Task is linked from the index's task section
  and has a recognizable title, its ticket ID when present, and a brief
  description. Report omissions and duplicate entries with their paths.

### Broken Wikilinks
- `[[links]]` that don't resolve to existing vault files under `wiki/`
- Wikilinks must be wiki-semantic — no `wiki/` prefix, no `../`

### Legacy Wiki Purity (Convention 0.3)
- Scan all Markdown files under `wiki/` for `[[raw/...]]`, `## Raw Sources`,
  `⏳ pending`, and `✅ ingested`.
- Every match is an existing artifact, not a current lifecycle state.
- Report each match as:
  `[LEGACY] Wiki Purity: <path> line <n> — <matched artifact>`
- Severity: WARN. Never report this check as FAIL or ERROR, and do not alter
  pages to remediate it.

### Stale `wiki/` Prefix
- Content wikilinks: `[[projects/...]]` not `[[wiki/projects/...]]` (MCP args may use `wiki/`)
- Scan `.md` for `[[wiki/` and `](wiki/` → `[ERROR] Stale wiki/ prefix in link: <path> line <n>`
- Severity: ERROR

### Misplaced repo-root projects/ (path sanity)
- In MCP `repo-bound` mode, if `list_directory("projects")` finds paths outside
  `wiki/projects/` (in local mode inspect the known vault repo's `projects/`
  directory metadata only; report checks outside available scope as not performed):
  - `[ERROR] Misplaced pages outside wiki/: projects/...`
- Report the misplaced path for a separately approved repair; lint never moves,
  rewrites, or deletes pages.
- Severity: ERROR

### Archived Page Path (Convention 0.4)
- Pages with `status: archived | deprecated` must be physically in `archive/`.
- Find all `.md` files with frontmatter `status: archived` OR `status: deprecated`
- Verify path contains `archive/` at any level
- If not → `[FAIL] Misplaced archived page: <path> (status=<status>)`
- Severity: FAIL

### Missing Hubs (Convention 0.5)
- Entities with at least five backlinks from Concept pages need `00_Index.md`.
- Resolve actual wikilink targets including aliases and anchors from `library/*/Concepts/**/*.md` and `projects/*/Concepts/**/*.md`
- Count backlinks per Entity (how many different Concept files mention it)
- For each Entity with ≥5 backlinks:
  - Check existence of `00_Index.md`:
    - `entities/<Entity>/00_Index.md` OR
    - `projects/*/Entities/<Entity>/00_Index.md`
  - If missing → `[WARN] Hub needed: [[Entity]] (<N> backlinks, no 00_Index.md)`
- Severity: WARN
- Action: Manual hub creation (not automatic)

### Dataview Coverage (Convention 0.6)
- Every top-level namespace must be covered by a dashboard `FROM` clause.
- Discover top-level namespaces:
  ```bash
  ls -d */ | grep -v -E '(.llm-wiki|.obsidian|.git)'
  ```
  (run inside vault root) Example: `projects/`, `library/`
- Read `index.md`, extract all dataview blocks with `FROM`
- For each namespace, check inclusion in at least one `FROM`
- Report uncovered: `[WARN] Uncovered namespace: <name>/ not in any FROM clause`
- Severity: WARN

## Report Format

```markdown
### Lint Report — <date>
- Orphans: <N> — PASS/WARN/FAIL
- Staleness: <N> — PASS/WARN/FAIL
- Contradictions: <N> — PASS/WARN/FAIL
- Coverage gaps: <N> — PASS/WARN/FAIL
- Index drift: <N> — PASS/WARN/FAIL
- Broken wikilinks: <N> — PASS/WARN/FAIL
- Legacy Wiki Purity: <N> — PASS/WARN
- Stale `wiki/` prefix: <N> — PASS/WARN/FAIL
- Misplaced repo-root projects/: <N> — PASS/WARN/FAIL
- Archived page path: <N> — PASS/WARN/FAIL
- Missing hubs: <N> — PASS/WARN/FAIL
- Dataview coverage: <N> — PASS/WARN/FAIL

### Details (WARN/FAIL only)
- <path> — <issue>
```

## Logging

Lint never writes. If requested, propose a log entry through vault-write and
wait for save. Use the selected backend binding.
