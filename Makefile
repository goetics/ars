.PHONY: check sync-models validate

SHELL := bash

check:
	bash -n install.sh
	uv lock --check
	uv run --no-sync ruff check
	uv run --no-sync ruff format --check
	uv run --no-sync mypy --strict src
	uv run --no-sync pytest -rs
	uv run --no-sync ars validate

sync-models:
	uv run ars sync-models

validate:
	uv run ars validate
