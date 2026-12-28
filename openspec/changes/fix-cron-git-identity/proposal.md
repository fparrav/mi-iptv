## Why

El 2026-12-28, al quitar Tailscale, fptraccar perdió el dominio del que git deducía el correo del autor. Desde las 14:45 cada corrida renovó las URLs pero `git commit` falló (`unable to auto-detect email address`), y Canal 13 dejó de cargar al vencer su sesión DAI.

## What Changes

- Los scripts de cron que publican definen una identidad propia cuando la máquina no tiene `user.email` configurado.

## Capabilities

### New Capabilities

- `cron-publish-identity`: la publicación por cron no depende de la configuración de git de cada máquina.

### Modified Capabilities

## Impact

`scripts/cron_online_refresh.sh`, `scripts/cron_update.sh`, `tests/verify/`.
