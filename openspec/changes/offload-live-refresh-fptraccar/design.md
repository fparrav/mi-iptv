## Contexto

`update_online_token.py` refresca cinco señales con una sola corrida: TVN (scrape `live.tvn.cl` → token mdstrm → wrappers `tvn-live*.m3u8`), CHV y Canal 13 (embed rudo.video → evento dpsgo/Google DAI), Mega (rudo.video → dps.live smil) y CNN Chile (live de YouTube). Hoy corre completa cada 10 min en rpi1.

Tests de egreso 2026-12-21 (curl desde cada candidato):

| Host | rpi1 (residencial) | GitHub Actions | fptraccar (Oracle A1) |
|---|---|---|---|
| m3u.cl | ✓ | ✗ 403 (histórico) | ✓ 200 |
| live.tvn.cl | ✓ | — | ✗ 403 |
| mdstrm.com | ✓ | ✗ 403 (histórico) | — |
| rudo.video / origin.dpsgo.com / dai.google.com / dps.live / YouTube | ✓ | — | ✓ 200 |

GitHub Actions además encola runners >10 min (observado) y el historial del repo documenta skips de 10-17 h en schedules horarios. fptraccar tiene Python 3.10, git, 25 G libres y corre 24/7 (Traccar).

## Decisiones

1. **TVN se queda en rpi1**, horario (`--only-tvn`). El token mdstrm vence en <9 h; horario sobra y reduce los pushes que disparan `update-epg.yml` (hoy cada ~10 min cuando el token rota).
2. **CHV/13/Mega/CNN a fptraccar cada 10 min** (`--skip-tvn`): mantiene la cadencia probada. Se descarta GitHub por cadencia y confiabilidad de scheduling.
3. **Flags en `update_online_token.py`**: `--only-tvn` / `--skip-tvn`, mutuamente excluyentes (argparse). Sin flags = comportamiento actual (compatibilidad hacia atrás con el cron viejo de rpi1 durante la transición).
4. **`cron_online_refresh.sh`**: propaga `"$@"` al script Python, etiqueta el commit con `$(hostname -s)` (en vez del `[rpi1]` fijo) y reintenta el push con re-fetch (mismo patrón de 2 intentos que `cron_update.sh`) porque ahora hay dos pushers a `main`.
5. **Auth de fptraccar**: deploy key ed25519 nueva (`~/.ssh/iptv_deploy` en fptraccar) con write access, mismo patrón que rpi1. Clon por `ssh://git@github.com/fparrav/mi-iptv.git`.
6. **Gestión del cron de fptraccar**: manual por ahora (crontab + documentación en `CLAUDE.md`); ansible-izarlo (traccar repo o playbook nuevo) queda como follow-up opcional.
7. **Orden de despliegue**: (a) push del código con flags → (b) setup y prueba de fptraccar → (c) cambio del crontab de rpi1 vía playbook → (d) cleanup de workflows muertos. Así no hay ventana sin refresco: rpi1 sigue con el `*/10` completo hasta que fptraccar está probado.

## Riesgos y mitigaciones

- **Oracle recupera la A1** (tier gratuito): Traccar genera tráfico continuo que la mantiene activa; si pierde la máquina, se recrea y se reinstala el cron (documentado).
- **fptraccar caído**: CHV/13/Mega/CNN dejan de refrescarse hasta que vuelva. Los UUIDs DAI pinneados "keep serving" (documentado en `fetch_rudo_live`), así que la degradación es lenta, no inmediata.
- **Push races rpi1 ↔ fptraccar**: reintento con re-fetch en `cron_online_refresh.sh`; peor caso, el cambio se aplica en la corrida siguiente (10 min).
- **TVN horario vs 10 min**: si el token rotara en <1 h (no observado; vence en <9 h), TVN podría quedar muerto hasta la siguiente corrida. Aceptable.