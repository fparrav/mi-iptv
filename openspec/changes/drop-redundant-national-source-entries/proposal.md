## Why

The four national flagship signals (TVN `0104`, Mega `0105`, CHV `0106`, Canal 13 `0107`) are covered by own dynamic streams: scrapers that read each channel's official website and serve stable wrapper files from GitHub Pages (`tvn-live*.m3u8`, `mega-live*.m3u8`, `chv-live-*.m3u8`, `c13-live-*.m3u8`), refreshed every 15 min by cron. The fetched sources (m3u.cl, iptv-org, televito-tdt, alpox) nevertheless keep contributing additional entries for the same four signals — alternate copies with different URLs (e.g. `redirector.dps.live/hls/13cl?PlaylistM3UCL` pasted into the `streams` config, `CHV ✪ | CL` via the m3u.cl rudo redirector). URL-based dedup cannot collapse them (different URLs), so the player ends up with several `#EXTINF` entries per flagship channel and the user's search is cluttered ("entorpecen la búsqueda").

## What Changes

- `configs/sources.json`: new key `drop_source_entries_for` — list of canonical `tvg-id`s whose non-own entries are redundant (today: `["0104", "0105", "0106", "0107"]`).
- `scripts/update.py`: new filter `drop_redundant_source_entries()`, applied to `filtered` after canonical-ID remapping and before `drop_mirrors_of_own_channels()`. Predicate: drop a channel when its `tvg_id` is in the configured set AND its URL is not an own wrapper URL (`TVN_PAGES_BASE`). Own dynamic/wrapper entries are always kept.
- `CLAUDE.md`: document the new pipeline step.

Out of scope (explicitly kept): thematic sub-channels (CHV Noticias, CHV Deportes, TVN 24 Horas, 13 Kids/Cultura/… , Mega 2, Meganoticias…), foreign lookalikes (Canal 13 México/Guatemala/Argentina, Mega TV US/PE/PY, TVN RD…), and unmatched names such as `Canal 13 (Señal de Pruebas) [CL]` (hash `tvg-id`, not a family alias). None of them are covered by the own scrapers, so they are not redundant.

## Capabilities

### New Capabilities

(none)

### Modified Capabilities

- `chilean-channels-mapping`: the "Channel families have canonical IDs" requirement gains an exception to its "Multiple sources of the same family stay as separate playlist entries sharing one canonical ID" scenario: for canonical IDs listed in `drop_source_entries_for`, non-own source entries are dropped instead of kept as alternate sources.

## Impact

- Code: `scripts/update.py` (one new function, one call site). Config: `configs/sources.json` (+1 key). Docs: `CLAUDE.md`.
- Output: `output/playlist.m3u` loses the redundant flagship entries (today exactly two: the `streams`-config `Canal 13` dps.live link and m3u.cl's `CHV ✪ | CL`); every future run drops any source entry that canonicalizes to `0104`–`0107`. Dropped entries also stop being probed by `filter_dead_streams()`, saving probe time.
- Regenerated `output/` artifacts are NOT committed with this change; the rpi1 cron (which pulls `origin/main` every 15 min) regenerates and publishes them.
- No change to dedup, country filtering, canonicalization aliases, or EPG grouping of sub-channels.