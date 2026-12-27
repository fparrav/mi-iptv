# IPTV Personal

Lista IPTV personalizada agregada de fuentes públicas, con enfoque en canales chilenos.

## Fuentes

- [Alpox json-teles](https://github.com/Alplox/json-teles) - M3U con canales de Chile y Latinoamérica
- [m3u.cl](https://m3u.cl/lista/CL.m3u) - Lista de canales chilenos
- [Televito TDT-Mundo](https://github.com/Televito/TDT-Mundo) - IPTV de mundo hispanohablante
- [iptv-org/cl](https://github.com/iptv-org/iptv) - Canales de Chile (M3U público)
- [iptv-org/spa](https://github.com/iptv-org/iptv) - Canales en español de todo el mundo (M3U público)

## Playlist

La lista generada se encuentra en:
- **Local (red):** `http://iptv/playlist.m3u` (A record + Traefik)
- **Remote:** `https://fparrav.github.io/mi-iptv/output/playlist.m3u`

## Actualización automática

El playlist se regenera a diario (07:05 America/Santiago) mediante cron en rpi1. No se ejecuta en GitHub Actions: m3u.cl responde 403 a las IPs de Actions.

Las URLs de los canales en vivo (TVN, CHV, Canal 13, Mega, Mega 2, Meganoticias y Megatiempo) expiran en horas, así que el cron las refresca cada 15 minutos y las fija en archivos wrapper estables dentro de `output/` (p. ej. `tvn-live.m3u8`, `mega-live-1080.m3u8`): el player solo ve URLs estables. El refresco lo hacen rpi1 y un servidor Oracle (fptraccar) en paralelo; rpi2 hace de respaldo si ninguno publica.

## Configuración local

```bash
pip install -r requirements.txt
python scripts/update.py
```

El pipeline descarga las fuentes habilitadas de `configs/sources.json`, deduplica por URL, descarta entradas placeholder y streams muertos, y filtra por país (`default_country`, hoy `CL` más canales sin país).

## Agregar fuentes

Editar `configs/sources.json` y añadir nuevas fuentes al array `sources`.

## Apple TV

Configurar el player IPTV con la URL del playlist.

## EPG

La playlist generada incluye la URL de EPG en el header `url-tvg`, consumida automáticamente por el player IPTV:

- `http://epg.lan/puticastillo.xml`