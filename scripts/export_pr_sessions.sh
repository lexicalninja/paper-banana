#!/usr/bin/env bash
# Export lore session markdown files for all commits in a PR.
#
# Usage:
#   scripts/export_pr_sessions.sh [base-branch]
#
# Default base branch is 'main'. Run this before creating a PR.
# Exported files are written to docs/sessions/ and staged for commit.
#
# Example:
#   scripts/export_pr_sessions.sh
#   scripts/export_pr_sessions.sh develop

set -euo pipefail

BASE="${1:-main}"
SESSIONS_DIR="$(git rev-parse --show-toplevel)/docs/sessions"
mkdir -p "$SESSIONS_DIR"

# Get all commits on current branch not in base
COMMITS=$(git log "${BASE}..HEAD" --format="%H")

if [[ -z "$COMMITS" ]]; then
  echo "No commits found between ${BASE} and HEAD. Nothing to export."
  exit 0
fi

COMMIT_COUNT=$(echo "$COMMITS" | wc -l | tr -d ' ')
echo "Found ${COMMIT_COUNT} commit(s) ahead of ${BASE}."

EXPORTED=0
SKIPPED=0

while IFS= read -r COMMIT; do
  SHORT="${COMMIT:0:8}"

  # Get sessions linked to this commit as JSON
  JSON=$(lore show --commit "$COMMIT" -f json 2>/dev/null || true)
  if [[ -z "$JSON" ]]; then
    echo "  [$SHORT] no lore data — skipping"
    ((SKIPPED++)) || true
    continue
  fi

  # Extract session IDs
  SESSION_IDS=$(echo "$JSON" | python3 -c "
import sys, json
data = json.load(sys.stdin)
for s in data.get('sessions', []):
    print(s['session_id'])
" 2>/dev/null || true)

  if [[ -z "$SESSION_IDS" ]]; then
    echo "  [$SHORT] no linked sessions — skipping"
    ((SKIPPED++)) || true
    continue
  fi

  COMMIT_MSG=$(git log -1 --format="%s" "$COMMIT")

  while IFS= read -r SESSION_ID; do
    SHORT_SID="${SESSION_ID:0:8}"
    OUT="$SESSIONS_DIR/${SESSION_ID}.md"

    if [[ -f "$OUT" ]]; then
      echo "  [$SHORT] session ${SHORT_SID} already exported — skipping"
      ((SKIPPED++)) || true
      continue
    fi

    echo "  [$SHORT] exporting session ${SHORT_SID} (\"${COMMIT_MSG}\")"
    lore export "$SESSION_ID" --redact -f markdown -o "$OUT"
    git add "$OUT"
    ((EXPORTED++)) || true
  done <<< "$SESSION_IDS"

done <<< "$COMMITS"

echo ""
echo "Done. Exported ${EXPORTED} session(s), skipped ${SKIPPED}."

if [[ $EXPORTED -gt 0 ]]; then
  echo ""
  echo "Session files are staged. Commit them before opening the PR:"
  echo "  git commit -m \"docs: add lore session exports for PR\""
fi
