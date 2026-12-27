## 1. Crear tabla canónica de canales chilenos

- [x] 1.1 Crear `configs/chilean-channels.json` con estructura `{ families: {}, exclusions: {} }` y las 24 familias verificadas (22 originales + 2 adicionales descubiertas iterativamente). Cada familia lleva `aliases`, `canonical_name`, y `canonical_id` — para `cl-tvn`, `canonical_id` es `"0104"` (id real reusado de `epg-mapping.json`, ver design.md Decision 2 Opción C); para el resto, `canonical_id` es el mismo slug (`cl-chilevision`, `cl-mega`, etc.)
- [x] 1.2 Documentar las ~26 exclusiones internacionales con patrón de tvg-id hint (`.es@`, `.mx@`, `.ar@`, `.do@`, `.pe@`, `.bo@`, `.sv@`, `.py@`, `.ni@`, `.il@`, `.cr@`, `.gt@`)
- [x] 1.3 Verificar que cada alias en `families[].aliases` corresponde a un nombre real encontrado en el playlist de 3099 canales (verificación iterativa con búsqueda de variantes por familia)

## 2. Extender pipeline para cargar y aplicar mapeo canónico

- [x] 2.1 En `update.py`, agregar función `_load_channel_mapping()` que lea `configs/chilean-channels.json`
- [x] 2.2 Crear función `_normalize_for_lookup(text)` que aplique `.lower()` + strip de diacríticos
- [x] 2.3 Crear función `match_family(channel, mapping)` que devuelva el `canonical_id` (no el slug interno) si existe match exacto contra `aliases` (exact-match ONLY, nunca substring/contains)
- [x] 2.4 En `compute_channel_id()`, agregar fallback: antes del hash, verificar `match_family()` contra la tabla

## 3. Prevenir falsos positivos con lista de exclusión

- [x] 3.1 Crear función `is_excluded(channel, mapping)` que verifique si un canal matchea alguna exclusion rule
- [x] 3.2 La verificación inspecciona `channel.tvg_id` (sufijo iptv-org) Y `channel.name` contra el pattern de exclusión (prioriza tvg_hint sobre text pattern)
- [x] 3.3 Integrar en pipeline post-dedup: antes de asignar canonical_id, verificar `is_excluded()` → si excluido, no aplicar mapeo

## 4. Sobrescribir tvg-id nativo con canonical_id

- [x] 4.1 En el pipeline post-dedup+post-filter (línea ~502 de update.py), agregar paso para reescribir `tvg-id` en canales mapeados
- [x] 4.2 Si un canal matchea una familia: su `tvg-id` se sobrescribe al `canonical_id` de esa familia (`"0104"` para `cl-tvn`, `"cl-chilevision"` para Chilevisión, etc.) INDEPENDIENTEMENTE de su `tvg-id` nativo actual
- [x] 4.3 Log en stdout el conteo: `"Remapped {N} channels to canonical IDs (alias mapping)"`

## 5. ~~Suprimir tvg-name cuando existe tvg-id~~ — eliminada, ya implementado

Verificado en revisión de validez: `Channel.to_m3u_line()` (scripts/update.py:39) ya suprime `tvg-name` globalmente cuando `tvg-id` existe, para todos los canales, no solo m3u.cl. No hay tarea de código pendiente aquí.

## 6. Validar cambios en el pipeline completo

- [x] 6.1 Ejecutar `python3 scripts/update.py` localmente y verificar que el output tenga:
    - [x] 6.1.1 Canales chilenos con ids canónicos correctos (verificados: TVN->0104, CHV->cl-chilevision, Mega->cl-mega, Canal 13->cl-canal13, etc.)
    - [x] 6.1.2 No se asignó slug chileno a canales internacionales con nombre similar (0 falsos positivos verificados)
    - [x] 6.1.3 Count de canales similar al previo (~3099 sin cambios drásticos — mantenido en 3099)
- [x] 6.2 Inspeccionar manualmente los 14 canales mapeados en `output/playlist.m3u` para confirmar que los slugs son correctos
- [x] 6.3 Commit + push y verificar el playlist publicado en GitHub Pages
     Verificado: commit `4b7ce26a7` pushhead con 29 `cl-*` IDs en output/playlist.m3u,
