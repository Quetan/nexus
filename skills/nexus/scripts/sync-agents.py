#!/usr/bin/env python3
"""Install the Phase 2a agent profiles for each client, or verify them.

Profiles ship inside the skill, so this works after a bare `skills add`.
Without installed profiles the research tracks silently inherit the parent
model; --check is the preflight that catches that.
"""

import argparse
import re
import shutil
from pathlib import Path


CLIENTS = (
    # client, profile dir bundled in the skill, user-level target, model pattern
    ('codex', 'codex', Path('.codex/agents'), re.compile(r'^model\s*=\s*"([^"]+)"', re.M)),
    ('cursor', 'cursor', Path('.cursor/agents'), re.compile(r'^model:\s*(\S+)', re.M)),
    ('claude', 'claude', Path('.claude/agents'), re.compile(r'^model:\s*(\S+)', re.M)),
)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true', help='Report missing or stale profiles without writing')
    parser.add_argument('--client', action='append', choices=[client[0] for client in CLIENTS],
                        help='Active client(s) to require even before the client directory exists; '
                             'default is every client already present on this machine')
    args = parser.parse_args()
    root = Path(__file__).resolve().parent.parent
    home = Path.home()
    rows = []
    problems = []
    for client, bundle, user_dir, model_re in CLIENTS:
        if args.client and client not in args.client:
            continue
        source = root / 'agents' / bundle
        target = home / user_dir
        if not source.is_dir():
            problems.append('%s: no bundled profiles at %s' % (client, source))
            continue
        if not args.client and not (home / user_dir.parts[0]).is_dir():
            rows.append((client, 'not installed', 'client absent, skipped'))
            continue
        for profile in sorted(source.iterdir()):
            text = profile.read_text()
            match = model_re.search(text)
            model = match.group(1) if match else 'MISSING model field'
            if not match:
                problems.append('%s: no model in %s' % (client, profile.name))
            installed = target / profile.name
            if args.check:
                if not installed.is_file():
                    problems.append('%s: %s not installed' % (client, installed))
                elif installed.read_text() != text:
                    problems.append('%s: %s stale' % (client, installed))
            else:
                target.mkdir(parents=True, exist_ok=True)
                shutil.copy2(str(profile), str(installed))
            rows.append((client, profile.stem, model))
    width = max([len(row[0]) for row in rows] or [6]) + 2
    for client, name, model in rows:
        print('%-*s %-18s %s' % (width, client, name, model))
    if problems:
        print('\n' + '\n'.join(problems))
        return 1
    print('\nProfiles installed and current. This reports the configured model; '
          'the client banner remains the confirmation of what ran.')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
