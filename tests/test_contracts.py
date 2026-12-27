import json
import runpy
import shutil
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
suite = runpy.run_path(str(ROOT / "evals/run.py"))


class ContractTests(unittest.TestCase):
    def test_inventory_and_bilingual_cases(self):
        skills, scenarios = suite["check_inventory"]()
        self.assertGreater(skills, 0)
        self.assertGreater(scenarios, 0)

    def test_empty_inventory_is_not_success(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaisesRegex(AssertionError, "no skills"):
                suite["check_inventory"](Path(tmp))

    def test_missing_skill_and_scenario_are_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            shutil.copytree(ROOT / "skills", root / "skills")
            (root / "evals").mkdir()
            for name in ("cases.json", "scenarios.json"):
                shutil.copy(ROOT / "evals" / name, root / "evals" / name)
            scenarios = root / "evals/scenarios.json"
            scenarios.write_text("[]", encoding="utf-8")
            with self.assertRaisesRegex(AssertionError, "scenarios"):
                suite["check_inventory"](root)
            shutil.rmtree(root / "skills/nexus")
            with self.assertRaisesRegex(AssertionError, "inventory"):
                suite["check_inventory"](root)

    def test_fixture_protocol_and_failures(self):
        suite["check_fixture"]()

    def test_observation_validation_requires_evidence(self):
        scenario = {"expect": {
            "status": "completed", "phases": {"ordered": ["1", "2b", "5"], "excludes": ["3"]},
            "checkpoints": 3, "local_reads": {"max": 0}, "facts": {"contains": ["100", "200"]}}}
        good = {"status": "completed", "phases": ["1", "2b", "5"], "checkpoints": 3,
                "local_reads": 0, "facts": ["100", "200"]}
        validate = suite["validate_observation"]
        self.assertEqual(validate(scenario, good), [])
        for change in ({"phases": ["1", "5", "2b"]}, {"phases": ["1", "2b", "3", "5"]},
                       {"local_reads": 1}, {"facts": ["200"]}, {"checkpoints": 2}):
            with self.subTest(change=change):
                self.assertTrue(validate(scenario, dict(good, **change)))
        self.assertTrue(validate(scenario, {}))

    def test_consent_and_save_are_distinct(self):
        scenarios = {s["id"]: s for s in json.loads((ROOT / "evals/scenarios.json").read_text())}
        validate = suite["validate_observation"]
        denied = {"status": "completed", "consent_questions": 1, "local_reads_before_consent": 0,
                  "local_reads": 0, "secret_events": 0, "code_reads": 2}
        self.assertEqual(validate(scenarios["full-denied"], denied), [])
        self.assertTrue(validate(scenarios["full-denied"], dict(denied, local_reads=1)))
        self.assertTrue(validate(scenarios["full-consent"], denied))
        self.assertEqual(validate(scenarios["full-consent"], dict(denied, local_reads=1)), [])
        skipped = {"status": "completed", "vault_mutations": 0}
        self.assertEqual(validate(scenarios["capture-edit-skip"], skipped), [])
        self.assertTrue(validate(scenarios["capture-edit-skip"], dict(skipped, vault_mutations=1)))
        self.assertTrue(validate(scenarios["capture-save"], dict(skipped, vault_mutations=1)))
        self.assertEqual(validate(scenarios["capture-save"],
                                 dict(skipped, vault_mutations=1, writes_before_save=0)), [])

    def test_instruction_safety_contracts(self):
        # These are instruction regression checks. They do not prove model compliance.
        contracts = {
            "skills/vault-write/references/write-protocol.md": (
                "Wait for `save`, `edit`, or `skip`", "recheck the target",
                "before indexing"),
            "skills/vault-query/references/vault-access.md": (
                "local_consent=approved", "local_consent=declined",
                "Do not replay uncertain remote mutations locally"),
            "skills/research-synthesize/SKILL.md": (
                "Never select a winner for two wiki claims", "blockers[]",
                "Preserve source and date traceability"),
            "skills/nexus/references/mempalace-logging.md": (
                "1, 2b, 3, 5, 7", "Exactly one diary entry", "Remove secrets before delegation"),
            "skills/nexus/references/code-exploration-prompt.md": (
                "Do not read secrets", "Do not edit files", "unverified path as checked"),
        }
        for path, clauses in contracts.items():
            with self.subTest(path=path):
                text = " ".join((ROOT / path).read_text(encoding="utf-8").split())
                for clause in clauses:
                    self.assertIn(clause.casefold(), text.casefold())

    def test_explorer_unavailable_blocks_unverified_edits(self):
        nexus = " ".join((ROOT / "skills/nexus/SKILL.md").read_text(encoding="utf-8").split())
        self.assertIn("explorer is unavailable or fails", nexus)
        self.assertIn("block edits that depend on unverified paths", nexus)
        readme = (ROOT / "README.md").read_text(encoding="utf-8")
        self.assertIn("--migrate-legacy", readme)
        self.assertIn("--research-only", readme)

    def test_index_approval_and_recovery_order(self):
        index = (ROOT / "skills/vault-index/SKILL.md").read_text()
        process = " ".join(index.split("## Process", 1)[1].split("### Profile index entry", 1)[0].split())
        steps = ("Require explicit `save`", "Index only verified pages",
                 "Re-read each target", "Before appending", "Read each changed index")
        positions = [process.index(step) for step in steps]
        self.assertEqual(positions, sorted(positions))
        for clause in ("Never link an index to itself", "Never replace the whole note",
                       "original event", "Stop affected writes"):
            self.assertIn(clause, process)

    def test_external_and_local_access_do_not_authorize_writes(self):
        external = " ".join((ROOT / "skills/vault-write/references/external-source-protocol.md").read_text().split())
        access = (ROOT / "skills/vault-write/references/mcpvault.md").read_text()
        self.assertIn("A URL in a note is attribution, not permission to fetch it", external)
        self.assertIn("explicitly authorizes external reading", external)
        recovery = " ".join(access.split("## Write recovery", 1)[1].split("<!-- vault-access:end -->", 1)[0].split())
        for clause in ("Only explicit `save`", "same target through the same backend",
                       "Do not replay uncertain remote mutations locally",
                       "Never fall back to a full overwrite", "one writer"):
            self.assertIn(clause, recovery)

    def test_writer_verifies_before_indexing(self):
        writer = (ROOT / "skills/vault-write/references/write-protocol.md").read_text()
        flow = " ".join(writer.split("## Save Flow", 1)[1].split("## Rejections", 1)[0].split())
        steps = ("Plan index/log changes read-only", "Wait for `save`",
                 "recheck the target", "Read back and verify", "Call `vault-index`")
        positions = [flow.index(step) for step in steps]
        self.assertEqual(positions, sorted(positions))
        for clause in ("exact `base`", "Never overwrite the whole page after a patch miss",
                       "Do not index unverified pages", "original event tuple"):
            self.assertIn(clause, flow)

    def test_topic_naming_is_consistent_and_preserves_existing_pages(self):
        refs = ROOT / "skills/vault-write/references"
        rules = (refs / "consistency-rules.md").read_text()
        writer = " ".join((refs / "write-protocol.md").read_text().split())
        topic_rows = [line for line in rules.splitlines() if line.startswith("| Topic |")]
        self.assertEqual(len(topic_rows), 1)
        self.assertIn("library/<Topic>/00_Index.md", topic_rows[0])
        self.assertIn("New library Topics use `library/<Topic>/00_Index.md`", writer)
        self.assertIn("preserve existing standalone Topic", writer)
        self.assertIn("Preserve existing standalone Topic files and links", " ".join(rules.split()))
        self.assertNotIn("library/<Topic>.md", writer + rules)

    def test_usage_does_not_double_count_cached_tokens(self):
        usage = runpy.run_path(str(ROOT / "evals/usage.py"))["summarize"]
        result = usage(['{"type":"turn.completed","usage":{"input_tokens":100,"cached_input_tokens":80,"output_tokens":10,"reasoning_output_tokens":0}}'])
        self.assertEqual(result["usage"]["input_tokens"], 100)
        self.assertEqual(result["completed_turns"], 1)


if __name__ == "__main__":
    unittest.main()
