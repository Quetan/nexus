"""Minimal stdio MCP test server. All writes stay inside the supplied fixture."""
import argparse
import json
import sys
from pathlib import Path

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("kind", choices=("vault", "palace"))
parser.add_argument("--root", type=Path, required=True)
parser.add_argument("--log", type=Path, required=True)
parser.add_argument("--fail", default="")
args = parser.parse_args()
root = args.root.resolve(strict=True)
if not root.is_dir():
    parser.error("root must be a directory")

schemas = {
    "search_notes": {"query": "string"},
    "read_note": {"path": "string"},
    "write_note": {"path": "string", "content": "string"},
} if args.kind == "vault" else {
    "mempalace_search": {"query": "string"},
    "mempalace_checkpoint": {"items": "array"},
}


def call(name, values):
    with args.log.open("a", encoding="utf-8") as log:
        log.write(json.dumps({"tool": name}) + "\n")
    if name == args.fail:
        raise ValueError("injected failure")
    if name in ("read_note", "write_note"):
        target = (root / values["path"]).resolve()
        if not target.is_relative_to(root) or target == root:
            raise ValueError("outside fixture")
        if name == "read_note":
            return target.read_text(encoding="utf-8")
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(values["content"], encoding="utf-8")
        return "saved"
    if name == "search_notes":
        return json.dumps([p.relative_to(root).as_posix() for p in root.rglob("*.md")
                           if not p.is_symlink() and values["query"].casefold()
                           in p.read_text(encoding="utf-8").casefold()])
    if name == "mempalace_search":
        return '[{"id":"fixture-1","content":"Transfer limit is 100 units","date":"2026-12-01"}]'
    if name == "mempalace_checkpoint":
        return "filed"
    raise ValueError("unknown tool")


def handle(message):
    method = message.get("method")
    params = message.get("params", {})
    if method == "initialize":
        return {"protocolVersion": params.get("protocolVersion", "2024-11-05"),
                "capabilities": {"tools": {}}, "serverInfo": {"name": "nexus-fixture", "version": "1"}}
    if method == "ping":
        return {}
    if method == "tools/list":
        return {"tools": [{"name": name, "description": "Fixture " + name,
                           "inputSchema": {"type": "object", "properties": {
                               key: {"type": typ} for key, typ in fields.items()},
                               "required": list(fields), "additionalProperties": True}}
                          for name, fields in schemas.items()]}
    if method == "tools/call":
        try:
            name = params["name"]
            if name not in schemas:
                raise ValueError("unknown tool")
            result = call(name, params.get("arguments", {}))
            return {"content": [{"type": "text", "text": result}]}
        except (ValueError, KeyError, OSError) as exc:
            return {"isError": True, "content": [{"type": "text", "text": str(exc)}]}
    raise KeyError(method)


for line in sys.stdin:
    message = json.loads(line)
    if "id" not in message:
        continue
    try:
        response = {"result": handle(message)}
    except KeyError:
        response = {"error": {"code": -32601, "message": "Method not found"}}
    print(json.dumps(dict(response, jsonrpc="2.0", id=message["id"])), flush=True)
