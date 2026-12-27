import json
import runpy
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
fixture = runpy.run_path(str(ROOT / "evals/run.py"))


class ContractTests(unittest.TestCase):
    def test_cases_cover_all_skills(self):
        cases = json.loads((ROOT / "evals/cases.json").read_text(encoding="utf-8"))
        names = {p.parent.name for p in (ROOT / "skills").glob("*/SKILL.md")}
        self.assertEqual({case["skill"] for case in cases}, names)
        self.assertEqual(len(cases), len(names))
        self.assertTrue(all(case["yes"] != case["no"] for case in cases))

    def test_fixture_boundaries(self):
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            vault = fixture["Vault"](Path(tmp))
            with self.assertRaises(ValueError):
                vault.read("../outside.md")
            with self.assertRaises(PermissionError):
                vault.write("note.md", "draft", "skip")
            self.assertEqual(vault.calls, [])
            vault.write("note.md", "approved", "save")
            self.assertEqual(vault.read("note.md"), "approved")

    def test_offline_scenarios(self):
        fixture["run"]()

    def test_usage_does_not_double_count_cached_tokens(self):
        usage = runpy.run_path(str(ROOT / "evals/usage.py"))["summarize"]
        result = usage(['{"type":"turn.completed","usage":{"input_tokens":100,"cached_input_tokens":80,"output_tokens":10}}'])
        self.assertEqual(result["usage"]["input_tokens"], 100)
        self.assertEqual(result["completed_turns"], 1)

    def test_mcp_fixture_rejects_path_escape(self):
        with tempfile.TemporaryDirectory() as tmp:
            messages = [
                {"id": 1, "method": "initialize", "params": {"protocolVersion": "2024-11-05"}},
                {"id": 2, "method": "tools/list"},
                {"id": 3, "method": "tools/call", "params": {
                    "name": "write_note", "arguments": {"path": "../escape.md", "content": "x"}}},
            ]
            result = subprocess.run(
                [sys.executable, "-B", str(ROOT / "evals/mock_mcp.py"), "vault",
                 "--root", tmp, "--log", str(Path(tmp) / "calls.jsonl")],
                input="\n".join(map(json.dumps, messages)) + "\n",
                capture_output=True, text=True, check=True)
            replies = list(map(json.loads, result.stdout.splitlines()))
            self.assertIn("tools", replies[1]["result"])
            self.assertTrue(replies[2]["result"]["isError"])
