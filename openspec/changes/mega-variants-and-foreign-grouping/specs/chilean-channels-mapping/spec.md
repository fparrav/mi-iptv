## ADDED Requirements
### Requirement: Calidades de Mega
El sistema SHALL publicar "Mega" y una entrada por cada resolución disponible, sin mirrors redundantes.
#### Scenario: Master disponible
- **WHEN** el master con variantes responde
- **THEN** el grupo Chile contiene Mega, Mega (1080p), (720p), (432p) y (288p)

### Requirement: Canales extranjeros Mega
El sistema SHALL agrupar por país los canales no chilenos cuyo nombre empiece una palabra con "Mega" y añadir `[CC]` al nombre.
#### Scenario: Canal peruano
- **WHEN** el tvg-id termina en `.pe@SD`
- **THEN** queda en la categoría "Perú" con sufijo `[PE]`
