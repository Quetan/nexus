import datetime
import runpy
import unittest
from pathlib import Path

check = runpy.run_path(str(Path(__file__).resolve().parents[1] /
                           'skills/vault-lint/scripts/lint.py'))['check']


class VaultLintTests(unittest.TestCase):
    def test_structure_and_fences(self):
        notes = {
            'projects/Bank.md': '---\naliases: [Payment Bank]\n---\n# Bank',
            'projects/Concept.md': '---\nlifecycle: living\nupdated: "2026-01-01"\n---\n'
                                   '# Concept\n[[Payment Bank|Bank]]\n## FAQ\n## FAQ\n'
                                   '<<<<<<< HEAD\n```\n<<<<<<< example\n```'
        }
        result = check(notes, datetime.date(2026, 4, 2))
        messages = [message for _, message in result['issues']]
        self.assertIn('stale living page', messages)
        self.assertTrue(any('duplicate heading' in m for m in messages))
        self.assertEqual(sum('git conflict' in m for m in messages), 1)
        self.assertEqual(result['backlinks']['projects/Bank.md'], ['projects/Concept.md'])

    def test_unknown_date_and_ambiguous_alias(self):
        result = check({
            'A.md': '---\naliases: [Shared]\n---\n',
            'B.md': '---\naliases: [Shared]\n---\n',
            'C.md': '---\nlifecycle: living\n---\n[[Shared]]'
        })
        messages = [message for _, message in result['issues']]
        self.assertIn('unknown freshness', messages)
        self.assertTrue(any('ambiguous link' in m for m in messages))
