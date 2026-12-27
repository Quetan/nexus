---
name: research-synthesize
description: >
  Use when merging structured findings from MemPalace and the wiki into unified,
  plan-relevant context. Called by nexus after Phase 2a. Standalone use: after
  collecting multiple research sources that need deduplication and conflict
  handling.
---

# research-synthesize

## Input

- Planned tracks (one for light, both for medium/full)
- MemPalace contract when planned: `{status, findings[], gaps[]}`
- Wiki contract when planned: `{status, findings[], gaps[]}`
- Task scope and proposed plan steps, when known

## Process

1. Combine `findings[]` directly. Identify conflicting wiki claims before deduplication or cross-source comparison; preserve both claims and their sources.
2. Deduplicate claims about the same entity and fact.
3. Retain only implementation-relevant facts: schema, endpoints, configuration,
   decisions, and constraints.
4. Resolve contradictions only across sources (MemPalace versus wiki): normalize
   evidenced claim dates and retain the newer record only when comparable. Page creation, filing and update dates do not establish claim dates.
5. Never select a winner for two wiki claims. Also preserve both claims when
   cross-source dates are equal or missing.
6. Promote an uncertainty to a blocker when a conflicting or missing
   plan-relevant fact changes implementation choice, scope, or verification. Map it
   to the affected step; retain all other uncertainty as a gap.

## Output contract

```json
{
  "status": "success",
  "findings": [
    {
      "fact": "<plan-relevant fact>",
      "source": "drawer:<id>|wiki:<path>",
      "date": ""
    }
  ],
  "gaps": ["<non-blocking gap>"],
  "blockers": [
    {
      "step": "<blocked plan step>",
      "reason": "<unresolved conflict or required fact>",
      "claims": [{"fact": "...", "source": "...", "date": ""}],
      "question": "<focused requester question>"
    }
  ]
}
```

## Constraints

- Cap `findings[]` at 15; merge related facts before dropping plan-relevant ones.
- Preserve source and date traceability for every retained claim.
- Compute status over planned tracks only. If none are available, return `failed`.
  If any planned track is unavailable or partial, return `partial`. Completed
  empty results are `success` with gaps. Use an empty date for unknown claim dates.
- Every unresolved within-wiki conflict and every equal- or missing-date
  cross-source conflict that affects implementation requires a `blockers[]` entry
  with a focused requester question.
- Never blend conflicting facts, invent a date, or narrate searches.
- `research-brief` localizes nothing; `research-plan` alone localizes the final
  requester-facing output.
