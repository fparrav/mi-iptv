#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."

if ! git config user.email >/dev/null; then
    host="$(hostname -s)"
    export GIT_AUTHOR_NAME="IPTV Pipeline ($host)" GIT_AUTHOR_EMAIL="iptv-pipeline@$host"
    export GIT_COMMITTER_NAME="$GIT_AUTHOR_NAME" GIT_COMMITTER_EMAIL="$GIT_AUTHOR_EMAIL"
fi
TAG="[$(hostname -s 2>/dev/null || echo cron)]"

for attempt in 1 2; do
    git fetch -q origin
    git reset -q --hard origin/main

    if "${PYTHON:-.venv/bin/python}" scripts/update_online_token.py "$@"; then
        echo "[ok] URLs en vivo válidas — sin cambios"
        exit 0
    fi

    if git diff --quiet -- output/playlist.m3u 'output/*live*.m3u8'; then
        echo "[ok] sin cambios que pushear"
        exit 0
    fi

    git add output/playlist.m3u 'output/*live*.m3u8'
    git commit -q -m "chore: refresh live URLs $TAG"
    if git push -q origin main; then
        echo "[ok] URLs en vivo renovadas y pusheadas"
        exit 0
    fi
    echo "[warn] push rechazado (intento $attempt) — se reintenta desde origin"
done

echo "[error] push falló tras 2 intentos"
exit 1