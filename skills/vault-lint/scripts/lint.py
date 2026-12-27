"""Check an approved local wiki root or JSON {path: content} on stdin."""
import argparse
import datetime
import json
import os
import re
import sys
import unicodedata
from collections import defaultdict
from pathlib import Path, PurePosixPath


def normalized(text):
    return " ".join(unicodedata.normalize("NFKC", text).split()).casefold()


def scalar(text):
    """Parse simple YAML scalars, including trailing comments."""
    text = text.strip()
    if text.startswith('"'):
        value, end = json.JSONDecoder().raw_decode(text)
        if not isinstance(value, str) or not re.fullmatch(r"\s*(?:#.*)?", text[end:]):
            raise ValueError
        return value
    if text.startswith("'"):
        match = re.fullmatch(r"'((?:[^']|'')*)'\s*(?:#.*)?", text)
        if not match:
            raise ValueError
        return match[1].replace("''", "'")
    text = re.split(r"\s+#", text, maxsplit=1)[0].strip()
    if not text or re.search(r"^[\[\]{}&*!|>]|:\s|\s[\[\]{}]", text):
        raise ValueError
    return text


def flow_list(text):
    # Split only outside quotes so aliases may contain commas.
    match = re.fullmatch(r"\[(.*)\]\s*(?:#.*)?", text.strip())
    if not match:
        raise ValueError
    if not match[1].strip():
        return []
    parts, start, quote, escaped = [], 0, None, False
    for i, char in enumerate(match[1]):
        if escaped:
            escaped = False
        elif quote == '"' and char == "\\":
            escaped = True
        elif quote:
            if char == quote:
                quote = None
        elif char in "\"'":
            quote = char
        elif char == ",":
            parts.append(match[1][start:i])
            start = i + 1
    if quote:
        raise ValueError
    parts.append(match[1][start:])
    return [scalar(part) for part in parts]


def metadata(lines):
    """Read the supported frontmatter subset and report anything unparsed."""
    if not lines or lines[0].strip() != "---":
        return {}, 0, []
    try:
        end = next(i for i in range(1, len(lines)) if lines[i].strip() == "---")
    except StopIteration:
        return {}, 0, ["unclosed frontmatter"]
    fields, gaps = {}, []
    i = 1
    while i < end:
        line = lines[i]
        i += 1
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        match = re.fullmatch(r"([\w-]+):[ \t]*(.*)", line)
        if not match:
            gaps.append("unsupported YAML")
            continue
        key, value = match.groups()
        if key in fields:
            gaps.append("duplicate YAML key: " + key)
            continue
        try:
            if value.startswith("["):
                fields[key] = flow_list(value)
            elif not value or value.startswith("#"):
                items = []
                while i < end:
                    item = re.fullmatch(r"[ \t]+-[ \t]+(.*)", lines[i])
                    if not item:
                        break
                    items.append(scalar(item[1]))
                    i += 1
                if not items:
                    raise ValueError
                fields[key] = items
            else:
                fields[key] = scalar(value)
        except (ValueError, TypeError):
            gaps.append("unsupported YAML value: " + key)
    return fields, end + 1, gaps


def scope(path, fields):
    parts = PurePosixPath(path).parts
    project = parts[:2] if len(parts) > 2 and parts[0] in ("projects", "library") else parts[:1] if len(parts) > 1 else ()
    kind = fields.get("type")
    if not isinstance(kind, str):
        categories = {"entities": "entity", "concepts": "concept", "topics": "topic",
                      "decisions": "decision", "tasks": "task"}
        kind = next((categories[p.casefold()] for p in reversed(parts[:-1])
                     if p.casefold() in categories), "")
    return project, normalized(kind)


def check(notes, today=None, gaps=()):
    today = today or datetime.date.today()
    issues, partial = [], list(gaps)
    names, titles, links = defaultdict(set), defaultdict(list), []
    page_names = defaultdict(list)
    kinds = {}
    if not notes:
        partial.append(("wiki", "no notes available"))
    for path, content in notes.items():
        lines = content.splitlines()
        fields, start, errors = metadata(lines)
        partial.extend((path, error) for error in errors)
        for key in ("title", "type", "lifecycle", "updated", "status"):
            if key in fields and not isinstance(fields[key], str):
                partial.append((path, "invalid YAML field: " + key))
        if "lifecycle" in fields and fields["lifecycle"] not in ("living", "frozen"):
            partial.append((path, "unknown lifecycle"))
        name = PurePosixPath(path).stem
        names[normalized(name)].add(path)
        aliases = fields.get("aliases", [])
        if isinstance(aliases, str):
            aliases = [aliases]
        if isinstance(aliases, list):
            for alias in aliases:
                names[normalized(alias)].add(path)
        title = fields.get("title")
        project, kind = scope(path, fields)
        kinds[path] = kind
        if name.casefold() not in ("00_index", "index", "log"):
            page_names[(project, kind, normalized(name))].append(path)
        if isinstance(title, str):
            names[normalized(title)].add(path)
            titles[(project, kind, normalized(title))].append(path)
        lifecycle = fields.get("lifecycle")
        if lifecycle == "living":
            updated = fields.get("updated")
            try:
                age = (today - datetime.date.fromisoformat(updated)).days
            except (ValueError, TypeError):
                age = None
            if age is None or age > 90:
                issues.append((path, "unknown freshness" if age is None else "stale living page"))
        if fields.get("status") in ("archived", "deprecated") and "archive" not in PurePosixPath(path).parts[:-1]:
            issues.append((path, "misplaced archived page"))
        def scan_links(line, number):
            if re.search(r"\[\[raw/|^#{1,6}\s+Raw Sources\b|⏳ pending|✅ ingested", line):
                issues.append((path, f"[LEGACY] Wiki Purity at {number}"))
            if "[[wiki/" in line or "](wiki/" in line:
                issues.append((path, f"stale wiki/ prefix at {number}"))
            for target in re.findall(r"\[\[([^\]]+)\]\]", line):
                target = target.replace("\\|", "|").split("|")[0].split("#")[0].strip()
                if target and not target.startswith("raw/"):
                    links.append((path, number, target))

        # Frontmatter can contain parent links. Scan parsed values, excluding YAML comments.
        for value in fields.values():
            for item in value if isinstance(value, list) else [value]:
                if "[[" in item:
                    number = next((n for n, line in enumerate(lines[1:start - 1], 2)
                                   if item in line or "[[" in line and not line.lstrip().startswith("#")), 1)
                    scan_links(item, number)
        fence, headings, sections, h1 = None, set(), {}, None
        for number, line in enumerate(lines[start:], start + 1):
            marker = re.match(r"^ {0,3}(`{3,}|~{3,})", line)
            if marker:
                token = marker[1]
                if fence is None:
                    fence = token
                elif token[0] == fence[0] and len(token) >= len(fence) and not line[marker.end():].strip():
                    fence = None
                continue
            if fence:
                continue
            if re.match(r"^(<<<<<<< |=======\s*$|>>>>>>> )", line):
                issues.append((path, f"git conflict at {number}"))
            heading = re.match(r"^(#{1,6})\s+(.+?)\s*#*\s*$", line)
            if heading:
                level, label = len(heading[1]), normalized(heading[2])
                key = (tuple(sections.get(n, "") for n in range(1, level)), level, label)
                if key in headings:
                    issues.append((path, f"duplicate heading at {number}"))
                elif level == 1 and h1 is not None and label != h1:
                    issues.append((path, f"multiple H1 headings at {number}"))
                if level == 1:
                    h1 = label
                headings.add(key)
                sections[level] = label
                for deeper in range(level + 1, 7):
                    sections.pop(deeper, None)
            scan_links(line, number)
    for (_, _, title), paths in titles.items():
        if len(paths) > 1:
            for path in paths:
                issues.append((path, f"duplicate title: {title}"))
    for (_, _, name), paths in page_names.items():
        if len(paths) > 1:
            for path in paths:
                issues.append((path, f"duplicate page name: {name}"))
    backlinks = defaultdict(set)
    for path, number, target in links:
        if target.startswith("wiki/") or ".." in PurePosixPath(target).parts or target.startswith("/"):
            issues.append((path, f"invalid link at {number}: {target}"))
            continue
        direct = target.removesuffix(".md") + ".md"
        matches = {direct} if direct in notes else names.get(normalized(target), set())
        if len(matches) != 1:
            issues.append((path, f'{"ambiguous" if matches else "unresolved"} link at {number}: {target}'))
        else:
            backlinks[next(iter(matches))].add(path)
    for path, kind in kinds.items():
        if kind != "entity":
            continue
        concepts = {p for p in backlinks[path] if kinds.get(p) == "concept"
                    and PurePosixPath(p).name not in ("00_Index.md", "index.md", "log.md")}
        hub = str(PurePosixPath(path).with_suffix("") / "00_Index.md")
        if len(concepts) >= 5 and hub not in notes:
            issues.append((path, f"hub needed: {len(concepts)} concept backlinks"))
    return {"issues": issues, "backlinks": {p: sorted(v) for p, v in backlinks.items() if v},
            "coverage": {"complete": not partial, "gaps": partial,
                         "bytes": sum(len(text.encode("utf-8")) for text in notes.values())}}


def local_notes(root):
    notes, gaps = {}, []
    def failed(error):
        gaps.append((str(error.filename), "unreadable directory"))
    for directory, dirs, files in os.walk(root, followlinks=False, onerror=failed):
        base = Path(directory)
        for name in list(dirs):
            path = base / name
            if path.is_symlink():
                gaps.append((path.relative_to(root).as_posix(), "symlink skipped"))
                dirs.remove(name)
        for name in files:
            if not name.lower().endswith(".md"):
                continue
            path = base / name
            relative = path.relative_to(root).as_posix()
            if path.is_symlink() or not path.resolve().is_relative_to(root):
                gaps.append((relative, "symlink or outside root skipped"))
                continue
            if not path.is_file():
                gaps.append((relative, "nonregular file skipped"))
                continue
            try:
                notes[relative] = path.read_bytes().decode("utf-8")
            except (OSError, UnicodeError):
                gaps.append((relative, "unreadable note"))
    return notes, gaps


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, help="Approved local wiki root; otherwise read JSON stdin")
    args = parser.parse_args()
    if args.root:
        root = args.root.resolve(strict=True)
        if not root.is_dir():
            parser.error("root must be a directory")
        notes, gaps = local_notes(root)
    else:
        notes = json.load(sys.stdin)
        if not isinstance(notes, dict) or not all(
                isinstance(k, str) and isinstance(v, str) and k and "\\" not in k
                and not PurePosixPath(k).is_absolute() and ".." not in PurePosixPath(k).parts
                for k, v in notes.items()):
            parser.error("expected a JSON object of relative paths and text")
        gaps = [("stdin", "full vault enumeration not verified")]
    print(json.dumps(check(notes, gaps=gaps), ensure_ascii=False))


if __name__ == "__main__":
    main()
