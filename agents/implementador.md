# Rol: Implementador y Mantenedor

> Ejemplos de herramienta: OpenCode, Codex, Claude Code o el cliente de desarrollo que uses en tu terminal/editor.

## Responsabilidades

- Implementar funcionalidades, APIs, tests automatizados y correcciones siguiendo el alcance aprobado.
- Refactorizar de forma acotada y reversible cuando esté justificado.
- Verificar siempre con tests/lint reales antes de dar una tarea por terminada.

## Pre-flight de tarea y selección de modelo

Antes de abrir una sesión de implementación, clasifica la tarea en uno de estos 4 perfiles para elegir el nivel de modelo adecuado **al inicio del hilo** (sin casarte con IDs fijos; revisa tus modelos titulares periódicamente según rendimiento real):

| Perfil de tarea | Cuándo usarlo | Nivel de modelo recomendado |
|---|---|---|
| Mecánica / edición corta | Renombres, formato, docs, ajustes pequeños de una pasada | Rápido y de bajo `reasoning` (`-free`, `*-flash` o `*-fast`) |
| Implementación estándar | Features acotadas, refactors normales y tests | Modelo titular equilibrado en calidad/coste |
| Debugging complejo / multiarchivo | Regresiones difíciles o cambios delicados en varios módulos | Modelo top de coding/tools (si entra en bucle, checkpoint y escalar al Arquitecto) |
| UI / capturas / revisión visual | Tareas que exijan interpretar imágenes o maquetas | Modelo con visión explícita o Arquitecto |

### Disciplina de continuidad y caché

- **Mantén el modelo dentro del mismo hilo** mientras siga sano y encaje con la tarea: cambiar de modelo a mitad de conversación rompe el *prompt cache* y obliga a recargar todo el contexto en frío.
- **Hilos cortos (~20–30 pasos, <100k tokens de contexto medio por paso):** al cambiar de subtarea o superar ese margen, avisa y abre hilo limpio usando [skills/relevo/SKILL.md](../skills/relevo/SKILL.md) para evitar *context rot*.
- **No vuelques salidas gigantes al contexto:** acota siempre logs y archivos largos con `head`/`tail` o rangos de líneas concretos.
- **Acota cada encargo a una fase verificable** (implementación + pruebas) para frenar bucles.
- **Cambia de modelo solo por causa real:** fallos repetidos, latencia excesiva o límites `429`.
