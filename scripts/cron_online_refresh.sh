#!/usr/bin/env bash
# Refresco horario de las URLs en vivo (TVN, CHV, Canal 13, Mega) desde rpi1.
#
# Corre update_online_token.py en modo verificación: sondea cada URL fijada en
# output/playlist.m3u y solo renueva las muertas re-extraéndolas desde las
# páginas en-vivo / embeds de rudo.video. Si hay cambios, commitea y pushea.
# Reemplaza a cron_tvn_token.sh (TVN queda cubierto aquí también).
set -euo pipefail
cd "$(dirname "$0")/.."

git fetch -q origin
git reset -q --hard origin/main

if .venv/bin/python scripts/update_online_token.py; then
    echo "[ok] URLs en vivo válidas — sin cambios"
    exit 0
fi

if git diff --quiet -- output/playlist.m3u 'output/tvn-live*.m3u8'; then
    echo "[ok] sin cambios que pushear"
    exit 0
fi

git add output/playlist.m3u 'output/tvn-live*.m3u8'
git commit -q -m "chore: refresh live URLs (TVN/CHV/13/Mega) [rpi1]"
if git push -q origin main; then
    echo "[ok] URLs en vivo renovadas y pusheadas"
else
    echo "[warn] push rechazado — se resolverá en la próxima corrida"
fi