# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Commands

```bash
# Setup
pip install -r requirements.txt

# Run the aggregator (generates output/playlist.m3u)
python scripts/update.py
```

No test suite exists. Validate changes by running the script and inspecting `output/playlist.m3u`.

To publish: commit `output/playlist.m3u` and push — GitHub Pages sirve el archivo automáticamente. El workflow de GitHub Actions (`workflow_dispatch`) también puede dispararse manualmente desde la UI de GitHub.

## Architecture

Single-script pipeline in `scripts/update.py`:

1. **Fetch** — downloads each enabled source from `configs/sources.json` in priority order
2. **Parse** — `parse_m3u()` converts raw M3U text into `Channel` dataclass instances
3. **Deduplicate** — `deduplicate()` deduplicates by URL (scheme+host+path, ignoring query params); keeps the entry with richer metadata when URLs collide
4. **Filter placeholders** — `is_placeholder()` drops separator/non-channel entries
5. **Filter by country** — `filter_channels()` keeps channels matching `default_country` (default: `"CL"`) plus channels with no country (grouped as `"Other"`)
6. **Canonicalización + reagrupado chileno** — familias de `chilean-channels.json` (match exacto con exclusiones) reciben su `tvg-id` canónico y `group-title="Chile"`; también entran a "Chile" los canales de fuentes CL-específicas (`m3u.cl`, `iptv-org-cl`) y los nombres con tag `| CL`. Después se descartan las entradas de fuentes cuyo `tvg-id` canónico esté en `drop_source_entries_for` de `configs/sources.json` (hoy 0104-0107: TVN/Mega/CHV/13, cubiertos por los scrapers propios vía wrappers en Pages) y cuya URL no sea un wrapper propio — son copias redundantes de origen desconocido que entorpecen la búsqueda en el player
7. **Sondeo de streams muertos** — cada canal chileno estático se prueba (2 intentos, 8 en paralelo); los que no sirven un M3U válido se descartan. Los dinámicos (TVN/CHV/13/Mega) quedan excluidos: se re-extraen en cada corrida y se renuevan horario con `update_online_token.py`
8. **Sort** — by `group_title` then `name`
9. **Write** — `write_m3u()` outputs to `output/playlist.m3u`

## Configuration (`configs/sources.json`)

- `sources[]` — list of M3U URLs; toggle with `"enabled": false`, order via `"priority"`
- `default_country` — ISO country code to filter by (e.g. `"CL"`)
- `enabled_groups` — list of group titles to include, or `["all"]` to skip group filtering
- `epg_urls[]` — EPG URLs embebidas en el header `url-tvg` del M3U (consumidas por el player IPTV)

### Fuentes activas

| Nombre | URL | Prioridad |
|---|---|---|
| alpox-json-teles | github.com/Alplox/json-teles | 1 |
| m3u.cl | m3u.cl/lista/CL.m3u (incluye `tvg-id` numéricos propios) | 2 |
| televito-tdt | github.com/Televito/TDT-Mundo | 3 |
| iptv-org-cl | iptv-org.github.io/iptv/countries/cl.m3u (224 canales con `tvg-id` estandarizados) | 4 |
| iptv-org-spa | iptv-org.github.io/iptv/languages/spa.m3u (canales en español de todo el mundo) | 5 |

### Deduplicación

`normalize_url()` compara `scheme://host/path` ignorando query strings. `normalize_key()` sigue usándose para nombres en otros contextos: strips resolución y tags — `"TVN (1080p) [Geo-blocked]"` → `"tvn"`. Cuando hay duplicados por URL, gana el entry con más metadata (`tvg-id` > `tvg_logo` > `group_title`). Por esto, iptv-org gana sobre otras fuentes para canales que tienen `tvg-id`.

## Documentación

Los avances y modificaciones se documentan en el vault de Obsidian (`/Users/felipe/Library/Mobile Documents/iCloud~md~obsidian/Documents/MyVault`) según las reglas del `CLAUDE.md` del mismo vault.

## Deployment

- `output/playlist.m3u` is served via **GitHub Pages** at `https://fparrav.github.io/mi-iptv/output/playlist.m3u`
- The playlist is regenerated **daily at 07:05 (America/Santiago) by cron on rpi1** (`scripts/cron_update.sh` → commit `chore: update IPTV playlist [rpi1]`). It cannot run in GitHub Actions: m3u.cl returns 403 to Actions IPs (the disabled `update.yml` was removed)
- The TVN mdstrm token expires in <9h and apps like UHF cache the playlist once a day: TVN entries point at **stable wrapper files** (`output/tvn-live.m3u8` auto + `tvn-live-1080/720/480.m3u8` per quality, served from Pages) that the rpi1 cron rewrites hourly with the current mdstrm→DAI URLs (`fetch_tvn_live` scrapes live.tvn.cl, follows the mdstrm redirect to the Google DAI master and pins the 3 variants)
- Meganoticias, Megatiempo y Mega 2 (`megamedia_live`; Mega 2 desde mega.cl) usan el mismo patrón que TVN (token mdstrm, segmentos gateados por UA vía proxy `mdstrm-proxy`, solo LAN); rpi1 los refresca junto con TVN en `--only-tvn`
- **Live-URL refresh split by egress** (tests 2026-12-21; `scripts/update_online_token.py --only-tvn|--skip-tvn`, driven by `scripts/cron_online_refresh.sh`):
  - **rpi1, cada 15 min (minutos 10, 25, 40 y 55), `--only-tvn`**: live.tvn.cl y mdstrm.com solo responden desde IP residencial (Oracle devuelve 403 de live.tvn.cl; GitHub Actions 403 de mdstrm). 15 min porque la URL interna del wrapper TVN muere en ~30-50 min (diagnóstico 2026-12-20). Los minutos van desfasados de fptraccar (:00/:15/:30/:45) para que los dos pushers nunca colisionen: antes, rpi1 en `*/15` coincidía con fptraccar en `:00`/`:30` y Pages cancelaba el run en curso (~40 runs cancelados/día, notificados como fallo en la app móvil)
  - **fptraccar (Oracle A1, `ubuntu@`), cada 15 min, `--skip-tvn`**: refresca CHV/Canal 13 (rudo.video → evento dpsgo/Google DAI, variantes pinneadas entre corridas), Mega (rudo.video → dps.live smil), CNN Chile (live de YouTube). La extracción propia de TVN 24 Horas se **retiró por completo** el 2026-12-26 (fetcher `mdstrm_live`, sus pruebas y la entrada `24h-live` de configuración): el feed mdstrm `689ba606…` resultó ser un rebroadcast desfasado ~3 h del live y no es la fuente correcta; las entradas de 24 Horas que ya estaban en la playlist (iptv-org `24Horas.cl@SD` y la ✪ de m3u.cl) son canales/fuentes independientes y se conservan. El fix del edge a3 en el proxy mdstrm (rpi-stack) se conserva por sí mismo. (Era `*/10`; se pasó a `*/15` el 2026-12-26 para bajar de ~240 a ~190 runs/día y no colisionar con rpi1) Repo en `~/iptv` con `.venv` (requiere `python3.10-venv`), crontab manual conviviendo con duckdns, y push con su propia deploy key `~/.ssh/iptv_deploy` (write access, id distinta a la de rpi1)
  - **rpi2, respaldo, cada 5 min (`scripts/cron_backup_refresh.sh`)**: si no hay commit `[rpi1]` en 20 min, ejecuta `--only-tvn` (como máximo cada 15 min) y publica como `[rpi2]` con su propia deploy key. Se instala con `ansible/iptv-cron-playbook.yml` de rpi-stack
  - Los dos pushers a `main` se protegen con reintento de push + re-fetch (peor caso: cambio aplicado en la corrida siguiente)
- Also reachable locally as `http://iptv/playlist.m3u` via:
  - DNS A record in UDM Pro: `iptv` → `10.0.0.205` (rpi1)
  - Traefik dynamic config on rpi1 (`/home/felipe/traefik/iptv.yml`) 302-redirects to GitHub Pages
- rpi1 pushes with a deploy key (`~/.ssh/iptv_deploy`, write access to this repo)
