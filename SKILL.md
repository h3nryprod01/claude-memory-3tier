---
name: memory-3tier
description: >-
  Per-repo + cross-project + code-structure memory that survives new sessions
  and /compact. A SessionStart hook loads a markdown memory bank; the agent
  keeps it updated as work progresses. TRIGGER when starting work in a repo,
  before a compaction, or at session end — read activeContext.md first, and
  write state back so the next session (or post-compact context) can recover it.
metadata:
  origin: community
---

# Memory 3-Tier — per-repo state that survives compaction

The hook **loads** memory at session start and after `/compact`. Keeping it
**updated** is your job. Do not assume the hook writes for you.

## Four layers — do not write to the wrong one

| Layer | Location | Holds | When to write |
|-------|----------|-------|---------------|
| Personal | `~/.claude/memory/*.md` | Who the user is, cross-project prefs | Per your personal memory routine |
| **Tier 0 — Repo** | `<repo>/.claude/memory/*.md` | THIS repo's state | After meaningful progress/decisions, **before /compact**, at session end |
| **Tier 1 — Cross-project** | basic-memory (Obsidian) | Reusable insight/pattern across repos | When you learn something reusable elsewhere |
| **Tier 2 — Code** | CodeGraph (`codegraph_*`) | Live code structure | Never by hand — query it |

## Tier 0 discipline (most important)

The hook injects `.claude/memory/*` at session start. Before acting, **read
`activeContext.md`**.

- `activeContext.md` — the source of truth for "what am I doing / next step /
  blocker". Update it **before a compaction** and at session end. This is what
  defeats `/compact` memory loss.
- `decisions.md` — append `| date | decision | why |`. Do not re-litigate
  locked decisions.
- `progress.md` — what works / what's left / known issues.
- `architecture.md` — only what a code index CANNOT tell you: rationale,
  constraints, external contracts, gotchas. Do **not** copy code structure here
  (it goes stale) — let CodeGraph answer structure live.

## Tier 1 (basic-memory)

- Recall at the start of cross-cutting work: search before re-solving a problem
  you've hit before.
- Record reusable patterns/insights as notes with `[[wiki-links]]` to grow the
  graph. Not for single-repo state (that's Tier 0) and not for secrets/PII.

## Tier 2 (CodeGraph)

- Prefer `codegraph_*` tools over grep for structural questions (callers,
  callees, impact, "where is X defined"). Trust the index; don't re-verify with
  grep. The hook auto-builds the index in the background on first session.

## Red flags

- Starting to code without reading `activeContext.md`.
- Letting a compaction happen with stale `activeContext.md`.
- Writing code structure into `architecture.md` instead of querying CodeGraph.
- Recording repo-specific state into Tier 1, or personal/secret data anywhere.
