## 1. Config and code

- [x] 1.1 Add `"drop_source_entries_for": ["0104", "0105", "0106", "0107"]` to `configs/sources.json`.
- [x] 1.2 Add `drop_redundant_source_entries(channels, canonical_ids)` to `scripts/update.py`: keep a channel unless `ch.tvg_id in canonical_ids` and `not ch.url.startswith(TVN_PAGES_BASE)`; return `channels` unchanged when the set is empty.
- [x] 1.3 Call it in `main()` on `filtered` immediately before `filtered = drop_mirrors_of_own_channels(filtered)`, passing `set(config.get("drop_source_entries_for", []))`.
- [x] 1.4 Document the step in `CLAUDE.md` (architecture pipeline list + a note that own wrapper coverage defines "own" entries).

## 2. Verify

- [x] 2.1 Run `.venv/bin/python scripts/update.py` locally (bounded timeout) and confirm in `output/playlist.m3u`: the two redundant flagship entries are gone (dps.live `Canal 13`, m3u.cl `CHV ✪ | CL`), all own wrapper entries for `0104`–`0107` remain, and thematic/foreign lookalikes (CHV Noticias, 13 Kids, Canal 13 Jalisco, Mega TV US, `Canal 13 (Señal de Pruebas) [CL]`) are untouched.
- [x] 2.2 Confirm total channel count drops by exactly the number of removed redundant entries (no collateral loss).
- [x] 2.3 `git restore output/` so generated artifacts are not part of the commit (the rpi1 cron regenerates and publishes them).

## 3. Ship

- [x] 3.1 Commit `scripts/update.py`, `configs/sources.json` and `CLAUDE.md` together (scoped commit, one scope) and push after rebase onto `origin/main`.
- [x] 3.2 Within ~15 min confirm via the rpi1 cron commit / Pages playlist that the published playlist no longer contains the redundant flagship entries.