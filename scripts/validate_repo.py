#!/usr/bin/env python3
"""Validador ligero del repositorio plantilla (100% stdlib).

Comprueba:
  1. Que todos los enlaces Markdown internos apunten a archivos existentes.
  2. Que no se hayan colado patrones obvios de secretos, tokens ni rutas personales.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

LINK_RE = re.compile(r"\[[^\]]*\]\(([^)]+)\)")
SECRET_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("private-key", re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----")),
    ("github-pat", re.compile(r"\bgh[pousr]_[A-Za-z0-9]{20,}\b")),
    ("hc-ping-uuid", re.compile(r"https?://hc-ping\.com/[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}", re.I)),
    ("telegram-token", re.compile(r"\b\d{8,11}:[A-Za-z0-9_-]{30,}\b")),
)


def validate_markdown_links(root: Path = ROOT) -> list[str]:
    errors: list[str] = []
    for md in sorted(root.rglob("*.md")):
        if ".git" in md.parts:
            continue
        text = md.read_text(encoding="utf-8")
        for match in LINK_RE.finditer(text):
            target = match.group(1).strip()
            if target.startswith(("http://", "https://", "mailto:", "#")):
                continue
            path_part = target.split("#", 1)[0]
            if not path_part:
                continue
            resolved = (md.parent / path_part).resolve()
            if not resolved.exists():
                errors.append(f"{md.relative_to(root)}: enlace roto -> {target}")
    return errors


def validate_no_secrets(root: Path = ROOT) -> list[str]:
    errors: list[str] = []
    for path in sorted(root.rglob("*")):
        if ".git" in path.parts or "__pycache__" in path.parts or not path.is_file():
            continue
        if path.name == "validate_repo.py":
            continue
        try:
            text = path.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            continue
        for label, pattern in SECRET_PATTERNS:
            if pattern.search(text):
                errors.append(f"{path.relative_to(root)}: posible secreto detectado ({label})")
    return errors


def main() -> int:
    errors = validate_markdown_links() + validate_no_secrets()
    if errors:
        print("Validación FALLIDA:")
        for err in errors:
            print(f"  - {err}")
        return 1
    print("Validación OK: enlaces Markdown y chequeo anti-secretos superados.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
