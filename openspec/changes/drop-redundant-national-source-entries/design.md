## Context

`main()` fetches sources, appends `dynamic_streams` results (own scrapers), writes wrapper files and rewrites those channels' URLs to `TVN_PAGES_BASE` (`https://fparrav.github.io/mi-iptv/output/…`), then remaps canonical `tvg-id`s from `configs/chilean-channels.json`, dedups by URL, filters, probes and writes. Own coverage of the four flagships = wrapper entries; source copies of the same signals survive dedup because their URLs differ.

## Decision: predicate by canonical ID + wrapper-URL test

Drop a channel when `ch.tvg_id in drop_source_entries_for` AND `not ch.url.startswith(TVN_PAGES_BASE)`.

- **Why canonical ID (after remap):** it is the identity the player groups by, and remap already ran over `all_channels` (same object references as `filtered`), so source entries named "CHV ✪ | CL", "Canal 13 (1080p)", "Mega ✪ | CL" etc. already carry `0104`–`0107` by the time the filter runs. No alias-table extensions are needed for the flagships: the four family alias lists already cover the source variants seen in practice.
- **Why the wrapper-URL test instead of `original_source`/`is_dynamic`:** own coverage is exactly "the URL is one of our wrapper files"; that holds for every dynamic type today (`tvn_live`, `rudo_live`, `megamedia_live`, `hls_variants` all write wrappers) and is immune to entries arriving from the `streams` key or with empty `original_source`. `is_dynamic` alone is not enough: the `streams`-config `Canal 13` entry is not dynamic but is a redundant alternate link the user wants gone.
- **Why a config list, not a per-family flag in `chilean-channels.json`:** that file describes channel identity (aliases → canonical ID); "which IDs are redundantly covered by own scrapers" is pipeline policy and changes when scraper coverage changes. Keeping it in `sources.json` (next to `dead_hosts`/`dead_urls`) avoids overloading the mapping file.
- **Placement:** right before `drop_mirrors_of_own_channels(filtered)`, i.e. after canonical remap and before `filter_dead_streams()` — dropped entries then also skip probing.

## Consequences

- Future source variants of the flagships (any source, any URL) are dropped automatically; no maintenance unless a new flagship becomes covered.
- Removing an ID from `drop_source_entries_for` restores alternate-source entries without a code change.
- Entries that never canonicalize (unmatched names, test signals, foreign lookalikes) are untouched — the alias list is a closed set, so false positives remain structurally impossible.