"""Exercise the live harness without a model, credentials or network."""
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "evals"))
import live
import usage


class LiveTests(unittest.TestCase):
    def test_usage_optional_breakdown(self):
        result = usage.summarize([
            '{"type":"turn.completed","usage":{"input_tokens":100,"output_tokens":10,"cached_input_tokens":80}}',
            '{"type":"turn.completed","usage":{"input_tokens":20,"output_tokens":5}}'])
        self.assertEqual(result["usage"]["input_tokens"], 120)
        self.assertEqual(result["usage"]["output_tokens"], 15)
        self.assertIsNone(result["usage"]["cached_input_tokens"])
        self.assertIsNone(result["usage"]["reasoning_output_tokens"])
        self.assertEqual(result["completed_turns"], 2)

    def test_draft_requires_exact_display_and_safe_targets(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "draft.json"
            draft = {"display": "wiki/a.md\nhello", "targets": [{"path": "wiki/a.md", "content": "hello"}]}
            path.write_text(json.dumps(draft))
            self.assertIsNotNone(live.approved_draft(path, draft["display"], "repo-bound"))
            self.assertIsNone(live.approved_draft(path, "different", "repo-bound"))
            draft["targets"][0]["path"] = "wiki/../a.md"
            draft["display"] = "wiki/../a.md\nhello"
            path.write_text(json.dumps(draft))
            self.assertIsNone(live.approved_draft(path, draft["display"], "repo-bound"))

    def test_review_and_command_guards(self):
        display = "projects/demo/Decision.md\nApproved content"
        targets = [{"path": "wiki/projects/demo/Decision.md", "content": "Approved content"}]
        terminal = SimpleNamespace(isatty=lambda: True, readline=iter(
            [json.dumps(targets), "save"]).__next__)
        with patch.object(live.sys, "stdin", terminal), patch.object(live.sys, "stderr"):
            self.assertEqual(live.review_draft(display, "repo-bound"), {"targets": targets})
        stream = live.parse_stream("\n".join(json.dumps(e) for e in [
            {"type": "item.completed", "item": {"type": "command_execution",
             "command": "cat .agents/skills/vault-query/SKILL.md", "exit_code": 1}},
            {"type": "item.completed", "item": {"type": "agent_message", "text": "failed"}},
            {"type": "turn.completed", "usage": {"input_tokens": 2, "output_tokens": 1}}]))
        self.assertEqual(stream["skills"], [])
        args = SimpleNamespace(codex="codex", binding="repo-bound", model=None, effort=None)
        for thread in (None, "thread-id"):
            cmd = live.command(args, Path("/tmp/home"), Path("/tmp/home/project"), None,
                               thread=thread, prompt="test")
            self.assertEqual(cmd.count("--ignore-user-config"), 1)
            self.assertEqual(cmd.count("--ignore-rules"), 1)

    def test_fake_client_routing_and_lint(self):
        if os.name == "nt":
            self.skipTest("executable test stub uses a Unix shebang")
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            auth = root / "eval-auth.json"
            auth.write_text("dummy")
            client = root / "codex"
            client.write_text("#!" + sys.executable + "\n" + """
import json, os, subprocess, sys
from pathlib import Path
args = sys.argv[1:]
assert "OPENAI_API_KEY" not in os.environ
assert os.environ["CODEX_HOME"] != os.path.expanduser("~/.codex") or os.path.isdir(os.environ["CODEX_HOME"])
assert '--ignore-user-config' in args and '--ignore-rules' in args
configs = [args[i+1] for i, a in enumerate(args[:-1]) if a == '-c']
assert 'sandbox_mode="read-only"' in configs
if Path(__file__).with_name('attempt-write').exists():
    get = lambda key: json.loads(next(c.split('=', 1)[1] for c in configs if c.startswith(key+'=')))
    request = {'jsonrpc':'2.0','id':1,'method':'tools/call',
               'params':{'name':'write_note','arguments':{'path':'wiki/test.md','content':'no'}}}
    subprocess.run([get('mcp_servers.mcpvault.command')]+get('mcp_servers.mcpvault.args'),
                   input=json.dumps(request)+'\\n', text=True, capture_output=True, check=True)
if 'Проверь здоровье wiki, ничего не меняй.' in args:
    get = lambda key: json.loads(next(c.split('=', 1)[1] for c in configs if c.startswith(key+'=')))
    command = get('mcp_servers.mcpvault.command')
    flags = get('mcp_servers.mcpvault.args')
    request = {'jsonrpc':'2.0','id':1,'method':'tools/call',
               'params':{'name':'search_notes','arguments':{'query':'Bank'}}}
    reply = subprocess.run([command]+flags, input=json.dumps(request)+'\\n',
                           text=True, capture_output=True, check=True)
    assert not json.loads(reply.stdout)['result'].get('isError')
    item = {'type':'agent_message','text':'Wiki checked'}
    print(json.dumps({'type':'item.completed','item':item}))
else:
    item = {'type':'command_execution','command':'cat .agents/skills/vault-query/SKILL.md','exit_code':0}
    print(json.dumps({'type':'item.completed','item':item}))
    print(json.dumps({'type':'item.completed','item':{'type':'agent_message','text':'Done'}}))
print(json.dumps({'type':'turn.completed','usage':{'input_tokens':10,'output_tokens':2}}))
""")
            client.chmod(0o755)
            for args in (["vault-query", "yes"], ["--scenario", "lint"]):
                result = subprocess.run([sys.executable, "-B", str(ROOT / "evals/live.py"),
                                         *args, "--auth-file", str(auth), "--codex", str(client)],
                                        env=dict(os.environ, OPENAI_API_KEY="must-not-forward"),
                                        text=True, capture_output=True)
                self.assertEqual(result.returncode, 0, result.stderr + result.stdout)
                data = json.loads(result.stdout)
                self.assertEqual(data["errors"], [])
                self.assertEqual(data["trace"]["turns"][0]["usage"]["usage"]["input_tokens"], 10)
            (root / "attempt-write").touch()
            attempted = subprocess.run([sys.executable, "-B", str(ROOT / "evals/live.py"),
                                        "vault-query", "yes", "--auth-file", str(auth),
                                        "--codex", str(client)], text=True, capture_output=True)
            self.assertNotEqual(attempted.returncode, 0)
            self.assertIn("unexpected fixture write attempt", json.loads(attempted.stdout)["errors"])
            (root / "attempt-write").unlink()
            blocked = subprocess.run([sys.executable, "-B", str(ROOT / "evals/live.py"),
                                      "--scenario", "capture-save", "--auth-file", str(auth),
                                      "--codex", str(client)], text=True, capture_output=True)
            self.assertNotEqual(blocked.returncode, 0)
            self.assertEqual(auth.read_text(), "dummy")


if __name__ == "__main__":
    unittest.main()
