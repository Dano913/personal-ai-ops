"""Tests unitarios para skills/context-handoff/scripts/git_snapshot.py."""

from __future__ import annotations

import importlib.util
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPT_PATH = ROOT / "skills" / "context-handoff" / "scripts" / "git_snapshot.py"

spec = importlib.util.spec_from_file_location("git_snapshot", SCRIPT_PATH)
assert spec and spec.loader
git_snapshot = importlib.util.module_from_spec(spec)
spec.loader.exec_module(git_snapshot)


class ContextHandoffSnapshotTest(unittest.TestCase):
    def test_snapshot_reports_branch_head_changes_and_sensitive_warning(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp)
            subprocess.run(["git", "init", "-b", "main"], cwd=repo, check=True, capture_output=True)
            subprocess.run(["git", "config", "user.email", "test@example.com"], cwd=repo, check=True)
            subprocess.run(["git", "config", "user.name", "Test"], cwd=repo, check=True)
            (repo / "app.py").write_text("print('v1')\n", encoding="utf-8")
            subprocess.run(["git", "add", "app.py"], cwd=repo, check=True)
            subprocess.run(["git", "commit", "-m", "feat: initial"], cwd=repo, check=True, capture_output=True)

            # Local edit + untracked .env (must warn without leaking content)
            (repo / "app.py").write_text("print('v2')\n", encoding="utf-8")
            (repo / ".env").write_text("SUPER_SECRET=never_print_me\n", encoding="utf-8")

            rc, out = git_snapshot.build_snapshot(repo)
            self.assertEqual(rc, 0)
            self.assertIn("**Branch:** `main`", out)
            self.assertIn("app.py", out)
            self.assertIn("Security warning", out)
            self.assertIn("`.env`", out)
            self.assertNotIn("never_print_me", out)

    def test_snapshot_fails_cleanly_outside_git_repo(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            rc, out = git_snapshot.build_snapshot(Path(tmp))
            self.assertEqual(rc, 1)
            self.assertIn("Not a Git repository", out)


if __name__ == "__main__":
    unittest.main()
