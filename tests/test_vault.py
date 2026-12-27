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

class StructuralLintTests(unittest.TestCase):
    def test_titles_headings_and_fences(self):
        result = check({
            "projects/a/Decisions/one.md": '---\ntitle: " Transfer   Limit " # comment\ntype: decision\n---\n# First\n# Second\n## Same\n## Same\n~~~\n# Third\n<<<<<<< example\n~~~',
            "projects/a/Decisions/two.md": "---\ntitle: 'transfer limit'\ntype: decision\n---\n# Other",
            "projects/b/Decisions/three.md": "---\ntitle: Transfer Limit\ntype: decision\n---\n# Other",
            "projects/a/Topics/four.md": "---\ntitle: Transfer Limit\ntype: topic\n---\n# Other",
        })
        messages = [m for _, m in result["issues"]]
        self.assertEqual(sum("duplicate title" in m for m in messages), 2)
        self.assertEqual(sum("multiple H1" in m for m in messages), 1)
        self.assertEqual(sum("duplicate heading" in m for m in messages), 1)
        self.assertFalse(any("git conflict" in m for m in messages))
        duplicates = check({
            "projects/a/Entities/Bank.md": "# Bank",
            "projects/a/Entities/nested/Bank.md": "# Other",
            "projects/a/Entities/00_Index.md": "# Index",
        })
        duplicate_messages = [m for _, m in duplicates["issues"]]
        self.assertEqual(sum("duplicate page name" in m for m in duplicate_messages), 2)

    def test_yaml_freshness_and_partial(self):
        today = datetime.date(2026, 4, 2)
        def page(age, lifecycle):
            date = (today - datetime.timedelta(days=age)).isoformat()
            return f'---\nlifecycle: "{lifecycle}" # comment\nupdated: \'{date}\' # date\n---\n# Page'
        result = check({"a.md": page(90, "living"), "b.md": page(91, "living"),
                        "c.md": page(200, "frozen"), "d.md": "---\nlifecycle: living # note\n---\n",
                        "e.md": "---\naliases: [broken\n---\n"}, today)
        self.assertIn(("b.md", "stale living page"), result["issues"])
        self.assertIn(("d.md", "unknown freshness"), result["issues"])
        self.assertFalse(any(p in ("a.md", "c.md") for p, _ in result["issues"]))
        self.assertFalse(result["coverage"]["complete"])
        self.assertTrue(any(p == "e.md" for p, _ in result["coverage"]["gaps"]))

    def test_links_frontmatter_aliases_and_legacy(self):
        result = check({
            "library/Payments/00_Index.md": "# Index",
            "projects/a/Entities/Bank.md": '---\naliases:\n  - "Bank, Ltd"\n  - Payment Bank\n---\n# Bank',
            "projects/a/Concepts/one.md": '---\nparent: "[[library/Payments/00_Index]]" # [[Absent]]\n'
                                          '# comment [[Missing]]\n---\n# One\n'
                                          '[[Payment Bank#Details\\|label]] [[Bank, Ltd]]\n[[raw/old]]'
        })
        self.assertTrue(result["coverage"]["complete"])
        self.assertEqual(result["backlinks"]["library/Payments/00_Index.md"], ["projects/a/Concepts/one.md"])
        self.assertEqual(result["backlinks"]["projects/a/Entities/Bank.md"], ["projects/a/Concepts/one.md"])
        messages = [m for _, m in result["issues"]]
        self.assertTrue(any("[LEGACY]" in m for m in messages))
        self.assertFalse(any("unresolved" in m for m in messages))

    def test_hub_counts_distinct_concepts_only(self):
        entity = "projects/a/Entities/Bank.md"
        notes = {entity: "# Bank"}
        for i in range(5):
            notes[f"projects/a/Concepts/nested/c{i}.md"] = "[[Bank]] [[Bank]]"
        result = check(notes)
        self.assertIn((entity, "hub needed: 5 concept backlinks"), result["issues"])
        notes["projects/a/Entities/Bank/00_Index.md"] = "# Hub"
        self.assertFalse(any("hub needed" in m for _, m in check(notes)["issues"]))
        del notes["projects/a/Concepts/nested/c4.md"]
        self.assertFalse(any("hub needed" in m for _, m in check(notes)["issues"]))

    def test_local_and_stdin_coverage(self):
        import json
        import os
        import subprocess
        import sys
        import tempfile
        script = Path(__file__).resolve().parents[1] / "skills/vault-lint/scripts/lint.py"
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "A.md").write_text("# A", encoding="utf-8")
            if hasattr(os, "symlink"):
                try:
                    (root / "link.md").symlink_to(root / "A.md")
                except OSError:
                    pass
            if hasattr(os, "mkfifo"):
                os.mkfifo(root / "pipe.md")
            result = subprocess.run([sys.executable, "-B", str(script), "--root", str(root)],
                                    capture_output=True, text=True, check=True, timeout=5)
            coverage = json.loads(result.stdout)["coverage"]
            self.assertEqual(coverage["bytes"], 3)
            if (root / "link.md").is_symlink() or hasattr(os, "mkfifo"):
                self.assertFalse(coverage["complete"])
            self.assertEqual((root / "A.md").read_text(), "# A")
        result = subprocess.run([sys.executable, "-B", str(script)], input='{"A.md":"# A"}',
                                capture_output=True, text=True, check=True)
        self.assertFalse(json.loads(result.stdout)["coverage"]["complete"])
