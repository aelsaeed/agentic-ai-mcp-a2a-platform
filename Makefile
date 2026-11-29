UV ?= uv
.PHONY: sync up demo test lint typecheck evaluate benchmark compose observe down

sync:
	$(UV) sync --locked

up:
	$(UV) run --locked flagship up

demo:
	$(UV) run --locked flagship demo

test:
	$(UV) run --locked pytest

lint:
	$(UV) run --locked ruff check
	$(UV) run --locked ruff format --check

typecheck:
	$(UV) run --locked mypy

evaluate:
	$(UV) run --locked flagship evaluate

benchmark:
	$(UV) run --locked flagship benchmark

compose:
	docker compose up -d --build --wait

observe:
	docker compose -f docker-compose.yml -f infrastructure/observability.compose.yml up -d --build --wait

down:
	docker compose -f docker-compose.yml -f infrastructure/observability.compose.yml down
