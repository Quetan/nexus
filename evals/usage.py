"""Summarize Codex exec JSONL without counting token subsets twice."""
import json
import sys

KEYS = ("input_tokens", "cached_input_tokens", "output_tokens", "reasoning_output_tokens")


def summarize(lines):
    totals = dict.fromkeys(KEYS, 0)
    turns = 0
    missing = 0
    for line in lines:
        if not line.strip():
            continue
        event = json.loads(line)
        if event.get("type") != "turn.completed":
            continue
        usage = event.get("usage")
        if not isinstance(usage, dict) or any(
                type(usage.get(key)) is not int or usage[key] < 0
                for key in ("input_tokens", "output_tokens")):
            missing += 1
            continue
        turns += 1
        for key in KEYS:
            value = usage.get(key)
            if type(value) is not int or value < 0:
                totals[key] = None
            elif totals[key] is not None:
                totals[key] += value
    if not turns:
        totals = dict.fromkeys(KEYS)
    return {"completed_turns": turns, "missing_usage_turns": missing, "usage": totals,
            "child_usage": "unknown"}


if __name__ == "__main__":
    try:
        result = summarize(sys.stdin)
    except (ValueError, TypeError):
        sys.exit(1)
    print(json.dumps(result))
    if not result["completed_turns"] or result["missing_usage_turns"]:
        sys.exit(1)
