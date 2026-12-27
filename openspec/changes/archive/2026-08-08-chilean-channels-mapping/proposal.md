## Why

UHF y otras apps IPTV muestran canales duplicados o mal agrupados cuando una misma señal emite con nombres distintos por cada fuente (ej. "CHV" de m3u.cl vs "ChileVision" de iptv-org; "Mega" vs "Mega|HD|Santiago"). El pipeline actual usa deduplicación por URL normalizada, pero no unifica el `tvg-id` canónico cuando distintas fuentes entregan URLs diferentes para el mismo canal real. Esto impide que los players agrupen automáticamente variantes de la misma señal como fuentes alternativas/fallback.

Además, sin folding de acentos/case ni tabla de alias, el mecanismo existente (`epg_mapping.get()`) solo resuelve 4 canales (TVN, La Red, Telecanal, TV Más) — el resto genera hashes aleatorios por canal, impidiendo cualquier agrupación. El resultado observable: UHF muestra "Chilevisión" y "Chilevisión Noticias" como canales separados incluso cuando comparten la misma señal base; "Canal 13" de distintas fuentes no se agrupan; sub-canales (CHV Deportes, Meganoticias) colisionan con el flagship.

## What Changes

- **Tabla canónica de alias**: Nuevo mapeo `configs/chilean-channels.json` que documenta 22 familias de canales nacionales de Chile, cada una con un slug id canónico (`cl-tvn`, `cl-chilevision`, `cl-mega`, etc.) y lista de todos los nombres verificados por fuente que mapean a esa familia.
- **Lista de exclusión explícita**: Tabla separada dentro del mismo archivo con 25+ entradas internacionales que comparten nombre/substring pero pertenecen a otros países — nunca deben entrar al mapeo chileno (ej. `24 Horas` España ≠ `Canal 24 Horas` TVN; `Canal 13` México/Guatemala/España ≠ Canal 13 Chile).
- **Normalización para lookup**: Extender el lookup en `compute_channel_id()` con folding de acentos, case-insensitive y fallback por tabla de alias antes del hash. Esto permite que "CHV", "Chilevisión", "ChileVision" converjan al mismo id canónico.
- **Prioridad del mapeo canónico**: El nuevo mecanismo tiene prioridad sobre `tvg-id` nativo de fuente: si una entrada ya trae tvg-id (iptv-org, m3u.cl), pero la familia canónica se identifica por lookup en la tabla de alias, el tvg-id se reescribe al slug (`cl-chilevision`).

## Capabilities

### New Capabilities
- `chilean-channels-mapping`: Tabla canónica de 22 familias de canales nacionales chilenos con alias verificados por fuente, lista de exclusión internacional, y extensión del pipeline para normalizar lookup y aplicar mapeo canónico al tvg-id de todos los canales.

### Modified Capabilities
- Ninguno. Este cambio introduce una nueva capability `chilean-channels-mapping`; no modifica requirements de capabilities existentes.

## Impact

- **Archivos modificados**: `scripts/update.py` — extender `compute_channel_id()` y pipeline para leer la tabla canónica; agregar prioridad de mapeo sobre tvg-id nativo.
- **Nuevos archivos**: `configs/chilean-channels.json` — tabla de alias + exclusión (datos estáticos).
- **Archivos existentes no tocados**: `configs/epg-mapping.json` (4 entradas Puticastillo) se mantiene sin cambios; `scripts/update.py` solo se extiende, no se reescribe.
