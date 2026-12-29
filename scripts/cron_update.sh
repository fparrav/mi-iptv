#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."

if ! git config user.email >/dev/null; then
    host="$(hostname -s)"
    export GIT_AUTHOR_NAME="IPTV Pipeline ($host)" GIT_AUTHOR_EMAIL="iptv-pipeline@$host"
    export GIT_COMMITTER_NAME="$GIT_AUTHOR_NAME" GIT_COMMITTER_EMAIL="$GIT_AUTHOR_EMAIL"
fi

for attempt in 1 2; do
    git fetch -q origin
    git reset -q --hard origin/main

    "${PYTHON:-.venv/bin/python}" scripts/update.py

    if git diff --quiet -- output/playlist.m3u 'output/*live*.m3u8'; then
        echo "[ok] playlist sin cambios — nada que pushear"
        exit 0
    fi

    git add output/playlist.m3u 'output/*live*.m3u8'
    git commit -q -m "chore: update IPTV playlist [$(hostname -s)]"
    if git push -q origin main; then
        echo "[ok] playlist actualizada y pusheada"
        exit 0
    fi
    echo "[warn] push rechazado (intento $attempt) — se reintenta desde origin"
done

echo "[error] push falló tras 2 intentos"
exit 1