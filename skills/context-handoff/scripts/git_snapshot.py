#!/usr/bin/env python3
"""Read-only Git state snapshot for verified context handoffs (100% stdlib).

Prints a compact Markdown block with branch, HEAD, recent commits, working tree
status, diff stat, and a warning if sensitive filenames (e.g. `.env`, private
keys) appear in the working tree—without ever reading or printing file contents.

Usage:
  python3 scripts/git_snapshot.py
  python3 scripts/git_snapshot.py /path/to/repo
"""

from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path

SENSITIVE_NAMES = {".env", "id_rsa", "id_ed25519", ".git-credentials"}
ALLOWED_ENV_SUFFIXES = (".example", ".sample", ".template")


def _run_git(repo: Path, args: list[str], timeout: int = 15) -> tuple[int, str]:
    try:
        res = subprocess.run(
            ["git", "-C", str(repo), *args],
            capture_output=True,
            text=True,
            timeout=timeout,
        )
        return res.returncode, (res.stdout or "").strip()
    except (OSError, subprocess.TimeoutExpired) as exc:
        return 1, str(exc)


def _is_sensitive_path(rel_path: str) -> bool:
    name = rel_path.rsplit("/", 1)[-1]
    if name in SENSITIVE_NAMES:
        return True
    if name.startswith(".env.") and not name.endswith(ALLOWED_ENV_SUFFIXES):
        return True
    return False


def build_snapshot(repo: Path, max_files: int = 20) -> tuple[int, str]:
    rc, inside = _run_git(repo, ["rev-parse", "--is-inside-work-tree"])
    if rc != 0 or inside != "true":
        return 1, f"Not a Git repository: {repo}"

    _, branch = _run_git(repo, ["branch", "--show-current"])
    branch = branch or "(detached HEAD)"
    _, head = _run_git(repo, ["rev-parse", "--short", "HEAD"])
    head = head or "(no commits)"
    _, status_raw = _run_git(repo, ["status", "--porcelain"])
    _, diff_stat = _run_git(repo, ["diff", "--stat"])
    _, recent_log = _run_git(repo, ["log", "-n", "3", "--oneline"])

    status_lines = [line for line in status_raw.splitlines() if line.strip()]
    sensitive_hits: list[str] = []
    for line in status_lines:
        path_part = line[3:].strip().split(" -> ")[-1].strip('"')
        if _is_sensitive_path(path_part):
            sensitive_hits.append(path_part)

    out: list[str] = [
        "### Verified Git Snapshot",
        f"- **Branch:** `{branch}`",
        f"- **HEAD:** `{head}`",
        f"- **Working tree:** {'clean' if not status_lines else f'{len(status_lines)} changed path(s)'}",
    ]

    if status_lines:
        out.append("- **Changed files:**")
        for line in status_lines[:max_files]:
            out.append(f"  - `{line}`")
        if len(status_lines) > max_files:
            out.append(f"  - `... (+{len(status_lines) - max_files} more)`")

    if diff_stat:
        out.append("- **Unstaged diff stat:**")
        out.append("```text")
        out.append(diff_stat)
        out.append("```")

    if recent_log:
        out.append("- **Recent commits:**")
        for line in recent_log.splitlines():
            out.append(f"  - `{line}`")

    if sensitive_hits:
        out.append(
            "- **Security warning:** sensitive file(s) present in working tree "
            f"(do not stage or paste contents): {', '.join(f'`{p}`' for p in sensitive_hits[:5])}"
        )

    return 0, "\n".join(out)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Capture a compact read-only Git snapshot for a context handoff")
    parser.add_argument("repo", nargs="?", default=".", help="Path to Git repository (default: current directory)")
    parser.add_argument("--max-files", type=int, default=20, help="Maximum changed paths to list")
    args = parser.parse_args(argv)

    rc, text = build_snapshot(Path(args.repo).resolve(), max_files=max(1, args.max_files))
    stream = sys.stdout if rc == 0 else sys.stderr
    print(text, file=stream)
    return rc


if __name__ == "__main__":
    sys.exit(main())
