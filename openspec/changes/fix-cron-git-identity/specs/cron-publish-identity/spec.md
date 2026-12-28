## ADDED Requirements

### Requirement: Publicación sin identidad de git configurada
Los scripts de cron SHALL crear y publicar su commit aunque la máquina no tenga identidad de git, y SHALL respetar la identidad configurada cuando exista.

#### Scenario: Máquina sin identidad
- **WHEN** el cron genera cambios en una máquina sin `user.email` y git no puede deducirlo
- **THEN** el commit se publica con la identidad `IPTV Pipeline (<host>)`

#### Scenario: Máquina con identidad
- **WHEN** el repositorio tiene identidad configurada
- **THEN** el commit usa esa identidad
