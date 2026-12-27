"""Check an approved local wiki root or JSON {path: content} on stdin."""
import argparse
import datetime
import json
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path, PurePosixPath


def check(notes, today=None):
    today = today or datetime.date.today()
    issues = []
    names = defaultdict(set)
    links = []
    for path, content in notes.items():
        name = PurePosixPath(path).stem
        names[name].add(path)
        meta = re.match(r'^---\s*\n(.*?)\n---(?:\n|$)', content, re.S)
        fields = meta.group(1) if meta else ''
        for alias in re.findall(r'^aliases:\s*\[([^\]]*)\]', fields, re.M):
            for item in alias.split(','):
                if item.strip().strip("\"'"):
                    names[item.strip().strip("\"'")].add(path)
        block = re.search(r'^aliases:[ \t]*\n((?:[ \t]+-[^\n]*\n?)+)', fields, re.M)
        if block:
            for alias in re.findall(r'^\s*-\s*(.+)$', block.group(1), re.M):
                names[alias.strip().strip("\"'")].add(path)
        if re.search(r'^lifecycle:\s*living\s*$', fields, re.M):
            updated = re.search(r'^updated:\s*["\']?(\d{4}-\d\d-\d\d)', fields, re.M)
            try:
                age = (today - datetime.date.fromisoformat(updated.group(1))).days if updated else None
            except ValueError:
                age = None
            if age is None or age > 90:
                issues.append((path, 'unknown freshness' if age is None else 'stale living page'))
        fence = None
        headings = set()
        sections = {}
        for number, line in enumerate(content.splitlines(), 1):
            marker = re.match(r'^\s*(`{3,}|~{3,})', line)
            if marker:
                token = marker.group(1)
                if fence is None:
                    fence = token
                elif token[0] == fence[0] and len(token) >= len(fence):
                    fence = None
                continue
            if fence:
                continue
            if re.match(r'^(<<<<<<< |=======\s*$|>>>>>>> )', line):
                issues.append((path, f'git conflict at {number}'))
            heading = re.match(r'^(#{1,6})\s+(.+?)\s*#*\s*$', line)
            if heading:
                level, title = len(heading.group(1)), heading.group(2).casefold()
                key = (tuple(sections.get(n, '') for n in range(1, level)), level, title)
                if key in headings:
                    issues.append((path, f'duplicate heading at {number}'))
                headings.add(key)
                sections[level] = title
                for deeper in range(level + 1, 7):
                    sections.pop(deeper, None)
            for target in re.findall(r'\[\[([^\]]+)\]\]', line):
                target = target.replace('\\|', '|').split('|')[0].split('#')[0].strip()
                if target:
                    links.append((path, number, target))
    backlinks = defaultdict(set)
    for path, number, target in links:
        if target.startswith('wiki/') or '..' in PurePosixPath(target).parts:
            issues.append((path, f'invalid link at {number}: {target}'))
            continue
        direct = target.removesuffix('.md') + '.md'
        matches = {direct} if direct in notes else names.get(target, set())
        if len(matches) != 1:
            issues.append((path, f'{"ambiguous" if matches else "unresolved"} link at {number}: {target}'))
        else:
            backlinks[next(iter(matches))].add(path)
    titles = Counter((str(PurePosixPath(p).parent), PurePosixPath(p).stem.casefold()) for p in notes)
    for (directory, title), count in titles.items():
        if count > 1:
            issues.append((directory, f'duplicate filename: {title}'))
    return {'issues': issues, 'backlinks': {p: sorted(v) for p, v in backlinks.items()}}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', type=Path, help='Approved local wiki root; otherwise read JSON stdin')
    args = parser.parse_args()
    if args.root:
        root = args.root.resolve(strict=True)
        if not root.is_dir():
            parser.error('root must be a directory')
        notes = {}
        for path in root.rglob('*.md'):
            if path.is_symlink() or not path.resolve().is_relative_to(root):
                continue
            notes[path.relative_to(root).as_posix()] = path.read_text(encoding='utf-8')
    else:
        notes = json.load(sys.stdin)
        if not isinstance(notes, dict) or not all(isinstance(k, str) and isinstance(v, str)
                                                 for k, v in notes.items()):
            parser.error('expected a JSON object of paths and text')
    print(json.dumps(check(notes), ensure_ascii=False))


if __name__ == '__main__':
    main()
