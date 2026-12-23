#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."

timeout 60 git fetch -q origin

published_within() {
    [ -n "$(git log -1 --format=%h --since="$2 minutes ago" --fixed-strings --grep="$1" origin/main)" ]
}

if published_within "[rpi1]" 20 || published_within "[rpi2]" 13; then
    exit 0
fi

echo "[backup] rpi1 sin publicar hace más de 20 min — refresca $(hostname -s)"
exec bash scripts/cron_online_refresh.sh --only-tvn
