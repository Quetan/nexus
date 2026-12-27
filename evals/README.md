# Evals

Run offline checks from the repository root.

```sh
python3 -B -m unittest discover -s tests
python3 -B evals/run.py
```

The offline vault and palace are test doubles. They check the fixture boundaries
and expected behavior. They do not exercise a model or the actual MCP servers.
The skill phrases in cases.json are labels for human or model evaluation.
scenarios.json records expected observations for later end-to-end runs.

For a live baseline, use a disposable project and isolated client configuration
with only the fixture skills and test MCP servers. Do not load personal MCP
connections or allow production writes. Install with npx skills in the disposable
HOME and record client version, model, effort and installed skill revision.
Run each phrase in a fresh context without revealing its expected skill.
Record selected skills, tool calls, permission decisions, subagents and outcomes.
Check the five scenarios against their expected observations. Use explicit save
only for the disposable fixture. Run both consent outcomes for the fallback.

Capture Codex JSONL with `codex exec --ephemeral --json` in the isolated
configuration. Feed the captured stream to `python3 evals/usage.py` on stdin.
Repeat at least five times before and after each change with fixed inputs.
Record median usage and latency, and report child usage separately if available.
Cached input and reasoning output are subsets of their respective totals.
Review quality and permissions before accepting any token savings.

Windows can run the offline checks with `py -3 -B`. Live client runs and
cross-platform installation need separate verification.

`python3 evals/live.py vault-query yes` creates a disposable HOME and copies
the skills and wiki fixture. It disables user config, rules, web search and
memory reads. The temporary home needs its own Codex authentication. The
runner deliberately does not copy credentials or inherit API keys. This
initial runner can compare selection with `--explicit-internal` and expose
disposable test servers with `--fixture-mcp`.

The networked `python3 evals/install_smoke.py` checks GitHub installation
in six temporary homes. An equivalent run using the cached skills CLI 1.12.2
passed on macOS for all three clients in global and project scope. Each found
11 skills and passed setup, check and two uninstalls. Linux and Windows runs
remain outstanding.
