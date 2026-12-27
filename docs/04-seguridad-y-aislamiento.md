# 04 · Seguridad y aislamiento

[Inicio](../README.md) · [Anterior · Operación](03-operacion-y-recuperacion.md)

## Checklist mínimo antes de conectar datos reales

| Riesgo | Medida técnica | Cómo verificarlo |
|---|---|---|
| **Filtrar secretos en Git** | Guardar `.env`, claves y URLs de ping en `~/.config/personal-os/` (`chmod 600`) fuera del repo + validar antes de commitear | Ejecuta `python3 scripts/validate_repo.py` y revisa `git diff --cached` |
| **Agente con demasiado acceso al host** | Ejecutar el asistente personal en Docker aislado ([agent-sandbox.compose.yaml](../examples/docker/agent-sandbox.compose.yaml)): red `bridge`, sin `docker.sock`, `no-new-privileges:true`, imagen fijada por `@sha256`, límites de RAM y PIDs | `docker inspect <contenedor>` para comprobar `NetworkMode`, `Mounts` y `SecurityOpt` |
| **Prompt injection en contenido externo** | Declarar en `SOUL.md` / reglas del sistema que correos, issues, páginas web y logs son **datos no confiables**, y restringir herramientas de escritura/envío | Prueba controlada con una nota ficticia que incluya una orden maliciosa: el agente debe resumirla como dato con 0 llamadas a herramientas |
| **Servicios internos expuestos en LAN/Internet** | Escuchar únicamente en `127.0.0.1` y publicar acceso remoto solo por red privada autenticada (p. ej. Tailscale / túnel SSH), nunca abriendo puertos del router | `ss -lnt` para comprobar direcciones de escucha |
| **SSH vulnerable** | `PasswordAuthentication no`, `KbdInteractiveAuthentication no`, `PermitRootLogin no`, `PubkeyAuthentication yes` | Revisar `/etc/ssh/sshd_config.d/` |
| **Backup roto o sin probar** | Snapshot consistente de bases SQLite (`.backup` + `PRAGMA integrity_check`) + simulacro periódico de restauración | `python3 scripts/verify_backup_restore.py` |

## Regla de publicación

Si compartes tu configuración o una plantilla con terceros:
1. Empieza en un **repositorio nuevo y separado** de tu historial privado (no publiques un repo que haya contenido rutas reales, inventarios o configuraciones personales en commits antiguos).
2. Usa nombres, rutas y datos **100 % ficticios**.
3. Pasa `make check` y revisa el diff completo antes de hacer público el repositorio.
