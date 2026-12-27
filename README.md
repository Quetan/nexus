# Nexus

Nexus contains eleven portable agent skills for research before implementation and
approved capture of durable knowledge in an Obsidian wiki.

## Requirements

Use Codex, Cursor or Claude Code with Node.js and npm for `npx skills`.
Python 3.9 or newer runs the bundled standard-library scripts. Configure
MemPalace and mcpvault MCP connections separately in your client. A local wiki
may be used after an MCP failure with task-specific consent.

## Install

Choose a scope and client. These commands install from GitHub.

```sh
npx skills add Quetan/nexus --skill '*' -a codex -g -y
npx skills add Quetan/nexus --skill '*' -a cursor -g -y
npx skills add Quetan/nexus --skill '*' -a claude-code -g -y
```

For a project install, run from the project root and omit `-g`. Use `--copy`
when symlinks are unavailable. Multiple clients can be selected with
`-a codex cursor claude-code`.

Locate the installed Nexus skill directory and assign it to `SKILL_DIR`.
The profile script lives inside it. Codex and Cursor commonly share
`~/.agents/skills/nexus`, while Claude Code uses `~/.claude/skills/nexus`.
Project copies commonly live in `.agents/skills/nexus` or
`.claude/skills/nexus`. Use the actual installed location.

```sh
SKILL_DIR="$HOME/.agents/skills/nexus"
python3 "$SKILL_DIR/scripts/sync-agents.py" setup --client codex --scope global --dry-run
python3 "$SKILL_DIR/scripts/sync-agents.py" setup --client codex --scope global
python3 "$SKILL_DIR/scripts/sync-agents.py" check --client codex --scope global
```

Repeat with `--client cursor` or `--client claude`. For project scope use
`--scope project --project-root <project-directory>`. During research, Nexus
runs only the read-only `check --research-only` preflight and never installs or
repairs profiles. On Windows use
`py -3` and the installed script's absolute path. Codex profiles use
`$CODEX_HOME/agents` or `.codex/agents`. Cursor uses `~/.cursor/agents`
or `.cursor/agents`. Claude uses `~/.claude/agents` or `.claude/agents`.

Configure MCP in the selected scope using your server's connection details.
Codex uses `$CODEX_HOME/config.toml` or `.codex/config.toml`, Cursor uses
`~/.cursor/mcp.json` or `.cursor/mcp.json`, and Claude Code uses
`~/.claude.json` or project `.mcp.json`. The profile script does not
modify MCP configuration. Nexus does not register hooks or plugins.

Set `NEXUS_WIKI_ROOT` to an absolute wiki content directory if needed.
The task's explicit root takes precedence, followed by this variable and
`~/Development/obsidian-vault/wiki/`. A configured path still requires consent
before local note access.

## Update and remove

Update skills using `npx skills update -g --source Quetan/nexus` for global
scope or replace `-g` with `-p` for project scope. Then run setup and check
again for each installed client. Preview changes with `--dry-run`.

Profiles installed from the earlier `9ffcfb8` release are not overwritten
automatically. If they still match the shipped legacy files byte-for-byte,
preview and apply the explicit migration:

```sh
python3 "$SKILL_DIR/scripts/sync-agents.py" setup --client codex --scope global --migrate-legacy --dry-run
python3 "$SKILL_DIR/scripts/sync-agents.py" setup --client codex --scope global --migrate-legacy
```

Modified or unowned profiles remain preserved; reconcile those manually before
checking again.

Before removing skills, remove their managed profiles:

```sh
python3 "$SKILL_DIR/scripts/sync-agents.py" uninstall --client codex --scope global
npx skills remove Quetan/nexus -g -a codex
```

Use the matching scope and client for each installation. Modified profiles
are preserved for manual review. Remove any MCP configuration you created
separately if no other workflow needs it. Vault pages and history remain intact.

## Skills

| Skill | Purpose | Vault writes |
|---|---|---|
| nexus | Coordinate research and approved implementation | Delegates capture |
| onboarding-harness | Diagnose MCP binding | None |
| research-mempalace | Read institutional memory | None |
| research-wiki | Obtain structured wiki findings via vault-query | None |
| research-synthesize | Merge evidence and preserve conflicts | None |
| research-brief | Prepare internal implementation context | None |
| research-plan | Emit the localized final plan | None |
| vault-query | Answer from wiki evidence | None |
| vault-write | Draft typed pages and verify approved changes | After save |
| vault-index | Maintain navigation and log for approved changes | Approved targets |
| vault-lint | Check structure and semantic health | None |

## Permissions

| Permission | Allows | Does not allow |
|---|---|---|
| Local vault consent | Note reads under the approved root for this task | External reading, code changes, wiki capture |
| External-source approval | Reading authorized external sources | Code changes or wiki capture |
| Implementation approval | Approved edits to the repository | Wiki capture or local vault access |
| Explicit `save` of the displayed draft | The listed page, index and log changes | Other targets or future edits |

Checkpoints are delegated to a worker and recorded only for completed phases.
Query and lint never write.

## Workflow

Light requests use one research track. Medium and full requests use both tracks,
then code exploration and a localized plan. The parent delegates approved edits
and checkpoints to workers. Checkpoints remain per completed phase. A blocked
step waits for resolution. Models follow the installed profiles, and confirmed
deviations are reported.

Only `save` approves the displayed wiki changes. `edit` requests a new draft
and `skip` cancels it. Existing pages are checked for overlap and provenance.
Concepts link to a parent Topic. Known aliases and meaningful update dates
support discovery. FAQ sections are included when evidence answers a distinct
question. Structural lint uses the bundled Python checker with approved local
content or authorized JSON input. Incomplete coverage is reported.

External evidence requires explicit permission. Wikilinks omit the `wiki/`
prefix. Repo-bound MCP paths include it. Local access requires consent even
when a root is configured. The fallback never automatically creates a vault.

## Verification

```sh
python3 -B -m unittest discover -s tests
python3 -B evals/run.py
```

See [evals](evals/README.md) for isolated routing and token measurements.
Offline contract tests, fixture checks and local skills-CLI installation smoke
tests passed on macOS.
Pass `--source Quetan/nexus` to `python3 evals/install_smoke.py` for the
networked GitHub installation test.
Live model runs require separate authentication.
Linux and Windows client installation and live MCP integration remain unverified.
See [AGENTS.md](AGENTS.md) for the authoring contract.
