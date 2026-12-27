"""Install the working copy in temporary homes with the skills CLI."""
import argparse
import os
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", default=str(ROOT), help="Local skill directory or GitHub repository (default: working copy)")
    parser.add_argument("--skills-cli", type=Path, help="Use an installed skills/bin/cli.mjs instead of npx")
    args = parser.parse_args()
    if Path(args.source).is_dir():
        args.source = str(Path(args.source).resolve())
    cli = ["node", str(args.skills_cli.resolve())] if args.skills_cli else [
        "npx", "--yes", "skills"]
    for agent in ("codex", "cursor", "claude-code"):
        for scope in ("global", "project"):
            with tempfile.TemporaryDirectory() as tmp:
                home = Path(tmp)
                project = home / "project"
                project.mkdir()
                env = dict(os.environ, HOME=tmp, USERPROFILE=tmp,
                           CODEX_HOME=str(home / ".codex"), DISABLE_TELEMETRY="1", CI="1",
                           XDG_CONFIG_HOME=str(home / ".config"),
                           XDG_CACHE_HOME=str(home / ".cache"))
                command = cli + ["add", args.source, "--skill", "*", "-a", agent, "--copy", "-y"]
                if scope == "global":
                    command.append("-g")
                subprocess.run(command, cwd=project, env=env, check=True, timeout=180)
                base = home if scope == "global" else project
                skill = base / (".claude/skills/nexus" if agent == "claude-code"
                                else ".agents/skills/nexus")
                if len(list(skill.parent.glob("*/SKILL.md"))) != 11:
                    raise AssertionError("Expected all 11 installed skills")
                client = "claude" if agent == "claude-code" else agent
                for action in ("setup", "check", "setup", "uninstall", "uninstall"):
                    subprocess.run([sys.executable, "-B", str(skill / "scripts/sync-agents.py"),
                                    action, "--client", client, "--scope", scope,
                                    "--project-root", str(project)], cwd=project, env=env,
                                   check=True, timeout=30)
                print(agent, scope, "passed", flush=True)


if __name__ == "__main__":
    main()
