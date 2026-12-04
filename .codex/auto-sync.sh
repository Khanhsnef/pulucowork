#!/usr/bin/env bash
set -uo pipefail

LOCK_DIR="/tmp/pulu-workspace-auto-sync.lock"
if ! mkdir "$LOCK_DIR" 2>/dev/null; then
  # Remove stale lock older than 15 minutes
  if [ -n "$(find "$LOCK_DIR" -maxdepth 0 -mmin +15 2>/dev/null)" ]; then
    rmdir "$LOCK_DIR" 2>/dev/null || true
    mkdir "$LOCK_DIR" 2>/dev/null || exit 0
  else
    exit 0
  fi
fi
trap 'rmdir "$LOCK_DIR" 2>/dev/null || true' EXIT

WORKSPACE="/Users/ts-1148/Desktop/Pulu-workspace"
DRIVE_DIR="/Users/ts-1148/Library/CloudStorage/GoogleDrive-lephuongkhanh1995@gmail.com/My Drive/Pulu-workspace"

cd "$WORKSPACE" || exit 0

git add -A 2>/dev/null || true
if ! git diff --cached --quiet 2>/dev/null; then
  git commit -m "auto-sync: $(date +'%Y-%m-%d %H:%M')" >/dev/null 2>&1 || true
  git push >/dev/null 2>&1 || true
fi

if [ -d "$DRIVE_DIR" ]; then
  rsync -a --delete \
    --exclude='.git/' \
    --exclude='node_modules/' \
    --exclude='.venv/' \
    --exclude='__pycache__/' \
    --exclude='.DS_Store' \
    "$WORKSPACE/" "$DRIVE_DIR/" >/dev/null 2>&1 || true
fi
