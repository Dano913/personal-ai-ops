#!/usr/bin/env python3
"""Empaquetador de skills para Agensi (`SKILL.md` en la raíz del ZIP, 100% stdlib).

Valida la skill con `lint_skill.py`, excluye basura/temporales y crea un ZIP
con `SKILL.md` directamente en la raíz, listo para subir a Agensi.io (< 50 MB).

Uso:
  python3 scripts/package_skill.py relevo
  python3 scripts/package_skill.py skills/repo-ship --out dist/repo-ship.zip
"""

from __future__ import annotations

import argparse
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from scripts import lint_skill as linter  # noqa: E402

DEFAULT_DIST_DIR = ROOT / "dist"


def resolve_skill_dir(target: str) -> Path:
    candidate = Path(target)
    if candidate.is_dir():
        return candidate.resolve()
    under_skills = linter.DEFAULT_SKILLS_DIR / target
    if under_skills.is_dir():
        return under_skills.resolve()
    return candidate.resolve()


def package_skill(
    skill_dir: Path,
    out_zip: Path | None = None,
    strict: bool = False,
) -> tuple[Path, list[str], int]:
    """Valida y empaqueta `skill_dir` con `SKILL.md` en la raíz del ZIP."""
    errors, warnings = linter.lint_skill(skill_dir)
    if errors or (strict and warnings):
        lines = [f"ERROR: {e}" for e in errors] + [f"WARN: {w}" for w in warnings]
        raise ValueError("Validación fallida antes de empaquetar:\n" + "\n".join(lines))

    files = linter.iter_skill_files(skill_dir)
    if out_zip is None:
        DEFAULT_DIST_DIR.mkdir(parents=True, exist_ok=True)
        out_zip = DEFAULT_DIST_DIR / f"{skill_dir.name}.zip"
    else:
        out_zip.parent.mkdir(parents=True, exist_ok=True)

    archived: list[str] = []
    with zipfile.ZipFile(out_zip, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for fpath in files:
            arcname = fpath.relative_to(skill_dir).as_posix()
            zf.write(fpath, arcname=arcname)
            archived.append(arcname)

    # Verificación del ZIP resultante
    with zipfile.ZipFile(out_zip, "r") as zf:
        names = zf.namelist()
        if "SKILL.md" not in names:
            raise ValueError("El ZIP generado no contiene SKILL.md en la raíz")

    zip_size = out_zip.stat().st_size
    if zip_size > linter.MAX_PACKAGE_BYTES:
        out_zip.unlink(missing_ok=True)
        raise ValueError(f"El ZIP ({zip_size} bytes) supera el límite de 50 MB")

    return out_zip, archived, zip_size


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Empaqueta una skill en ZIP con SKILL.md en la raíz (Agensi)")
    parser.add_argument("skill", help="Nombre de skill en skills/ o ruta al directorio")
    parser.add_argument("--out", help="Ruta del ZIP de salida (por defecto: dist/<skill>.zip)")
    parser.add_argument("--strict", action="store_true", help="Abortar también si hay warnings de lint")
    args = parser.parse_args(argv)

    skill_dir = resolve_skill_dir(args.skill)
    out_zip = Path(args.out).resolve() if args.out else None

    try:
        zip_path, archived, size = package_skill(skill_dir, out_zip=out_zip, strict=args.strict)
    except ValueError as exc:
        print(str(exc), file=sys.stderr)
        return 1

    print(f"OK: {zip_path} ({size:,} bytes, {len(archived)} archivo(s))")
    for name in archived:
        print(f"  - {name}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
