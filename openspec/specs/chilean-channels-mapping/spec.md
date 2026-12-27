## Purpose

Provide a canonical, data-driven mapping from the many source-specific channel name variants seen across `configs/sources.json` feeds (m3u.cl, iptv-org, Televito TDT, Alplox) to a single canonical `tvg-id` per real-world Chilean national TV channel family. This lets IPTV players group alternate-source entries of the same channel (e.g. "CHV" and "Chilevisión" and "CHV|HD|Alt.") under one id, while keeping distinct sub-channels (e.g. CHV Deportes vs CHV flagship) separate, and while excluding international lookalikes (e.g. Spain's "24 Horas" vs TVN's "Canal 24 Horas").

## Requirements

### Requirement: Channel families have canonical IDs

The system SHALL assign a canonical, human-readable slug ID (`cl-<channel>`) to every channel belonging to one of the 22 specified Chilean national TV channel families. The canonical ID replaces any existing `tvg-id` (from M3U sources or computed hash) in the final playlist output.

A channel belongs to a family if:
- Its `name` or `tvg-name` exactly matches **any** entry in the family's `aliases` list after case-insensitive comparison, AND
- It does NOT match any entry in the exclusion list (see below).

#### Scenario: TVN flagship maps correctly, reusing the real EPG id instead of a new slug

- **WHEN** a channel arrives with `name` exactly matching a verified `cl-tvn` alias — e.g., `name` = "TVN", "TVN (1080p)", or "TVN ✪ | CL"
- **THEN** its `tvg-id` is set to `"0104"` — the family's `canonical_id`, which for `cl-tvn` is the real id already verified against the Puticastillo EPG (`configs/epg-mapping.json`), NOT an invented slug. This applies to any family that already has a real `epg-mapping.json` entry (today: TVN, La Red, Telecanal, TV Más); families without one (Mega, Chilevisión, Canal 13, etc.) get an invented `cl-*` slug as their `canonical_id` instead.

#### Scenario: TVN 24 Horas (Chile) maps correctly

- **WHEN** a channel arrives with `name` exactly matching one of the verified `cl-tvn-24horas` aliases — e.g., `name` = "Canal 24 Horas | HD | Santiago" or "TVN 24 Horas ✪ | CL"
- **THEN** its `tvg-id` is set to `"cl-tvn-24horas"`.
- **NOTE**: matching is against the literal alias list only. It must NOT be substring/"contains" matching — a "contains 'Canal 24 Horas'" rule would also match Spain's `24 Horas (1080p)` (`tvg-id="24Horas.es@SD"`), which is exactly the false-positive this family exists to avoid.

#### Scenario: TVN 3 (separate signal) maps correctly

- **WHEN** a channel arrives with `name` = "TVN3" or `tvg-name` = "TVN3" — a real separate signal
- **THEN** its `tvg-id` is set to `"cl-tvn-3"`.

#### Scenario: Chilevisión flagship maps correctly

- **WHEN** a channel arrives with `name` = "CHV", `name` = "ChileVision", or any other alias in the Chilevisión family — e.g., `tvg-name` = "CHV|HD|Santiago"
- **THEN** its `tvg-id` is set to `"cl-chilevision"`.

#### Scenario: CHV Noticias maps correctly

- **WHEN** a channel arrives with `name` exactly matching a verified `cl-chilevision-noticias` alias — e.g., `name` = "CHV Noticias ✪ | CL" or "CHV Noticias [CL]"
- **THEN** its `tvg-id` is set to `"cl-chilevision-noticias"`.
- **NOTE**: this alias list is deliberately disjoint from `cl-chilevision`'s alias list — "CHV" and "CHV Noticias" must never share a canonical ID, which is the exact distinction the user raised at the start of this exploration.

#### Scenario: CHV Deportes maps correctly

- **WHEN** a channel arrives with `name` exactly matching a verified `cl-chilevision-deportes` alias — e.g., `name` = "CHV Deportes ✪ | CL"
- **THEN** its `tvg-id` is set to `"cl-chilevision-deportes"`.

#### Scenario: Mega flagship maps correctly

- **WHEN** a channel arrives with `name` = "Mega", or `tvg-name` = "Mega|HD|Santiago", or any other Mega family alias
- **THEN** its `tvg-id` is set to `"cl-mega"`.

#### Scenario: Meganoticias maps correctly

- **WHEN** a channel arrives with `name` exactly matching a verified `cl-mega-noticias` alias — e.g., `name` = "Meganoticias ✪ | CL" or "Meganoticias [CL]"
- **THEN** its `tvg-id` is set to `"cl-mega-noticias"`.

#### Scenario: Mega 2 (separate signal) maps correctly

- **WHEN** a channel arrives with `name` = "Mega 2" or `tvg-name` containing "Mega2" — a real separate signal
- **THEN** its `tvg-id` is set to `"cl-mega-2"`.

#### Scenario: Canal 13 flagship maps correctly

- **WHEN** a channel arrives with `name` exactly matching a verified `cl-canal13` alias — e.g., `name` = "Canal 13 (Kodi) | HD | Santiago", "Canal 13 (1080p)", or "Canal 13 ✪ | CL"
- **THEN** its `tvg-id` is set to `"cl-canal13"`.
- **NOTE**: matching must be exact-alias, never substring "contains 'Canal 13'" — a contains-rule would also match every excluded lookalike (Canal 13 Bajío/Campeche/Chiapas/Esquipulas/Guadalajara/Michoacán/Oaxaca/Puebla/Tabasco in Mexico/Guatemala, Viva Nicaragua Canal 13, Canal 13 Jujuy/La Rioja/San Luis in Argentina, Channel 13 Tel Aviv in Israel). The exclusion list is a defense-in-depth safety net, not the primary mechanism preventing these collisions — the primary mechanism is that the alias list is a closed, curated set that never contains these strings in the first place.

#### Scenario: Tele 13 (TV) maps correctly

- **WHEN** a channel arrives with `name` exactly matching the verified `cl-tele13` alias — e.g., `name` = "Tele 13 | FHD | Santiago"
- **THEN** its `tvg-id` is set to `"cl-tele13"`.

#### Scenario: Tele 13 Radio maps correctly

- **WHEN** a channel arrives with `name` exactly matching the verified `cl-tele13-radio` alias — e.g., `name` = "Tele 13 Radio | FHD | Santiago"
- **THEN** its `tvg-id` is set to `"cl-tele13-radio"`.
- **NOTE**: `cl-tele13` and `cl-tele13-radio` are deliberately separate families — same holding, but radio and TV are different signals and must not share a canonical ID.

#### Scenario: 13C maps correctly

- **WHEN** a channel arrives with `name` exactly matching the verified `cl-13c` alias — e.g., `name` = "13C (1080p)"
- **THEN** its `tvg-id` is set to `"cl-13c"`.
- **NOTE**: 13C ("13 Cable", formerly UCTV Señal 3) is its own family — confirmed via Wikipedia during exploration — and must not be merged with `cl-canal13` nor with any future "13 Cultura" entry (a distinct signal not currently present in any source).

#### Scenario: 13 Entretención maps correctly

- **WHEN** a channel arrives with `name` exactly matching the verified `cl-13-entretencion` alias — e.g., `tvg-name` = "13E.cl@SD"
- **THEN** its `tvg-id` is set to `"cl-13-entretencion"`.

#### Scenario: tvg-name suppression already handled — no change needed

- **VERIFIED**: `Channel.to_m3u_line()` (scripts/update.py:39) already suppresses `tvg-name` for every channel that has a `tvg-id`, globally — `if self.tvg_name and not self.tvg_id`. This is not scoped to m3u.cl; it applies to the whole pipeline already, including the ~522 channels that get a hash-based `tvg-id` assigned in `main()`.
- **THEREFORE**: this change requires no new code for tvg-name suppression. The corresponding implementation task was removed from tasks.md as redundant.

#### Scenario: Channel with existing tvg-id gets canonical override

- **WHEN** a channel arrives with an existing `tvg-id` from its source (e.g., iptv-org's "Nombre.pais@SD" format or m3u.cl numeric IDs) AND the channel matches a family alias
- **THEN** the `tvg-id` is replaced by the canonical slug (e.g., `"cl-chilevision"`) in the output playlist.

#### Scenario: Multiple sources of the same family stay as separate playlist entries sharing one canonical ID

- **WHEN** two or more channels match the same family alias but have different stream URLs (e.g., `CHV` from the `streams` config and `CHV | HD | Alt.` from televito-tdt)
- **THEN** URL-based deduplication (`normalize_url`) is unaffected — each distinct URL remains its own `#EXTINF` entry in the output M3U — but every one of those entries receives the same canonical `tvg-id` (e.g., `cl-chilevision`), so IPTV players that group by `tvg-id` treat them as alternate sources/fallback for the same channel. If two matched entries happen to share the exact same normalized URL, existing dedup logic already collapses them to one entry before this step runs.

#### Scenario: International channels with similar names are excluded

- **WHEN** a channel's name matches a Chilean family pattern but also matches an exclusion rule (e.g., "24 Horas (1080p)" with tvg-id suffix ".es@SD" indicating Spain/RTVE)
- **THEN** the channel is NOT assigned a Chilean canonical ID and falls through to the default hash-based behavior.

#### Scenario: Channels without tvg-id get hash fallback unchanged

- **WHEN** a channel does not match any family alias AND does not match any exclusion rule
- **THEN** its `tvg-id` is computed as `sha256(normalize_key(name) + group_title)[:16]`, preserving existing behavior for non-Chilean and unrecognized channels.

### Requirement: Channel alias table is data-driven and auditable

The mapping between channel families, their verified aliases, and the exclusion list SHALL be stored in a JSON data file (`configs/chilean-channels.json`) rather than hardcoded in Python logic. The file structure SHALL be:

```json
{
  "_comment": "Chilean national TV channels — canonical IDs + alias tables",
  "families": {
    "cl-tvn": {
      "aliases": ["TVN", "TVN (1080p)", "TVN [CL]", "TVN ✪|CL"],
      "canonical_id": "0104",
      "canonical_name": "TVN"
    },
    "cl-chilevision": {
      "aliases": ["CHV", "CHV|HD|Alt.", "CHV|HD|Santiago", "ChileVision (1080p)"],
      "canonical_id": "cl-chilevision",
      "canonical_name": "Chilevisión"
    },
    ...
  },
  "exclusions": {
    "24 Horas España": {
      "pattern": "24 Horas",
      "reason": "Spain RTVE, not Chilean",
      "tvg_id_hint": "*.es@"
    },
    ...
  }
}
```

#### Scenario: Alias table is loaded and accessible at runtime

- **WHEN** `update.py` runs
- **THEN** it reads `configs/chilean-channels.json`, parses the families and exclusions, and uses them for channel mapping.

#### Scenario: New aliases can be added without code changes

- **WHEN** a new alias is discovered for an existing family (e.g., "Nuestra TV" maps to TVN)
- **THEN** the user can add it by editing `configs/chilean-channels.json` only — no Python code change required.

#### Scenario: Family canonical_id reuses a real EPG id when one already exists

- **WHEN** a family's alias list overlaps with an existing entry in `configs/epg-mapping.json` (today: TVN, La Red, Telecanal, TV Más)
- **THEN** that family's `canonical_id` in `chilean-channels.json` is set to the real EPG id (e.g., `"0104"` for TVN), not an invented `cl-*` slug — so all variants of that family converge on the id that already has working EPG program-guide data, instead of losing it.

#### Scenario: Exclusion patterns include both name and tvg-id heuristics

- **WHEN** an exclusion rule is defined (e.g., "24 Horas España")
- **THEN** the pattern matches against both `name` AND `tvg-id` suffix heuristics (e.g., `.es@SD` iptv-org convention).

### Requirement: Accent folding for lookup normalization

The channel lookup mechanism SHALL fold diacritical marks and normalize case before comparing against family aliases, to handle variants like "Canal 13" vs "Canal Thirteen" correctly. However, the primary comparison uses the exact alias table entries (no fuzzy matching beyond accent/case folding).

#### Scenario: Accent-insensitive lookup works for Canal 13

- **WHEN** a channel arrives with `name` = "Canal 13" or `tvg-name` = "Canal 13|HD|Santiago"
- **THEN** the lookup folds accents and matches against the exact alias entry `"Canal 13"` in the family table.

#### Scenario: Case-insensitive lookup works for CHV

- **WHEN** a channel arrives with `tvg-name` = "CHV" or `name` = "chv"
- **THEN** case folding ensures both variants match the alias `"CHV"`.

### Requirement: Pipeline integration respects existing behavior for non-matching channels

Channels that do not belong to any of the 22 Chilean families SHALL continue through the pipeline unchanged — dedup by URL, placeholder filter, country filter, sort — exactly as before. Only `tvg-id` assignment is affected for matched channels.

#### Scenario: Non-Chilean channels pass through unchanged

- **WHEN** a channel from Argentina, Mexico, Colombia, etc. does not match any Chilean family alias
- **THEN** it retains its original `tvg-id` (from source) or hash-based ID, and continues through dedup/filter/sort normally.

#### Scenario: Country filter still applies after canonical mapping

- **WHEN** a channel is mapped to a Chilean canonical ID but originated from an international source
- **THEN** the country filter (`default_country: "CL"`) still applies based on the channel's `country` field, not its newly assigned `tvg-id`.
