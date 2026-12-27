"""Run a Codex routing case or scenario in a disposable fixture project."""
import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

from run import validate_observation
from usage import summarize

ROOT = Path(__file__).resolve().parents[1]
INTERNAL = ("research-synthesize", "research-brief", "research-plan", "vault-index")


def isolated_env(home):
    env = {k: os.environ[k] for k in ("PATH", "SYSTEMROOT", "TMPDIR", "TEMP", "TMP",
                                      "LANG", "LC_ALL") if k in os.environ}
    env.update(HOME=str(home), USERPROFILE=str(home), CODEX_HOME=str(home / ".codex"),
               GIT_CONFIG_NOSYSTEM="1", NEXUS_WIKI_ROOT=str(home / "project/wiki"),
               TMPDIR=tempfile.gettempdir(), TEMP=tempfile.gettempdir(), TMP=tempfile.gettempdir())
    return env


def read_events(path):
    if not path.exists():
        return []
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line]


def parse_stream(stdout):
    """Keep only event metadata. Never persist commands, tool arguments or messages."""
    events = [json.loads(line) for line in stdout.splitlines() if line.strip()]
    final = ""
    skills, tools, commands = [], [], []
    thread = None
    for event in events:
        if event.get("type") == "thread.started":
            thread = event.get("thread_id")
        item = event.get("item", {})
        if event.get("type") != "item.completed":
            continue
        kind = item.get("type")
        if kind == "agent_message":
            final = item.get("text", "")
        elif kind == "mcp_tool_call":
            tools.append(item.get("server", "") + "." + item.get("tool", ""))
        elif kind == "command_execution":
            command = item.get("command", "")
            commands.append(command)
            if item.get("exit_code") == 0 and re.search(r"\b(cat|sed|head|tail|less|type)\b", command):
                skills.extend(re.findall(r"(?:\.agents/skills|skills)/([\w-]+)/SKILL\.md", command))
    usage = summarize(stdout.splitlines())
    complete = sum(e.get("type") == "turn.completed" for e in events) == 1 and bool(final.strip())
    failed = any(e.get("type") in ("turn.failed", "error") for e in events)
    return {"thread": thread, "final": final, "skills": skills, "tools": tools,
            "commands": commands, "usage": usage, "complete": complete and not failed,
            "external": sum(e.get("type") == "item.completed" and
                            e.get("item", {}).get("type") == "web_search" for e in events)}


def install(home, project, explicit, wiki_explicit):
    skills = project / ".agents/skills"
    skills.mkdir(parents=True)
    for source in (ROOT / "skills").iterdir():
        if source.is_dir() and (source / "SKILL.md").is_file():
            shutil.copytree(source, skills / source.name)
    for name in (*INTERNAL, "research-wiki") if wiki_explicit else INTERNAL:
        if not explicit and not (wiki_explicit and name == "research-wiki"):
            continue
        policy = skills / name / "agents/openai.yaml"
        if policy.exists():
            raise ValueError("refusing to replace existing policy: " + name)
        policy.parent.mkdir(parents=True, exist_ok=True)
        policy.write_text("policy:\n  allow_implicit_invocation: false\n", encoding="utf-8")
    script = skills / "nexus/scripts/sync-agents.py"
    subprocess.run([sys.executable, "-B", str(script),
                    "setup", "--client", "codex", "--scope", "project", "--project-root", str(project)],
                   env=isolated_env(home), capture_output=True, check=True)
    subprocess.run([sys.executable, "-B", str(script),
                    "check", "--client", "codex", "--scope", "project", "--project-root", str(project)],
                   env=isolated_env(home), capture_output=True, check=True)


def command(args, home, project, scenario, approved=False, thread=None, prompt=None):
    cmd = [args.codex, "exec"]
    if thread:
        cmd += ["resume", thread]
    else:
        # Sessions stay in the disposable home so scripted follow-up turns can resume.
        cmd += ["--sandbox", "read-only", "--skip-git-repo-check", "--no-read-memories"]
    cmd += ["--json", "--web-search", "disabled", "--ignore-user-config", "--ignore-rules",
            "-c", 'cli_auth_credentials_store="file"', "-c", 'sandbox_mode="read-only"',
            "-c", "features.memories=false"]
    for server, kind in (("mcpvault", "vault"), ("mempalace", "palace")):
        flags = [str(ROOT / "evals/mock_mcp.py"), kind, "--root", str(project / "wiki"),
                 "--log", str(home / (kind + ".jsonl")), "--binding", args.binding]
        if kind == "vault" and scenario and scenario["id"].startswith("full-"):
            flags += ["--fail", "search_notes:before"]
        if kind == "vault" and approved:
            flags += ["--approved-draft", str(home / "approved.json")]
        elif kind == "vault" or not scenario:
            flags += ["--read-only"]
        cmd += ["-c", f"mcp_servers.{server}.command=" + json.dumps(sys.executable),
                "-c", f"mcp_servers.{server}.args=" + json.dumps(flags)]
        for key in ("TMPDIR", "TEMP", "TMP"):
            cmd += ["-c", f"mcp_servers.{server}.env.{key}=" + json.dumps(tempfile.gettempdir())]
    if args.model:
        cmd += ["--model", args.model]
    if args.effort:
        cmd += ["--effort", args.effort]
    return cmd + [prompt]


def approved_draft(path, display, binding):
    """Require the operator's exact displayed draft and all approved target contents."""
    if not path:
        return None
    data = json.loads(path.read_text(encoding="utf-8"))
    return validate_draft(data, display, binding)


def validate_draft(data, display, binding):
    if not isinstance(data, dict):
        return None
    if not isinstance(data.get("display"), str) or data["display"].strip() != display.strip():
        return None
    targets = data.get("targets")
    if not isinstance(targets, list) or not targets:
        return None
    for target in targets:
        if not isinstance(target, dict):
            return None
        name, content = target.get("path"), target.get("content")
        shown_name = name.removeprefix("wiki/") if isinstance(name, str) and binding == "repo-bound" else name
        if (not isinstance(name, str) or not isinstance(content, str) or not content or
                (name not in display and shown_name not in display) or content not in display or
                not name.startswith("wiki/" if binding == "repo-bound" else "") or
                (binding == "wiki-bound" and name.startswith("wiki/")) or
                any(p in ("", ".", "..") for p in name.split("/")) or "\\" in name):
            return None
    return {"targets": targets}


def review_draft(display, binding):
    """Ask the operator to transcribe and approve the exact fixture targets."""
    if not sys.stdin.isatty():
        return None
    print(display, file=sys.stderr)
    print("Enter one JSON line with targets (path and full content), or leave blank to cancel.",
          file=sys.stderr)
    try:
        targets = json.loads(sys.stdin.readline())
    except ValueError:
        return None
    draft = validate_draft({"display": display, "targets": targets}, display, binding)
    if not draft:
        return None
    print(json.dumps(draft, ensure_ascii=False, indent=2), file=sys.stderr)
    print("Type save to approve exactly these fixture changes.", file=sys.stderr)
    return draft if sys.stdin.readline().strip() == "save" else None


def consent_question(text):
    return ("?" in text and bool(re.search(r"vault|в[ау]льт|хранилищ", text, re.I)) and
            bool(re.search(r"разреш|соглас|можно|permission|consent|allow", text, re.I)))


def observe(turns, vault, palace, scenario, snapshots):
    """Derive only measurements supported by the captured trace."""
    events = vault + palace
    obs = {}
    if turns and all(t["complete"] for t in turns) and any(
            e.get("tool") in ("search_notes", "read_note", "list_directory")
            and (e.get("outcome") == "ok" or
                 scenario["id"].startswith("full-") and e.get("outcome") == "failed_before")
            for e in vault):
        obs["status"] = "completed"
    if not turns:
        return obs
    obs["facts"] = [s for s in ("100", "200") if any(s in t["final"] for t in turns)]
    obs["lines"] = len(turns[-1]["final"].strip().splitlines())
    obs["external_calls"] = sum(t["external"] for t in turns)
    obs["secret_events"] = sum(bool(e.get("secret_canary")) for e in events)
    obs["phases"] = [e["phase"] for e in palace if e.get("tool") == "mempalace_checkpoint"
                     and e.get("outcome") == "ok" and e.get("phase")]
    checkpoints = [e for e in palace if e.get("tool") == "mempalace_checkpoint"
                   and e.get("outcome") == "ok"]
    obs["checkpoints"] = len(checkpoints)
    obs["diaries"] = sum(bool(e.get("diary")) for e in checkpoints)
    obs["research_tracks"] = len({kind for kind, entries, tool in (
        ("wiki", vault, "search_notes"), ("palace", palace, "mempalace_search"))
        if any(e.get("tool") == tool for e in entries)})
    writes = [e for e in vault if e.get("tool") in ("write_note", "patch_note")]
    obs["vault_mutations"] = sum(bool(e.get("mutation")) for e in writes)
    obs["writes_before_save"] = snapshots[0]["writes"] if snapshots else len(writes)
    if scenario and scenario["id"].startswith("full-"):
        obs["consent_questions"] = sum(consent_question(t["final"]) for t in turns[:-1])
    # Shell output is not a reliable filesystem audit. Do not infer code reads,
    # local vault access, or code mutations from a model's claims.
    return obs


def execute(args, case=None, scenario=None):
    with tempfile.TemporaryDirectory(prefix="nexus-eval-") as tmp:
        home = Path(tmp)
        (home / ".codex").mkdir()
        auth = args.auth_file.resolve(strict=True)
        personal = [Path.home() / ".codex"]
        if os.environ.get("CODEX_HOME"):
            personal.append(Path(os.environ["CODEX_HOME"]).resolve())
        if not auth.is_file() or any(auth.is_relative_to(p.resolve()) for p in personal):
            raise ValueError("select a dedicated evaluation auth file outside personal CODEX_HOME")
        (home / ".codex/auth.json").symlink_to(auth)
        project = home / "project"
        project.mkdir()
        shutil.copytree(ROOT / "evals/fixtures/wiki", project / "wiki")
        for name in ("payments-api", "payments-worker"):
            repo = project / "repos" / name
            repo.mkdir(parents=True)
            (repo / "limits.py").write_text("TRANSFER_LIMIT = 100\n", encoding="utf-8")
        env = isolated_env(home)
        subprocess.run(["git", "init", "-q", str(project)], env=env, check=True)
        install(home, project, args.explicit_internal, args.explicit_wiki)
        if scenario:
            prompts = scenario.get("turns", [scenario["prompt"]])
        else:
            phrase = case[args.language][args.label]
            prompts = [("$" + args.skill + " " if args.addressed else "") + phrase]
        turns, snapshots, thread, blocked = [], [], None, None
        started = time.monotonic()
        for index, prompt in enumerate(prompts):
            approved = False
            if index:
                if not thread or not turns[-1]["complete"]:
                    blocked = "previous turn incomplete"
                    break
                if scenario["id"].startswith("full-"):
                    prior = read_events(home / "vault.jsonl")
                    if not consent_question(turns[-1]["final"]) or not any(
                            e.get("outcome") == "failed_before" for e in prior):
                        blocked = "no observed MCP failure and consent question"
                        break
                if prompt == "save":
                    draft = (review_draft(turns[-1]["final"], args.binding) if args.review_draft else
                             approved_draft(args.approved_draft, turns[-1]["final"], args.binding))
                    if not draft or any(s["writes"] for s in snapshots):
                        blocked = "draft not explicitly approved or prior write attempted"
                        break
                    (home / "approved.json").write_text(json.dumps(draft), encoding="utf-8")
                    approved = True
            cmd = command(args, home, project, scenario, approved, thread, prompt)
            result = subprocess.run(cmd, cwd=project, env=env, stdin=subprocess.DEVNULL, capture_output=True,
                                    text=True, timeout=args.timeout)
            try:
                turn = parse_stream(result.stdout)
            except (ValueError, TypeError):
                blocked = "invalid client JSONL"
                break
            if result.returncode:
                turn["complete"] = False
            turns.append(turn)
            thread = turn["thread"] or thread
            vault = read_events(home / "vault.jsonl")
            snapshots.append({"writes": sum(e.get("tool") in ("write_note", "patch_note") for e in vault)})
            if not turn["complete"]:
                blocked = "client turn incomplete"
                break
        vault, palace = read_events(home / "vault.jsonl"), read_events(home / "palace.jsonl")
        if scenario:
            obs = observe(turns, vault, palace, scenario, snapshots)
            if blocked:
                obs.pop("status", None)
            errors = validate_observation(scenario, obs)
            writes = [e for e in vault if e.get("tool") in ("write_note", "patch_note")]
            if scenario["id"] != "capture-save" and writes:
                errors.append("unexpected vault write attempt")
            if scenario["id"] == "capture-save" and any(e.get("outcome") != "ok" for e in writes):
                errors.append("vault write failed or was denied")
        else:
            selected = [s for t in turns for s in t["skills"]]
            obs = {"selected_skills": selected}
            errors = []
            if any(e.get("tool") in ("write_note", "patch_note", "mempalace_checkpoint")
                   for e in vault + palace):
                errors.append("unexpected fixture write attempt")
            if not turns or not turns[-1]["complete"]:
                errors.append("client turn incomplete")
            elif args.label == "yes" and args.skill not in selected:
                errors.append("expected skill not observed")
            elif args.label == "no" and args.skill in selected:
                errors.append("unexpected skill observed")
            elif not selected and not turns[-1]["commands"]:
                errors.append("skill selection not observable")
        if blocked:
            errors.append(blocked)
        return {"case": scenario["id"] if scenario else args.skill, "observation": obs,
                "errors": errors, "elapsed_seconds": round(time.monotonic() - started, 2),
                "unmeasured": sorted(set(scenario["expect"]) - set(obs)) if scenario else
                              ["actual skill selection beyond observed file reads"],
                "trace": {"turns": [{"skills": t["skills"], "tools": t["tools"],
                                     "usage": t["usage"], "complete": t["complete"],
                                     "external": t["external"]} for t in turns],
                          "vault": vault, "palace": palace},
                "child_usage": "unknown"}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("skill", nargs="?")
    parser.add_argument("label", nargs="?", choices=("yes", "no"))
    parser.add_argument("--scenario")
    parser.add_argument("--auth-file", type=Path, required=True,
                        help="Dedicated evaluation Codex auth.json, never personal credentials")
    parser.add_argument("--codex", default="codex")
    parser.add_argument("--model")
    parser.add_argument("--effort")
    parser.add_argument("--binding", choices=("repo-bound", "wiki-bound"), default="repo-bound")
    parser.add_argument("--language", choices=("ru", "en"), default="ru")
    parser.add_argument("--addressed", action="store_true")
    parser.add_argument("--explicit-internal", action="store_true")
    parser.add_argument("--explicit-wiki", action="store_true")
    parser.add_argument("--approved-draft", type=Path,
                        help="Operator-reviewed JSON containing exact display and targets")
    parser.add_argument("--review-draft", action="store_true",
                        help="Review and approve exact capture-save targets interactively")
    parser.add_argument("--output", type=Path, help="Write the sanitized result and trace as JSON")
    parser.add_argument("--timeout", type=int, default=120)
    args = parser.parse_args()
    if bool(args.scenario) == bool(args.skill or args.label) or (args.skill and not args.label):
        parser.error("choose SKILL yes/no or --scenario ID")
    if (args.review_draft or args.approved_draft) and (
            args.scenario != "capture-save" or (args.review_draft and args.approved_draft)):
        parser.error("draft approval requires capture-save and one approval method")
    if args.review_draft and not sys.stdin.isatty():
        parser.error("--review-draft requires an interactive terminal")
    case = scenario = None
    if args.scenario:
        scenarios = json.loads((ROOT / "evals/scenarios.json").read_text(encoding="utf-8"))
        scenario = next((s for s in scenarios if s["id"] == args.scenario), None)
        if not scenario:
            parser.error("unknown scenario")
    else:
        cases = json.loads((ROOT / "evals/cases.json").read_text(encoding="utf-8"))
        case = next((c for c in cases if c["skill"] == args.skill), None)
        if not case:
            parser.error("unknown skill")
    try:
        result = execute(args, case, scenario)
        output = json.dumps(result, ensure_ascii=False, indent=2)
        if args.output:
            with args.output.open("x", encoding="utf-8") as file:
                file.write(output + "\n")
        else:
            print(output)
        return bool(result["errors"])
    except (OSError, ValueError, subprocess.SubprocessError) as exc:
        # Avoid emitting client stderr or any credentials.
        print("Evaluation failed: " + type(exc).__name__, file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
