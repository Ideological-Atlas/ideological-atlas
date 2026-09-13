ifneq ("$(wildcard ../.env)","")
	include ../.env
	export
endif

COMPOSE := docker compose

.DEFAULT_GOAL := help

help:
	@awk 'BEGIN {FS = ":.*## "} /^[a-zA-Z_-]+:.*## / {printf "\033[36m%-18s\033[0m %s\n", $$1, $$2}' $(MAKEFILE_LIST)

.PHONY: help up down logs test lint typecheck format shell seed

up: ## Start local DynamoDB, MinIO, Mailpit and the API
	@$(COMPOSE) up -d --build

down: ## Stop the services
	@$(COMPOSE) down

logs: ## API logs
	@$(COMPOSE) logs -f backend

test: ## Full test suite with coverage
	@$(COMPOSE) run --rm backend uv run coverage run -m unittest discover -s tests -t . && \
		$(COMPOSE) run --rm backend uv run coverage report

lint: ## Ruff and bandit
	@$(COMPOSE) run --rm backend uv run ruff check .
	@$(COMPOSE) run --rm backend uv run bandit -c pyproject.toml -q -r src

typecheck: ## Mypy
	@$(COMPOSE) run --rm backend uv run mypy src

format: ## Format the code
	@$(COMPOSE) run --rm backend uv run ruff format .
	@$(COMPOSE) run --rm backend uv run ruff check --fix .

shell: ## Shell inside the container
	@$(COMPOSE) exec backend bash

seed: ## Import the fixture content
	@$(COMPOSE) run --rm backend uv run python -m app.cli import-content \
		--fixtures /content/fixtures --media /content/fixtures/flags

superuser: ## Create or update the panel superuser
	@$(COMPOSE) run --rm backend uv run python -m app.cli create-superuser
