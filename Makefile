.PHONY: check sync-models validate

SHELL := bash

check:
	uv lock --check
	uv run --no-sync ruff check
	uv run --no-sync ruff format --check
	uv run --no-sync mypy --strict src
	uv run --no-sync pytest -rs
	uv run --no-sync goetics validate

sync-models:
	uv run goetics sync-models

validate:
	uv run goetics validate
