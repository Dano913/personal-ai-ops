# 02 · Gobernanza, recursos y pre-flight de modelos

[Inicio](../README.md) · [Anterior · Arquitectura](01-arquitectura.md) · [Siguiente · Operación](03-operacion-y-recuperacion.md)

## 1. Política de decisiones (autonomía vs intervención)

- **Autonomía del agente:** lectura, análisis, tests locales, ediciones pequeñas dentro del alcance aprobado.
- **Requiere aprobación humana explícita:** cambios de arquitectura, nuevas dependencias o costes, instalación de software, cambios en servicios/permisos, borrado de datos o publicación externa (`git push`, despliegues).

## 2. Reparto orientativo entre roles

No hace falta un sistema rígido, pero sí saber qué va a cada capa:
- **Implementación y tests:** agente de desarrollo sobre el repo.
- **Análisis, arquitectura, UI y revisión independiente:** agente arquitecto/revisor.
- **Comprobaciones periódicas, backups e informes:** scripts deterministas (0 créditos).

## 3. Filosofía de selección de modelos (*Pre-flight*)

Cuando tienes decenas de modelos disponibles, intentar re-rankearlos en cada mensaje suele ser contraproducente por dos motivos: añade fricción y **destruye el *prompt cache* del proveedor** si cambias de modelo a mitad de una sesión larga.

Un criterio mucho más eficaz y sencillo:
1. **Define 3–4 perfiles estables** (ver tabla en [agents/implementador.md](../agents/implementador.md)):
   - *Mecánica / edición corta* → modelo rápido y de bajo `reasoning`.
   - *Implementación estándar* → modelo titular equilibrado en calidad/coste.
   - *Debugging complejo* → modelo top de coding/tools.
   - *UI / capturas* → modelo con visión explícita.
2. **Elige al abrir el hilo y mantén el modelo** mientras siga sano para exprimir la caché.
3. **Corta hilos largos con relevo limpio:** cuando cambie la subtarea o el contexto empiece a degradar atención, abre un hilo nuevo con [skills/relevo/SKILL.md](../skills/relevo/SKILL.md).
4. **Revisa tus titulares con datos reales una vez al mes:** prioriza tu tasa real de éxito en herramientas, latencia y frecuencia de errores `429` sobre décimas en benchmarks externos.
5. **No inventes cuotas ni métricas:** si una plataforma no expone saldo real, indícalo y trabaja con límites prudentes.
