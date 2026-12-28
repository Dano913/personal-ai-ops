#!/usr/bin/env python3
"""Validador determinista de skills (formato Agent Skills / Agensi, 100% stdlib).

Comprueba que cada carpeta de skill cumple los requisitos de publicación:
  - `SKILL.md` en la raíz con frontmatter YAML válido (`name` y `description`).
  - Sin secretos, sin archivos sensibles ni rutas privadas hardcodeadas.
  - Enlaces Markdown relativos válidos y sin escapar fuera de la carpeta.
  - Sintaxis válida en `scripts/*.py` (`ast.parse`) y `scripts/*.sh` (`bash -n`).
  - Tamaño total por debajo del límite de 50 MB.

Uso:
  python3 scripts/lint_skill.py                  # valida todas en skills/
  python3 scripts/lint_skill.py skills/relevo    # valida una skill concreta
  python3 scripts/lint_skill.py --strict         # falla también ante warnings
"""

from __future__ import annotations

import argparse
import ast
import re
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_SKILLS_DIR = ROOT / "skills"
MAX_PACKAGE_BYTES = 50 * 1024 * 1024  # 50 MB (Agensi upload limit)

NAME_RE = re.compile(r"^[a-z0-9][a-z0-9-]{1,62}$")
LINK_RE = re.compile(r"!?\[[^\]]*\]\(([^)]+)\)")

SECRET_PATTERNS = [
    re.compile(r"-----BEGIN (?:RSA |OPENSSH |EC |DSA )?PRIVATE KEY-----"),
    re.compile(r"\bAKIA[0-9A-Z]{16}\b"),
    re.compile(r"\bghp_[A-Za-z0-9]{36}\b"),
    re.compile(r"\bgithub_pat_[A-Za-z0-9_]{20,}\b"),
    re.compile(r"\bsk-[A-Za-z0-9]{20,}\b"),
]

PRIVATE_PATH_PATTERNS = [
    re.compile(r"/home/[a-zA-Z0-9._-]+/"),
    re.compile(r"/Users/[a-zA-Z0-9._-]+/"),
    re.compile(r"C:\\Users\\[a-zA-Z0-9._-]+\\"),
    re.compile(r"\.tail[a-f0-9]+\.ts\.net"),
]

FORBIDDEN_FILENAMES = {
    ".env",
    "id_rsa",
    "id_ed25519",
    ".git-credentials",
    "rclone.conf",
}
FORBIDDEN_SUFFIXES = (".pem", ".key", ".sqlite", ".sqlite3", ".db")
IGNORED_DIR_NAMES = {"__pycache__", ".git", ".pytest_cache", "node_modules"}
IGNORED_FILE_NAMES = {".DS_Store", "Thumbs.db"}


def parse_frontmatter(text: str) -> tuple[dict[str, str] | None, str, str]:
    """Extrae frontmatter YAML simple (`key: val` y bloques `>` / `>-` / `|` / `|-`).

    Devuelve (fields_or_None, body, error_msg).
    """
    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        return None, text, "falta el bloque de frontmatter YAML al inicio (`---`)"

    end_idx = None
    for i in range(1, len(lines)):
        if lines[i].strip() == "---":
            end_idx = i
            break
    if end_idx is None:
        return None, text, "frontmatter YAML sin cierre (`---`)"

    fm_lines = lines[1:end_idx]
    body = "\n".join(lines[end_idx + 1 :])
    fields: dict[str, str] = {}
    i = 0
    while i < len(fm_lines):
        raw = fm_lines[i]
        stripped = raw.strip()
        if not stripped or stripped.startswith("#"):
            i += 1
            continue
        if ":" not in raw:
            return None, body, f"línea inválida en frontmatter: {raw!r}"
        key, rest = raw.split(":", 1)
        key = key.strip()
        val = rest.strip()
        if val in (">", ">-", "|", "|-"):
            block_lines: list[str] = []
            i += 1
            while i < len(fm_lines):
                nxt = fm_lines[i]
                if nxt.startswith((" ", "\t")):
                    block_lines.append(nxt.strip())
                    i += 1
                elif not nxt.strip():
                    block_lines.append("")
                    i += 1
                else:
                    break
            sep = " " if val.startswith(">") else "\n"
            fields[key] = sep.join(line for line in block_lines if line).strip()
            continue
        if len(val) >= 2 and val[0] == val[-1] and val[0] in ("'", '"'):
            val = val[1:-1]
        fields[key] = val
        i += 1

    return fields, body, ""


def iter_skill_files(skill_dir: Path) -> list[Path]:
    files: list[Path] = []
    for path in sorted(skill_dir.rglob("*")):
        rel_parts = path.relative_to(skill_dir).parts
        if any(part in IGNORED_DIR_NAMES for part in rel_parts):
            continue
        if path.is_file() and path.name not in IGNORED_FILE_NAMES and not path.name.endswith(".pyc"):
            files.append(path)
    return files


def lint_skill(skill_dir: Path) -> tuple[list[str], list[str]]:
    errors: list[str] = []
    warnings: list[str] = []

    if not skill_dir.is_dir():
        return [f"no es un directorio: {skill_dir}"], warnings

    skill_md = skill_dir / "SKILL.md"
    if not skill_md.is_file():
        errors.append("falta `SKILL.md` en la raíz de la skill")
        return errors, warnings

    content = skill_md.read_text(encoding="utf-8")
    fields, body, fm_err = parse_frontmatter(content)
    if fm_err or fields is None:
        errors.append(fm_err or "frontmatter inválido")
    else:
        name = fields.get("name", "").strip()
        desc = fields.get("description", "").strip()
        if not name:
            errors.append("frontmatter: falta campo obligatorio `name`")
        elif not NAME_RE.match(name):
            errors.append(f"frontmatter: `name` inválido ({name!r}); usa minúsculas, números y guiones")
        elif name != skill_dir.name:
            warnings.append(f"frontmatter: `name` ({name!r}) difiere del directorio ({skill_dir.name!r})")

        if not desc:
            errors.append("frontmatter: falta campo obligatorio `description`")
        elif len(desc) < 20:
            warnings.append(f"frontmatter: `description` muy corta ({len(desc)} chars); conviene detallar cuándo activar la skill")
        elif len(desc) > 1024:
            errors.append(f"frontmatter: `description` excede 1024 caracteres ({len(desc)})")

    if not body.strip():
        errors.append("`SKILL.md` no tiene instrucciones tras el frontmatter")

    total_bytes = 0
    files = iter_skill_files(skill_dir)
    for fpath in files:
        rel = fpath.relative_to(skill_dir)
        size = fpath.stat().st_size
        total_bytes += size

        fname = fpath.name
        if fname in FORBIDDEN_FILENAMES or (fname.startswith(".env.") and not fname.endswith((".example", ".sample", ".template"))):
            errors.append(f"archivo sensible no permitido: `{rel}`")
        if fpath.suffix.lower() in FORBIDDEN_SUFFIXES:
            errors.append(f"extensión sensible/binaria no permitida: `{rel}`")

        # Text checks
        try:
            text = fpath.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            text = ""

        if text:
            for pat in SECRET_PATTERNS:
                if pat.search(text):
                    errors.append(f"posible secreto detectado en `{rel}`")
                    break
            for pat in PRIVATE_PATH_PATTERNS:
                if pat.search(text):
                    errors.append(f"ruta o dominio privado hardcodeado en `{rel}`")
                    break

        # Markdown link checks
        if fpath.suffix.lower() == ".md" and text:
            for match in LINK_RE.finditer(text):
                raw_target = match.group(1).strip()
                if not raw_target or raw_target.startswith(("#", "http://", "https://", "mailto:")):
                    continue
                target_path = raw_target.split("#", 1)[0].strip()
                if not target_path:
                    continue
                resolved = (fpath.parent / target_path).resolve()
                try:
                    resolved.relative_to(skill_dir.resolve())
                except ValueError:
                    errors.append(f"enlace escapa fuera de la skill en `{rel}`: `{raw_target}`")
                    continue
                if not resolved.exists():
                    errors.append(f"enlace roto en `{rel}`: `{raw_target}`")

        # Script syntax checks
        if fpath.suffix == ".py" and text:
            try:
                ast.parse(text, filename=str(rel))
            except SyntaxError as exc:
                errors.append(f"error de sintaxis Python en `{rel}` (línea {exc.lineno}): {exc.msg}")
        elif fpath.suffix == ".sh" and shutil.which("bash"):
            res = subprocess.run(["bash", "-n", str(fpath)], capture_output=True, text=True, timeout=15)
            if res.returncode != 0:
                errors.append(f"error de sintaxis Bash en `{rel}`: {res.stderr.strip()}")

    if total_bytes > MAX_PACKAGE_BYTES:
        mb = total_bytes / (1024 * 1024)
        errors.append(f"tamaño total ({mb:.1f} MB) supera el límite de 50 MB")

    return errors, warnings


def discover_skill_dirs(targets: list[str]) -> list[Path]:
    if targets:
        return [Path(t).resolve() for t in targets]
    if not DEFAULT_SKILLS_DIR.is_dir():
        return []
    return sorted(p for p in DEFAULT_SKILLS_DIR.iterdir() if p.is_dir() and not p.name.startswith("."))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Valida skills en formato SKILL.md (Agent Skills / Agensi)")
    parser.add_argument("paths", nargs="*", help="Directorios de skills a validar (por defecto: todos en skills/)")
    parser.add_argument("--strict", action="store_true", help="Devolver exit 1 también si hay warnings")
    args = parser.parse_args(argv)

    skill_dirs = discover_skill_dirs(args.paths)
    if not skill_dirs:
        print("No se encontraron directorios de skills para validar.", file=sys.stderr)
        return 1

    total_errors = 0
    total_warnings = 0
    for sdir in skill_dirs:
        errs, warns = lint_skill(sdir)
        total_errors += len(errs)
        total_warnings += len(warns)
        status = "FAIL" if errs else ("WARN" if warns else "OK")
        print(f"[{status}] {sdir.name}")
        for e in errs:
            print(f"  ERROR: {e}")
        for w in warns:
            print(f"  WARN:  {w}")

    if total_errors > 0 or (args.strict and total_warnings > 0):
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
