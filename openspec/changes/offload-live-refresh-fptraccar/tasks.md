## 1. Código en el repo iptv

- [x] 1.1 `scripts/update_online_token.py`: agregar argparse con `--only-tvn` y `--skip-tvn` (mutuamente excluyentes); envolver el bloque TVN en `if not skip_tvn` y los bloques CHV/13/Mega/CNN en `if not only_tvn`. Sin flags = comportamiento idéntico al actual.
- [x] 1.2 `scripts/cron_online_refresh.sh`: propagar `"$@"` a `update_online_token.py`, commit tag `[$(hostname -s)]`, bucle de 2 intentos con `git fetch + reset --hard` antes de cada intento (patrón `cron_update.sh`).
- [x] 1.3 Verificar localmente: `update_online_token.py --help` y ejecución de `--skip-tvn`/`--only-tvn` sin commit accidental (contra una copia temporal de la playlist si hace falta).
- [x] 1.4 Commit + push (scope `pipeline` o `scripts`, gitmoji, sin referencias a IA).

## 2. fptraccar (Oracle A1)

- [x] 2.1 Generar deploy key ed25519 `~/.ssh/iptv_deploy` en fptraccar y agregarla al repo con write access (`gh api repos/fparrav/mi-iptv/keys`); configurar `~/.ssh/config` para github.com.
- [x] 2.2 Clonar el repo en `~/iptv`, crear `.venv`, `pip install -r requirements.txt`, configurar `user.name`/`user.email` de git.
- [x] 2.3 Prueba manual: `bash scripts/cron_online_refresh.sh --skip-tvn` — debe refrescar wrappers y pushear si hay cambios (o reportar sin cambios).
- [x] 2.4 Instalar crontab: `*/10 * * * * cd ~/iptv && bash scripts/cron_online_refresh.sh --skip-tvn >> ~/iptv/.cron.log 2>&1`.

## 3. rpi1 vía rpi-stack

- [x] 3.1 `rpi-stack/ansible/iptv-cron-playbook.yml`: reemplazar el `*/10` completo por horario (`17 * * * *`) con `cron_online_refresh.sh --only-tvn`; mantener `5 7 * * *` diario; actualizar el comentario de cabecera.
- [x] 3.2 Correr el playbook contra rpi1 y verificar el crontab resultante.

## 4. Cleanup y documentación

- [x] 4.1 Borrar `.github/workflows/update.yml` y `.github/workflows/update-tvn-token.yml` (deshabilitados manualmente, reemplazados).
- [x] 4.2 Actualizar `CLAUDE.md` del repo iptv (sección Deployment: nuevo topología rpi1/fptraccar) y el `CLAUDE.md` de rpi-stack (descripción de los crons IPTV).
- [x] 4.3 Nota en el vault de Obsidian según sus reglas; actualizar memories de sesión si corresponde.
- [x] 4.4 Verificación final con la skill verify-gate.