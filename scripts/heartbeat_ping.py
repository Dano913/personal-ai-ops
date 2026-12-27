#!/usr/bin/env python3
"""Ping de heartbeat externo (Healthchecks.io / Uptime Kuma) sin secretos en Git.

Lee la URL de ping desde `HEARTBEAT_URL` o desde `~/.config/personal-os/heartbeat.url`
(permisos 600, fuera del repositorio).

Uso:
  python3 scripts/heartbeat_ping.py --check-config
  python3 scripts/heartbeat_ping.py
"""

from __future__ import annotations

import os
import sys
import urllib.error
import urllib.request
from pathlib import Path

DEFAULT_URL_FILE = Path.home() / ".config" / "personal-os" / "heartbeat.url"


def resolve_url_file() -> Path:
    return Path(os.environ.get("HEARTBEAT_URL_FILE", str(DEFAULT_URL_FILE))).expanduser()


def load_url() -> str:
    env_url = (os.environ.get("HEARTBEAT_URL") or "").strip()
    if env_url:
        return env_url
    path = resolve_url_file()
    if path.is_file():
        for line in path.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if line and not line.startswith("#"):
                return line
    return ""


def main(argv: list[str] | None = None) -> int:
    args = argv if argv is not None else sys.argv[1:]
    url_file = resolve_url_file()
    source = "HEARTBEAT_URL (env)" if (os.environ.get("HEARTBEAT_URL") or "").strip() else str(url_file)
    url = load_url()
    if "--check-config" in args:
        print(f"Heartbeat {'configurado' if url else 'NO configurado'}: {source}")
        return 0 if url else 2
    if not url:
        print(f"Heartbeat no configurado (crea {url_file} con permisos 600).", file=sys.stderr)
        return 2
    if not url.lower().startswith(("http://", "https://")):
        print("URL de heartbeat inválida.", file=sys.stderr)
        return 2
    try:
        req = urllib.request.Request(url, method="GET", headers={"User-Agent": "personal-os-heartbeat/1"})
        with urllib.request.urlopen(req, timeout=10) as resp:
            if 200 <= resp.status < 300:
                print(f"Heartbeat OK (HTTP {resp.status})")
                return 0
            print(f"Heartbeat respuesta inesperada HTTP {resp.status}", file=sys.stderr)
            return 1
    except urllib.error.HTTPError as exc:
        print(f"Heartbeat HTTP {exc.code}", file=sys.stderr)
        return 1
    except Exception as exc:
        print(f"Heartbeat sin conexión: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
