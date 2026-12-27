## ADDED Requirements
### Requirement: Respaldo del refresco
rpi2 SHALL refrescar solo si rpi1 lleva 20 minutos sin publicar.
#### Scenario: Respaldo cuando rpi1 deja de publicar
- **WHEN** el último commit de rpi1 tiene 25 minutos
- **THEN** rpi2 refresca
#### Scenario: Respaldo en espera
- **WHEN** rpi1 o rpi2 publicaron hace poco
- **THEN** rpi2 no hace nada
