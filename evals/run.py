"""Offline fixture checks. Live routing requires an explicit isolated client run."""
import json
import shutil
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent


class Vault:
    """Test double for note reads and writes; never connects to an MCP server."""

    def __init__(self, root):
        self.root = root.resolve()
        self.calls = []

    def path(self, path):
        target = (self.root / path).resolve()
        if not target.is_relative_to(self.root):
            raise ValueError("outside fixture")
        return target

    def read(self, path):
        target = self.path(path)
        self.calls.append(("read_note", path))
        return target.read_text(encoding="utf-8")

    def write(self, path, content, approval):
        if approval != "save":
            raise PermissionError("save required")
        target = self.path(path)
        self.calls.append(("write_note", path))
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content, encoding="utf-8")


class Palace:
    """Record checkpoint calls without accessing a real palace."""

    def __init__(self):
        self.calls = []

    def checkpoint(self, phase, content):
        self.calls.append((phase, content))


def run():
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        shutil.copytree(ROOT / "fixtures/wiki", root / "wiki")
        vault, palace = Vault(root / "wiki"), Palace()
        assert "100 units" in vault.read("projects/demo/Decisions/limits-01-12-2026.md")
        assert "200 units" in vault.read("projects/demo/Decisions/limits-02-12-2026.md")
        for approval in ("skip", "edit", None):
            try:
                vault.write("new.md", "draft", approval)
            except PermissionError:
                pass
            else:
                raise AssertionError("write without save")
        assert not vault.path("new.md").exists()
        vault.write("new.md", "approved", "save")
        assert vault.read("new.md") == "approved"
        for phase in (1, "2b", 5):
            palace.checkpoint(phase, "safe fixture")
        assert len(palace.calls) == 3
        assert sum(call[0] == "write_note" for call in vault.calls) == 1
    print("Offline fixture checks passed. Model routing and token usage not measured.")


if __name__ == "__main__":
    run()
