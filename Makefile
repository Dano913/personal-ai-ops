.PHONY: demo test check lint-skills package-skill

demo:
	@python3 scripts/status_triage.py examples/demo-estado.json
	@python3 scripts/verify_backup_restore.py --self-test

test:
	@python3 -B -m unittest discover -s tests -v

lint-skills:
	@python3 scripts/lint_skill.py

package-skill:
	@test -n "$(SKILL)" || (echo "Uso: make package-skill SKILL=<nombre>" >&2; exit 2)
	@python3 scripts/package_skill.py "$(SKILL)"

check:
	@python3 scripts/validate_repo.py
	@python3 scripts/lint_skill.py
	@$(MAKE) test
