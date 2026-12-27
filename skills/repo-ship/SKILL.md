---
name: repo-ship
description: >-
  Procedimiento seguro para validar, hacer commit selectivo y push sin mezclar
  cambios ajenos ni filtrar secretos en Git.
---

# Commit y Push limpio

## Reglas clave

- **No mezclar cambios ajenos:** revisa siempre `git status -sb` y `git diff --stat` antes de añadir archivos. Usa `git add <archivo1> <archivo2>` explícito (nunca `git add -A` si hay trabajo previo de otra tarea en el working tree).
- **Sin secretos en Git:** inspecciona `git diff --cached` para asegurar que no entra ningún `.env`, token, URL de ping/webhook, clave privada ni base de datos local.
- **Push solo bajo petición:** crea primero el commit local y ejecuta `git push` solo cuando el usuario lo haya confirmado.

## Validación previa

1. Ejecuta la suite de validación y tests del repositorio (`make check`, `npm test`, `pytest`, etc.) y reporta el resultado real.
2. Usa mensajes convencionales claros (`feat:`, `fix:`, `docs:`, `chore:`) coherentes con `git log -n 5 --oneline`.
3. Tras el commit (y el push si se pidió), verifica el estado final con:
   ```bash
   git log -n 1 --stat && git status -sb
   ```
