#!/usr/bin/env python3
"""
Per-repo memory hook (SessionStart) — Tier 0 + Tier 2.

Tier 0: bootstrap + load a per-repo markdown memory bank (.claude/memory/)
        and inject it into context. Fires on session startup, resume, AND
        after /compact (source == "compact") -> rehydrates state the
        compaction summarized away.

Tier 2: for a git repo with no CodeGraph index, kick off `codegraph init -i`
        in the background (non-blocking, once) so structure is queryable.

Hard rule: FAIL-OPEN. Any error -> exit 0, never block a session.
Opt out per repo: touch .claude/memory/.disabled
"""
import json
import os
import sys
import shutil
import subprocess
from datetime import date

FILE_CAP = 6000        # chars per memory file injected
TODAY = date.today().isoformat()


def git_root(start):
    try:
        r = subprocess.run(
            ["git", "-C", start, "rev-parse", "--show-toplevel"],
            capture_output=True, text=True, timeout=5,
        )
        if r.returncode == 0:
            return r.stdout.strip()
    except Exception:
        pass
    return None


TEMPLATES = {
    "activeContext.md": (
        "# Active Context\n\n"
        "> The single source of truth for \"what am I doing right now.\"\n"
        "> Update this BEFORE /compact and at session end.\n\n"
        "## Current focus\n_(what is being worked on right now)_\n\n"
        "## Next steps\n- \n\n"
        "## Blockers / open questions\n- \n\n"
        "## Recent changes\n- [{today}] memory bank initialized\n"
    ),
    "progress.md": (
        "# Progress\n\n"
        "## Works\n- \n\n"
        "## Left to build\n- \n\n"
        "## Known issues\n- \n"
    ),
    "decisions.md": (
        "# Decisions\n\n"
        "Locked technical/product decisions. Do not re-litigate without cause.\n\n"
        "| Date | Decision | Why |\n|------|----------|-----|\n"
    ),
    "architecture.md": (
        "# Architecture (the WHY)\n\n"
        "> Code structure (what-calls-what) is live-queryable via CodeGraph "
        "(`codegraph_*` tools) — keep that OUT of here so it can't go stale.\n"
        "> This file holds only what CodeGraph cannot: rationale, constraints, "
        "gotchas, external contracts.\n\n"
        "## System shape\n_(1-paragraph mental model)_\n\n"
        "## Constraints & invariants\n- \n\n"
        "## Gotchas\n- \n"
    ),
}


def ensure_bank(mem_dir):
    """Create skeleton files if missing. Returns True if anything bootstrapped."""
    created = False
    if not os.path.isdir(mem_dir):
        os.makedirs(mem_dir, exist_ok=True)
        created = True
    for name, body in TEMPLATES.items():
        path = os.path.join(mem_dir, name)
        if not os.path.exists(path):
            with open(path, "w", encoding="utf-8") as f:
                f.write(body.format(today=TODAY))
            created = True
    return created


def read_bank(mem_dir):
    chunks = []
    for name in ["activeContext.md", "progress.md", "decisions.md", "architecture.md"]:
        path = os.path.join(mem_dir, name)
        if not os.path.exists(path):
            continue
        try:
            with open(path, "r", encoding="utf-8") as f:
                txt = f.read().strip()
        except Exception:
            continue
        if len(txt) > FILE_CAP:
            txt = txt[:FILE_CAP] + "\n…(truncated)…"
        chunks.append(f"### {name}\n{txt}")
    return "\n\n".join(chunks)


def maybe_codegraph(root, mem_dir):
    """Background-init CodeGraph for a git repo lacking an index. Returns a note."""
    if os.path.isdir(os.path.join(root, ".codegraph")):
        return ("CodeGraph index present — use `codegraph_*` tools for code "
                "structure (callers/callees/impact/context) instead of grep.")
    cg = shutil.which("codegraph") or os.path.expanduser("~/.local/bin/codegraph")
    if not os.path.exists(cg):
        return ""
    marker = os.path.join(mem_dir, ".codegraph-init-started")
    if os.path.exists(marker):
        return "CodeGraph indexing was started earlier (building in background)."
    try:
        with open(os.devnull, "wb") as dn:
            subprocess.Popen(
                [cg, "init", "-i", root],
                cwd=root, stdout=dn, stderr=dn,
                start_new_session=True,
            )
        with open(marker, "w", encoding="utf-8") as f:
            f.write(TODAY + "\n")
        return ("CodeGraph index is being built in the background "
                "(`codegraph init -i`). It will be queryable shortly.")
    except Exception:
        return ""


def main():
    try:
        payload = json.load(sys.stdin)
    except Exception:
        payload = {}

    start = (os.environ.get("CLAUDE_PROJECT_DIR")
             or payload.get("cwd")
             or os.getcwd())
    start = os.path.abspath(start)
    home = os.path.expanduser("~")

    # Only act inside a real git project (never the bare home dir).
    if start == home:
        sys.exit(0)
    root = git_root(start)
    if not root:
        sys.exit(0)

    mem_dir = os.path.join(root, ".claude", "memory")
    if os.path.exists(os.path.join(mem_dir, ".disabled")):
        sys.exit(0)

    try:
        bootstrapped = ensure_bank(mem_dir)
        bank = read_bank(mem_dir)
        cg_note = maybe_codegraph(root, mem_dir)
    except Exception:
        sys.exit(0)

    parts = [
        "## Project memory — load this state before acting",
        f"Source: `{os.path.relpath(mem_dir, root)}/` in this repo. "
        "Keep `activeContext.md` and `decisions.md` updated as you work, "
        "and especially before a compaction.",
    ]
    if bootstrapped:
        parts.append("> Memory bank was just initialized (empty skeletons). "
                     "Fill them in as real state accrues.")
    if bank:
        parts.append(bank)
    if cg_note:
        parts.append(cg_note)

    print(json.dumps({
        "hookSpecificOutput": {
            "hookEventName": "SessionStart",
            "additionalContext": "\n\n".join(parts).strip(),
        }
    }))
    sys.exit(0)


if __name__ == "__main__":
    main()
