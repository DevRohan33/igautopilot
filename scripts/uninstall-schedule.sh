#!/usr/bin/env bash
# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Rohan Parveag - https://rohanparveag.in
# Remove the background scheduler installed by install-schedule.sh. Your files are not touched.
set -euo pipefail
LABEL="io.github.igautopilot.tick"
if [[ "$(uname)" == "Darwin" ]]; then
  PLIST="$HOME/Library/LaunchAgents/$LABEL.plist"
  launchctl unload "$PLIST" 2>/dev/null || true
  rm -f "$PLIST"
else
  ( crontab -l 2>/dev/null | grep -v "igautopilot tick" || true ) | crontab -
fi
echo "Scheduler removed."
