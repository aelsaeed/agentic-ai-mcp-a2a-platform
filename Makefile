UV ?= uv
COMPOSE = docker compose --env-file .flagship/identity/compose.env
STACK = -f docker-compose.yml -f infrastructure/observability.compose.yml
.PHONY: sync up demo test lint typecheck evaluate benchmark keys compose observe down

sync:
	$(UV) sync --locked

up:
	$(UV) run --locked harbor up --demo

demo:
	$(UV) run --locked harbor demo --demo

test:
	$(UV) run --locked pytest

lint:
	$(UV) run --locked ruff check
	$(UV) run --locked ruff format --check

typecheck:
	$(UV) run --locked mypy

evaluate:
	$(UV) run --locked harbor evaluate

benchmark:
	$(UV) run --locked harbor benchmark

keys:
	$(UV) run --locked harbor keys

compose:
	$(COMPOSE) up -d --build --wait

observe:
	$(COMPOSE) $(STACK) up -d --build --wait

down:
	$(COMPOSE) $(STACK) down
