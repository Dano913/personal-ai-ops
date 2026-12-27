#!/usr/bin/env python3
"""Convierte un JSON de estado en un parte tri-estado (FALLO -> SIN VERIFICAR -> OK).

No llama a modelos ni usa la red (0 créditos).
- Cualquier valor desconocido o dato ausente/antiguo pasa a SIN VERIFICAR.
- Si existe `generated_at` en el JSON, se usa como referencia cuando se pasa
  `--reference-from-file` o por defecto para el ejemplo demo; en producción usa
  la hora UTC actual si `updated_at` supera `max_age_hours`.

Uso:
  python3 scripts/status_triage.py examples/demo-estado.json
  python3 scripts/status_triage.py estado.json --strict-exit
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import sys
from dataclasses import dataclass
from pathlib import Path

MAX_BYTES = 65536
STATE_ORDER = {"FALLO": 0, "SIN VERIFICAR": 1, "OK": 2}
RAW_TO_TRI = {
    "failed": "FALLO",
    "fail": "FALLO",
    "error": "FALLO",
    "fallo": "FALLO",
    "unknown": "SIN VERIFICAR",
    "stale": "SIN VERIFICAR",
    "unverified": "SIN VERIFICAR",
    "sin verificar": "SIN VERIFICAR",
    "ok": "OK",
    "healthy": "OK",
    "correcto": "OK",
}


@dataclass
class TriageItem:
    name: str
    state: str
    detail: str


def _parse_iso_utc(raw: str | None) -> dt.datetime | None:
    if not isinstance(raw, str) or not raw.strip():
        return None
    text = raw.strip()
    if text.endswith("Z"):
        text = text[:-1] + "+00:00"
    try:
        parsed = dt.datetime.fromisoformat(text)
    except ValueError:
        return None
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=dt.timezone.utc)
    return parsed.astimezone(dt.timezone.utc)


def load_status_file(path: Path) -> dict:
    try:
        with path.open("rb") as fh:
            raw = fh.read(MAX_BYTES + 1)
        if len(raw) > MAX_BYTES:
            return {}
        data = json.loads(raw.decode("utf-8"))
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError, RecursionError):
        return {}


def evaluate_checks(
    data: dict,
    *,
    now_utc: dt.datetime | None = None,
) -> list[TriageItem]:
    checks = data.get("checks")
    if not isinstance(checks, list) or not checks:
        return [TriageItem("estado", "SIN VERIFICAR", "archivo ausente, vacío o sin lista 'checks'")]

    now = now_utc or _parse_iso_utc(data.get("generated_at")) or dt.datetime.now(dt.timezone.utc)
    items: list[TriageItem] = []
    for entry in checks:
        if not isinstance(entry, dict):
            continue
        name = str(entry.get("name") or "sin-nombre")
        raw_state = str(entry.get("state") or "").strip().lower()
        state = RAW_TO_TRI.get(raw_state, "SIN VERIFICAR")
        detail = str(entry.get("detail") or "").strip() or "sin detalle"

        max_age = entry.get("max_age_hours")
        updated = _parse_iso_utc(entry.get("updated_at"))
        if state == "OK" and isinstance(max_age, (int, float)) and max_age > 0:
            if updated is None:
                state = "SIN VERIFICAR"
                detail = f"{detail} (falta marca de tiempo updated_at)"
            else:
                age_hours = max((now - updated).total_seconds() / 3600.0, 0.0)
                if age_hours > float(max_age):
                    state = "SIN VERIFICAR"
                    detail = f"dato desfasado ({age_hours:.1f}h > {float(max_age):.0f}h): {detail}"

        items.append(TriageItem(name=name, state=state, detail=detail))

    if not items:
        return [TriageItem("estado", "SIN VERIFICAR", "sin entradas válidas en 'checks'")]
    return sorted(items, key=lambda item: (STATE_ORDER.get(item.state, 9), item.name))


def format_triage(items: list[TriageItem]) -> str:
    ordered = sorted(items, key=lambda item: (STATE_ORDER.get(item.state, 9), item.name))
    lines = ["== Parte tri-estado (fallos primero) =="]
    for item in ordered:
        lines.append(f"[{item.state}] {item.name} — {item.detail}")
    counts = {k: sum(1 for i in ordered if i.state == k) for k in ("FALLO", "SIN VERIFICAR", "OK")}
    lines.append(
        f"Resumen: {counts['FALLO']} fallo(s), {counts['SIN VERIFICAR']} sin verificar, {counts['OK']} ok."
    )
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Resume un archivo de estado JSON con semántica tri-estado.")
    parser.add_argument("path", type=Path, help="Ruta al archivo JSON de estado")
    parser.add_argument(
        "--use-current-time",
        action="store_true",
        help="Comparar frescura contra la hora UTC actual (recomendado en producción)",
    )
    parser.add_argument(
        "--strict-exit",
        action="store_true",
        help="Devolver exit 1 si existe algún FALLO",
    )
    args = parser.parse_args(argv)

    data = load_status_file(args.path)
    now = dt.datetime.now(dt.timezone.utc) if args.use_current_time else None
    items = evaluate_checks(data, now_utc=now)
    print(format_triage(items))
    if args.strict_exit and any(i.state == "FALLO" for i in items):
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
