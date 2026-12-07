#!/usr/bin/env bash
# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Rohan Parveag - https://rohanparveag.in
#
# Refuses personal data in git: run by the pre-commit hook and by CI.
#   bash scripts/check-no-personal-data.sh            check staged + tracked files
#   bash scripts/install-git-hook.sh                  run it before every commit
#
# Fails on: anything in workspace/ (except its README), media (video, audio,
# images, fonts, PDFs, zips), app data (state, records, reports, csv/jsonl
# outside templates), secrets (.env, keys, tokens in text), files over 1 MB.
# The only images allowed are README screenshots in docs/img/ (demo data).
set -euo pipefail
cd "$(git rev-parse --show-toplevel)"

FILES=$( { git diff --cached --name-only --diff-filter=ACMR; git ls-files; } | sort -u )
TEMPLATE_CSV="src/igautopilot/templates/workspace/2-research/inbox.csv"
bad=0
flag() { echo "  ✗ $1  ($2)"; bad=1; }

while IFS= read -r f; do
  [[ -z "$f" || ! -e "$f" ]] && continue
  case "$f" in
    workspace/README.md) ;;
    workspace/*) flag "$f" "personal workspace" ;;
  esac
  lower=$(printf '%s' "$f" | tr '[:upper:]' '[:lower:]')
  case "$lower" in
    docs/img/*.png|docs/img/*.gif|docs/img/*.svg) ;;
    *.mp4|*.mov|*.m4v|*.avi|*.mkv|*.webm|*.wav|*.mp3|*.m4a|*.aac) flag "$f" "video/audio" ;;
    *.png|*.jpg|*.jpeg|*.webp|*.gif|*.heic|*.heif|*.tif|*.tiff|*.psd|*.ai|*.fig|*.sketch) flag "$f" "image/design file" ;;
    *.pdf|*.zip|*.ttf|*.otf|*.woff|*.woff2) flag "$f" "binary/document" ;;
    *.env|*/.env|.env|.env.*|*.pem|*.key|*.p12|*.keystore|*.jks) flag "$f" "secret file" ;;
    *state.json|*records.jsonl|*day.json|*dashboard.html|*posts.json|*account-history.csv|*swipe-file.md|*_from-access.md|*.log|*.db|*.sqlite*) flag "$f" "app data / output" ;;
    *.csv|*.jsonl) [[ "$f" == "$TEMPLATE_CSV" ]] || flag "$f" "data file" ;;
  esac
  size=$(wc -c < "$f" | tr -d ' ')
  (( size > 1048576 )) && flag "$f" "over 1 MB"
  if grep -IqE "IGAA[A-Za-z0-9_-]{20,}|EAA[A-Za-z0-9]{30,}|sk-ant-[A-Za-z0-9_-]{10,}|(IG_ACCESS_TOKEN|ANTHROPIC_API_KEY)=[A-Za-z0-9_-]{10,}" "$f" 2>/dev/null; then
    flag "$f" "looks like a token or API key"
  fi
done <<< "$FILES"

if (( bad )); then
  echo
  echo "Personal data found - not allowed in this repository."
  echo "Unstage it:  git restore --staged <file>     (your file stays on disk)"
  exit 1
fi
echo "✓ no personal data: $(echo "$FILES" | grep -c .) file(s) checked"
