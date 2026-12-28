## ADDED Requirements

### Requirement: Refresco único
El contenedor SHALL renovar todos los canales propios cada 15 minutos y regenerar la playlist una vez al día, publicando en `main` sin ejecuciones simultáneas.

#### Scenario: Ciclo de refresco
- **WHEN** se cumple el intervalo de 15 minutos y las señales cambiaron
- **THEN** se publica un commit con los enlaces de TVN, Megamedia, CHV, Canal 13 y Mega

#### Scenario: Regeneración diaria
- **WHEN** son las 07:05 en America/Santiago
- **THEN** se regenera y publica la playlist completa

### Requirement: Una sola réplica
El servicio SHALL ejecutar una sola réplica y recrearla cuando termine de forma inesperada.

#### Scenario: El contenedor termina
- **WHEN** el proceso del contenedor termina
- **THEN** el Swarm crea uno nuevo sin intervención

### Requirement: fptraccar preferente
El servicio SHALL ejecutarse en fptraccar mientras el nodo responda, y en rpi1 o rpi2 cuando no.

#### Scenario: fptraccar no responde
- **WHEN** rpi1 ve a fptraccar como no disponible
- **THEN** el contenedor arranca en rpi1 o rpi2 y sigue publicando

#### Scenario: fptraccar vuelve
- **WHEN** fptraccar vuelve a estar disponible
- **THEN** el contenedor regresa a fptraccar

### Requirement: Salida por la casa acotada al contenedor
Solo el tráfico del contenedor hacia TCP 443, 1936 y 8081 SHALL salir por el túnel; el resto de fptraccar SHALL seguir por su interfaz estándar.

#### Scenario: Tráfico del contenedor
- **WHEN** el contenedor abre una conexión a TCP 443
- **THEN** sale con la IP pública de la casa

#### Scenario: Resto de la máquina
- **WHEN** el sistema, sus actualizaciones u otro contenedor abren una conexión a Internet
- **THEN** sale por `ens3` con la IP de Oracle y la web de Traccar sigue respondiendo

### Requirement: No publicar enlaces inservibles
El contenedor SHALL abstenerse de publicar cuando su salida no sea la de la casa.

#### Scenario: Túnel caído
- **WHEN** el túnel no está disponible o la IP de salida es la de Oracle
- **THEN** no se publica ningún commit y el ciclo queda registrado como fallido

### Requirement: Aviso de falta de publicación
El sistema SHALL avisar cuando pasen 45 minutos sin un ciclo correcto.

#### Scenario: Ciclos fallidos
- **WHEN** no hay un ciclo correcto durante 45 minutos
- **THEN** Uptime Kuma marca el monitor como caído y notifica
