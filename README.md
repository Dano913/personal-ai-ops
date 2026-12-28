# Personal AI Ops

[Abrir la guía interactiva](https://dano913.github.io/personal-ai-ops/) · [Descargar ZIP](https://github.com/Dano913/personal-ai-ops/archive/refs/heads/main.zip)

**Dirige varios agentes de IA y reserva tus tokens para lo que importa.** Guía práctica y kit ejecutable (sin dependencias externas) para organizar tus proyectos con distintos modelos —de pago o gratis— mientras la vigilancia del equipo, los backups cifrados y las alertas corren en scripts deterministas sin gastar créditos.

Este repositorio extrae la capa genérica y reutilizable de un sistema personal de ingeniería asistida por IA: pensado para alguien que mantiene varios proyectos propios en su máquina y quiere orden, control de contexto/modelos y operación fiable **sin sobreingeniería**.

---

## Prueba en 1 minuto (sin cuentas de IA ni `pip`)

Solo necesitas Python 3.10+:

```bash
git clone https://github.com/Dano913/personal-ai-ops.git
cd personal-ai-ops
make demo
make check
```

Verás en segundos:
1. Un **parte tri-estado (`FALLO` → `SIN VERIFICAR` → `OK`)** calculado con datos ficticios (`examples/demo-estado.json`), que nunca confunde un dato ausente o antiguo con `OK`.
2. Un **simulacro completo de restauración verificada** (crea una base SQLite y un archivo testigo en `/tmp`, valida `PRAGMA integrity_check` y SHA-256 byte a byte, y limpia el directorio temporal).
3. La validación de enlaces Markdown, auditoría anti-secretos y la suite completa de tests unitarios.

---

## Cómo encaja todo

```mermaid
flowchart TD
    U[Humano · Decisiones críticas] --> A[Arquitecto · Análisis y revisión]
    U --> I[Implementador · Código y tests]
    U --> O[Operador · Asistente en sandbox Docker]
    A -. Relevo verificable .-> I
    I --> G[Repositorios Git + AGENTS.md + Skills]
    J[Timers / Cron deterministas · 0 tokens] --> T[Parte tri-estado y avisos]
    J --> B[Simulacro de restauración de backups]
    J --> H[Heartbeat externo cada 5 min]
```

**Principio central:** separa lo que requiere razonamiento (agentes de IA trabajando sobre Git) de lo que debe ser predecible, barato y silencioso (scripts deterministas a 0 créditos para salud, métricas, backups y vigilancia).

---

## Recorrido recomendado

| Paso | Qué aprender / configurar | Archivo |
|---|---|---|
| 0 | **Montarlo en tu equipo de cero a producción (5 fases)** | [00 · Puesta en marcha paso a paso](docs/00-puesta-en-marcha.md) |
| 1 | Arquitectura y separación de responsabilidades | [01 · Arquitectura](docs/01-arquitectura.md) |
| 2 | Gobernanza, reparto de agentes y **pre-flight de modelos** | [02 · Gobernanza y recursos](docs/02-gobernanza-y-recursos.md) |
| 3 | Automatizaciones a 0 tokens, tri-estado, backups y heartbeat | [03 · Operación y recuperación](docs/03-operacion-y-recuperacion.md) |
| 4 | Aislamiento Docker, secretos fuera de Git y *prompt injection* | [04 · Seguridad y aislamiento](docs/04-seguridad-y-aislamiento.md) |

---

## Qué incluye este kit

- **Reglas y roles agnósticos de proveedor:**
  - [AGENTS.md](AGENTS.md) — normas base cortas (<2 KB) listas para copiar a cualquier repo.
  - [agents/arquitecto.md](agents/arquitecto.md), [agents/implementador.md](agents/implementador.md) (incluye matriz *pre-flight* de selección de modelo y disciplina de prompt cache) y [agents/operador.md](agents/operador.md).
- **Skills reutilizables:**
  - [skills/context-handoff/SKILL.md](skills/context-handoff/SKILL.md) — handoff corto y verificado en inglés (con `scripts/git_snapshot.py` y plantilla) listo para empaquetar y publicar en Agensi.
  - [skills/relevo/SKILL.md](skills/relevo/SKILL.md) — cambio limpio de agente o hilo nuevo contrastando el estado real de Git.
  - [skills/repo-ship/SKILL.md](skills/repo-ship/SKILL.md) — validación, commit selectivo y push sin mezclar cambios ajenos ni filtrar secretos.
- **Scripts deterministas (100 % stdlib Python):**
  - [scripts/check_host.py](scripts/check_host.py) — vigilancia configurable desde `config.json` (unidades `systemd`, HTTP, Docker, disco y RAM) con salida tri-estado y JSON compatible con `status_triage.py`.
  - [scripts/status_triage.py](scripts/status_triage.py) — resumen tri-estado (`FALLO` → `SIN VERIFICAR` → `OK`) con control de frescura de datos.
  - [scripts/run_job.py](scripts/run_job.py) — runner con timeout, logs rotados y notificaciones bajo fallo o salida.
  - [scripts/verify_backup_restore.py](scripts/verify_backup_restore.py) — simulacro efímero de restauración (`rclone` o `--self-test` local) con `PRAGMA integrity_check` y SHA-256.
  - [scripts/heartbeat_ping.py](scripts/heartbeat_ping.py) — señal externa anti-silencios (Healthchecks.io / Uptime Kuma) leyendo la URL desde un archivo `0600` fuera de Git.
  - [scripts/validate_repo.py](scripts/validate_repo.py) — validador de enlaces Markdown y patrones de secretos.
  - [scripts/lint_skill.py](scripts/lint_skill.py) y [scripts/package_skill.py](scripts/package_skill.py) — validador y empaquetador de skills en formato ZIP (`SKILL.md` en la raíz, frontmatter, seguridad y límite 50 MB; `make lint-skills` y `make package-skill SKILL=<nombre>`).
- **Plantillas de despliegue de ejemplo:**
  - [examples/backup-core.sh.example](examples/backup-core.sh.example) — backup cifrado con `rclone crypt` + snapshots consistentes de SQLite (`.backup` + `PRAGMA integrity_check`).
  - [examples/systemd/](examples/systemd/personal-os-job.service.example) — unidades `systemd --user` para jobs periódicos y heartbeat.
  - [examples/docker/agent-sandbox.compose.yaml](examples/docker/agent-sandbox.compose.yaml) — contenedor de agente aislado (`bridge`, sin `docker.sock`, `no-new-privileges`, límites de RAM/PIDs y rotación de logs).

---

## Cómo adaptarlo a tu máquina

1. Crea tu propia copia/instancia privada a partir de esta plantilla (mantén tus rutas, proyectos y registros en un repo privado).
2. Copia `config.example.json` a tu ruta local de configuración (fuera de Git si contiene nombres de host o rutas privadas).
3. Copia [AGENTS.md](AGENTS.md) y las [skills](skills/relevo/SKILL.md) a tu workspace de trabajo.
4. Añade automatizaciones **solo cuando reduzcan trabajo medible** y prueba siempre la recuperación antes de confiar en una copia.

## Licencia

[MIT](LICENSE)
