---
name: research-plan
description: >
  Use when generating the single requester-localized, human-readable implementation
  plan after research is complete. Called by nexus during Phase 5. Standalone
  use: when internal context needs a concise plan for the requester. Requires:
  research-brief.
---

# research-plan

## What it does

Emit exactly one user-facing deliverable in plain language. Phase 5 owns that
emission; do not repeat Phase 4 context, expose internal handoffs, or surface
source citations or raw commands to the requester. Include verified file paths and edits.

## Input

- Internal context contract from `research-brief` (paths, sources, commands live here)
- Task scope (repos, services)
- Requester locale (inferred, or requested once if ambiguous)
- Complexity tier

## Output contract

```markdown
## <localized "Plan">

### <localized "Context">

<2-3 short plain-language paragraphs for medium/full — what matters and why.>

### <localized "Steps">
1. <what to do and why, in everyday language>.
2. ...

### <localized "Verification">
<how to confirm success — described in words, not shell commands.>

### <localized "Blockers"> (only when present)
- <blocked step in plain language>: <reason>. <localized requester question>
```

## Simplicity rules

- Write for a human reader, not an agent log. Use the requester's locale and
  everyday language; avoid internal jargon (drawer IDs, MCP modes, skill names).
- Medium/full: exactly 2-3 short context paragraphs, then 3-7 one-line steps.
  Each implementation step names its goal, repository-relative files and
  required edits, dependencies, assigned worker and verification. Group related
  edits when needed. Use only verified paths and mark proposed new files as new.
- Light: omit the standard sections. Emit 3-5 concise plain-language lines
  answering the request, plus a localized blockers section only if action is
  prevented.
- Verification: describe the check in words ("run the test suite", "confirm the
  endpoint returns 200") — do not paste commands.
- Omit non-blocking gaps and conflicts. Include every `blockers[]` item from the
  internal context as a localized blocker tied to its step and requester question.
- Do not emit implementation code or any content after verification except blockers.
- Keep commands, drawer IDs and wiki paths in internal handoffs. Carry file
  changes, dependencies and verification from Phase 4 into the requester plan.
