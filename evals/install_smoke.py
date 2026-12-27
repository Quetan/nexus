"""Networked GitHub installation smoke test in temporary homes."""
import os
import subprocess
import tempfile
from pathlib import Path


def main():
    for agent in ("codex", "cursor", "claude-code"):
        for scope in ("global", "project"):
            with tempfile.TemporaryDirectory() as tmp:
                home = Path(tmp)
                project = home / "project"
                project.mkdir()
                env = dict(os.environ, HOME=tmp, USERPROFILE=tmp,
                           CODEX_HOME=str(home / ".codex"), DISABLE_TELEMETRY="1", CI="1")
                command = ["npx", "--yes", "skills", "add", "Quetan/nexus",
                           "--skill", "*", "-a", agent, "--copy", "-y"]
                if scope == "global":
                    command.append("-g")
                subprocess.run(command, cwd=project, env=env, check=True, timeout=180)
                base = home if scope == "global" else project
                skill = base / (".claude/skills/nexus" if agent == "claude-code"
                                else ".agents/skills/nexus")
                assert len(list(skill.parent.glob("*/SKILL.md"))) == 11
                client = "claude" if agent == "claude-code" else agent
                for action in ("setup", "check", "uninstall", "uninstall"):
                    subprocess.run([os.sys.executable, "-B", str(skill / "scripts/sync-agents.py"),
                                    action, "--client", client, "--scope", scope,
                                    "--project-root", str(project)], cwd=project, env=env,
                                   check=True, timeout=30)
                print(agent, scope, "passed")


if __name__ == "__main__":
    main()
