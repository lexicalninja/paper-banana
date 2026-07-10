#!/usr/bin/env bash
# PreToolUse hook: export lore sessions before any `gh pr create` command.
# Claude Code pipes hook JSON to stdin; this script reads it and checks
# whether the Bash command being run is a PR creation.

INPUT=$(cat)

COMMAND=$(echo "$INPUT" | python3 -c \
  "import sys,json; print(json.load(sys.stdin).get('tool_input',{}).get('command',''))" \
  2>/dev/null || true)

[[ "$COMMAND" == *"gh pr create"* ]] || exit 0

echo "Exporting lore sessions before PR..." >&2
bash "$(git rev-parse --show-toplevel)/scripts/export_pr_sessions.sh" >&2 || true
