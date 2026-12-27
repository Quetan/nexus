"""Summarize Codex exec JSONL usage from stdin. Child usage may be separate."""
import json
import sys


def summarize(lines):
    totals = dict.fromkeys(("input_tokens", "cached_input_tokens", "output_tokens",
                            "reasoning_output_tokens"), 0)
    turns = 0
    for line in lines:
        if not line.strip():
            continue
        event = json.loads(line)
        if event.get("type") == "turn.completed" and "usage" in event:
            turns += 1
            for key in totals:
                totals[key] += event["usage"].get(key, 0)
    return {"completed_turns": turns, "usage": totals}


if __name__ == "__main__":
    result = summarize(sys.stdin)
    print(json.dumps(result))
    if not result["completed_turns"]:
        sys.exit(1)
