#!/usr/bin/env python3
"""UserPromptSubmit hook: auto-recall from basic-memory (Tier-1 Obsidian vault).

Searches the user's vault (via the basic-memory CLI) for notes relevant to the
current prompt and injects the top hits as background context.

Design constraints:
  - NEVER block the prompt. Always exit 0; emit nothing on any error/timeout.
  - Fast: plain FTS (no embedding model load) so it stays snappy per-prompt.
  - Quiet: skip trivial prompts, slash commands, and empty result sets.
"""
import json
import shutil
import subprocess
import sys

PROJECT = "ai-memory"   # repointed to the whole 2nBrain vault
MIN_LEN = 12            # skip trivial prompts
MAX_QUERY = 200         # cap query length sent to FTS
PAGE_SIZE = 5
TIMEOUT = 5             # seconds; hard ceiling so a prompt never stalls
MAX_CONTEXT = 1800      # cap injected context size


def main() -> None:
    try:
        data = json.load(sys.stdin)
    except Exception:
        return

    prompt = (data.get("prompt") or "").strip()
    if len(prompt) < MIN_LEN or prompt.startswith("/"):
        return

    bm = shutil.which("basic-memory")
    if not bm:
        return

    query = prompt[:MAX_QUERY]
    try:
        out = subprocess.run(
            [bm, "tool", "search-notes", query,
             "--page-size", str(PAGE_SIZE), "--project", PROJECT],
            capture_output=True, text=True, timeout=TIMEOUT,
        ).stdout.strip()
    except Exception:
        return

    if not out:
        return
    low = out.lower()
    if "no results" in low or "no matching" in low or "not found" in low:
        return

    if len(out) > MAX_CONTEXT:
        out = out[:MAX_CONTEXT] + "\n... (truncated)"

    context = (
        '<vault-recall source="basic-memory">\n'
        "Background context auto-recalled from the user's Obsidian vault for this "
        "prompt. It reflects what was written when saved — verify before relying "
        "on specifics.\n\n"
        + out +
        "\n</vault-recall>"
    )

    print(json.dumps({
        "hookSpecificOutput": {
            "hookEventName": "UserPromptSubmit",
            "additionalContext": context,
        }
    }))


if __name__ == "__main__":
    main()
