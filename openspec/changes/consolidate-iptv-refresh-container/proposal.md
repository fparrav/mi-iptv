## Why

El refresco está repartido en tres cron (rpi1, rpi2 y fptraccar) con configuración manual distinta en cada máquina. CHV, Canal 13, Mega y CNN no tienen respaldo, y el 2026-12-28 fptraccar estuvo casi cinco horas sin publicar sin que nada avisara. Desde que fptraccar puede salir a Internet por la IP de la casa, un solo contenedor puede renovar todos los canales.

## What Changes

- Un único servicio en el Swarm, preferentemente en fptraccar (si no responde, en rpi1 o rpi2), ejecuta el refresco cada 15 minutos y la regeneración diaria.
- Solo el tráfico de ese contenedor hacia TCP 443, 1936 y 8081 sale por el túnel; el resto de la máquina sigue por `ens3`.
- No publica si la salida no es la de la casa.
- Avisa a Uptime Kuma cuando deja de publicar.
- Se retiran los cron de rpi1, rpi2 y fptraccar. **BREAKING** para la operación: desaparece el respaldo de rpi2.

## Capabilities

### New Capabilities

- `live-refresh-container`: refresco y publicación de la playlist desde un solo contenedor.

### Modified Capabilities

## Impact

- Este repo: `Dockerfile`, `scripts/` (entrypoint y los dos scripts de publicación), `tests/verify/`, documentación.
- `rpi-stack`: servicio del stack, playbook del host fptraccar, retiro de `iptv-cron-playbook.yml`.
- UDM: una política nueva para el aviso a Uptime Kuma (la de salida a Internet ya existe).
- Si caen fptraccar y rpi1 a la vez, o la conexión de la casa, no se renueva ningún canal.
