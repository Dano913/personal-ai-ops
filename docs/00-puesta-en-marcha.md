# 00 · Puesta en marcha paso a paso (de cero a tu Personal OS)

[Inicio](../README.md) · [Siguiente · Arquitectura](01-arquitectura.md)

Esta guía te permite replicar el sistema completo en tu propia máquina en **5 fases incrementales**. No necesitas montar las 5 el primer día: cada fase aporta valor por sí sola.

---

## Fase 0 · Prueba en local sin instalar nada (2 min)

Solo necesitas Python 3.10+:

```bash
make demo
make check
```

Comprueba que entiendes la salida del parte tri-estado (`FALLO → SIN VERIFICAR → OK`) y del simulacro de restauración.

---

## Fase 1 · Crea tu instancia privada y tu `config.json` (10 min)

1. Crea un repositorio **privado** para tu sistema personal (no subas tus rutas ni tus proyectos a un repo público).
2. Copia [AGENTS.md](../AGENTS.md), los perfiles de [agents/](../agents/implementador.md) y las skills ([relevo](../skills/relevo/SKILL.md) y [repo-ship](../skills/repo-ship/SKILL.md)) a tu espacio de trabajo.
3. Crea tu archivo de configuración fuera de Git:
   ```bash
   install -d -m 700 ~/.config/personal-os
   cp config.example.json ~/.config/personal-os/config.json
   chmod 600 ~/.config/personal-os/config.json
   ```
4. Edita `~/.config/personal-os/config.json` con tus unidades `systemd`, endpoints HTTP locales, contenedores Docker y umbrales reales de disco/RAM.

---

## Fase 2 · Vigilancia determinista a 0 tokens (10 min)

1. Prueba la comprobación de salud sobre tu configuración real:
   ```bash
   python3 scripts/check_host.py --config ~/.config/personal-os/config.json --summary
   ```
2. *(Opcional)* Si quieres avisos por Telegram cuando falle un job, crea `~/.config/personal-os/telegram-alerts.env` (`chmod 600`) con `TELEGRAM_BOT_TOKEN` y `TELEGRAM_CHAT_ID`.
3. Adapta [examples/systemd/personal-os-job.service.example](../examples/systemd/personal-os-job.service.example) y su `.timer` en `~/.config/systemd/user/` invocando `scripts/run_job.py --notify on-failure -- python3 scripts/check_host.py --config ~/.config/personal-os/config.json`.
4. Activa el timer:
   ```bash
   systemctl --user daemon-reload
   systemctl --user enable --now personal-os-job.timer
   ```

---

## Fase 3 · Backup cifrado + ensayo real de restauración (15 min)

1. Configura un remoto cifrado en `rclone` (`rclone config`, p. ej. `crypt:` sobre tu nube elegida).
2. Copia y adapta la plantilla de backup:
   ```bash
   install -d -m 700 ~/.local/bin
   cp examples/backup-core.sh.example ~/.local/bin/backup-core.sh
   chmod 700 ~/.local/bin/backup-core.sh
   ```
3. Prueba primero en simulación y luego ejecuta tu primer backup real:
   ```bash
   ~/.local/bin/backup-core.sh --dry-run
   ~/.local/bin/backup-core.sh
   ```
4. **Verifica que realmente puedes restaurar** antes de confiar en la copia:
   ```bash
   python3 scripts/verify_backup_restore.py --config ~/.config/personal-os/config.json
   ```
5. Programa `~/.local/bin/backup-core.sh` como un timer diario envuelto en `scripts/run_job.py --notify on-failure`.

---

## Fase 4 · Alerta externa anti-silencios (5 min)

Si a veces dejas tu equipo encendido sin estar delante:
1. Crea un check gratuito en Healthchecks.io (`Period: 5m`, `Grace: 15m`) y conecta tu canal de alerta (Telegram o email).
2. Guarda la URL de ping en `~/.config/personal-os/heartbeat.url` con `chmod 600`.
3. Comprueba el envío:
   ```bash
   python3 scripts/heartbeat_ping.py
   ```
4. Copia [personal-os-heartbeat.service.example](../examples/systemd/personal-os-heartbeat.service.example) y [personal-os-heartbeat.timer.example](../examples/systemd/personal-os-heartbeat.timer.example) a `~/.config/systemd/user/` y actívalos con `systemctl --user enable --now`.

---

## Fase 5 (opcional) · Asistente aislado + acceso remoto privado

Solo cuando necesites operar desde móvil o portátil fuera de casa:
1. **Asistente en sandbox Docker:** adapta [agent-sandbox.compose.yaml](../examples/docker/agent-sandbox.compose.yaml) fijando un digest `@sha256` real, sin `docker.sock` y con las reglas de [agents/operador.md](../agents/operador.md) en tu `SOUL.md`.
2. **Red privada sin abrir puertos del router:** instala Tailscale (o usa túneles SSH) y publica únicamente tus servicios locales (`127.0.0.1`) hacia tu red privada.
3. **Orquestación de proyectos:** conecta tu cliente de agentes (p. ej. T3 Code + OpenCode/Codex/Antigravity) y aplica el criterio *pre-flight* de [02-gobernanza-y-recursos.md](02-gobernanza-y-recursos.md) y la skill [relevo](../skills/relevo/SKILL.md).
