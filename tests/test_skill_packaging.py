"""Tests unitarios para scripts/lint_skill.py y scripts/package_skill.py."""

from __future__ import annotations

import tempfile
import unittest
import zipfile
from pathlib import Path

from scripts import lint_skill, package_skill


class SkillLintAndPackageTest(unittest.TestCase):
    def _write_valid_skill(self, base: Path, name: str = "demo-skill") -> Path:
        sdir = base / name
        (sdir / "scripts").mkdir(parents=True)
        (sdir / "references").mkdir(parents=True)
        (sdir / "SKILL.md").write_text(
            "---\n"
            f"name: {name}\n"
            "description: >-\n"
            "  Focused workflow for validating and packaging portable agent skills cleanly.\n"
            "---\n\n"
            "# Demo Skill\n\n"
            "See [guide](references/guide.md) and run `scripts/helper.py`.\n",
            encoding="utf-8",
        )
        (sdir / "references" / "guide.md").write_text("# Guide\nDetails.\n", encoding="utf-8")
        (sdir / "scripts" / "helper.py").write_text("print('ok')\n", encoding="utf-8")
        return sdir

    def test_valid_skill_passes_lint_and_packages_with_skill_md_at_zip_root(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            sdir = self._write_valid_skill(tmp_path)
            # Añadir basura que debe ser ignorada en el ZIP
            (sdir / "scripts" / "__pycache__").mkdir()
            (sdir / "scripts" / "__pycache__" / "helper.cpython-314.pyc").write_bytes(b"pyc")
            (sdir / ".DS_Store").write_bytes(b"junk")

            errors, warnings = lint_skill.lint_skill(sdir)
            self.assertEqual(errors, [])
            self.assertEqual(warnings, [])

            out_zip = tmp_path / "dist" / "demo-skill.zip"
            zip_path, archived, size = package_skill.package_skill(sdir, out_zip=out_zip)
            self.assertTrue(zip_path.is_file())
            self.assertGreater(size, 0)
            self.assertIn("SKILL.md", archived)
            self.assertIn("scripts/helper.py", archived)
            self.assertIn("references/guide.md", archived)
            self.assertFalse(any("__pycache__" in n or ".DS_Store" in n for n in archived))

            with zipfile.ZipFile(zip_path, "r") as zf:
                self.assertIn("SKILL.md", zf.namelist())

    def test_lint_rejects_secrets_private_paths_broken_links_and_bad_python(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            sdir = Path(tmp) / "bad-skill"
            (sdir / "scripts").mkdir(parents=True)
            fake_token = "ghp_" + "1234567890" * 3 + "123456"
            (sdir / "SKILL.md").write_text(
                "---\n"
                "name: bad-skill\n"
                "description: Valid description length for testing lint failures.\n"
                "---\n\n"
                "Path /home/alice/secret and [missing](references/nope.md)\n"
                f"Token {fake_token}\n",
                encoding="utf-8",
            )
            (sdir / "scripts" / "broken.py").write_text("def broken(:\n", encoding="utf-8")

            errors, _warnings = lint_skill.lint_skill(sdir)
            joined = "\n".join(errors)
            self.assertIn("secreto", joined)
            self.assertIn("ruta o dominio privado", joined)
            self.assertIn("enlace roto", joined)
            self.assertIn("sintaxis Python", joined)

            with self.assertRaises(ValueError):
                package_skill.package_skill(sdir, out_zip=Path(tmp) / "bad.zip")

    def test_lint_rejects_missing_frontmatter_fields(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            sdir = Path(tmp) / "no-fm"
            sdir.mkdir()
            (sdir / "SKILL.md").write_text("# No frontmatter\n", encoding="utf-8")
            errors, _warnings = lint_skill.lint_skill(sdir)
            self.assertTrue(any("frontmatter" in e for e in errors))


if __name__ == "__main__":
    unittest.main()
