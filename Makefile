.PHONY: install lint typecheck test dev migrate seed eval

UV ?= uv
BACKEND_DIR := backend

install:
	cd $(BACKEND_DIR) && $(UV) sync

lint:
	cd $(BACKEND_DIR) && $(UV) run ruff check src tests
	cd $(BACKEND_DIR) && $(UV) run ruff format --check src tests
	cd $(BACKEND_DIR) && $(UV) run mypy src

typecheck:
	cd $(BACKEND_DIR) && $(UV) run mypy src

test:
	cd $(BACKEND_DIR) && $(UV) run pytest

format:
	cd $(BACKEND_DIR) && $(UV) run ruff format src tests
	cd $(BACKEND_DIR) && $(UV) run ruff check --fix src tests
