#!/usr/bin/env python3
"""Simulacro efímero de restauración y verificación de backups (100% stdlib).

Comprueba que una copia realmente se puede restaurar antes de confiar en ella:
  1. Restaura en un directorio temporal `chmod 700` eliminado siempre al salir.
  2. Valida inventario JSON (estructura y frescura).
  3. Valida snapshots SQLite en modo solo lectura (`PRAGMA integrity_check` == `ok`).
  4. Verifica un archivo testigo byte a byte (SHA-256).

Incluye `--self-test` para ensayar el flujo completo en local sin rclone ni red.

Uso:
  python3 scripts/verify_backup_restore.py --self-test
  python3 scripts/verify_backup_restore.py --config config.example.json
"""

from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import os
import sqlite3
import subprocess
import sys
import tempfile
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Callable

STATE_ORDER = {"FALLO": 0, "SIN VERIFICAR": 1, "OK": 2}


@dataclass
class CheckResult:
    name: str
    state: str
    detail: str


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def rclone_copyto(remote_spec: str, dest: Path, timeout: int = 120) -> tuple[int, str]:
    try:
        res = subprocess.run(["rclone", "copyto", remote_spec, str(dest)], capture_output=True, text=True, timeout=timeout)
        return res.returncode, (res.stderr or res.stdout or "").strip()
    except FileNotFoundError:
        return 127, "rclone no encontrado en PATH"
    except subprocess.TimeoutExpired:
        return 124, f"timeout tras {timeout}s"
    except OSError as exc:
        return 1, str(exc)


def _parse_iso_utc(raw: str) -> dt.datetime | None:
    text = raw.strip()
    if not text:
        return None
    if text.endswith("Z"):
        text = text[:-1] + "+00:00"
    try:
        parsed = dt.datetime.fromisoformat(text)
    except ValueError:
        return None
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=dt.timezone.utc)
    return parsed.astimezone(dt.timezone.utc)


def verify_inventory(path: Path, *, now_utc: dt.datetime | None = None, max_age_hours: float = 48.0) -> CheckResult:
    name = "inventario"
    if not path.is_file() or path.stat().st_size == 0:
        return CheckResult(name, "FALLO", "archivo ausente o vacío tras restaurar")
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        return CheckResult(name, "FALLO", f"JSON inválido ({exc})")
    if not isinstance(data, dict):
        return CheckResult(name, "FALLO", "raíz JSON no es un objeto")
    ts_raw = data.get("generated_at") or data.get("timestamp")
    if isinstance(ts_raw, str):
        parsed = _parse_iso_utc(ts_raw)
        if parsed is None:
            return CheckResult(name, "SIN VERIFICAR", "JSON válido pero fecha no interpretable")
        age_hours = max(((now_utc or dt.datetime.now(dt.timezone.utc)) - parsed).total_seconds() / 3600.0, 0.0)
        if age_hours > max_age_hours:
            return CheckResult(name, "SIN VERIFICAR", f"antiguo ({age_hours:.1f}h > {max_age_hours:.0f}h)")
        return CheckResult(name, "OK", f"JSON válido ({path.stat().st_size} bytes, antigüedad {age_hours:.1f}h)")
    return CheckResult(name, "SIN VERIFICAR", "JSON válido sin marca de tiempo generated_at")


def verify_sqlite(name: str, path: Path) -> CheckResult:
    if not path.is_file() or path.stat().st_size == 0:
        return CheckResult(name, "FALLO", "archivo ausente o vacío")
    conn: sqlite3.Connection | None = None
    try:
        conn = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
        row = conn.execute("PRAGMA integrity_check;").fetchone()
        if not row or row[0] != "ok":
            return CheckResult(name, "FALLO", f"PRAGMA integrity_check != ok ({row})")
        tables = conn.execute("SELECT COUNT(*) FROM sqlite_master WHERE type='table';").fetchone()[0]
        if tables <= 0:
            return CheckResult(name, "SIN VERIFICAR", "integridad ok pero 0 tablas")
        return CheckResult(name, "OK", f"integrity_check=ok, {tables} tablas, {path.stat().st_size} bytes")
    except sqlite3.DatabaseError as exc:
        return CheckResult(name, "FALLO", f"error SQLite ({exc})")
    finally:
        if conn is not None:
            conn.close()


def verify_witness(restored: Path, local: Path) -> CheckResult:
    name = "testigo"
    if not restored.is_file():
        return CheckResult(name, "FALLO", "archivo testigo no restaurado")
    if not local.is_file():
        return CheckResult(name, "SIN VERIFICAR", f"restaurado ({restored.stat().st_size} bytes), sin copia local")
    h_rest = sha256_file(restored)
    h_loc = sha256_file(local)
    if h_rest != h_loc:
        return CheckResult(name, "SIN VERIFICAR", "SHA-256 difiere de la copia local")
    return CheckResult(name, "OK", f"verificado byte a byte ({restored.stat().st_size} bytes, sha256={h_rest[:12]})")


def run_verification(
    *,
    remote: str,
    inventory_path: str,
    sqlite_targets: list[tuple[str, str]],
    witness_remote: str,
    witness_local: Path,
    max_age_hours: float = 48.0,
    copy_fn: Callable[[str, Path], tuple[int, str]] = rclone_copyto,
    now_utc: dt.datetime | None = None,
) -> list[CheckResult]:
    results: list[CheckResult] = []
    prefix = remote.rstrip("/")
    if not prefix.endswith(":"):
        prefix += "/"

    with tempfile.TemporaryDirectory(prefix="personal-os-restore-") as tmp:
        tmp_dir = Path(tmp)
        os.chmod(tmp_dir, 0o700)

        inv_dest = tmp_dir / "latest.json"
        rc, msg = copy_fn(f"{prefix}{inventory_path}", inv_dest)
        if rc != 0:
            results.append(CheckResult("inventario", "FALLO", f"copia falló (rc={rc}): {msg[:140]}"))
        else:
            results.append(verify_inventory(inv_dest, now_utc=now_utc, max_age_hours=max_age_hours))

        for idx, (label, rel) in enumerate(sqlite_targets):
            dest = tmp_dir / f"db_{idx}_{Path(rel).name}"
            rc, msg = copy_fn(f"{prefix}{rel}", dest)
            if rc != 0:
                if "not found" in msg.lower() or "didn't find" in msg.lower():
                    results.append(CheckResult(label, "SIN VERIFICAR", f"no existe en remoto ({rel})"))
                else:
                    results.append(CheckResult(label, "FALLO", f"copia falló (rc={rc}): {msg[:140]}"))
            else:
                results.append(verify_sqlite(label, dest))

        wit_dest = tmp_dir / "witness"
        rc, msg = copy_fn(f"{prefix}{witness_remote}", wit_dest)
        if rc != 0:
            results.append(CheckResult("testigo", "SIN VERIFICAR", f"no restaurado (rc={rc})"))
        else:
            results.append(verify_witness(wit_dest, witness_local))

    return sorted(results, key=lambda r: (STATE_ORDER.get(r.state, 9), r.name))


def run_self_test() -> list[CheckResult]:
    """Ejecuta un simulacro completo 100% local y efímero sin rclone ni red."""
    now = dt.datetime.now(dt.timezone.utc)
    with tempfile.TemporaryDirectory(prefix="personal-os-selftest-src-") as src_tmp:
        src = Path(src_tmp)
        os.chmod(src, 0o700)
        inv = src / "latest.json"
        inv.write_text(json.dumps({"generated_at": now.strftime("%Y-%m-%dT%H:%M:%SZ"), "demo": True}), encoding="utf-8")

        db = src / "demo.db"
        conn = sqlite3.connect(db)
        try:
            conn.execute("CREATE TABLE registros (id INTEGER PRIMARY KEY, valor TEXT);")
            conn.execute("INSERT INTO registros (valor) VALUES ('ensayo-ficticio');")
            conn.commit()
        finally:
            conn.close()

        witness = src / "witness.txt"
        witness.write_text("Registro ficticio de verificación byte a byte.\n", encoding="utf-8")

        mapping = {
            "demo:inventario/latest.json": inv,
            "demo:config/app/demo.db": db,
            "demo:dotfiles/witness.txt": witness,
        }

        def local_copy(spec: str, dest: Path) -> tuple[int, str]:
            origin = mapping.get(spec)
            if not origin or not origin.is_file():
                return 3, "object not found"
            dest.write_bytes(origin.read_bytes())
            return 0, ""

        return run_verification(
            remote="demo:",
            inventory_path="inventario/latest.json",
            sqlite_targets=[("sqlite:demo", "config/app/demo.db")],
            witness_remote="dotfiles/witness.txt",
            witness_local=witness,
            max_age_hours=48.0,
            copy_fn=local_copy,
            now_utc=now,
        )


def format_report(results: list[CheckResult]) -> str:
    ordered = sorted(results, key=lambda r: (STATE_ORDER.get(r.state, 9), r.name))
    lines = ["== Simulacro de restauración verificada =="]
    for r in ordered:
        lines.append(f"[{r.state}] {r.name} — {r.detail}")
    counts = {k: sum(1 for r in ordered if r.state == k) for k in ("FALLO", "SIN VERIFICAR", "OK")}
    lines.append(f"Resumen: {counts['FALLO']} fallo(s), {counts['SIN VERIFICAR']} sin verificar, {counts['OK']} ok.")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Simulacro efímero de restauración y verificación de backups.")
    parser.add_argument("--self-test", action="store_true", help="Ejecutar ensayo local autocontenido (sin rclone)")
    parser.add_argument("--config", type=Path, help="Ruta a archivo JSON de configuración (ver config.example.json)")
    parser.add_argument("--remote", default="", help="Sobrescribe el remoto rclone (p. ej. crypt:)")
    parser.add_argument("--json", action="store_true", help="Emitir resultado en JSON")
    args = parser.parse_args(argv)

    if args.self_test:
        results = run_self_test()
    else:
        cfg_backup: dict = {}
        if args.config and args.config.is_file():
            cfg_backup = (json.loads(args.config.read_text(encoding="utf-8")) or {}).get("backup", {})
        remote = args.remote or cfg_backup.get("remote", "crypt:")
        targets = [tuple(t) for t in cfg_backup.get("sqlite_targets", [])]
        results = run_verification(
            remote=remote,
            inventory_path=cfg_backup.get("inventory_path", "inventario/latest.json"),
            sqlite_targets=targets,
            witness_remote=cfg_backup.get("witness_remote", "dotfiles/.gitconfig"),
            witness_local=Path(str(cfg_backup.get("witness_local", "~/.gitconfig"))).expanduser(),
            max_age_hours=float(cfg_backup.get("max_age_hours", 48.0)),
        )

    if args.json:
        print(json.dumps([asdict(r) for r in results], ensure_ascii=False, indent=2))
    else:
        print(format_report(results))
    return 1 if any(r.state == "FALLO" for r in results) else 0


if __name__ == "__main__":
    sys.exit(main())
