# 01 · Arquitectura y separación de responsabilidades

[Inicio](../README.md) · [Anterior · Puesta en marcha](00-puesta-en-marcha.md) · [Siguiente · Gobernanza y recursos](02-gobernanza-y-recursos.md)

## El error más común al montar un "Personal OS" con IA

Conectar un único agente con acceso total al disco, a Docker, a las credenciales y a los cron jobs. Es cómodo el primer día, pero:
- Quema tokens en comprobaciones rutinarias que un script de 40 líneas hace en milisegundos.
- Si el agente se confunde o sufre *prompt injection*, tiene demasiado radio de impacto.
- Cuando un proveedor falla o cambia de modelo, todo se detiene.

## La separación en cuatro capas

| Capa | Qué vive aquí | Regla clave |
|---|---|---|
| **1. Repositorios Git** | Código, `AGENTS.md`, skills, ADRs y documentación | La fuente de verdad está en archivos versionados, nunca en la memoria de un chat. |
| **2. Agentes de desarrollo** | [Arquitecto](../agents/arquitecto.md) e [Implementador](../agents/implementador.md) | Un solo escritor por repo a la vez; relevo explícito con [skills/relevo/SKILL.md](../skills/relevo/SKILL.md). |
| **3. Jobs deterministas (0 tokens)** | Timers `systemd --user` / cron ejecutando scripts Python/Bash | Salud, backups, métricas y vigilancia corren sin LLM y solo avisan si hay señal real. |
| **4. Asistente personal (sandbox)** | [Operador](../agents/operador.md) en contenedor Docker aislado | Sin `docker.sock`, sin acceso al `HOME`, recibiendo únicamente resúmenes filtrados. |

## Regla de crecimiento sano

Añade un servicio, automatización o plantilla **solo cuando reduzca trabajo medible cada semana**. Si una pieza lleva un mes sin tocarse ni aportar señal, archívala o elimínala.
