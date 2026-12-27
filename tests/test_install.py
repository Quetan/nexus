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


class InstallSafetyTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.project = self.root / "project"
        self.project.mkdir()
        self.skill = self.root / "skill"
        shutil.copytree(ROOT / "skills/nexus", self.skill)
        self.env = dict(os.environ, HOME=str(self.root), USERPROFILE=str(self.root),
                        CODEX_HOME=str(self.root / ".codex"))
        self.script = self.skill / "scripts/sync-agents.py"

    def invoke(self, action, *args):
        return subprocess.run([sys.executable, "-B", str(self.script), action,
                               "--project-root", str(self.project), *args],
                              cwd=self.root, env=self.env, capture_output=True, text=True)

    def test_scope_client_matrix_and_dry_run(self):
        for client in ("codex", "cursor", "claude"):
            for scope in ("global", "project"):
                with self.subTest(client=client, scope=scope):
                    args = ("--client", client, "--scope", scope)
                    base = (self.root if scope == "global" else self.project) / ("." + client)
                    self.assertEqual(self.invoke("setup", *args, "--dry-run").returncode, 0)
                    self.assertFalse(base.exists())
                    for action in ("setup", "check", "setup", "uninstall", "uninstall"):
                        result = self.invoke(action, *args)
                        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
                    self.assertFalse(list((base / "agents").glob("nexus-*")))

    def test_project_symlink_cannot_modify_global_profiles(self):
        self.assertEqual(self.invoke("setup", "--client", "codex").returncode, 0)
        global_agents = self.root / ".codex/agents"
        before = {p.name: p.read_bytes() for p in global_agents.iterdir()}
        try:
            (self.project / ".codex").symlink_to(self.root / ".codex", target_is_directory=True)
        except (OSError, NotImplementedError) as exc:
            self.skipTest(str(exc))
        for action in ("setup", "uninstall"):
            result = self.invoke(action, "--client", "codex", "--scope", "project")
            self.assertNotEqual(result.returncode, 0, result.stdout)
            self.assertEqual({p.name: p.read_bytes() for p in global_agents.iterdir()}, before)

    def test_invalid_profiles_prevent_all_client_writes(self):
        path = self.skill / "agents/cursor/nexus-wiki.md"
        original = path.read_bytes()
        no_model = b"".join(line for line in original.splitlines(keepends=True)
                            if not line.startswith(b"model:"))
        variants = [
            original.replace(b"name: nexus-wiki", b"name: wrong"),
            original.replace(b"name: nexus-wiki", b"name: nexus-wiki\nname: nexus-wiki"),
            no_model.replace(b"readonly: true", b"model: \"\"\nreadonly: true"),
            no_model.replace(b"readonly: true", b"model: x\nmodel: y\nreadonly: true"),
            no_model + b"\nmodel: body-only\n",
            no_model.replace(b"readonly: true", b"model:\n  x\nreadonly: true"),
            original + b"\xff",
        ]
        for data in variants:
            with self.subTest(data=data[:100]):
                path.write_bytes(data)
                result = self.invoke("setup", "--client", "codex", "--client", "cursor")
                self.assertNotEqual(result.returncode, 0, result.stdout)
                self.assertFalse((self.root / ".codex/agents").exists())
                self.assertFalse((self.root / ".cursor/agents").exists())

    def test_invalid_toml_fields_and_foreign_targets(self):
        path = self.skill / "agents/codex/nexus-wiki.toml"
        original = path.read_bytes()
        for data in (
            original.replace(b'name = "nexus-wiki"', b'name = "foreign"'),
            original.replace(b'name = "nexus-wiki"', b'name = "nexus-wiki"\nname = "nexus-wiki"'),
            original.replace(b'model = "gpt-6-luna"', b'model = ""'),
            original.replace(b'model = "gpt-6-luna"', b'model = "x"\nmodel = "y"'),
            original.replace(b'model = "gpt-6-luna"', b'model =\n"x"'),
        ):
            with self.subTest(data=data[:100]):
                path.write_bytes(data)
                result = self.invoke("setup", "--client", "codex")
                self.assertNotEqual(result.returncode, 0, result.stdout)
                self.assertFalse((self.root / ".codex/agents").exists())
        path.write_bytes(original)
        agents = self.root / ".codex/agents"
        agents.mkdir(parents=True)
        (agents / "nexus-wiki.toml").write_text("foreign")
        self.assertNotEqual(self.invoke("setup", "--client", "codex").returncode, 0)
        self.assertEqual(list(agents.iterdir()), [agents / "nexus-wiki.toml"])
        self.assertEqual((agents / "nexus-wiki.toml").read_text(), "foreign")

    def test_research_only_and_effective_project_override(self):
        self.assertEqual(self.invoke("setup", "--client", "codex").returncode, 0)
        (self.root / ".codex/agents/nexus-implementer.toml").unlink()
        args = ("--client", "codex", "--research-only")
        self.assertEqual(self.invoke("check", *args).returncode, 0)
        self.assertNotEqual(self.invoke("check", "--client", "codex").returncode, 0)
        self.assertEqual(self.invoke("setup", "--client", "codex", "--scope", "project").returncode, 0)
        (self.project / ".codex/agents/nexus-wiki.toml").write_text("user override")
        result = self.invoke("check", *args, "--scope", "global")
        self.assertNotEqual(result.returncode, 0, result.stdout)

    def test_legacy_migration_requires_exact_hash_and_opt_in(self):
        import contextlib
        import hashlib
        import io
        import runpy
        from unittest.mock import patch

        namespace = runpy.run_path(str(self.script))
        main = namespace["main"]
        name = "nexus-wiki.toml"
        legacy = b"old shipped profile"
        target = self.root / ".codex/agents" / name
        target.parent.mkdir(parents=True)
        target.write_bytes(legacy)
        hashes = {"codex": {name: hashlib.sha256(legacy).hexdigest()}}

        def invoke(*flags):
            argv = [str(self.script), "setup", "--client", "codex", *flags]
            with patch.dict(os.environ, self.env, clear=True), patch.object(sys, "argv", argv), \
                    patch.dict(main.__globals__, {"LEGACY_HASHES": hashes}), \
                    contextlib.redirect_stdout(io.StringIO()):
                return main()

        self.assertNotEqual(invoke(), 0)
        self.assertEqual(target.read_bytes(), legacy)
        self.assertEqual(invoke("--migrate-legacy", "--dry-run"), 0)
        self.assertEqual(target.read_bytes(), legacy)
        target.write_bytes(legacy + b" edited")
        self.assertNotEqual(invoke("--migrate-legacy"), 0)
        self.assertEqual(target.read_bytes(), legacy + b" edited")
        target.write_bytes(legacy)
        self.assertEqual(invoke("--migrate-legacy"), 0)
        self.assertEqual(target.read_bytes(), (self.skill / "agents/codex" / name).read_bytes())

    @unittest.skipUnless(os.environ.get("NEXUS_TEST_LEGACY_HISTORY"), "optional historical integration")
    def test_shipped_legacy_profiles(self):
        for client in ("codex", "cursor", "claude"):
            agents = self.root / ("." + client) / "agents"
            agents.mkdir(parents=True)
            for source in (self.skill / "agents" / client).iterdir():
                old = subprocess.check_output(["git", "show", "9ffcfb8:skills/nexus/agents/"
                                               + client + "/" + source.name], cwd=ROOT)
                (agents / source.name).write_bytes(old)
            result = self.invoke("setup", "--client", client, "--migrate-legacy")
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            for source in (self.skill / "agents" / client).iterdir():
                self.assertEqual((agents / source.name).read_bytes(), source.read_bytes())
