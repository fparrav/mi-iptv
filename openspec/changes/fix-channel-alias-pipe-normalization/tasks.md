## 1. Fix alias normalization in match_family()

- [x] 1.1 In `scripts/update.py`, change `match_family()` (line ~72) so stored aliases are normalized with `_normalize_for_lookup()` instead of `.lower()` only, matching the normalization already applied to the incoming channel name. @worker:free
- [x] 1.2 Add the missing alias `"canal 24 horas | sd | santiago | alt."` to the `cl-tvn-24horas` family in `configs/chilean-channels.json` (keep the existing `"canal 24 horas | sd | santiago alt."` entry — harmless, no longer needed but not worth removing in this change). @worker:free

## 2. Verify no regressions

- [x] 2.1 Run a script (throwaway, not committed) that normalizes every alias across every family in `configs/chilean-channels.json` with the updated function and confirms zero cross-family collisions (same check performed during exploration — must still hold after any manual edits). @worker:orchestrator
- [x] 2.2 Run `python3 scripts/update.py` and confirm in `output/playlist.m3u`: @worker:orchestrator
  - [x] 2.2.1 `Canal 24 Horas | HD | Santiago` → `tvg-id="cl-tvn-24horas"`
  - [x] 2.2.2 `Canal 24 Horas | SD | Santiago | Alt.` → `tvg-id="cl-tvn-24horas"`
  - [x] 2.2.3 `Canal 13 (Kodi) | HD | Santiago` → `tvg-id="cl-canal13"`
  - [x] 2.2.4 `Tele 13 | FHD | Santiago` → `tvg-id="cl-tele13"`
  - [x] 2.2.5 `Tele 13 Radio | FHD | Santiago` → `tvg-id="cl-tele13-radio"`
  - [x] 2.2.6 `CHV | HD | Santiago` still → `tvg-id="cl-chilevision"` (no regression)
  - [x] 2.2.7 `CHV Noticias [CL]` still → `tvg-id="cl-chilevision-noticias"` (no regression, not merged with Chilevisión)
  - [x] 2.2.8 Total channel count after dedup/filter stays close to the prior baseline (no unexpected drop from a broken normalization edge case)
- [x] 2.3 Commit `scripts/update.py`, `configs/chilean-channels.json`, and the regenerated `output/playlist.m3u` together; push per the project's publish flow (GitHub Pages serves `output/playlist.m3u` directly). @worker:orchestrator
  - Commit created locally as `3be7d1aa5`, then rebased onto `origin/main` (256 unrelated remote auto-commits) as `1da7e554d` and pushed. `output/playlist.m3u` regenerated post-rebase to resolve the generated-file conflict; fix verified present after regen. `origin/main` confirmed at `1da7e554d` via `git ls-remote`.
