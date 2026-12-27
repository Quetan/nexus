import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class InstallTests(unittest.TestCase):
    def test_clean_home_check_never_writes(self):
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp)
            skill = home / "installed nexus"
            shutil.copytree(ROOT / "skills/nexus", skill)
            env = dict(os.environ, HOME=tmp, USERPROFILE=tmp,
                       CODEX_HOME=str(home / "custom-codex"))
            for client in ("codex", "cursor", "claude"):
                result = subprocess.run(
                    [sys.executable, "-B", str(skill / "scripts/sync-agents.py"),
                     "--check", "--client", client],
                    cwd=home, env=env, capture_output=True, text=True)
                self.assertNotEqual(result.returncode, 0, result.stdout)
            self.assertEqual(list(home.iterdir()), [skill])

    def test_vault_access_bundles(self):
        result = subprocess.run(
            [sys.executable, "-B", str(ROOT / "scripts/sync-vault-access.py"), "--check"],
            capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_setup_check_uninstall_preserves_user_edits(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            env = dict(os.environ, HOME=tmp, USERPROFILE=tmp,
                       CODEX_HOME=str(root / "custom codex"))
            script = ROOT / "skills/nexus/scripts/sync-agents.py"

            def invoke(action, scope="global"):
                return subprocess.run(
                    [sys.executable, "-B", str(script), action, "--client", "codex",
                     "--scope", scope, "--project-root", str(root / "project")],
                    env=env, cwd=root, capture_output=True, text=True)

            for scope, agents in (("global", root / "custom codex/agents"),
                                  ("project", root / "project/.codex/agents")):
                self.assertEqual(invoke("setup", scope).returncode, 0)
                self.assertEqual(invoke("check", scope).returncode, 0)
                self.assertEqual(invoke("setup", scope).returncode, 0)
                edited = agents / "nexus-wiki.toml"
                edited.write_text("user edits", encoding="utf-8")
                self.assertNotEqual(invoke("setup", scope).returncode, 0)
                self.assertNotEqual(invoke("uninstall", scope).returncode, 0)
                self.assertEqual(edited.read_text(encoding="utf-8"), "user edits")

    def test_unowned_profile_is_never_removed(self):
        with tempfile.TemporaryDirectory() as tmp:
            agents = Path(tmp) / ".codex/agents"
            agents.mkdir(parents=True)
            profile = agents / "nexus-wiki.toml"
            profile.write_text("existing", encoding="utf-8")
            env = dict(os.environ, HOME=tmp, USERPROFILE=tmp, CODEX_HOME=str(agents.parent))
            result = subprocess.run(
                [sys.executable, "-B", str(ROOT / "skills/nexus/scripts/sync-agents.py"),
                 "uninstall", "--client", "codex"], env=env, capture_output=True)
            self.assertEqual(result.returncode, 0)
            self.assertEqual(profile.read_text(encoding="utf-8"), "existing")
