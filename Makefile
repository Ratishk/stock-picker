PYTHON ?= python3
PIP ?= $(PYTHON) -m pip

.PHONY: install test api web

install:
	$(PIP) install -e .[dev]

test:
	pytest

api:
	earnings-tone-api

web:
	cd apps/web && npm run dev

