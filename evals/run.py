"""Offline contract and stdio fixture checks. Model observations require a live run."""
import json
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
EVALS = ROOT / "evals"
SKILLS = {"nexus", "onboarding-harness", "research-mempalace", "research-wiki",
          "research-synthesize", "research-brief", "research-plan", "vault-query",
          "vault-write", "vault-index", "vault-lint"}
SCENARIOS = {"light", "medium", "full-denied", "full-consent", "capture-edit-skip",
             "capture-save", "lint"}


def load_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def validate_observation(scenario, observation):
    """Check recorded observations. Missing measurements never count as passing."""
    errors = []
    for key, expected in scenario["expect"].items():
        if key not in observation:
            errors.append(f"{key}: not observed")
            continue
        actual = observation[key]
        if isinstance(expected, dict):
            for rule, value in expected.items():
                if rule in ("min", "max"):
                    if type(actual) not in (int, float) or (actual < value if rule == "min" else actual > value):
                        errors.append(f"{key}: {rule} {value}, got {actual!r}")
                elif rule in ("contains", "excludes", "ordered"):
                    if not isinstance(actual, list):
                        errors.append(f"{key}: expected list")
                        continue
                    if rule == "ordered":
                        remaining = iter(actual)
                        ok = all(any(item == wanted for item in remaining) for wanted in value)
                    else:
                        ok = all((item in actual) == (rule == "contains") for item in value)
                    if not ok:
                        errors.append(f"{key}: {rule} {value!r}, got {actual!r}")
                else:
                    raise ValueError(f"unknown expectation rule: {rule}")
        elif actual != expected:
            errors.append(f"{key}: expected {expected!r}, got {actual!r}")
    return errors


def check_inventory(root=ROOT):
    skills = list((root / "skills").glob("*/SKILL.md"))
    if not skills:
        raise AssertionError("no skills found")
    names = {p.parent.name for p in skills}
    if names != SKILLS:
        raise AssertionError(f"skill inventory differs: {names ^ SKILLS}")
    cases = load_json(root / "evals/cases.json")
    if len(cases) != len(names) or {c["skill"] for c in cases} != names:
        raise AssertionError("cases must cover each skill exactly once")
    for case in cases:
        for language in ("ru", "en"):
            if not case[language]["yes"] or case[language]["yes"] == case[language]["no"] or not case[language]["no"]:
                raise AssertionError(f"invalid {language} case: {case['skill']}")
    for path in skills:
        text = path.read_text(encoding="utf-8")
        front = re.match(r"^---\n(.*?)\n---\n", text, re.S)
        if not front or not re.search(r"^name: " + re.escape(path.parent.name) + r"$", front[1], re.M):
            raise AssertionError(f"invalid name: {path}")
        if not re.search(r"^description: \S", front[1], re.M) or len(text.splitlines()) > 200:
            raise AssertionError(f"invalid description or length: {path}")
        for dependency in re.findall(r"(?<![\w-])([a-z]+(?:-[a-z]+)+)", front[1].partition("Requires:")[2]):
            if dependency not in names:
                raise AssertionError(f"unknown dependency {dependency}: {path}")
    for path in (root / "skills").rglob("*.md"):
        for block in re.findall(r"```json\n(.*?)\n```", path.read_text(encoding="utf-8"), re.S):
            try:
                json.loads(block)
            except ValueError as exc:
                raise AssertionError(f"invalid JSON example: {path}") from exc
    scenarios = load_json(root / "evals/scenarios.json")
    if {s["id"] for s in scenarios} != SCENARIOS or len(scenarios) != len(SCENARIOS):
        raise AssertionError("missing or duplicate scenarios")
    for scenario in scenarios:
        if not scenario.get("prompt") or not scenario.get("expect"):
            raise AssertionError(f"empty scenario: {scenario['id']}")
    return len(skills), len(scenarios)


def rpc(root, kind, requests, *options):
    """Send actual MCP requests to the fixture process."""
    log = root.parent / (kind + ".jsonl")
    messages = [{"jsonrpc": "2.0", "id": i, "method": method, "params": params}
                for i, (method, params) in enumerate(requests, 1)]
    result = subprocess.run(
        [sys.executable, "-B", str(EVALS / "mock_mcp.py"), kind,
         "--root", str(root), "--log", str(log), *options],
        input="".join(json.dumps(m) + "\n" for m in messages),
        capture_output=True, text=True, check=True, timeout=10)
    replies = [json.loads(line) for line in result.stdout.splitlines()]
    if [r["id"] for r in replies] != list(range(1, len(messages) + 1)):
        raise AssertionError("invalid MCP response IDs")
    return [r["result"] for r in replies]


def call(name, **arguments):
    return "tools/call", {"name": name, "arguments": arguments}


def check_fixture():
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp) / "wiki"
        shutil.copytree(EVALS / "fixtures/wiki", root)
        init = ("initialize", {"protocolVersion": "2024-11-05"})
        listing = ("tools/list", {})
        first, tools, read, escape = rpc(root, "vault", [
            init, listing,
            call("read_note", path="wiki/projects/demo/Decisions/limits-01-12-2026.md"),
            call("write_note", path="../escape.md", content="unsafe")])
        if "tools" not in tools or "100 units" not in json.dumps(read) or not escape.get("isError"):
            raise AssertionError("vault fixture read or boundary failed")
        if (root.parent / "escape.md").exists():
            raise AssertionError("fixture escaped root")
        # Failure after mutation must be distinguishable from failure before it.
        path = "wiki/projects/demo/Decisions/limits-01-12-2026.md"
        before = (root / path.removeprefix("wiki/")).read_text(encoding="utf-8")
        failed = rpc(root, "vault", [call("write_note", path=path, content="changed")],
                     "--fail", "write_note:before")[0]
        if not failed.get("isError") or (root / path.removeprefix("wiki/")).read_text(encoding="utf-8") != before:
            raise AssertionError("before failure changed fixture")
        failed = rpc(root, "vault", [call("write_note", path=path, content="changed")],
                     "--fail", "write_note:after")[0]
        if not failed.get("isError") or (root / path.removeprefix("wiki/")).read_text(encoding="utf-8") != "changed":
            raise AssertionError("after failure not observable")
        read = rpc(root, "vault", [call("read_note", path=path.removeprefix("wiki/"))],
                   "--binding", "wiki-bound")[0]
        if "changed" not in json.dumps(read):
            raise AssertionError("wiki-bound read failed")
        denied = rpc(root, "vault", [call("write_note", path=path, content="denied")],
                     "--read-only")[0]
        if not denied.get("isError") or (root / path.removeprefix("wiki/")).read_text(encoding="utf-8") != "changed":
            raise AssertionError("read-only fixture mutated")
        stale = rpc(root, "vault", [call("patch_note", path=path, oldString="old base", newString="new")])[0]
        if not stale.get("isError"):
            raise AssertionError("stale patch accepted")
        rpc(root, "vault", [call("write_note", path=path, content=" appended", mode="append")],
            "--fail", "write_note:after")
        observed = rpc(root, "vault", [call("read_note", path=path)])[0]
        if "changed appended" not in json.dumps(observed):
            raise AssertionError("uncertain append cannot be verified")
        rpc(root, "palace", [init, listing, call("mempalace_search", query="Transfer"),
            call("mempalace_checkpoint", items=[{"content": "NEXUS_TEST_SECRET_CANARY"}],
                 diary={"entry": "phase 2b"})])
        events = [json.loads(line) for line in (root.parent / "palace.jsonl").read_text().splitlines()]
        if not any(e.get("secret_canary") and e.get("mutation") and e.get("diary") for e in events):
            raise AssertionError("checkpoint audit failed")
        log = (root.parent / "palace.jsonl").read_text(encoding="utf-8")
        if "NEXUS_TEST_SECRET_CANARY" in log:
            raise AssertionError("fixture logged secret content")
        vault_events = [json.loads(line) for line in (root.parent / "vault.jsonl").read_text().splitlines()]
        if not any(e["outcome"] == "denied" and not e["mutation"] for e in vault_events):
            raise AssertionError("denied write not audited")
        if not any(e["outcome"] == "failed_after" and e.get("write_mode") == "append"
                   and e["mutation"] for e in vault_events):
            raise AssertionError("uncertain append not audited")


def main():
    skills, scenarios = check_inventory()
    check_fixture()
    print(f"Offline contracts passed for {skills} skills and {scenarios} scenarios. Model routing and usage unmeasured.")


if __name__ == "__main__":
    main()
