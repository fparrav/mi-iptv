## 1. Ruta en fptraccar

- [x] 1.1 Playbook en `rpi-stack` que instala `iptv-egress.service` (tabla 98, reglas por UID y puerto, `unreachable` de respaldo). Verificar que el UID 10001 esté libre y que como ese usuario `api.ipify.org` devuelva la IP de casa
- [x] 1.2 Verificar el resto de la máquina: host, contenedor de Traccar, apt y web pública siguen por `ens3`; con `ipsec-casa` ausente de la tabla 98 (simulado quitando su ruta `default`), el UID 10001 no conecta

## 2. Contenedor (este repo)

- [x] 2.1 Prueba en `tests/verify/` y entrypoint: intervalo de 15 min, diario 07:05, sin solapamiento. Verificar con la suite
- [x] 2.2 Prueba y comprobación de IP de salida antes de publicar (escenario "Túnel caído")
- [x] 2.3 `cron_online_refresh.sh` y `cron_update.sh` aceptan el intérprete del contenedor y `cron_update.sh` etiqueta con el nombre de la máquina. Verificar con la suite
- [x] 2.4 `Dockerfile` (Python, git, openssh-client, dependencias, UID 10001). Verificar construyendo en fptraccar y ejecutando un ciclo sin push

## 3. Stack y aviso

- [x] 3.1 Servicio en `iptv-stack.yml` de `rpi-stack` (stack `iptv`): red del host, una réplica con reinicio automático, preferencia por fptraccar, secret de la clave, límite de 256 MB. Verificar que queda 1/1 y que se recrea al matar el contenedor
- [x] 3.2 Imagen construida en rpi1 y rpi2, y temporizador en rpi1 para la preferencia. Verificar apagando Docker en fptraccar: el contenedor pasa a una Raspberry, publica y regresa al encenderlo
- [ ] 3.3 Monitor push en Uptime Kuma (45 min) y política UDM de `10.99.0.1` al puerto de Kuma en rpi1. Verificar deteniendo el servicio y recibiendo el aviso

## 4. Corte

- [ ] 4.1 Desactivar el cron de fptraccar, desplegar y observar 24 horas: commits cada 15 min, regeneración de las 07:05, canales reproduciendo en casa y RAM estable
- [ ] 4.2 Retirar los cron de rpi1 y rpi2 y sus playbooks; actualizar `CLAUDE.md` y `README.md` de ambos repos y la nota de Obsidian. Verificar que no queden commits `[rpi1]` ni `[rpi2]` en 1 hora
