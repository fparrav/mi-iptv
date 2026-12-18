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
6. **Canonicalización + reagrupado chileno** — familias de `chilean-channels.json` (match exacto con exclusiones) reciben su `tvg-id` canónico y `group-title="Chile"`; también entran a "Chile" los canales de fuentes CL-específicas (`m3u.cl`, `iptv-org-cl`) y los nombres con tag `| CL`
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
| iptv-org-cl | iptv-org.github.io/iptv/countries/cl.m3u (81 canales con `tvg-id` estandarizados) | 4 |

### Deduplicación

`normalize_url()` compara `scheme://host/path` ignorando query strings. `normalize_key()` sigue usándose para nombres en otros contextos: strips resolución y tags — `"TVN (1080p) [Geo-blocked]"` → `"tvn"`. Cuando hay duplicados por URL, gana el entry con más metadata (`tvg-id` > `tvg_logo` > `group_title`). Por esto, iptv-org gana sobre otras fuentes para canales que tienen `tvg-id`.

## Documentación

Los avances y modificaciones se documentan en el vault de Obsidian (`/Users/felipe/Library/Mobile Documents/iCloud~md~obsidian/Documents/MyVault`) según las reglas del `CLAUDE.md` del mismo vault.

## Deployment

- `output/playlist.m3u` is served via **GitHub Pages** at `https://fparrav.github.io/mi-iptv/output/playlist.m3u`
- The playlist is regenerated **daily at 07:05 (America/Santiago) by cron on rpi1 — desfasado 5 min del refresh horario para evitar colisión de index.lock** (`scripts/cron_update.sh` → commit `chore: update IPTV playlist [rpi1]`). It no longer runs in GitHub Actions: m3u.cl returns 403 to Actions IPs, so `update.yml` was disabled manually
- The TVN mdstrm token expires in <9h and apps like UHF cache the playlist once a day: TVN entries point at **stable wrapper files** (`output/tvn-live.m3u8` auto + `tvn-live-1080/720/480.m3u8` per quality, served from Pages) that the rpi1 cron rewrites hourly with the current mdstrm→DAI URLs (`fetch_tvn_live` scrapes live.tvn.cl, follows the mdstrm redirect to the Google DAI master and pins the 3 variants). The old Actions workflow `update-tvn-token.yml` ran every 3h blind (`--no-verify`) and is disabled
- **Hourly live-URL refresh** (`scripts/cron_online_refresh.sh` → `scripts/update_online_token.py`, replaces `cron_tvn_token.sh` once added to rpi1's crontab): refreshes the TVN wrappers and probes the pinned URLs of CHV and Canal 13 (rudo.video embed → dpsgo Google DAI event → per-resolution variants, pinned between runs) and Mega (rudo.video embed → dps.live smil), re-extracting only the dead ones. The daily `update.py` run also refreshes all of them via the `rudo_live`/`tvn_live` dynamic-stream scrapers
- Also reachable locally as `http://iptv/playlist.m3u` via:
  - DNS A record in UDM Pro: `iptv` → `10.0.0.205` (rpi1)
  - Traefik dynamic config on rpi1 (`/home/felipe/traefik/iptv.yml`) 302-redirects to GitHub Pages
- rpi1 pushes with a deploy key (`~/.ssh/iptv_deploy`, write access to this repo)
