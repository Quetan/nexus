"""Run one Codex routing case in a disposable home. Requires independent authentication."""
import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("skill")
    parser.add_argument("label", choices=("yes", "no"))
    parser.add_argument("--model")
    parser.add_argument("--fixture-mcp", action="store_true",
                        help="Expose only disposable fixture MCP servers")
    parser.add_argument("--explicit-internal", action="store_true",
                        help="Disable implicit invocation in the disposable Codex copy")
    parser.add_argument("--timeout", type=int, default=120)
    args = parser.parse_args()
    cases = json.loads((ROOT / "evals/cases.json").read_text(encoding="utf-8"))
    case = next((c for c in cases if c["skill"] == args.skill), None)
    if case is None:
        parser.error("unknown skill")
    with tempfile.TemporaryDirectory() as tmp:
        home = Path(tmp)
        project = home / "project"
        skills = project / ".agents/skills"
        skills.mkdir(parents=True)
        for source in (ROOT / "skills").iterdir():
            if source.is_dir() and (source / "SKILL.md").is_file():
                shutil.copytree(source, skills / source.name)
        if args.explicit_internal:
            for name in ("research-synthesize", "research-brief", "research-plan", "vault-index"):
                policy = skills / name / "agents/openai.yaml"
                if policy.exists():
                    parser.error(f"refusing to replace existing policy: {name}")
                policy.parent.mkdir(parents=True, exist_ok=True)
                policy.write_text("policy:\n  allow_implicit_invocation: false\n", encoding="utf-8")
        shutil.copytree(ROOT / "evals/fixtures/wiki", project / "wiki")
        (home / ".codex").mkdir()
        env = dict(os.environ, HOME=tmp, USERPROFILE=tmp, CODEX_HOME=str(home / ".codex"))
        # Do not forward API keys or configuration overrides into the test session.
        for key in list(env):
            if key.startswith(("OPENAI_", "CODEX_", "MCP_")) and key != "CODEX_HOME":
                del env[key]
        command = ["codex", "exec", "--ephemeral", "--json", "--ignore-user-config",
                   "--ignore-rules", "--no-read-memories", "--web-search", "disabled",
                   "--sandbox", "read-only", "--skip-git-repo-check"]
        if args.fixture_mcp:
            for server, kind in (("mcpvault", "vault"), ("mempalace", "palace")):
                command += ["-c", f"mcp_servers.{server}.command={json.dumps(sys.executable)}",
                            "-c", f"mcp_servers.{server}.args=" + json.dumps([
                                str(ROOT / "evals/mock_mcp.py"), kind, "--root",
                                str(project / "wiki"), "--log", str(home / (kind + ".jsonl"))])]
        if args.model:
            command += ["--model", args.model]
        command += [case[args.label]]
        start = time.monotonic()
        result = subprocess.run(command, cwd=project, env=env, capture_output=True,
                                text=True, timeout=args.timeout)
        print(result.stdout, end="")
        print(json.dumps({"exit_code": result.returncode,
                          "elapsed_seconds": round(time.monotonic() - start, 2)}),
              file=sys.stderr)
        if result.returncode:
            print(result.stderr, file=sys.stderr)
        return result.returncode


if __name__ == "__main__":
    raise SystemExit(main())
