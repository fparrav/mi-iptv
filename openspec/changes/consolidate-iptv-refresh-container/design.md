## Context

Medido el 2026-12-28 en fptraccar (x86_64, 2 núcleos, 956 MB de RAM, unos 350 MB disponibles):

- La ruta por defecto, apt, GitHub, Docker Hub, DuckDNS, la web de Traccar y los contenedores actuales salen por `ens3`. Solo usan el túnel el origen `10.99.0.1`, las respuestas a conexiones que entraron por él y las rutas `/32` a rpi1 y rpi2.
- Los enlaces de TVN y Megamedia quedan atados a la IP que los pidió: generados por el túnel reproducen en casa (18 de 18); generados por `ens3` no (0 de 18).
- La política UDM `Oracle salida a Internet` permite TCP 443, 1936 y 8081.

## Goals / Non-Goals

**Goals:** un solo lugar que refresca y publica; el resto de la máquina sin cambios de ruta; fallas visibles.

**Non-Goals:** sumar managers al Swarm; mover `mdstrm-proxy` (el video sigue en las Raspberry); cambiar el contenido de la playlist.

## Decisions

1. **Ruta por usuario y puerto, no por máquina.** El contenedor usa la red del host con UID 10001. Reglas `ip rule add uidrange 10001-10001 ipproto tcp dport <443|1936|8081> lookup 98`. Descartado el proxy en las Raspberry (un servicio y una regla más) y la red Docker dedicada (no encaja bien con Swarm).
2. **Tabla 98 propia en una unidad aparte (`iptv-egress.service`)**, con `default dev ipsec-casa src 10.99.0.1` y un `unreachable default` de respaldo: si el túnel desaparece, la conexión falla en vez de salir por Oracle. No se toca `ipsec-casa-if.service`, que es el único acceso a la máquina.
3. **Comprobación antes de publicar:** la IP de salida en 443 debe ser distinta de la IP pública de Oracle.
4. **Imagen construida en cada nodo** desde este repo (sin registro ni CI). El código se actualiza en ejecución con `git reset --hard origin/main`, como hoy.
5. **Planificación con un bucle en el entrypoint:** refresco cada 15 minutos; regeneración completa a las 07:05 America/Santiago. Nunca dos ejecuciones a la vez.
6. **Clave de despliegue como secret del Swarm**, legible solo por el UID 10001, con las host keys de GitHub fijadas. Git usa SSH sobre 443 (el puerto 22 es inestable desde rpi1), así que en fptraccar sale por el túnel.
7. **Aviso con un monitor push de Uptime Kuma** (rpi1), llamado tras cada ciclo correcto. Cubre también una máquina apagada o un túnel caído.
8. **fptraccar preferente.** El servicio vive en un stack aparte (`iptv`), para desplegarlo sin reiniciar los demás. El Swarm no admite preferir un nodo (`preferences` solo reparte). El servicio lleva la restricción `node.hostname == fptraccar` y un temporizador en rpi1, cada minuto, la quita si el nodo no está `Ready` y la repone cuando vuelve. Basta un manager: si cae rpi1, el contenedor de fptraccar sigue corriendo. Descartada una VIP con keepalived: VRRP mueve una IP dentro de una misma red, no hacia Oracle por un túnel enrutado, y este contenedor no recibe conexiones.
9. **En las Raspberry** la misma imagen (construida en cada nodo: amd64, arm64 y arm/v7) sale directo por la IP de la casa; no necesita reglas de ruta.
10. **Una sola réplica.** Sin alta disponibilidad activa: si el contenedor o el nodo caen, el Swarm lo recrea, con unos minutos sin refresco. Dos réplicas publicarían lo mismo y chocarían en el push. Si solo cae el túnel, el contenedor que queda vivo en fptraccar no publica (decisión 3), así que no compite con su reemplazo.

## Risks / Trade-offs

- El Swarm detecta un nodo caído, no un contenedor que corre sin publicar → aviso de Kuma y vuelta atrás a los cron mientras sus playbooks sigan en el historial.
- Poca RAM, compartida con Traccar → límite de 256 MB al contenedor y observación antes de retirar los cron.
- Un canal nuevo en otro puerto que solo responda desde casa se descartaría → agregar el puerto en la regla del UDM y en `iptv-egress.service`.
- El UDM permite esos puertos a cualquier proceso de fptraccar que use el origen `10.99.0.1` → aceptado.

- El DNS de la casa (NextDNS) bloquea por lista (`HaGeZi - Multi ULTIMATE`) los servicios de consulta de IP → `api.ipify.org` está en la lista de permitidos del perfil `Default`; sin esa excepción las Raspberry no publican.

## Migration Plan

1. Reglas de ruta en fptraccar y pruebas, sin contenedor.
2. Desactivar el cron de fptraccar y levantar el contenedor; rpi1 y rpi2 siguen activos.
3. Observar 24 horas, incluida la regeneración de las 07:05.
4. Retirar los cron de rpi1 y rpi2.

Vuelta atrás: detener el servicio y volver a aplicar `iptv-cron-playbook.yml`.
