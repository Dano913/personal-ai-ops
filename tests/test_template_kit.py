"""Suite completa de pruebas del kit Personal OS Template (100% stdlib)."""

from __future__ import annotations

import datetime as dt
import os
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from scripts import heartbeat_ping, run_job, status_triage, validate_repo, verify_backup_restore


class StatusTriageTest(unittest.TestCase):
    def test_demo_file_orders_failures_unverified_and_ok(self) -> None:
        data = status_triage.load_status_file(ROOT / "examples" / "demo-estado.json")
        items = status_triage.evaluate_checks(data)
        self.assertEqual([i.state for i in items], ["FALLO", "SIN VERIFICAR", "SIN VERIFICAR", "OK"])
        report = status_triage.format_triage(items)
        self.assertIn("1 fallo(s), 2 sin verificar, 1 ok.", report)

    def test_missing_file_returns_unverified(self) -> None:
        data = status_triage.load_status_file(ROOT / "examples" / "no-existe.json")
        items = status_triage.evaluate_checks(data)
        self.assertEqual(len(items), 1)
        self.assertEqual(items[0].state, "SIN VERIFICAR")


class RunJobTest(unittest.TestCase):
    def test_on_failure_silent_on_ok_and_notifies_on_timeout(self) -> None:
        sent: list[tuple[str, str, str]] = []

        def fake_send(token: str, chat_id: str, text: str):
            sent.append((token, chat_id, text))
            return True, "HTTP 200"

        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            env_file = tmp_path / "alerts.env"
            env_file.write_text("TELEGRAM_BOT_TOKEN=fake-token\nTELEGRAM_CHAT_ID=12345\n", encoding="utf-8")

            rc_ok = run_job.run_job(
                name="demo-ok",
                cmd=[sys.executable, "-c", "print('ok')"],
                notify="on-failure",
                timeout=10,
                log_root=tmp_path / "logs",
                env_file=env_file,
                send_fn=fake_send,
            )
            self.assertEqual(rc_ok, 0)
            self.assertEqual(sent, [])
            self.assertTrue((tmp_path / "logs" / "demo-ok" / "latest.log").exists())

            rc_to = run_job.run_job(
                name="demo-timeout",
                cmd=[sys.executable, "-c", "import time; time.sleep(5)"],
                notify="on-failure",
                timeout=1,
                log_root=tmp_path / "logs",
                env_file=env_file,
                send_fn=fake_send,
            )
            self.assertEqual(rc_to, 124)
            self.assertEqual(len(sent), 1)
            self.assertIn("TIMEOUT", sent[0][2])
            self.assertNotIn("fake-token", sent[0][2])


class VerifyBackupRestoreTest(unittest.TestCase):
    def test_self_test_verifies_all_checks(self) -> None:
        results = verify_backup_restore.run_self_test()
        self.assertEqual(len(results), 3)
        self.assertTrue(all(r.state == "OK" for r in results))

    def test_detects_corrupt_sqlite_and_stale_inventory(self) -> None:
        now = dt.datetime(2026, 12, 27, 18, 0, tzinfo=dt.timezone.utc)
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp)
            bad_db = p / "bad.db"
            bad_db.write_bytes(b"corrupt")
            self.assertEqual(verify_backup_restore.verify_sqlite("sqlite:bad", bad_db).state, "FALLO")

            stale = p / "old.json"
            stale.write_text('{"generated_at": "2026-12-10T00:00:00Z"}', encoding="utf-8")
            self.assertEqual(
                verify_backup_restore.verify_inventory(stale, now_utc=now, max_age_hours=48).state,
                "SIN VERIFICAR",
            )


class HeartbeatTest(unittest.TestCase):
    def test_missing_and_invalid_url_return_2(self) -> None:
        old_env = os.environ.get("HEARTBEAT_URL")
        old_file = os.environ.get("HEARTBEAT_URL_FILE")
        try:
            os.environ.pop("HEARTBEAT_URL", None)
            os.environ["HEARTBEAT_URL_FILE"] = "/tmp/nonexistent-personal-os-hb.url"
            self.assertEqual(heartbeat_ping.main(["--check-config"]), 2)
            os.environ["HEARTBEAT_URL"] = "ftp://invalid.example"
            self.assertEqual(heartbeat_ping.main([]), 2)
        finally:
            if old_env is None:
                os.environ.pop("HEARTBEAT_URL", None)
            else:
                os.environ["HEARTBEAT_URL"] = old_env
            if old_file is None:
                os.environ.pop("HEARTBEAT_URL_FILE", None)
            else:
                os.environ["HEARTBEAT_URL_FILE"] = old_file


class RepoValidationTest(unittest.TestCase):
    def test_repo_links_and_secrets_pass(self) -> None:
        self.assertEqual(validate_repo.validate_markdown_links(ROOT), [])
        self.assertEqual(validate_repo.validate_no_secrets(ROOT), [])


if __name__ == "__main__":
    unittest.main()
