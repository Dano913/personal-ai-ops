# 03 · Operación determinista y recuperación verificada

[Inicio](../README.md) · [Anterior · Gobernanza](02-gobernanza-y-recursos.md) · [Siguiente · Seguridad](04-seguridad-y-aislamiento.md)

## 1. Semántica tri-estado y «fallos primero»

Todo script de monitorización o informe debe respetar tres estados estrictos (implementado en [scripts/status_triage.py](../scripts/status_triage.py)):

1. **`FALLO`**: error confirmado (servicio caído, prueba rota, integridad fallida). Aparece siempre primero y sale con código distinto de `0`.
2. **`SIN VERIFICAR`**: dato ausente, timeout de sonda, formato cambiado o archivo **desfasado** (por encima de su umbral de frescura). Nunca se disfraza de `OK`.
3. **`OK`**: comprobado y dentro de frescura.

Prueba el ejemplo incluido:

```bash
python3 scripts/status_triage.py examples/demo-estado.json
```

## 2. Jobs periódicos a 0 tokens (`run_job.py` + `systemd --user`)

Usa [scripts/run_job.py](../scripts/run_job.py) como envoltorio estándar para tus tareas programadas:
- Aplica timeout explícito (`--timeout`).
- Guarda logs con permisos `0700` y rotación automática de 30 días.
- Entrega avisos solo cuando corresponde (`--notify on-failure` para salud/backups, `--notify on-output` para watchers con novedades).

Tienes unidades de ejemplo listas para adaptar en [examples/systemd/personal-os-job.service.example](../examples/systemd/personal-os-job.service.example) y [examples/systemd/personal-os-job.timer.example](../examples/systemd/personal-os-job.timer.example).

## 3. «Recuperar antes de confiar» (simulacro de backup)

Una copia cifrada solo existe de verdad cuando verificas que puedes restaurarla. [scripts/verify_backup_restore.py](../scripts/verify_backup_restore.py):
- Restaura en un directorio temporal efímero (`chmod 700`) que se borra siempre al terminar.
- Verifica frescura y sintaxis del inventario JSON.
- Abre cada snapshot SQLite en modo solo lectura y ejecuta `PRAGMA integrity_check;`.
- Compara SHA-256 byte a byte de un archivo testigo no sensible contra la copia local.

```bash
# Prueba autocontenida local (sin rclone ni red)
python3 scripts/verify_backup_restore.py --self-test

# Uso real contra tu remoto cifrado (p. ej. rclone crypt:)
python3 scripts/verify_backup_restore.py --remote crypt: --config mi-config.json
```

## 4. Señal externa anti-silencios (heartbeat)

Un panel dentro de tu propio equipo deja de avisar justo cuando el equipo se apaga o se queda sin red. [scripts/heartbeat_ping.py](../scripts/heartbeat_ping.py) envía un ping periódico a un servicio externo (p. ej. Healthchecks.io o Uptime Kuma):
1. Crea un check externo (p. ej. `Period: 5m`, `Grace: 15m`) con aviso por Telegram/email.
2. Guarda únicamente la URL de ping en `~/.config/personal-os/heartbeat.url` con `chmod 600` (nunca en Git).
3. Activa las unidades basadas en [examples/systemd/personal-os-heartbeat.service.example](../examples/systemd/personal-os-heartbeat.service.example) y [examples/systemd/personal-os-heartbeat.timer.example](../examples/systemd/personal-os-heartbeat.timer.example) (incluyen `ConditionPathExists` para desactivarse limpiamente si borras el archivo).
