PYTHON ?= python3
UV ?= uv
CHECK_PYTHON_VERSION ?= 3.12
CHECK_PYTHON := $(UV) run --no-project --python $(CHECK_PYTHON_VERSION) --with-requirements requirements-dev.txt python
COACH := skills/algorithm-coach/scripts/coach.py

.PHONY: help install check-env test smoke validate site-check check

help:
	@$(PYTHON) $(COACH) --help

install:
	@$(PYTHON) scripts/install.py

check-env:
	@command -v "$(UV)" >/dev/null 2>&1 || { echo "ERROR: uv is required; install it from https://docs.astral.sh/uv/" >&2; exit 2; }

test: check-env
	@$(CHECK_PYTHON) -m pytest -q

smoke: check-env
	@$(CHECK_PYTHON) scripts/smoke.py

validate: check-env
	@$(CHECK_PYTHON) scripts/validate_repo.py

site-check: check-env
	@$(CHECK_PYTHON) scripts/validate_site.py

check: validate site-check test smoke
