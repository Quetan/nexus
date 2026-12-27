#!/usr/bin/env python3
"""Install, check or remove bundled Nexus agent profiles."""
import argparse
import hashlib
import json
import os
import re
import tempfile
from pathlib import Path

try:
    import tomllib
except ImportError:  # Python 3.9 and 3.10
    tomllib = None

CLIENTS = {"codex": ".codex", "cursor": ".cursor", "claude": ".claude"}
ROLES = ("nexus-implementer", "nexus-mempalace", "nexus-wiki")
# Exact bundled profiles from 9ffcfb8. Migration requires explicit opt-in.
LEGACY_HASHES = {
    "codex": {
        "nexus-implementer.toml": "0e68817527aaf5ecf6f0b4908efc29181d5a3ade56ae932c7d566b8cab1a49c5",
        "nexus-mempalace.toml": "881333ea35a5d07b5b86556119af6f6bb7792dfee4ebe88c84232bd34bf44108",
        "nexus-wiki.toml": "9963f42ac5d969a5e18698242d6fd899cc58283feb610a3fa6bbee3f8f2e7cef",
    },
    "cursor": {
        "nexus-implementer.md": "95d54716e2f2bacc60fd01c5c0e7b4448bac3313d1cf892eb8bb27b2ea2f33f4",
        "nexus-mempalace.md": "a9a9a69ae9533068a24bfd3bfdc85464585014c01deb7e97c4197f30e9db4e91",
        "nexus-wiki.md": "35db81baa9b17be597f988c26172e485d89ccac28ffed010b30b58ab671de18b",
    },
    "claude": {
        "nexus-implementer.md": "2f4613ce8ce0a0ac782e03dc0d12ef6e6544f673dd2ff033b35901a6c0f5f61f",
        "nexus-mempalace.md": "2b1a570319359a505036587a585e55553629df9becb86e2c5371b135721a4e13",
        "nexus-wiki.md": "a53a88b518a8c70b7154bfecb36f920484b633f1da5b0c1c903cb128ef452ab7",
    },
}


def digest(data):
    return hashlib.sha256(data).hexdigest()


def simple_toml(text):
    """Parse the shipped root strings and standalone multiline instructions."""
    result = {}
    lines = iter(text.splitlines())
    for line in lines:
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        match = re.fullmatch(r'([A-Za-z_][A-Za-z_0-9]*)\s*=\s*(.*?)\s*', line)
        if not match or match[1] in result:
            raise ValueError("Unsupported or duplicate TOML key")
        key, value = match.groups()
        if value == '"""':
            for part in lines:
                if part == '"""':
                    break
                if '"""' in part or "\\" in part:
                    raise ValueError("Unsupported multiline TOML")
            else:
                raise ValueError("Unterminated TOML string")
            result[key] = None
        elif value.startswith('"') and value.endswith('"') and not value.startswith('"""'):
            result[key] = json.loads(value)
        elif re.fullmatch(r"'[^']*'", value):
            result[key] = value[1:-1]
        else:
            raise ValueError("Unsupported TOML value")
    return result


def frontmatter(text):
    lines = text.splitlines()
    if not lines or lines[0] != "---":
        raise ValueError("Missing frontmatter")
    try:
        end = lines.index("---", 1)
    except ValueError:
        raise ValueError("Unterminated frontmatter") from None
    result = {}
    previous = None
    for line in lines[1:end]:
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        match = re.fullmatch(r'([A-Za-z_][\w-]*):(?:[ \t]+(.*))?', line)
        if not match:
            if line[0].isspace() and previous not in ("name", "model"):
                continue
            raise ValueError("Invalid frontmatter")
        key, value = match.groups()
        if key in result:
            raise ValueError("Duplicate frontmatter key: " + key)
        result[key] = value or ""
        previous = key
    for key in ("name", "model"):
        value = result.get(key, "").strip()
        if value.startswith('"'):
            value = json.loads(value)
        elif re.fullmatch(r"'(?:[^']|'')*'", value):
            value = value[1:-1].replace("''", "'")
        else:
            value = re.split(r"\s+#", value, maxsplit=1)[0].strip()
            if value.casefold() in ("null", "true", "false", "yes", "no", "on", "off"):
                raise ValueError("Non-string frontmatter value: " + key)
        result[key] = value
    return result


def profile_data(root, client, role):
    name = role + (".toml" if client == "codex" else ".md")
    data = (root / "agents" / client / name).read_bytes()
    text = data.decode("utf-8").replace("\r\n", "\n")
    if client == "codex":
        fields = tomllib.loads(text) if tomllib else simple_toml(text)
    else:
        fields = frontmatter(text)
    if fields.get("name") != role:
        raise ValueError("Incorrect name")
    model = fields.get("model")
    if not isinstance(model, str) or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._/\-\[\]=]*", model):
        raise ValueError("Missing or invalid model")
    return name, data


def safe_base(base):
    # Do not follow a project .codex (or other client directory) into a global install.
    if base.is_symlink() or (base / "agents").is_symlink():
        raise ValueError("Refusing symlink client or agents directory")
    if base.exists() and not base.is_dir():
        raise ValueError("Client path is not a directory")
    target = base / "agents"
    if target.exists() and not target.is_dir():
        raise ValueError("Agents path is not a directory")
    return target


def read_file(path):
    if path.is_symlink() or (path.exists() and not path.is_file()):
        raise ValueError("Refusing non-regular file: " + str(path))
    if path.exists() and path.stat().st_nlink != 1:
        raise ValueError("Refusing linked file: " + str(path))
    return path.read_bytes() if path.exists() else None


def replace_file(path, data):
    # Replace the directory entry without writing through a link.
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as tmp:
        temporary = Path(tmp.name)
        try:
            tmp.write(data)
        except OSError:
            temporary.unlink()
            raise
    try:
        os.replace(temporary, path)
    finally:
        if temporary.exists():
            temporary.unlink()


def prepare(root, client, base, project_base, action, research_only, migrate):
    target = safe_base(base)
    manifest = target / ".nexus-profiles.json"
    raw = read_file(manifest)
    owned = json.loads(raw.decode("utf-8")) if raw is not None else {}
    suffix = ".toml" if client == "codex" else ".md"
    allowed = {role + suffix for role in ROLES}
    if (not isinstance(owned, dict) or any(
            name not in allowed or not isinstance(value, str) or not re.fullmatch(r"[0-9a-f]{64}", value)
            for name, value in owned.items())):
        raise ValueError("Invalid ownership manifest")
    roles = ROLES[1:] if research_only else ROLES
    changes, problems = [], []
    for role in roles:
        try:
            name, data = profile_data(root, client, role)
            path = target / name
            current = read_file(path)
            if action == "check":
                if current != data:
                    problems.append(f"{role}: missing or stale {path}")
                if project_base is not None:
                    override = safe_base(project_base) / name
                    override_data = read_file(override)
                    if override_data is not None and override_data != data:
                        problems.append(f"{role}: stale project override {override}")
            elif action == "setup":
                legacy = migrate and current is not None and digest(current) == LEGACY_HASHES[client][name]
                if current == data and (not legacy or name in owned):
                    continue
                if current is not None and owned.get(name) != digest(current) and not legacy:
                    problems.append(f"{role}: refusing to overwrite {path}")
                else:
                    changes.append((path, data, current))
            elif name in owned:
                if current is not None and digest(current) != owned[name]:
                    problems.append(f"{role}: preserving modified {path}")
                else:
                    changes.append((path, None, current))
        except (OSError, ValueError) as exc:
            problems.append(f"{role}: {exc}")
    return target, manifest, raw, owned, changes, problems


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", nargs="?", choices=("setup", "check", "uninstall"))
    parser.add_argument("--check", action="store_true", help="Legacy read-only check")
    parser.add_argument("--client", action="append", choices=CLIENTS)
    parser.add_argument("--scope", choices=("global", "project"), default="global")
    parser.add_argument("--project-root", type=Path, default=Path.cwd())
    parser.add_argument("--dry-run", action="store_true", help="Preview profile changes")
    parser.add_argument("--research-only", action="store_true", help="Check the two research roles")
    parser.add_argument("--migrate-legacy", action="store_true", help="Replace exact known legacy profiles")
    args = parser.parse_args()
    if args.check and args.action not in (None, "check"):
        parser.error("--check cannot be combined with a write action")
    action = args.action or ("check" if args.check else "setup")
    if args.research_only and action != "check":
        parser.error("--research-only requires check")
    if args.migrate_legacy and action != "setup":
        parser.error("--migrate-legacy requires setup")
    if action != "check" and not args.client:
        parser.error("Specify --client for setup or uninstall")
    root = Path(__file__).resolve().parent.parent
    project = args.project_root.resolve()
    home = Path.home()
    plans, problems = [], []
    global_bases = {client: (Path(os.environ.get("CODEX_HOME", home / ".codex"))
                             if client == "codex" else home / CLIENTS[client])
                    for client in CLIENTS}
    for client in dict.fromkeys(args.client or CLIENTS):
        project_base = project / CLIENTS[client]
        base = project_base if args.scope == "project" else global_bases[client]
        try:
            if action != "check":
                if args.scope == "project" and any(base.resolve() == p.resolve() for p in global_bases.values()):
                    raise ValueError("Project client directory overlaps a global installation")
                if args.scope == "global" and any(base.resolve() == p.resolve()
                        for other, p in global_bases.items() if other != client):
                    raise ValueError("Client directories overlap")
            plan = prepare(root, client, base,
                           project_base if action == "check" and args.scope == "global" else None,
                           action, args.research_only, args.migrate_legacy)
            problems.extend(f"{client}: {problem}" for problem in plan[-1])
            plans.append((client, plan))
        except (OSError, ValueError) as exc:
            problems.append(f"{client}: {exc}")
    if problems:
        print("\n".join(problems))
        return 1
    for client, (target, manifest, manifest_base, owned, changes, _) in plans:
        if action == "check":
            print(f"{client}: check {target}")
            continue
        for path, data, _ in changes:
            print(f"{'remove' if data is None else 'install'} {path}")
        if args.dry_run:
            continue
        try:
            for path, data, previous in changes:
                safe_base(target.parent)
                if read_file(manifest) != manifest_base:
                    raise ValueError("Ownership manifest changed during setup")
                if read_file(path) != previous:
                    raise ValueError("Profile changed during setup: " + str(path))
                target.mkdir(parents=True, exist_ok=True)
                if data is None:
                    if previous is not None:
                        path.unlink()
                    owned.pop(path.name, None)
                else:
                    replace_file(path, data)
                    owned[path.name] = digest(data)
                manifest_base = (json.dumps(owned, indent=2) + "\n").encode("utf-8")
                replace_file(manifest, manifest_base)
            if action == "uninstall" and manifest.exists() and not owned:
                manifest.unlink()
        except (OSError, ValueError) as exc:
            print(f"{client}: {exc}")
            return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
