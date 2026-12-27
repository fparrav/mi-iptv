## Why
Mega solo ofrece 1080p (el feed oficial dps.live tiene una sola variante) y aparece repetido; al buscar "Mega" se mezcla con canales extranjeros.

## What Changes
- Entradas Mega (1080p/720p/432p/288p) desde el master VTR, con wrappers estables en `output/`.
- Se descartan los mirrors estáticos redundantes de Mega.
- Canales extranjeros "Mega*" pasan a una categoría por país y llevan sufijo `[CC]`.

## Capabilities
### Modified Capabilities
- `chilean-channels-mapping`
## Impact
`scripts/update.py`, `configs/sources.json`, `output/mega-live-*.m3u8`.
