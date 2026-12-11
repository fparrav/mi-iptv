#!/usr/bin/env bash
# Refresco horario del token TVN desde rpi1.
#
# Corre update_tvn_token.py en modo verificación (default): mdstrm.com
# bloquea las IPs de GitHub Actions (403) pero no la IP residencial, así
# que aquí el token actual se verifica de verdad contra la API y solo se
# reemplaza si está inválido. Reemplaza al workflow de Actions, que
# corría a ciegas (--no-verify).
set -euo pipefail
cd "$(dirname "$0")/.."

git fetch -q origin
git reset -q --hard origin/main

if .venv/bin/python scripts/update_tvn_token.py; then
    echo "[ok] token TVN válido — sin cambios"
    exit 0
fi

# exit 1 = script actualizó el token en el archivo local → commitear
if git diff --quiet output/playlist.m3u; then
    echo "[ok] sin cambios que pushear"
    exit 0
fi

git add output/playlist.m3u
git commit -q -m "chore: update TVN token [rpi1]"
if git push -q origin main; then
    echo "[ok] token TVN renovado y pusheado"
else
    echo "[warn] push rechazado — se resolverá en la próxima corrida"
fi