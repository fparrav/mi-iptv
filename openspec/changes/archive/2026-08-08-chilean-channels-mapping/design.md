## Context

El agregador IPTV (`scripts/update.py`) procesa 5 fuentes M3U públicas para generar una playlist unificada de ~3000 canales. Actualmente, `compute_channel_id()` resuelve solo 4 canales (TVN, La Red, Telecanal, TV Más) mediante un mapeo exact-case en `epg-mapping.json`; el resto recibe hashes SHA-256. Esto impide que apps como UHF agrupen variantes del mismo canal cuando distintas fuentes entregan URLs diferentes.

Se identificaron 22 familias de canales nacionales chilenos y ~25+ entradas internacionales con nombres similares que NUNCA deben fusionarse. La tabla canónica se almacenará en `configs/chilean-channels.json` (archivo de datos separado, no mezclado con EPG IDs reales).

## Goals / Non-Goals

**Goals:**
- Asignar un `tvg-id` canónico slug (`cl-<channel>`) a los 22 canales nacionales chilenos.
- Normalizar lookup: accent folding + case-insensitive antes de matching contra alias table.
- Prevenir falsos positivos internacionales mediante lista de exclusión con patrones de tvg-id (`.es@`, `.mx@`, etc.).
- Sobrescribir `tvg-id` nativo de fuente cuando corresponda (iptv-org, m3u.cl).
- Suprimir `tvg-name` en canales que tienen `tvg-id` presente para prevenir substring matching en UHF.

**Non-Goals:**
- No es un motor de fuzzy-matching genérico. Solo matchea contra strings literales verificados por fuente.
- No cambia el pipeline de dedup por URL (se mantiene tal cual).
- No mapea canales no-chilenos (Argentina, México, Colombia, etc.).
- No resuelve el problema de EPG IDs nativos de iptv-org (`Nombre.pais@SD`); eso sigue existiendo para canales no mapeados.
- No intenta verificar los EPGs Puticastillo (fuera del alcance: red local del usuario).

## Decisions

### Decision 1: ¿Dónde almacenar la tabla canónica?

**Decisión:** `configs/chilean-channels.json` — archivo separado de `epg-mapping.json`.

**Racional:**
- `epg-mapping.json` contiene ids REALES del EPG Puticastillo (0104, 0102, etc.). Mezclar con slugs inventados por nosotros (`cl-tvn`, `cl-chilevision`) semánticamente es incorrecto.
- El usuario confirmó explícitamente esta decisión en la sesión de exploración.
- Separación de concerns: EPG IDs reales vs. canonical IDs para agrupación.

**Alternativa considerada:** Extender `epg-mapping.json`. Rechazada porque no hay una forma limpia de distinguir entre "este es un ID real del EPG" y "este es un slug inventado por nosotros".

### Decision 2: ¿Sobrescribir tvg-id nativo de fuente?

**Decisión:** SÍ — la tabla canónica tiene prioridad sobre cualquier `tvg-id` existente.

**Racional:**
- Sin esto, iptv-org seguiría entregando `CHV.cl@SD` para Chilevisión y m3u.cl seguiría con IDs numéricos (`1153`), impidiendo la agrupación.
- Trade-off: podría romper el matching contra `iptv-org.xml` EPG específicamente para esos canales. Mitigación: los otros 2 EPGs (puticastillo, programadorx) siguen disponibles como fallback.

**Resuelto — Opción C:** cuando una familia ya tiene un id real en `epg-mapping.json` (hoy: TVN=`0104`, La Red=`0102`, Telecanal=`0101`, TV Más=`0103`), el id canónico de esa familia **es ese id real**, no un slug `cl-*` inventado. Solo se inventa un slug (`cl-chilevision`, `cl-mega`, etc.) para familias sin id real previo. Regla general: `canonical_id(familia) = epg_mapping[nombre_exacto] si existe, si no slug cl-<nombre>`.

Con esto, `cl-tvn` deja de existir como slug — la familia TVN converge a `tvg-id="0104"` para las 4 variantes (`TVN`, `TVN (1080p)`, `TVN ✪ | CL`, `TVN [CL]`), preservando el EPG real de Puticastillo Y logrando la agrupación, sin trade-off. Mismo criterio se aplica automáticamente si La Red/Telecanal/TV Más ganan variantes adicionales en el futuro.

### Decision 3: Normalización de lookup

**Decisión:** Función `normalize_for_lookup()` que aplica: (1) `.lower()`, (2) stripping de diacríticos (á→a, é→e, etc.), (3) trimming. Luego comparacion exacta contra cada alias en la tabla.

**Racional:**
- `normalize_key()` existente ya hace case-insensitive y strip de resolución pero NO quita acentos ni maneja diacríticos latinos.
- Se necesita una función NUEVA (`normalize_for_lookup`) porque `normalize_key` se usa para hashing (input → output determinístico) y cambiar su comportamiento podría romper otros canales.
- El lookup table tiene la forma: `{ "cl-tvn": { "aliases": ["tvn", "tvn (1080p)", ...], ... } }` — los aliases ALREADY están en lowercase sin acentos para evitar esta complejidad en runtime.

**Decisión refinada:** Los aliases en `chilean-channels.json` se almacenan YA normalizados (lowercase, sin acentos). En runtime, el pipeline normaliza el `channel.name` / `tvg-name` de la misma forma y hace un `in` check contra los aliases. No se necesita folding de diacríticos en Python si los aliases ya están pre-normalizados — solo `.lower()` + strip.

**Alternativa considerada:** Folding de diacríticos en runtime con `unicodedata.normalize('NFD', text).encode('ASCII', 'ignore').decode()`. Más genérica pero añade overhead por canal (~3000 canales × 2 normalizaciones × table lookup). Se prefiere la aproximación pre-normalizada para un single-script pipeline.

### Decision 4: Estructura de `chilean-channels.json`

**Decisión:** Dos secciones separadas en el mismo archivo:
- `"families"` — dict: slug interno → `{aliases: [], canonical_id: "", canonical_name: ""}`. `canonical_id` es el valor que efectivamente se escribe en `tvg-id`: para la mayoría de familias es el mismo slug (`cl-chilevision`), pero para familias con id real en `epg-mapping.json` (TVN, La Red, Telecanal, TV Más) `canonical_id` es ese id real (`"0104"`, etc.) — ver Decision 2, Opción C.
- `"exclusions"` — dict: key → `{pattern: "", reason: "", tvg_id_hint: ""}`

**Racional:**
- Separación clara de concerns dentro del mismo archivo.
- `tvg_id_hint` permite detectar exclusiones basadas en el sufijo iptv-org (`.es@`, `.mx@`) sin hardcodear en Python.
- Los canales no mapeados caen automáticamente al comportamiento de hash existente.
- Separar `slug` (clave interna del JSON, siempre `cl-*`, útil para debugging/logs) de `canonical_id` (el valor real de salida) evita tener que hardcodear una excepción en el código Python para las 4 familias con id real — el archivo de datos ya lo resuelve.

### Decision 5: Supresión de tvg-name cuando existe tvg-id

**~~Decisión~~ Verificado — YA IMPLEMENTADO, no requiere cambios.**

Se asumió incorrectamente que esta regla solo aplicaba a canales de m3u.cl. Se verificó el código actual (`scripts/update.py:39`): `if self.tvg_name and not self.tvg_id: attrs.append(...)`. Esto ya suprime `tvg-name` para **cualquier** canal con `tvg-id`, de forma global — incluyendo los ~522 canales que reciben un `tvg-id` por hash en `main()`. La Tarea 5 original (tasks.md) se eliminó por redundante.

## Risks / Trade-offs

| Risk | Impacto | Mitigación |
|------|---------|------------|
| Sobrescribir `tvg-id` nativo rompe EPG match contra iptv-org.xml para canales específicos | Medio — algunos canales perderán guía de programación | Los otros 2 EPGs (puticastillo, programadorx) siguen disponibles como fallback. Validar con `python3 scripts/update.py` y verificar que los canales mapeados tengan EPG por al menos uno de los 3 EPGs. |
| Lista de exclusiones incompleta deja pasar un canal internacional falso-positivo | Bajo — el peor caso es que dos canales separados (uno chileno, uno internacional) compartan ID; la probabilidad es baja dado el alcance acotado a ~25 canales nacionales | Revisión manual post-implementación del playlist de 3000+ canales. Los exclusiones documentadas cubren los casos conocidos. |
| Overhead de lookup en pipeline de 3000+ canales | Bajo — solo un dict lookup O(1) por canal | Normalización precomputada; el JSON se carga una sola vez al inicio del script. |
| `normalize_for_lookup()` confunde canales con nombres parcialmente similares dentro de la misma familia | Bajo — los aliases son strings literales exactos, no substrings genéricos | Los aliases en la tabla son verificados por fuente (no inventados). El user confirmó: "matching debe ser por strings literales conocidos". |

## Migration Plan

1. Crear `configs/chilean-channels.json` con las 22 familias y exclusión list verificadas contra el playlist fresco de 3099 canales.
2. Modificar `compute_channel_id()` para: (a) cargar el JSON, (b) verificar familia antes de hash, (c) verificar exclusiones.
3. Agregar override en el pipeline post-dedup: si un canal no-mapeado tiene tvg-id nativo y matchea una familia → sobrescribir con slug canónico.
4. Extender la regla de supresión de `tvg-name` a todos los canales con tvg-id (actualmente solo se aplica a m3u.cl channels).
5. Ejecutar `python3 scripts/update.py` y validar que: (a) el conteo total se mantiene cercano al baseline actual (~3099 canales tras dedup/filtro — última corrida verificada en esta exploración), (b) canales chilenos tienen slugs correctos, (c) ningún canal internacional fue mal-mapeado.
6. Commit `configs/chilean-channels.json` + cambios en `update.py`, push a main, verificar que el playlist publicado (`github.io/mi-iptv`) tenga los IDs correctos.

## Appendix: Tabla verificada de familias y exclusiones

Verificada contra el playlist fresco de **3099 canales** (`python3 scripts/update.py`, no 2943 como referenciaba una versión anterior de este documento). Esta es la fuente de verdad para construir `configs/chilean-channels.json` en la Tarea 1.1 — no depende de recuperar historial de chat de otra sesión.

| Familia | Slug canónico | Aliases verificados (nombre → tvg-id origen) |
|---|---|---|
| TVN | `cl-tvn` *(canonical_id real: `0104`, ver Decision 2 Opción C)* | `TVN`→`0104`, `TVN (1080p)`→`TVN.cl@SD`, `TVN [CL]`→`0104`, `TVN ✪ \| CL`→`452` |
| TVN 24 Horas | `cl-tvn-24horas` | `Canal 24 Horas \| HD \| Santiago`→hash, `Canal 24 Horas \| SD \| Santiago \| Alt.`→hash, `TVN 24 Horas ✪ \| CL`→`448` |
| TVN 3 | `cl-tvn-3` | `TVN3 (1080p) [Geo-blocked]`→`TVN3.cl@SD` (única fuente) |
| Chilevisión | `cl-chilevision` | `CHV`→hash, `CHV \| HD \| Alt.`→hash, `CHV \| HD \| Santiago`→hash, `ChileVision (1080p)`→`ChileVision.cl@SD` |
| CHV Noticias | `cl-chilevision-noticias` | `CHV Noticias ✪ \| CL`→`1153`, `CHV Noticias [CL]`→hash |
| CHV Deportes | `cl-chilevision-deportes` | `CHV Deportes ✪ \| CL`→`1763` (única fuente) |
| Mega | `cl-mega` | `Mega \| HD \| Santiago`→hash, `Mega \| SD \| Santiago`→hash, `Mega (1080p)`→`Mega.cl@SD`, `Mega ✪ \| CL`→`455`, `Mega (1) [CL]`→hash |
| Meganoticias | `cl-mega-noticias` | `Meganoticias ✪ \| CL`→`449`, `Meganoticias [CL]`→hash |
| Mega 2 | `cl-mega-2` | `Mega 2 (1080p)`→`Mega2.cl@SD` (única fuente) |
| Canal 13 | `cl-canal13` | `Canal 13 (Kodi) \| HD \| Santiago`→hash, `Canal 13 (1080p)`→`Canal13.cl@SD`, `Canal 13 ✪ \| CL`→`457`, `Canal 13 ✪ \| CL`→`1733` |
| Tele 13 | `cl-tele13` | `Tele 13 \| FHD \| Santiago`→hash |
| Tele 13 Radio | `cl-tele13-radio` | `Tele 13 Radio \| FHD \| Santiago`→hash |
| 13C | `cl-13c` | `13C (1080p)`→`13C.cl@SD` |
| 13 Humor | `cl-13-humor` | `13Humor.cl@SD` |
| 13 Entretención | `cl-13-entretencion` | `13E.cl@SD` |
| 13 Realities | `cl-13-realities` | `13Realities.cl@SD`, `13 Realities \| CL`→`1448` |
| 13 Kids | `cl-13-kids` | `13Kids.cl@SD` |
| 13 Prime | `cl-13-prime` | `13P.cl@SD` |
| 13 Festival | `cl-13-festival` | `13Festival.cl@SD`, `13 Festival \| CL`→`1446` |
| 13 Teleseries | `cl-13-teleseries` | `13T.cl@SD`, `13 Teleseries \| CL`→`1032` |
| 13 Cocina | `cl-13-cocina` | `13 Cocina \| CL`→`1683` |
| 13 Viajes | `cl-13-viajes` | `13 Viajes \| CL`→`1684` |
| 13 Internacional | `cl-13-internacional` | `13 Internacional ✪ \| CL`→`1685` |
| 13 Pop | `cl-13-pop` | `13 Pop \| FHD \| Santiago`→hash |

**Exclusión explícita (NUNCA deben mapearse a un slug chileno):**

`24 Horas (1080p)`→`24Horas.es@SD` (España/RTVE — sin pista en el nombre, solo en tvg-id), `Canal 24 Horas Canarias/Catalunya`→`.es@SD`, `Canal 24 Horas RTVE | SD | Madrid` (España explícito), `Channel 13 | HD | Tel Aviv` (Israel), `Canal 13 Bajío/Campeche/Chiapas/Esquipulas/Guadalajara/Michoacán/Oaxaca/Puebla/Tabasco` (México/Guatemala), `Viva Nicaragua Canal 13` (Nicaragua), `Canal 13 Jujuy TV/La Rioja/San Luis` (Argentina), `Mega TV Jaen` (Perú), `Radio Mega TV Amazonia` (Bolivia), `Mega Cine TV` (Rep. Dominicana), `Mega TV` (Paraguay), `TVN (1080p) [Not 24/7]`→`TVN.do@HD` (Rep. Dominicana), `TVN (720p)`→`TVN.pa@SD` (Panamá), `TVN24`→`TVN24.do@SD` (Rep. Dominicana), `Canal 14 San Carlos`→`TVN14.cr@SD` (Costa Rica).

## Open Questions

1. **EPG validation post-change**: Después de la implementación, ¿cómo verificamos que los canales mapeados (ej. `cl-chilevision` con tvg-id `"CHV"` suprimido) siguen teniendo guía EPG? Los 3 EPGs actuales son redundantes pero no sabemos exactamente cuál cubre qué canal.
2. **Epígrafe de exclusión dinámica**: ¿Debería la exclusión usar un simple string prefix en `tvg_id` (`.es@`) o un regex para mayor expresividad (ej. `^.*\.es@.*$`)? Dada la acotación a solo 25 exclusiones, un string prefix debería ser suficiente.
3. **Fallback channels**: Si una fuente (ej. m3u.cl) cae por 403, ¿los canales mapeados siguen apareciendo en el playlist si la misma señal viene de otra fuente? Sí — los slugs canónicos son independentes de la fuente; lo que importa es que al menos UNA fuente entregue el canal con el metadata correcto.
4. ~~¿`cl-tvn` debe sobrescribir el `"0104"` real de `epg-mapping.json`?~~ **Resuelto (Opción C):** el `canonical_id` de la familia TVN es `"0104"` mismo, no un slug nuevo — ver Decision 2 y Decision 4. Sin trade-off: se preserva el EPG real y se logra la agrupación.
