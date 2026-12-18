#!/usr/bin/env bash
# Pipeline diario del playlist en rpi1.
#
# Corre update.py completo (las fuentes responden 200 desde la IP residencial;
# GitHub Actions recibe 403 de m3u.cl) y pushea output/playlist.m3u si cambió.
# Si el push es rechazado (el workflow horario del token pudo haber pusheado
# mientras corría), reintenta desde el origin recién bajado.
set -euo pipefail
cd "$(dirname "$0")/.."

for attempt in 1 2; do
    git fetch -q origin
    git reset -q --hard origin/main

    .venv/bin/python scripts/update.py

    # EPG limpiado (dedup) servido por nginx en rpi1 vía traefik http://epg/
    mkdir -p /home/felipe/epg
    .venv/bin/python scripts/clean_epg.py /home/felipe/epg/puticastillo.xml \
        || echo "[warn] clean_epg falló — UHF usará el upstream crudo"

    if git diff --quiet -- output/playlist.m3u 'output/tvn-live*.m3u8'; then
        echo "[ok] playlist sin cambios — nada que pushear"
        exit 0
    fi

    git add output/playlist.m3u 'output/tvn-live*.m3u8'
    git commit -q -m "chore: update IPTV playlist [rpi1]"
    if git push -q origin main; then
        echo "[ok] playlist actualizada y pusheada"
        exit 0
    fi
    echo "[warn] push rechazado (intento $attempt) — se reintenta desde origin"
done

echo "[error] push falló tras 2 intentos"
exit 1