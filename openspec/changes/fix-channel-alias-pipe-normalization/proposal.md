## Why

`match_family()` (`scripts/update.py:57-75`) is supposed to assign a canonical `tvg-id` to every known Chilean channel variant so IPTV clients like UHF group them into one entry. It normalizes the incoming channel `name` with `_normalize_for_lookup()` (lowercase + diacritic stripping + collapsing whitespace around `|`), but only applies `.lower()` to the stored `aliases` from `configs/chilean-channels.json` — never the same whitespace/pipe collapsing. Aliases hand-typed in the "natural" spaced form (`"canal 24 horas | hd | santiago"`) can therefore never equal a real channel name, which is always pipe-compacted by `_normalize_for_lookup()`. Families only group correctly today because someone manually duplicated a handful of aliases in pre-compacted form (Mega, CHV) — a workaround that was never applied to TVN 24 Horas, Canal 13 (Kodi), Tele 13, or Tele 13 Radio, leaving their real SD/HD variants stuck on hash-based `tvg-id`s and un-grouped in UHF.

## What Changes

- `scripts/update.py`: apply `_normalize_for_lookup()` to each stored alias inside `match_family()` (not just `.lower()`), so alias comparison uses the exact same normalization as the incoming channel name.
- `configs/chilean-channels.json`: add the alias `"canal 24 horas | sd | santiago | alt."` to the `cl-tvn-24horas` family. The existing entry `"canal 24 horas | sd | santiago alt."` joins "santiago" and "alt." with a space instead of a pipe, so it can never equal the real source string (`"Canal 24 Horas | SD | Santiago | Alt."`) even after the code fix.

## Capabilities

### New Capabilities

(none)

### Modified Capabilities

- `chilean-channels-mapping`: the "Channel families have canonical IDs" requirement's alias-matching mechanism changes from case-insensitive-only comparison to full `_normalize_for_lookup()` comparison (accent folding + pipe/whitespace collapsing) on both sides of the match. The scenario "TVN 24 Horas (Chile) maps correctly" (which already documents `"Canal 24 Horas | HD | Santiago"` as an expected-matching alias) currently fails in the real implementation for the HD/SD/Alt variants — this change makes the implementation satisfy the existing documented scenario, and extends it to cover the "Alt." SD variant explicitly.

## Impact

- Code: `scripts/update.py` (`match_family()`, ~1 line).
- Config data: `configs/chilean-channels.json` (`families.cl-tvn-24horas.aliases`, +1 entry).
- Output: `output/playlist.m3u` will show `tvg-id="cl-tvn-24horas"` instead of a hash for `Canal 24 Horas | HD | Santiago` and `Canal 24 Horas | SD | Santiago | Alt.` (televito-tdt), and `tvg-id="cl-canal13"` / `"cl-tele13"` / `"cl-tele13-radio"` instead of a hash for `Canal 13 (Kodi) | HD | Santiago`, `Tele 13 | FHD | Santiago`, and `Tele 13 Radio | FHD | Santiago`. No URLs, logos, or group titles change; deduplication behavior (`deduplicate()`) and the CHV / CHV Noticias / CHV Deportes separation are unaffected (verified: zero cross-family alias collisions after normalization).
- Out of scope: bracket/parenthesis tag variants (e.g. `"Chilevisión [CL]"`, `"24 horas [CL]"`, `"Canal CHV Noticias (1080p)"`, `"13 Pop | CL"`) are a separate, broader normalization gap (`_normalize_for_lookup()` doesn't strip `(1080p)`/`[CL]`-style tags) and are not addressed by this change.
