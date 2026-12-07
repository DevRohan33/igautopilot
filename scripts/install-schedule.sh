#!/usr/bin/env bash
# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Rohan Parveag - https://rohanparveag.in
# Install the background scheduler:  bash scripts/install-schedule.sh [WORKSPACE]
#
# Installs ONE job that runs `igautopilot tick` every 15 minutes and at login.
# `tick` reads workspace/config.json -> schedule and does whatever is due:
# posting, preparing tomorrow, research, sync, reminders, the Monday report. Change times in config.json;
# no need to re-run this script. Remove it with scripts/uninstall-schedule.sh.
#
# macOS: launchd.  Linux: cron.  Windows: use Task Scheduler (docs/04-scheduling.md).
set -euo pipefail
INTERVAL=900   # seconds between checks
LABEL="io.github.igautopilot.tick"

REPO="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
WS="$(cd "${1:-${IG_WORKSPACE:-$REPO/workspace}}" 2>/dev/null && pwd)" || {
  echo "Workspace not found. Run first:  igautopilot init"; exit 1; }
if [[ -x "$REPO/.venv/bin/python" ]]; then PY="$REPO/.venv/bin/python"; else PY="$(command -v python3)"; fi
LOGS="$WS/6-reports/logs"
mkdir -p "$LOGS"

echo "Repository : $REPO"
echo "Workspace  : $WS"
echo "Python     : $PY"
echo

if [[ "$(uname)" == "Darwin" ]]; then
  PLIST="$HOME/Library/LaunchAgents/$LABEL.plist"
  mkdir -p "$(dirname "$PLIST")"
  cat > "$PLIST" <<PL
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0"><dict>
  <key>Label</key><string>$LABEL</string>
  <key>WorkingDirectory</key><string>$REPO</string>
  <key>ProgramArguments</key>
  <array><string>$PY</string><string>-m</string><string>igautopilot</string>
         <string>tick</string><string>--quiet</string></array>
  <key>EnvironmentVariables</key>
  <dict>
    <key>PATH</key><string>/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin</string>
    <key>PYTHONPATH</key><string>$REPO/src</string>
    <key>IG_WORKSPACE</key><string>$WS</string>
  </dict>
  <key>RunAtLoad</key><true/>
  <key>StartInterval</key><integer>$INTERVAL</integer>
  <key>StandardErrorPath</key><string>$LOGS/scheduler.err</string>
  <key>StandardOutPath</key><string>$LOGS/scheduler.out</string>
</dict></plist>
PL
  launchctl unload "$PLIST" 2>/dev/null || true
  launchctl load "$PLIST"
  echo "Installed: checks every $((INTERVAL / 60)) min and at login."
  echo "  check  : launchctl list | grep igautopilot"
  echo
  echo "If $LOGS/scheduler.err says 'Operation not permitted', macOS is blocking"
  echo "background access to ~/Documents or ~/Desktop. Give python Full Disk Access"
  echo "(System Settings -> Privacy & Security) or keep the workspace elsewhere."
else
  ENVV="PYTHONPATH=\"$REPO/src\" IG_WORKSPACE=\"$WS\""
  CMD="cd \"$REPO\" && $ENVV \"$PY\" -m igautopilot tick --quiet >> \"$LOGS/scheduler.out\" 2>&1"
  ( crontab -l 2>/dev/null | grep -v "igautopilot tick" || true
    echo "@reboot sleep 60 && $CMD"
    echo "*/15 * * * * $CMD" ) | crontab -
  echo "Installed cron jobs:"
  crontab -l | grep "igautopilot tick"
fi
echo
echo "Today's plan : igautopilot today"
echo "Pause        : \"paused\": true in $WS/config.json"
echo "Remove       : bash scripts/uninstall-schedule.sh"
echo "Logs         : $LOGS/"
