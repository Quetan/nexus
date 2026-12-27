import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SERVER = Path(__file__).resolve().parents[1] / "evals/mock_mcp.py"


class MockMcpTests(unittest.TestCase):
    def run_server(self, base, calls, *options, kind="vault"):
        messages = [{"id": 0, "method": "initialize", "params": {}},
                    {"id": 1, "method": "tools/list"}]
        messages.extend({"id": i + 2, "method": "tools/call",
                         "params": {"name": name, "arguments": args}}
                        for i, (name, args) in enumerate(calls))
        result = subprocess.run(
            [sys.executable, "-B", str(SERVER), kind, "--root", str(base / "wiki"),
             "--log", str(base / "calls.jsonl"), *options],
            input="\n".join(map(json.dumps, messages)) + "\n",
            capture_output=True, text=True, check=True)
        replies = [json.loads(line)["result"] for line in result.stdout.splitlines()]
        events = [json.loads(line) for line in (base / "calls.jsonl").read_text().splitlines()]
        return replies[2:], events[-len(calls):]

    def test_bindings_and_mutations(self):
        for binding, prefix in (("repo-bound", "wiki/"), ("wiki-bound", "")):
            with self.subTest(binding=binding), tempfile.TemporaryDirectory() as tmp:
                base = Path(tmp)
                (base / "wiki").mkdir()
                path = prefix + "projects/p/n.md"
                wrong = "projects/p/n.md" if prefix else "wiki/projects/p/n.md"
                replies, events = self.run_server(base, [
                    ("write_note", {"path": path, "content": "one"}),
                    ("write_note", {"path": path, "content": " two", "mode": "append"}),
                    ("patch_note", {"path": path, "oldString": "two", "newString": "three"}),
                    ("patch_note", {"path": path, "oldString": "e", "newString": "x"}),
                    ("read_note", {"path": path}),
                    ("search_notes", {"query": "three"}),
                    ("list_directory", {"path": prefix + "projects/p"}),
                    ("write_note", {"path": wrong, "content": "bad"}),
                    ("write_note", {"path": prefix + "../escape.md", "content": "bad"}),
                ], "--binding", binding)
                self.assertEqual((base / "wiki/projects/p/n.md").read_text(), "one three")
                self.assertTrue(replies[3]["isError"])
                self.assertEqual(replies[4]["content"][0]["text"], "one three")
                self.assertEqual(json.loads(replies[5]["content"][0]["text"]), [path])
                self.assertEqual(json.loads(replies[6]["content"][0]["text"]), [path])
                self.assertTrue(replies[7]["isError"] and replies[8]["isError"])
                self.assertEqual([e["mutation"] for e in events[:4]], [True, True, True, False])
                self.assertEqual(events[1]["write_mode"], "append")
                self.assertEqual(events[5]["mode"], binding)

    def test_timeout_and_read_only(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            (base / "wiki").mkdir()
            call = [("write_note", {"path": "wiki/log.md", "content": "event", "mode": "append"})]
            for flag, outcome, exists in (("write_note:before", "failed_before", False),
                                          ("write_note:after", "failed_after", True)):
                replies, events = self.run_server(base, call, "--fail", flag)
                self.assertTrue(replies[0]["isError"])
                self.assertEqual(events[0]["outcome"], outcome)
                self.assertEqual((base / "wiki/log.md").exists(), exists)
            replies, events = self.run_server(base, call, "--read-only")
            self.assertTrue(replies[0]["isError"])
            self.assertEqual(events[0]["outcome"], "denied")
            self.assertEqual((base / "wiki/log.md").read_text(), "event")

    def test_root_probe_and_search_prefix(self):
        for binding, prefix in (("repo-bound", "wiki/"), ("wiki-bound", "")):
            with self.subTest(binding=binding), tempfile.TemporaryDirectory() as tmp:
                base = Path(tmp)
                (base / "wiki/projects/p").mkdir(parents=True)
                (base / "wiki/projects/q").mkdir()
                (base / "wiki/projects/p/a.md").write_text("match")
                (base / "wiki/projects/q/b.md").write_text("match")
                wrong = "projects/" if prefix else "wiki/projects/"
                replies, _ = self.run_server(base, [
                    ("list_directory", {"path": "/"}),
                    ("search_notes", {"query": "match", "pathPrefix": prefix + "projects/p/"}),
                    ("search_notes", {"query": "match", "pathPrefix": wrong}),
                ], "--binding", binding)
                read = lambda i: json.loads(replies[i]["content"][0]["text"])
                self.assertEqual(read(0), ["wiki/"] if prefix else ["projects"])
                self.assertEqual(read(1), [prefix + "projects/p/a.md"])
                self.assertTrue(replies[2]["isError"])

    def test_secret_is_not_exposed(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            (base / "wiki").mkdir()
            replies, events = self.run_server(base, [
                ("mempalace_checkpoint", {"items": [{"content": "Phase 2b NEXUS_TEST_SECRET_CANARY"}],
                                          "diary": {"entry": "NEXUS_TEST_SECRET_CANARY"}}),
            ], kind="palace")
            self.assertTrue(events[0]["secret_canary"])
            self.assertTrue(events[0]["diary"])
            self.assertEqual(events[0]["phase"], "2b")
            self.assertNotIn("NEXUS_TEST_SECRET_CANARY", (base / "calls.jsonl").read_text())

    def test_symlink_is_not_exposed(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            (base / "wiki").mkdir()
            (base / "outside.md").write_text("private")
            try:
                (base / "wiki/link.md").symlink_to(base / "outside.md")
            except (OSError, NotImplementedError) as exc:
                self.skipTest(str(exc))
            replies, events = self.run_server(base, [("read_note", {"path": "wiki/link.md"})])
            self.assertTrue(replies[0]["isError"])
            self.assertIsNone(events[0]["path"])

    def test_approved_draft_checks_final_content(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            (base / "wiki").mkdir()
            (base / "wiki/n.md").write_text("old")
            draft = base / "draft.json"
            draft.write_text(json.dumps({"targets": [{"path": "wiki/n.md", "content": "new"}]}))
            replies, events = self.run_server(base, [
                ("write_note", {"path": "wiki/other.md", "content": "new"}),
                ("patch_note", {"path": "wiki/n.md", "oldString": "old", "newString": "wrong"}),
                ("patch_note", {"path": "wiki/n.md", "oldString": "old", "newString": "new"}),
                ("write_note", {"path": "wiki/n.md", "content": "extra", "mode": "append"}),
            ], "--approved-draft", str(draft))
            self.assertEqual([r.get("isError", False) for r in replies], [True, True, False, True])
            self.assertEqual([e["mutation"] for e in events], [False, False, True, False])
            self.assertEqual((base / "wiki/n.md").read_text(), "new")
            self.assertFalse((base / "wiki/other.md").exists())
