#!/usr/bin/env bash
# Refresco de las URLs en vivo (TVN, CHV, Canal 13, Mega, CNN Chile).
#
# Corre en dos máquinas con reparto por egreso (tests 2026-12-21):
#   - rpi1 (IP residencial): cron horario con --only-tvn. live.tvn.cl y
#     mdstrm.com solo responden desde IP residencial (Oracle: 403, GitHub
#     Actions: 403).
#   - fptraccar (Oracle A1): cron cada 10 min con --skip-tvn. rudo.video,
#     origin.dpsgo.com, dai.google.com, dps.live y YouTube responden 200.
#
# Sondea/renueva y, si hay cambios, commitea y pushea. Hay dos pushers a
# main: el commit se reintenta con re-fetch desde origin (patrón
# cron_update.sh); peor caso se resuelve en la corrida siguiente.
set -euo pipefail
cd "$(dirname "$0")/.."
TAG="[$(hostname -s 2>/dev/null || echo cron)]"

for attempt in 1 2; do
    git fetch -q origin
    git reset -q --hard origin/main

    if .venv/bin/python scripts/update_online_token.py "$@"; then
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