## Context

`scripts/update.py` aggregates 5 M3U sources into one playlist. Since the `chilean-channels-mapping` change (archived 2026-08-08), `match_family()` assigns a canonical `tvg-id` to known Chilean channel variants by comparing the incoming channel's normalized `name` against a literal alias list in `configs/chilean-channels.json`. A later fix (`4b7ce26a7`, "normalize pipe spaces in channel name lookup") added pipe/whitespace collapsing to `_normalize_for_lookup()`, but only ever applied it to the channel-name side of the comparison — `match_family()` still normalizes the stored aliases with `.lower()` only (`scripts/update.py:72`). This asymmetry was verified directly against the 5 live sources: aliases typed in "natural" spaced form (`"canal 24 horas | hd | santiago"`) never match a real name (which is always pipe-compacted before comparison), while aliases someone happened to duplicate in pre-compacted form (Mega, CHV) do match. This leaves real SD/HD variants of TVN 24 Horas, Canal 13 (Kodi), Tele 13, and Tele 13 Radio ungrouped in UHF.

## Goals / Non-Goals

**Goals:**
- Make alias comparison symmetric: both sides of the `in` check in `match_family()` go through the identical `_normalize_for_lookup()` transform.
- Close the one alias-text gap (`cl-tvn-24horas` "Alt." variant) that the code fix alone cannot close, because the alias and the real name use different separators (space vs. pipe) around "alt.", not just different spacing.
- Preserve every existing guarantee from `chilean-channels-mapping`: URL-based dedup untouched, no cross-family alias collisions, CHV / CHV Noticias / CHV Deportes stay disjoint.

**Non-Goals:**
- Generalizing `_normalize_for_lookup()` to strip bracket/paren tags (`[CL]`, `(1080p)`, `✪|CL`) — that fixes a different class of gap (e.g. `"Chilevisión [CL]"`, `"24 horas [CL]"`) and has broader blast radius (touches every family's alias list, not just formatting). Tracked as a follow-up, not part of this change.
- Deduplicating the now-redundant pre-compacted aliases (e.g. Mega's `"mega|hd|santiago"` next to `"mega | sd | santiago"`) — harmless leftovers once both forms normalize identically; cleanup is optional and out of scope here.
- Any change to `deduplicate()`, `filter_channels()`, `is_excluded()`, or pipeline ordering.

## Decisions

### Decision 1: Fix the asymmetry at the comparison site, not by rewriting the JSON

**Decision:** Change `scripts/update.py:72` from `aliases = [a.lower() for a in family_data.get("aliases", [])]` to `aliases = [_normalize_for_lookup(a) for a in family_data.get("aliases", [])]`.

**Rationale:** `_normalize_for_lookup()` already exists and is exactly the transform applied to the channel-name side (line 69). Reusing it guarantees both sides of the comparison are always in sync going forward — any future normalization improvement (e.g. the bracket-stripping follow-up) automatically applies to both sides without a second edit site.

**Alternative considered:** Rewrite every alias in `configs/chilean-channels.json` to the compact, pre-normalized form (matching the original Decision 3 in the archived `chilean-channels-mapping` design, which assumed aliases would be stored pre-normalized). Rejected: it requires touching ~10 alias entries by hand, is easy to get wrong again the next time someone adds an alias by copy-pasting a name straight from a playlist (spaces included), and doesn't fix the root cause — the next spaced alias added will reintroduce the same bug. Fixing the comparison function is a one-time, structural fix.

### Decision 2: Add the missing "Alt." alias as literal data, not as a new normalization rule

**Decision:** Add `"canal 24 horas | sd | santiago | alt."` (pipe before "alt.") as a new alias entry, alongside the existing `"canal 24 horas | sd | santiago alt."` (space before "alt.").

**Rationale:** Verified via simulation that `_normalize_for_lookup("Canal 24 Horas | SD | Santiago | Alt.")` produces `"canal 24 horas|sd|santiago|alt."`, which never equals the existing alias's normalized form `"canal 24 horas|sd|santiago alt."` (no pipe before "alt.") — these are different strings, not a spacing difference Decision 1 can fix. The minimal correction is adding the correctly-separated alias; leaving the old one in place is harmless (it just never matches anything, same as before).

**Alternative considered:** Write a smarter tokenizer that splits on `|` and strips trailing modifier words like "alt." separately. Rejected as unnecessary complexity for a single known variant — the exact-alias-list design explicitly favors verified literal strings over generalized parsing (see `chilean-channels-mapping` proposal's stated non-goal: "No es un motor de fuzzy-matching genérico").

## Risks / Trade-offs

| Risk | Impact | Mitigation |
|------|--------|------------|
| Normalizing aliases could make two previously-distinct aliases (within or across families) collapse to the same string | Low — would silently merge two different channels under one `tvg-id` | Verified programmatically: computed `_normalize_for_lookup()` over every alias in every family and found zero collisions, cross-family or otherwise, before proposing this change |
| Fix could interact badly with URL-based deduplication and cause link loss | Low | Verified end-to-end with a pipeline simulation using real HD/SD URLs (`mdstrm.com/...` vs `170.244.209.30/...`) — `deduplicate()` keeps both entries before and after the fix; only `tvg-id` changes, not URLs |
| Other Chilean families might have the same spaced-alias problem beyond the ones tested | Medium — could leave some variants still ungrouped | Verified against live fetches of all 5 configured sources (`configs/sources.json`) for the affected families; any additional gaps found later are new data-only additions (append an alias), not a code change, since the comparison function is now correct by construction |

## Migration Plan

1. Apply the one-line fix in `scripts/update.py:72`.
2. Add the missing alias to `configs/chilean-channels.json` (`cl-tvn-24horas.aliases`).
3. Run `python3 scripts/update.py` locally and confirm in `output/playlist.m3u`:
   - `Canal 24 Horas | HD | Santiago` → `tvg-id="cl-tvn-24horas"`
   - `Canal 24 Horas | SD | Santiago | Alt.` → `tvg-id="cl-tvn-24horas"`
   - `Canal 13 (Kodi) | HD | Santiago` → `tvg-id="cl-canal13"`
   - `Tele 13 | FHD | Santiago` → `tvg-id="cl-tele13"`
   - `Tele 13 Radio | FHD | Santiago` → `tvg-id="cl-tele13-radio"`
   - `CHV | HD | Santiago` still → `tvg-id="cl-chilevision"`, `CHV Noticias [CL]` still → `tvg-id="cl-chilevision-noticias"` (no regression)
4. No rollback complexity: both changes are purely additive/corrective to existing mechanisms; reverting the single line and the single alias fully restores prior behavior.

## Open Questions

- Should the bracket/tag-stripping follow-up (`"Chilevisión [CL]"`, `"24 horas [CL]"`, `"Canal CHV Noticias (1080p)"`, `"13 Pop | CL"`) become its own change now, or wait until more such variants are observed? Left for the user to decide after this fix ships.
