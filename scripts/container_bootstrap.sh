#!/usr/bin/env bash
set -euo pipefail
repo="${REPO_DIR:-$HOME/repo}"

[ -d "$repo/.git" ] || timeout 300 git clone -q "$REPO_URL" "$repo"
timeout 120 git -C "$repo" fetch -q origin
git -C "$repo" reset -q --hard origin/main

exec bash "$repo/scripts/container_entrypoint.sh"
