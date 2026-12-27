#!/usr/bin/env python3
"""Runner genérico para jobs deterministas en el host (0 tokens, 100% stdlib).

Características:
  - Ejecuta un comando con timeout explícito (código 124 si expira).
  - Guarda logs por job en `~/.local/state/personal-os-jobs/<name>/` (permisos 0700)
    manteniendo `latest.log` y rotando logs > 30 días.
  - Política de aviso configurable:
      - `never`: solo log local.
      - `on-failure`: notifica únicamente si `rc != 0`.
      - `on-output`: notifica si `rc != 0` o si stdout/stderr no está vacío.
  - Entrega opcional por Telegram si existen `TELEGRAM_BOT_TOKEN` y
    `TELEGRAM_CHAT_ID` en `~/.config/personal-os/telegram-alerts.env` (chmod 600),
    sin imprimir jamás el token en stdout ni en logs.

Uso:
  python3 scripts/run_job.py --name demo --notify on-failure --timeout 60 -- python3 -c "print('ok')"
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

DEFAULT_ENV_FILE = Path.home() / ".config" / "personal-os" / "telegram-alerts.env"
DEFAULT_LOG_ROOT = Path.home() / ".local" / "state" / "personal-os-jobs"
MAX_MESSAGE_CHARS = 3500


def parse_env_file(path: Path) -> dict[str, str]:
    values: dict[str, str] = {}
    if not path.is_file():
        return values
    for raw in path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, val = line.partition("=")
        key = key.strip()
        val = val.strip()
        if val and val[0] in ("'", '"') and len(val) >= 2 and val[-1] == val[0]:
            val = val[1:-1]
        elif " #" in val:
            val = val.split(" #", 1)[0].strip()
        values[key] = val
    return values


def send_telegram(token: str, chat_id: str, text: str, timeout: int = 15) -> tuple[bool, str]:
    payload = json.dumps(
        {"chat_id": chat_id, "text": text[:MAX_MESSAGE_CHARS], "disable_web_page_preview": True}
    ).encode("utf-8")
    req = urllib.request.Request(
        f"https://api.telegram.org/bot{token}/sendMessage",
        data=payload,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return 200 <= resp.status < 300, f"HTTP {resp.status}"
    except Exception as exc:
        return False, type(exc).__name__


def run_job(
    *,
    name: str,
    cmd: list[str],
    notify: str = "on-failure",
    timeout: int = 120,
    log_root: Path = DEFAULT_LOG_ROOT,
    env_file: Path = DEFAULT_ENV_FILE,
    send_fn=send_telegram,
) -> int:
    job_dir = log_root / name
    job_dir.mkdir(parents=True, exist_ok=True)
    os.chmod(job_dir, 0o700)

    stamp = dt.datetime.now(dt.timezone.utc).strftime("%Y%m%d-%H%M%S")
    log_path = job_dir / f"{stamp}.log"

    timed_out = False
    try:
        res = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
        rc = res.returncode
        combined = "\n".join(p for p in ((res.stdout or "").strip(), (res.stderr or "").strip()) if p)
    except subprocess.TimeoutExpired as exc:
        timed_out = True
        rc = 124
        combined = f"Timeout excedido tras {timeout}s ejecutando: {' '.join(cmd)}"
        if exc.stdout:
            combined += "\n" + str(exc.stdout)

    log_path.write_text(f"# job={name} rc={rc} ts={stamp}\n{combined}\n", encoding="utf-8")
    os.chmod(log_path, 0o600)
    latest = job_dir / "latest.log"
    if latest.is_symlink() or latest.exists():
        latest.unlink()
    latest.symlink_to(log_path.name)

    # Limpieza de logs antiguos (> 30 días)
    cutoff = time.time() - 30 * 86400
    for old in job_dir.glob("*.log"):
        if old.is_file() and not old.is_symlink() and old != log_path and old.stat().st_mtime < cutoff:
            old.unlink(missing_ok=True)

    if combined:
        print(combined)

    should_notify = (
        (notify == "on-failure" and rc != 0)
        or (notify == "on-output" and (rc != 0 or bool(combined.strip())))
    )
    if should_notify:
        cfg = parse_env_file(env_file)
        token = cfg.get("TELEGRAM_BOT_TOKEN") or os.environ.get("TELEGRAM_BOT_TOKEN", "")
        chat_id = cfg.get("TELEGRAM_CHAT_ID") or os.environ.get("TELEGRAM_CHAT_ID", "")
        if token and chat_id:
            status_tag = "TIMEOUT" if timed_out else ("FALLO" if rc != 0 else "AVISO")
            msg = f"[{name}] {status_tag} (rc={rc})\n{combined or '(sin salida)'}"
            ok, detail = send_fn(token, chat_id, msg)
            print(f"[{name}] Notificación {'enviada' if ok else 'falló'} ({detail})")

    return rc


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Runner determinista para jobs periódicos del host.")
    parser.add_argument("--name", required=True, help="Identificador del job (para logs y avisos)")
    parser.add_argument("--notify", choices=("never", "on-failure", "on-output"), default="on-failure")
    parser.add_argument("--timeout", type=int, default=120, help="Timeout en segundos")
    parser.add_argument("--log-root", type=Path, default=DEFAULT_LOG_ROOT)
    parser.add_argument("--env-file", type=Path, default=DEFAULT_ENV_FILE)
    parser.add_argument("cmd", nargs=argparse.REMAINDER, help="Comando a ejecutar (tras --)")
    args = parser.parse_args(argv)

    cmd = list(args.cmd)
    if cmd and cmd[0] == "--":
        cmd = cmd[1:]
    if not cmd:
        parser.error("Indica el comando a ejecutar tras '--'.")

    return run_job(
        name=args.name,
        cmd=cmd,
        notify=args.notify,
        timeout=args.timeout,
        log_root=args.log_root,
        env_file=args.env_file,
    )


if __name__ == "__main__":
    sys.exit(main())
