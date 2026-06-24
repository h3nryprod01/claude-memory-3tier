#!/usr/bin/env bash
# Installer for claude-memory-3tier (Tier 0 hook).
# Copies the SessionStart hook and wires it into ~/.claude/settings.json.
# Idempotent + backs up settings.json. Tiers 1/2 are optional (see README).
set -euo pipefail

CLAUDE_DIR="${CLAUDE_CONFIG_DIR:-$HOME/.claude}"
HOOKS_DIR="$CLAUDE_DIR/hooks"
SETTINGS="$CLAUDE_DIR/settings.json"
SRC="$(cd "$(dirname "$0")" && pwd)/hooks/session_memory.py"

mkdir -p "$HOOKS_DIR"
cp "$SRC" "$HOOKS_DIR/session_memory.py"
chmod +x "$HOOKS_DIR/session_memory.py"
echo "Installed hook -> $HOOKS_DIR/session_memory.py"

if [ ! -f "$SETTINGS" ]; then
  echo '{}' > "$SETTINGS"
fi
cp "$SETTINGS" "$SETTINGS.bak.$(date +%Y%m%d-%H%M%S)"

python3 - "$SETTINGS" <<'PY'
import json, sys
p = sys.argv[1]
d = json.load(open(p))
hooks = d.setdefault("hooks", {})
ss = hooks.setdefault("SessionStart", [])
already = any("session_memory.py" in h.get("command", "")
             for grp in ss for h in grp.get("hooks", []))
if already:
    print("SessionStart hook already present — left unchanged.")
else:
    ss.append({
        "matcher": "",  # all sources incl. compact (post-compaction rehydrate)
        "hooks": [{"type": "command",
                   "command": "python3 ~/.claude/hooks/session_memory.py"}],
    })
    json.dump(d, open(p, "w"), indent=2, ensure_ascii=False)
    print("Added SessionStart hook to settings.json.")
json.load(open(p))  # validate
PY

# Optional Tier 1 auto-recall: only if basic-memory CLI is present.
if command -v basic-memory >/dev/null 2>&1; then
  RECALL_SRC="$(cd "$(dirname "$0")" && pwd)/hooks/recall_memory.py"
  cp "$RECALL_SRC" "$HOOKS_DIR/recall_memory.py"
  chmod +x "$HOOKS_DIR/recall_memory.py"
  echo "Installed hook -> $HOOKS_DIR/recall_memory.py"

  python3 - "$SETTINGS" <<'PY'
import json, sys
p = sys.argv[1]
d = json.load(open(p))
hooks = d.setdefault("hooks", {})
ups = hooks.setdefault("UserPromptSubmit", [])
already = any("recall_memory.py" in h.get("command", "")
             for grp in ups for h in grp.get("hooks", []))
if already:
    print("UserPromptSubmit recall hook already present — left unchanged.")
else:
    ups.append({
        "matcher": "",
        "hooks": [{"type": "command",
                   "command": "python3 ~/.claude/hooks/recall_memory.py"}],
    })
    json.dump(d, open(p, "w"), indent=2, ensure_ascii=False)
    print("Added UserPromptSubmit auto-recall hook to settings.json.")
json.load(open(p))  # validate
PY
else
  echo "Skipped Tier 1 auto-recall (basic-memory not on PATH). See README.md."
fi

echo
echo "Done. Restart Claude Code to activate."
echo "Optional Tier 2 (CodeGraph): put the 'codegraph' CLI on PATH and the hook auto-indexes."
echo "Optional Tier 1 (basic-memory): see README.md."
