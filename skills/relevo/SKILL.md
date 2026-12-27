---
name: relevo
description: >-
  Procedimiento corto y verificable para pasar el relevo de una tarea entre
  sesiones o agentes sin arrastrar hilos largos ni perder el estado real de Git.
---

# Relevo ligero entre agentes / sesiones

## Cuándo usarlo

- Al pasar una tarea entre agentes (p. ej. de Arquitecto a Implementador o viceversa).
- Al abrir un **hilo limpio** porque cambia la subtarea o el hilo actual acumula demasiado contexto.
- Al pausar un trabajo a medias para retomarlo más tarde sin releer toda la conversación.

## Paso 1 — Contrastar el estado real (nunca de memoria)

```bash
git branch --show-current && git rev-parse --short HEAD && git status -sb && git diff --stat
```

Distingue siempre entre **cambios ya commiteados** (rama + hash de `HEAD`) y **cambios locales sin commitear**.

## Paso 2 — Redactar el relevo en formato mínimo

1. **Objetivo:** qué problema se resuelve en 1–2 líneas.
2. **Estado Git:** repo, rama, `HEAD`, cambios commiteados vs locales.
3. **Hecho y verificado:** archivos tocados y resultados reales de pruebas ejecutadas (nunca dar por pasada una prueba no ejecutada).
4. **Decisiones y restricciones vigentes:** límites de alcance, arquitectura o seguridad que el siguiente agente no debe romper.
5. **Perfil de modelo sugerido:** `mecánica/rápida` | `implementación estándar` | `debugging complejo` | `UI/visión`.
6. **Siguiente paso exacto + criterio de aceptación:** qué hacer a continuación y cómo comprobar que está terminado.

## Reglas de seguridad

- **Omitir siempre** secretos, tokens, contraseñas, salidas de `.env` y datos personales innecesarios.
- **No cambiar de rama ni hacer commit/push** durante el relevo salvo autorización explícita.
- Usar rutas relativas al repositorio y hechos verificables en lugar de resúmenes narrativos largos.
