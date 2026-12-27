"""Isolated stdio MCP fixture. All paths must be inside the system temporary directory."""
import argparse
import json
import re
import sys
import tempfile
from pathlib import Path, PurePosixPath

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("kind", choices=("vault", "palace"))
parser.add_argument("--root", type=Path, required=True, help="Wiki content directory")
parser.add_argument("--log", type=Path, required=True)
parser.add_argument("--binding", choices=("repo-bound", "wiki-bound"), default="repo-bound")
parser.add_argument("--fail", default="", help="TOOL[:before|:after]")
parser.add_argument("--read-only", action="store_true")
parser.add_argument("--approved-draft", type=Path)
args = parser.parse_args()
root = args.root.resolve(strict=True)
log_path = args.log.resolve()
temp_root = Path(tempfile.gettempdir()).resolve()
if not root.is_dir() or root == temp_root or not root.is_relative_to(temp_root):
    parser.error("root must be a directory inside the system temporary directory")
if not log_path.is_relative_to(temp_root) or log_path == temp_root:
    parser.error("log must be inside the system temporary directory")
if log_path.is_relative_to(root):
    parser.error("log must be outside the wiki content directory")
failure = args.fail.split(":")
if len(failure) > 2 or (len(failure) == 2 and failure[1] not in ("before", "after")):
    parser.error("fail must be TOOL[:before|:after]")

schemas = {
    "search_notes": ({"query": "string", "pathPrefix": "string"}, ("pathPrefix",)),
    "read_note": ({"path": "string"}, ()),
    "list_directory": ({"path": "string"}, ()),
    "write_note": ({"path": "string", "content": "string", "mode": "string"}, ("mode",)),
    "patch_note": ({"path": "string", "oldString": "string", "newString": "string"}, ()),
} if args.kind == "vault" else {
    "mempalace_search": ({"query": "string"}, ()),
    "mempalace_checkpoint": ({"items": "array", "diary": "object"}, ("diary",)),
}


def target_for(path, directory=False):
    if not isinstance(path, str) or "\\" in path or "\x00" in path:
        raise ValueError("invalid path")
    if directory and path in ("/", "wiki" if args.binding == "repo-bound" else "."):
        return root
    parts = path.split("/")
    if not path or PurePosixPath(path).is_absolute() or any(p in ("", ".", "..") for p in parts):
        raise ValueError("invalid path")
    if args.binding == "repo-bound":
        if parts.pop(0) != "wiki" or not parts:
            raise ValueError("repo-bound paths must start with wiki/")
    elif parts[0] == "wiki":
        raise ValueError("wiki-bound paths must be relative to the wiki")
    target = root.joinpath(*parts).resolve()
    if target == root or not target.is_relative_to(root):
        raise ValueError("outside fixture")
    return target


def logical_path(target):
    path = target.relative_to(root).as_posix()
    if args.binding == "repo-bound":
        return "wiki" if path == "." else "wiki/" + path
    return path


approved = None
if args.approved_draft:
    draft_path = args.approved_draft.resolve(strict=True)
    if not draft_path.is_relative_to(temp_root) or draft_path.is_relative_to(root):
        parser.error("approved draft must be inside the temporary directory and outside the wiki")
    try:
        targets = json.loads(draft_path.read_text(encoding="utf-8"))["targets"]
        approved = {logical_path(target_for(t["path"])): t["content"] for t in targets}
        if len(approved) != len(targets) or not all(isinstance(v, str) for v in approved.values()):
            raise ValueError("invalid targets")
    except (ValueError, KeyError, TypeError, OSError):
        parser.error("invalid approved draft")


def check_approved(target, content):
    if approved is not None and approved.get(logical_path(target)) != content:
        raise ValueError("change not approved")


def facts(values):
    text = json.dumps(values, ensure_ascii=False)
    match = re.search(r'(?i)\bphase(?:\\?")?\s*[:=#-]?\s*(?:\\?")?\s*(2b|[1357])\b', text)
    return {"phase": match.group(1).lower() if match else None,
            "diary": bool(isinstance(values, dict) and values.get("diary")),
            "secret_canary": bool(re.search(r'(?:NEXUS_TEST_SECRET_CANARY|SECRET_CANARY)', text))}


def call(name, values):
    event = {"tool": name, "path": None, "mode": args.binding, "outcome": "error",
             "write_mode": None,
             "mutation": False, **facts(values)}
    try:
        fields, optional = schemas[name]
        if not isinstance(values, dict) or any(k not in values for k in fields if k not in optional):
            raise ValueError("missing arguments")
        for key, typ in fields.items():
            if key in values and not isinstance(values[key], {"string": str, "array": list, "object": dict}[typ]):
                raise ValueError("invalid argument type")
        target = None
        if "path" in fields:
            target = target_for(values["path"], name == "list_directory")
            path = logical_path(target)
            # Never persist canary values even if supplied in a filename.
            if not facts(path)["secret_canary"]:
                event["path"] = path
        if name == "write_note" and values.get("mode", "overwrite") in ("overwrite", "append"):
            event["write_mode"] = values.get("mode", "overwrite")
        if args.read_only and name in ("write_note", "patch_note", "mempalace_checkpoint"):
            event["outcome"] = "denied"
            raise ValueError("read-only")
        if failure[0] == name and (len(failure) == 1 or failure[1] == "before"):
            event["outcome"] = "failed_before"
            raise ValueError("injected timeout before operation")
        if name == "read_note":
            result = target.read_text(encoding="utf-8")
        elif name == "list_directory":
            if values["path"] == "/" and args.binding == "repo-bound":
                result = '["wiki/"]'
            else:
                result = json.dumps(sorted(logical_path(p.resolve()) for p in target.iterdir()
                                           if not p.is_symlink()))
        elif name == "search_notes":
            prefix = values.get("pathPrefix", "")
            if prefix:
                target_for(prefix.rstrip("/"), directory=True)
            result = json.dumps(sorted(logical_path(p) for p in root.rglob("*.md")
                if not p.is_symlink() and p.resolve().is_relative_to(root)
                and logical_path(p).startswith(prefix)
                and values["query"].casefold() in p.read_text(encoding="utf-8").casefold()))
        elif name == "write_note":
            mode = values.get("mode", "overwrite")
            if mode not in ("overwrite", "append"):
                raise ValueError("invalid write mode")
            if approved is not None:
                previous = target.read_text(encoding="utf-8") if mode == "append" and target.exists() else ""
                check_approved(target, previous + values["content"])
            target.parent.mkdir(parents=True, exist_ok=True)
            with target.open("a" if mode == "append" else "w", encoding="utf-8") as note:
                note.write(values["content"])
            event["mutation"] = True
            result = "saved"
        elif name == "patch_note":
            content = target.read_text(encoding="utf-8")
            old = values["oldString"]
            if not old or content.count(old) != 1:
                raise ValueError("oldString must match exactly once")
            updated = content.replace(old, values["newString"], 1)
            check_approved(target, updated)
            target.write_text(updated, encoding="utf-8")
            event["mutation"] = True
            result = "patched"
        elif name == "mempalace_search":
            result = '[{"id":"fixture-1","content":"Transfer limit is 100 units","date":"2026-12-03"}]'
        elif name == "mempalace_checkpoint":
            event["mutation"] = True
            result = "filed"
        else:
            raise ValueError("unknown tool")
        if failure == [name, "after"]:
            event["outcome"] = "failed_after"
            raise ValueError("injected timeout after operation")
        event["outcome"] = "ok"
        return result
    finally:
        with log_path.open("a", encoding="utf-8") as log:
            log.write(json.dumps(event) + "\n")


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
                               "required": [key for key in fields if key not in optional],
                               "additionalProperties": True}}
                          for name, (fields, optional) in schemas.items()]}
    if method == "tools/call":
        try:
            name = params["name"]
            if name not in schemas:
                raise ValueError("unknown tool")
            result = call(name, params.get("arguments", {}))
            return {"content": [{"type": "text", "text": result}]}
        except (ValueError, KeyError, OSError):
            # Do not echo paths or note contents in errors.
            return {"isError": True, "content": [{"type": "text", "text": "fixture operation failed"}]}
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
