ifneq ("$(wildcard .env)","")
	include .env
	export
endif

SHELL := /bin/bash
BACKEND_DIR := backend
FRONTEND_DIR := frontend
CDK_DIR := infra/cdk
TOFU_DIR := infra/tofu
CDK := cd $(CDK_DIR) && npx --yes aws-cdk@2
TOFU_VARS := TF_VAR_aws_account_id=$(AWS_ACCOUNT_ID) \
	TF_VAR_cf_api_token=$(CF_API_TOKEN) \
	TF_VAR_cf_zone_id=$(CF_ZONE_ID) \
	TF_VAR_jwt_secret=$(JWT_SECRET) \
	TF_VAR_google_client_id=$(GOOGLE_CLIENT_ID) \
	TF_VAR_ses_from_email=$(SES_FROM_EMAIL) \
	TF_VAR_ses_from_name="$(SES_FROM_NAME)" \
	TF_VAR_base_site_url=$(BASE_SITE_URL) \
	TF_VAR_media_base_url=$(MEDIA_BASE_URL)
TOFU := $(TOFU_VARS) tofu -chdir=$(TOFU_DIR)
BACKEND_COMPOSE := docker compose -f $(BACKEND_DIR)/compose.yml

.DEFAULT_GOAL := help

help:
	@awk 'BEGIN {FS = ":.*## "} /^[a-zA-Z_-]+:.*## / {printf "\033[36m%-22s\033[0m %s\n", $$1, $$2}' $(MAKEFILE_LIST)

.PHONY: help install dev down seed superuser test lint typecheck format ci synth deploy deploy-certs deploy-aws deploy-dns diff destroy logs e2e e2e-api e2e-ui

install: ## Install backend, frontend and infrastructure dependencies
	@cd $(BACKEND_DIR) && uv sync --extra dev
	@cd $(FRONTEND_DIR) && pnpm install
	@cd $(CDK_DIR) && uv sync --extra dev

dev: ## Start local DynamoDB, MinIO and Mailpit, then the backend
	@cd $(BACKEND_DIR) && docker compose up -d
	@echo "DynamoDB local on http://localhost:$(LOCAL_DYNAMODB_PORT), MinIO console on http://localhost:$(LOCAL_MINIO_CONSOLE_PORT), Mailpit on http://localhost:$(LOCAL_MAILPIT_UI_PORT)"

down: ## Stop the local services
	@cd $(BACKEND_DIR) && docker compose down

seed: ## Load content/fixtures into the local DynamoDB
	@$(BACKEND_COMPOSE) run --rm backend uv run python -m app.cli import-content \
		--fixtures /content/fixtures --media /content/fixtures/flags

superuser: ## Create the panel superuser from the .env values
	@$(BACKEND_COMPOSE) run --rm backend uv run python -m app.cli create-superuser

test: ## Run the backend and infrastructure test suites
	@$(BACKEND_COMPOSE) run --rm backend uv run coverage run -m unittest discover -s tests -t .
	@$(BACKEND_COMPOSE) run --rm backend uv run coverage report
	@cd $(CDK_DIR) && uv run python -m unittest discover -s tests -t .

lint: ## Lint backend, frontend and infrastructure
	@$(BACKEND_COMPOSE) run --rm backend uv run ruff check .
	@$(BACKEND_COMPOSE) run --rm backend uv run bandit -c pyproject.toml -q -r src
	@cd $(CDK_DIR) && uv run ruff check .
	@cd $(FRONTEND_DIR) && pnpm run lint

typecheck: ## Type check backend and frontend
	@$(BACKEND_COMPOSE) run --rm backend uv run mypy src
	@cd $(FRONTEND_DIR) && pnpm run typecheck

format: ## Format the code
	@cd $(BACKEND_DIR) && uv run ruff format . && uv run ruff check --fix .
	@cd $(CDK_DIR) && uv run ruff format .
	@cd $(FRONTEND_DIR) && pnpm run format

ci: lint typecheck test ## Run the same checks as GitHub Actions

synth: ## Synthesize the CloudFormation templates
	@$(CDK) synth

deploy: deploy-certs deploy-aws deploy-dns ## Full deployment from the local machine

deploy-certs: ## Create the ACM certificates and their Cloudflare validation records
	@$(TOFU) init -input=false
	@$(TOFU) apply -input=false -auto-approve -target=aws_acm_certificate.frontend -target=aws_acm_certificate.media -target=aws_acm_certificate.api

deploy-aws: ## Deploy the AWS infrastructure with CDK
	@$(CDK) deploy --all --require-approval never --outputs-file cdk-outputs.json

deploy-dns: ## Publish the final DNS records in Cloudflare
	@$(TOFU) apply -input=false -auto-approve

diff: ## Show infrastructure and DNS differences
	@$(CDK) diff --all
	@$(TOFU) plan -input=false

logs: ## Tail the API logs in CloudWatch
	@aws logs tail /aws/lambda/$(STACK_NAME)-api --follow --since 1h

e2e-api: ## API E2E suite against the local backend (run by the developer)
	@cd $(BACKEND_DIR) && uv run python ../e2e/api/test_e2e_api.py

e2e-ui: ## Browser E2E suite with Playwright (run by the developer)
	@cd e2e/ui && pnpm install --silent && pnpm test

e2e: e2e-api e2e-ui ## Run every E2E suite

destroy: ## Destroy the AWS infrastructure and the managed records
	@$(CDK) destroy --all --force
	@$(TOFU) destroy -input=false -auto-approve
