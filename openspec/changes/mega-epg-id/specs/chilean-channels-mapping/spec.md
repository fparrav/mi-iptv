## ADDED Requirements
### Requirement: Identificador de Mega
Las entradas de Mega SHALL usar el tvg-id 0105.
#### Scenario: Mega con programación
- **WHEN** se genera la playlist
- **THEN** cada entrada de Mega lleva tvg-id 0105

### Requirement: Identificador de Meganoticias
Las entradas de Meganoticias SHALL usar el tvg-id 0208.
#### Scenario: Meganoticias con programación
- **WHEN** la fuente publica Meganoticias
- **THEN** la entrada lleva tvg-id 0208

### Requirement: Señales de Megamedia
El sistema SHALL publicar Meganoticias y Megatiempo desde su web, en una entrada automática y una por resolución.
#### Scenario: Señales de Megamedia por resolución
- **WHEN** la web entrega el token
- **THEN** hay una entrada por resolución y sus URL pasan por el proxy LAN
#### Scenario: Mega 2 y Mega Ficción con programación
- **WHEN** una fuente entrega Mega 2 o Mega Ficción
- **THEN** usan 0109 y 0121 de la guía
#### Scenario: Mega 2 desde la web oficial
- **WHEN** se extrae Mega 2
- **THEN** la página de mega.cl entrega una entrada automática y una por resolución
#### Scenario: La señal propia reemplaza al espejo repetido
- **WHEN** una fuente trae el mismo nombre e identificador que una señal propia
- **THEN** queda solo la propia
