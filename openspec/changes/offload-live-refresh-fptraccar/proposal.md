## Why

El cron de rpi1 que corre cada 10 min (`cron_online_refresh.sh` → `update_online_token.py`) refresca las URLs en vivo de TVN, CHV, Canal 13, Mega y CNN Chile. Ese trabajo puede partirse: tests de egreso (2026-12-21) mostraron que

- **TVN debe quedarse en rpi1**: `live.tvn.cl` responde 403 desde fptraccar (Oracle) y `mdstrm.com` responde 403 desde GitHub Actions (documentado en el historial del repo). Solo la IP residencial de rpi1 alcanza ambos.
- **CHV / Canal 13 / Mega / CNN Chile pueden salir de rpi1**: `rudo.video`, `origin.dpsgo.com`, `dai.google.com`, `dps.live` y YouTube responden 200 desde fptraccar.
- **GitHub Actions es el candidato más débil**: mínimo horario con corridas encoladas (observado >10 min de cola) y skips de 10-17 h documentados en `update-tvn-token.yml`; fptraccar mantiene la cadencia de 10 min ya probada.

## What Changes

- `scripts/update_online_token.py`: flags `--only-tvn` (solo TVN, para rpi1) y `--skip-tvn` (todo salvo TVN, para fptraccar), mutuamente excluyentes.
- `scripts/cron_online_refresh.sh`: propaga argumentos a `update_online_token.py` y gana reintento de push con re-fetch (mismo patrón que `cron_update.sh`).
- Crontab de rpi1 (vía `rpi-stack/ansible/iptv-cron-playbook.yml`): el `*/10` completo pasa a horario con `--only-tvn`; el diario 07:05 (`cron_update.sh`) no cambia.
- fptraccar (Oracle A1, `ubuntu@`): nuevo clone del repo + deploy key con write + venv + cron `*/10` con `--skip-tvn`. Setup manual, documentado en `CLAUDE.md` (ansible-izarlo es follow-up opcional).
- Fuera los workflows muertos `.github/workflows/update.yml` y `update-tvn-token.yml` (deshabilitados manualmente desde antes).

## Capabilities

### New Capabilities

(none)

### Modified Capabilities

(none — la salida del pipeline no cambia; solo cambia qué máquina ejecuta cada parte del refresco)

## Impact

- rpi1: de 146 corridas/día a 25 (diaria + TVN horario). Menos presión en el RPi y menos pushes → menos disparos del workflow de EPG.
- fptraccar: un cron ligero cada 10 min (git fetch + python + eventual push).
- Riesgos: tier gratuito de Oracle (la A1 ya corre Traccar 24/7, no inactiva); si fptraccar cae, CHV/13/Mega/CNN dejan de refrescarse (los UUIDs DAI pinneados siguen sirviendo mientras el evento viva). Dos pushers a `main` (rpi1 + fptraccar) con reintento por rebase.