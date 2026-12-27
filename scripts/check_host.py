#!/usr/bin/env python3
"""Comprobación configurable de salud del host (0 tokens, 100% stdlib).

Lee qué vigilar desde un archivo JSON (`host_checks`, ver `config.example.json`):
  - Unidades `systemd --user`
  - Endpoints HTTP locales (con opción `expect_json_ok: true`)
  - Contenedores Docker en ejecución
  - Espacio en disco y memoria disponible (`/proc/meminfo` en Linux)

Emite:
  - Por defecto: silencioso en éxito (`exit 0`), o informe tri-estado
    (`FALLO -> SIN VERIFICAR`) si hay incidencias (`exit 1` ante `FALLO`).
  - `--summary`: muestra también las comprobaciones `OK`.
  - `--json` / `--output <ruta>`: genera el formato JSON compatible con
    `scripts/status_triage.py`.

Uso:
  python3 scripts/check_host.py --config mi-config.json
  python3 scripts/check_host.py --config mi-config.json --summary
  python3 scripts/check_host.py --config mi-config.json --json
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import shutil
import subprocess
import sys
import tempfile
import urllib.error
import urllib.request
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Callable

STATE_ORDER = {"FALLO": 0, "SIN VERIFICAR": 1, "OK": 2}
TRI_TO_JSON = {"FALLO": "failed", "SIN VERIFICAR": "unknown", "OK": "ok"}


@dataclass
class HostCheck:
    name: str
    state: str  # "FALLO" | "SIN VERIFICAR" | "OK"
    detail: str


def _run_cmd(cmd: list[str], timeout: int = 10) -> tuple[int, str, str]:
    try:
        res = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
        return res.returncode, (res.stdout or "").strip(), (res.stderr or "").strip()
    except FileNotFoundError:
        return 127, "", "binario no encontrado"
    except subprocess.TimeoutExpired:
        return 124, "", f"timeout tras {timeout}s"
    except OSError as exc:
        return 1, "", str(exc)


def _http_probe(url: str, *, expect_json_ok: bool = False, timeout: int = 5) -> tuple[str, str]:
    try:
        with urllib.request.urlopen(url, timeout=timeout) as resp:
            if expect_json_ok:
                if resp.status != 200:
                    return "FALLO", f"HTTP {resp.status}"
                data = json.loads(resp.read(65536).decode("utf-8", errors="replace"))
                if not isinstance(data, dict) or data.get("ok") is not True:
                    return "FALLO", "JSON sin ok=true"
                return "OK", "HTTP 200 (ok=true)"
            return "OK", f"HTTP {resp.status}"
    except urllib.error.HTTPError as exc:
        if expect_json_ok:
            return "FALLO", f"HTTP {exc.code}"
        return "OK", f"HTTP {exc.code}"
    except TimeoutError:
        return "SIN VERIFICAR", f"timeout tras {timeout}s"
    except Exception as exc:
        msg = str(exc)
        if "timed out" in msg.lower():
            return "SIN VERIFICAR", msg
        return "FALLO", msg


def _disk_probe(path: str) -> tuple[float, float]:
    usage = shutil.disk_usage(path)
    free_gb = usage.free / (1024**3)
    used_pct = (usage.used / usage.total) * 100.0 if usage.total else 0.0
    return used_pct, free_gb


def _mem_available_gb() -> float | None:
    meminfo_path = Path("/proc/meminfo")
    if not meminfo_path.is_file():
        return None
    for line in meminfo_path.read_text(encoding="utf-8").splitlines():
        if line.startswith("MemAvailable:"):
            parts = line.split()
            if len(parts) >= 2:
                return int(parts[1]) / (1024**2)
    return None


def collect_host_checks(
    host_cfg: dict,
    *,
    run_fn: Callable[[list[str], int], tuple[int, str, str]] = _run_cmd,
    http_fn: Callable[..., tuple[str, str]] = _http_probe,
    disk_fn: Callable[[str], tuple[float, float]] = _disk_probe,
    mem_fn: Callable[[], float | None] = _mem_available_gb,
) -> list[HostCheck]:
    results: list[HostCheck] = []

    # 1. Unidades systemd --user
    for unit in host_cfg.get("systemd_user_units") or []:
        rc, out, err = run_fn(["systemctl", "--user", "is-active", str(unit)], 10)
        if rc == 0:
            results.append(HostCheck(f"systemd:{unit}", "OK", "activo"))
        elif rc in (124, 127):
            results.append(HostCheck(f"systemd:{unit}", "SIN VERIFICAR", err or f"rc={rc}"))
        else:
            results.append(HostCheck(f"systemd:{unit}", "FALLO", f"estado={out or err or f'rc={rc}'}"))

    # 2. Endpoints HTTP
    for ep in host_cfg.get("http_endpoints") or []:
        if not isinstance(ep, dict) or not ep.get("url"):
            continue
        name = str(ep.get("name") or ep["url"])
        state, detail = http_fn(
            str(ep["url"]),
            expect_json_ok=bool(ep.get("expect_json_ok", False)),
            timeout=int(ep.get("timeout", 5)),
        )
        results.append(HostCheck(f"http:{name}", state, f"{ep['url']} ({detail})"))

    # 3. Contenedores Docker
    for container in host_cfg.get("docker_containers") or []:
        rc, out, err = run_fn(["docker", "inspect", "-f", "{{.State.Status}}", str(container)], 10)
        if rc in (124, 127):
            results.append(HostCheck(f"docker:{container}", "SIN VERIFICAR", err or f"rc={rc}"))
        elif rc != 0:
            results.append(HostCheck(f"docker:{container}", "FALLO", f"no encontrado o error ({err or f'rc={rc}'})"))
        elif out != "running":
            results.append(HostCheck(f"docker:{container}", "FALLO", f"estado={out}"))
        else:
            results.append(HostCheck(f"docker:{container}", "OK", "running"))

    # 4. Disco
    disk_cfg = host_cfg.get("disk")
    if isinstance(disk_cfg, dict):
        dpath = str(disk_cfg.get("path", "/"))
        max_pct = float(disk_cfg.get("max_used_pct", 90.0))
        min_gb = float(disk_cfg.get("min_free_gb", 8.0))
        try:
            used_pct, free_gb = disk_fn(dpath)
            if used_pct > max_pct or free_gb < min_gb:
                results.append(
                    HostCheck(
                        f"disco:{dpath}",
                        "FALLO",
                        f"{used_pct:.1f}% usado, {free_gb:.1f} GiB libres (umbral >{max_pct:.0f}% o <{min_gb:.0f} GiB)",
                    )
                )
            else:
                results.append(HostCheck(f"disco:{dpath}", "OK", f"{used_pct:.1f}% usado, {free_gb:.1f} GiB libres"))
        except OSError as exc:
            results.append(HostCheck(f"disco:{dpath}", "SIN VERIFICAR", str(exc)))

    # 5. Memoria disponible
    if "min_mem_available_gb" in host_cfg:
        min_mem = float(host_cfg["min_mem_available_gb"])
        avail = mem_fn()
        if avail is None:
            results.append(HostCheck("memoria", "SIN VERIFICAR", "/proc/meminfo no disponible"))
        elif avail < min_mem:
            results.append(HostCheck("memoria", "FALLO", f"{avail:.2f} GiB disponibles (< {min_mem:.2f} GiB)"))
        else:
            results.append(HostCheck("memoria", "OK", f"{avail:.2f} GiB disponibles"))

    return sorted(results, key=lambda r: (STATE_ORDER.get(r.state, 9), r.name))


def to_triage_payload(results: list[HostCheck], *, now_utc: dt.datetime | None = None) -> dict:
    stamp = (now_utc or dt.datetime.now(dt.timezone.utc)).strftime("%Y-%m-%dT%H:%M:%SZ")
    return {
        "generated_at": stamp,
        "checks": [
            {
                "name": r.name,
                "state": TRI_TO_JSON.get(r.state, "unknown"),
                "detail": r.detail,
                "updated_at": stamp,
                "max_age_hours": 24,
            }
            for r in results
        ],
    }


def format_report(results: list[HostCheck], *, include_ok: bool = False) -> str:
    ordered = sorted(results, key=lambda r: (STATE_ORDER.get(r.state, 9), r.name))
    visible = [r for r in ordered if include_ok or r.state != "OK"]
    if not visible:
        return ""
    lines = ["== Salud del host (fallos primero) =="]
    for r in visible:
        lines.append(f"[{r.state}] {r.name} — {r.detail}")
    return "\n".join(lines)


def _write_atomic(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(dir=str(path.parent), prefix=".tmp-", suffix=".json")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            fh.write(text)
        os.replace(tmp_name, path)
    finally:
        if os.path.exists(tmp_name):
            os.unlink(tmp_name)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Comprobación configurable de salud del host (0 tokens).")
    parser.add_argument("--config", type=Path, required=True, help="Archivo JSON con sección host_checks")
    parser.add_argument("--summary", action="store_true", help="Incluir también comprobaciones OK")
    parser.add_argument("--json", action="store_true", help="Emitir JSON compatible con scripts/status_triage.py")
    parser.add_argument("--output", type=Path, help="Guardar el JSON resultante de forma atómica en esta ruta")
    parser.add_argument("--strict", action="store_true", help="Salir con código 1 también ante SIN VERIFICAR")
    args = parser.parse_args(argv)

    if not args.config.is_file():
        print(f"ERROR: configuración no encontrada: {args.config}", file=sys.stderr)
        return 2

    cfg = json.loads(args.config.read_text(encoding="utf-8")) or {}
    host_cfg = cfg.get("host_checks", cfg)
    results = collect_host_checks(host_cfg)
    payload = to_triage_payload(results)

    if args.output:
        _write_atomic(args.output, json.dumps(payload, ensure_ascii=False, indent=2) + "\n")

    if args.json:
        print(json.dumps(payload, ensure_ascii=False, indent=2))
    else:
        report = format_report(results, include_ok=args.summary)
        if report:
            print(report)

    has_fail = any(r.state == "FALLO" for r in results)
    has_unv = any(r.state == "SIN VERIFICAR" for r in results)
    return 1 if (has_fail or (args.strict and has_unv)) else 0


if __name__ == "__main__":
    sys.exit(main())
