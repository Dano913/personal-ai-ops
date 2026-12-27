.PHONY: demo test check

demo:
	@python3 scripts/status_triage.py examples/demo-estado.json
	@python3 scripts/verify_backup_restore.py --self-test

test:
	@python3 -B -m unittest discover -s tests -v

check:
	@python3 scripts/validate_repo.py
	@$(MAKE) test
