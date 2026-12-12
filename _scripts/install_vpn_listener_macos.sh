#!/bin/bash
# One-command macOS LaunchAgent installer for @DMAIChat_Bot On-Demand Realtime Listener.
# - On Ahamove office Wi-Fi: connects directly to bi.ahamove.com (skips Pritunl automatically).
# - Outside office Wi-Fi: auto-connects Pritunl for ~15s to fetch Metabase, then disconnects immediately.
#
# Usage (from repo root on macOS):
#   bash _scripts/install_vpn_listener_macos.sh

set -euo pipefail

REPO_DIR="$(cd "$(dirname "$0")/.." && pwd)"
PYTHON_BIN="$(command -v python3 || true)"
if [[ -z "${PYTHON_BIN}" ]]; then
    echo "Error: python3 not found. Install Python 3 first."
    exit 1
fi

PLIST_DIR="$HOME/Library/LaunchAgents"
PLIST_FILE="$PLIST_DIR/com.ahamove.dmai.realtime-listener.plist"
LOG_DIR="$REPO_DIR/projects/dmai-chat-bot/.cache"
mkdir -p "$PLIST_DIR" "$LOG_DIR"

cat > "$PLIST_FILE" <<EOF
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
    <key>Label</key>
    <string>com.ahamove.dmai.realtime-listener</string>
    <key>ProgramArguments</key>
    <array>
        <string>${PYTHON_BIN}</string>
        <string>${REPO_DIR}/_scripts/realtime_vpn_listener.py</string>
    </array>
    <key>WorkingDirectory</key>
    <string>${REPO_DIR}</string>
    <key>RunAtLoad</key>
    <true/>
    <key>KeepAlive</key>
    <true/>
    <key>StandardOutPath</key>
    <string>${LOG_DIR}/vpn_listener_stdout.log</string>
    <key>StandardErrorPath</key>
    <string>${LOG_DIR}/vpn_listener_stderr.log</string>
    <key>EnvironmentVariables</key>
    <dict>
        <key>PATH</key>
        <string>/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin:/Applications/Pritunl.app/Contents/Resources</string>
    </dict>
</dict>
</plist>
EOF

launchctl unload "$PLIST_FILE" 2>/dev/null || true
launchctl load -w "$PLIST_FILE"

echo "Installed & started com.ahamove.dmai.realtime-listener"
echo "Repo: $REPO_DIR"
echo "Log:  $LOG_DIR/vpn_listener.log"
echo "Check status: launchctl list | grep dmai"
