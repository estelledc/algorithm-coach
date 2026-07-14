PYTHON ?= python3
COACH := skills/algorithm-coach/scripts/coach.py

.PHONY: help install test smoke validate site-check check

help:
	@$(PYTHON) $(COACH) --help

install:
	@$(PYTHON) scripts/install.py

test:
	@$(PYTHON) -m pytest -q

smoke:
	@$(PYTHON) scripts/smoke.py

validate:
	@$(PYTHON) scripts/validate_repo.py

site-check:
	@$(PYTHON) scripts/validate_site.py

check: validate site-check test smoke
