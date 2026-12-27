#!/usr/bin/env python3
"""Install, check or remove bundled Nexus agent profiles."""
import argparse
import hashlib
import json
import os
import re
from pathlib import Path

CLIENTS = {"codex": ".codex", "cursor": ".cursor", "claude": ".claude"}
ROLES = ("nexus-implementer", "nexus-mempalace", "nexus-wiki")


def digest(data):
    return hashlib.sha256(data).hexdigest()


def profile_data(root, client):
    suffix = ".toml" if client == "codex" else ".md"
    result = {}
    for role in ROLES:
        name = role + suffix
        data = (root / "agents" / client / name).read_bytes()
        text = data.decode("utf-8").replace("\r\n", "\n")
        if client == "codex":
            header = text.split("[", 1)[0]
            model = re.search(r'^model[ \t]*=[ \t]*"([^"\n]+)"[ \t]*$', header, re.M)
        else:
            if not text.startswith("---\n") or "\n---" not in text[4:]:
                raise ValueError("Invalid frontmatter: " + name)
            header = text[4:].split("\n---", 1)[0]
            model = re.search(r'^model:[ \t]*([^\s]+)[ \t]*$', header, re.M)
        if not model or model.group(1) in ('""', "''"):
            raise ValueError("Missing model: " + name)
        result[name] = data
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", nargs="?", choices=("setup", "check", "uninstall"))
    parser.add_argument("--check", action="store_true", help="Legacy read-only check")
    parser.add_argument("--client", action="append", choices=CLIENTS)
    parser.add_argument("--scope", choices=("global", "project"), default="global")
    parser.add_argument("--project-root", type=Path, default=Path.cwd())
    parser.add_argument("--dry-run", action="store_true", help="Preview profile changes")
    args = parser.parse_args()
    if args.check and args.action not in (None, "check"):
        parser.error("--check cannot be combined with a write action")
    action = args.action or ("check" if args.check else "setup")
    if action != "check" and not args.client:
        parser.error("Specify --client for setup or uninstall")
    root = Path(__file__).resolve().parent.parent
    home = Path.home()
    problems = []
    for client in dict.fromkeys(args.client or CLIENTS):
        base = (args.project_root.resolve() / CLIENTS[client]
                if args.scope == "project" else
                Path(os.environ.get("CODEX_HOME", home / ".codex")) if client == "codex"
                else home / CLIENTS[client])
        if not args.client and not base.is_dir():
            problems.append(client + ": client directory absent; specify --client to check")
            continue
        target = base / "agents"
        manifest = target / ".nexus-profiles.json"
        try:
            profiles = profile_data(root, client)
            if target.is_symlink() or manifest.is_symlink():
                raise ValueError("Refusing symlink target or manifest")
            owned = json.loads(manifest.read_text(encoding="utf-8")) if manifest.exists() else {}
            if not isinstance(owned, dict) or any(name not in profiles for name in owned):
                raise ValueError("Invalid ownership manifest")
            changes = []
            for name, data in profiles.items():
                path = target / name
                if path.is_symlink():
                    problems.append(f"{client}: symlink {path}")
                    continue
                current = path.read_bytes() if path.is_file() else None
                if action == "check":
                    if current != data:
                        problems.append(f"{client}: missing or stale {path}")
                elif action == "setup":
                    if current == data:
                        continue
                    if current is not None and owned.get(name) != digest(current):
                        problems.append(f"{client}: refusing to overwrite {path}")
                    else:
                        changes.append((path, data))
                elif name in owned:
                    if current is None:
                        changes.append((path, None))
                    elif digest(current) == owned[name]:
                        changes.append((path, None))
                    else:
                        problems.append(f"{client}: preserving modified {path}")
            if action != "check" and not problems:
                for path, data in changes:
                    print(f"{'remove' if data is None else 'install'} {path}")
                if args.dry_run:
                    continue
                for path, data in changes:
                    target.mkdir(parents=True, exist_ok=True)
                    if data is None:
                        if path.exists():
                            path.unlink()
                        owned.pop(path.name, None)
                    else:
                        path.write_bytes(data)
                        owned[path.name] = digest(data)
                    manifest.write_text(json.dumps(owned, indent=2) + "\n", encoding="utf-8")
                if action == "uninstall" and manifest.exists() and not owned:
                    manifest.unlink()
            print(f"{client}: {action} {target}")
        except (OSError, ValueError) as exc:
            problems.append(f"{client}: {exc}")
    if problems:
        print("\n".join(problems))
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
