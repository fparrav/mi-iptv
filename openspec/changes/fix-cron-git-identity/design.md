## Decisions

Si `git config user.email` está vacío, se exportan `GIT_AUTHOR_*` y `GIT_COMMITTER_*` como `IPTV Pipeline (<host>)`. Una identidad configurada se respeta (rpi1 y rpi2 no cambian). Se descarta fijarla solo en cada máquina: es configuración manual que se vuelve a perder al reinstalar.
