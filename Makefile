.PHONY: install lint typecheck test dev migrate seed eval eval-smoke

UV ?= uv
BACKEND_DIR := backend

install:
	cd $(BACKEND_DIR) && $(UV) sync

lint:
	cd $(BACKEND_DIR) && $(UV) run ruff check src tests alembic ../eval
	cd $(BACKEND_DIR) && $(UV) run ruff format --check src tests alembic ../eval
	cd $(BACKEND_DIR) && $(UV) run mypy src ../eval

typecheck:
	cd $(BACKEND_DIR) && $(UV) run mypy src ../eval

test:
	cd $(BACKEND_DIR) && $(UV) run pytest

eval-smoke:
	cd $(BACKEND_DIR) && $(UV) run pytest tests/test_eval_harness.py -v

format:
	cd $(BACKEND_DIR) && $(UV) run ruff format src tests
	cd $(BACKEND_DIR) && $(UV) run ruff check --fix src tests
