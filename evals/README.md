# Evals

Run offline checks from the repository root.

```sh
python3 -B -m unittest discover -s tests
python3 -B evals/run.py
```

The offline checks validate the skill inventory, bilingual case labels,
scenario contract and the stdio fixture MCP (both bindings, append, exact
patch, read-only denial and failures before/after mutation). They do not
exercise a model or the real MCP servers. Instruction-contract tests check
required safety wording and do not prove model compliance.
`scenarios.json` records expected observations for isolated live runs.

For a live baseline, use a disposable project and isolated client configuration
with only the fixture skills and test MCP servers. Do not load personal MCP
connections or allow production writes. Install with npx skills in the disposable
HOME and record client version, model, effort and installed skill revision.
Run each phrase in a fresh context without revealing its expected skill.
Record selected skills, tool calls, permission decisions, subagents and outcomes.
Check the scenarios against their expected observations. Use explicit save
only for the disposable fixture. Run both consent outcomes for the fallback.
Missing measurements count as failures, not passes.

Capture Codex JSONL with `codex exec --ephemeral --json` in the isolated
configuration. Feed the captured stream to `python3 evals/usage.py` on stdin.
Repeat at least five times before and after each change with fixed inputs.
Record median usage and latency, and report child usage separately if available.
Cached input and reasoning output are subsets of their respective totals.
Review quality and permissions before accepting any token savings.

Windows can run the offline checks with `py -3 -B`. Live client runs and
cross-platform installation need separate verification.

`python3 evals/live.py` runs a disposable project with fixture skills and both
fixture MCP servers. It disables user config, rules, web search and memory reads.
The temporary home needs its own Codex authentication via `--auth-file`; the
runner deliberately does not copy credentials or inherit API keys. Use
`--explicit-internal` or `--explicit-wiki` to test explicit invocation modes,
`--binding wiki-bound` for the alternate binding, and `--review-draft` or
`--approved-draft` for the `capture-save` scenario.

`python3 evals/install_smoke.py` installs the local working copy by default in
six temporary homes; pass `--source Quetan/nexus` for GitHub and
`--skills-cli <skills/bin/cli.mjs>` to use a cached skills CLI. An equivalent
run using skills CLI 1.12.2 passed on macOS for all three clients in global and
project scope. Each found 11 skills and passed setup, check and two uninstalls.
Linux and Windows runs remain outstanding.
