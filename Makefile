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
	TF_VAR_aws_region=$(AWS_REGION) \
	TF_VAR_cf_api_token=$(CF_API_TOKEN) \
	TF_VAR_cf_zone_id=$(CF_ZONE_ID) \
	TF_VAR_domain_name=$(DOMAIN) \
	TF_VAR_frontend_host=$(FRONTEND_HOST) \
	TF_VAR_www_host=$(WWW_HOST) \
	TF_VAR_api_host=$(API_HOST) \
	TF_VAR_media_host=$(MEDIA_HOST) \
	TF_VAR_mail_from_domain=$(or $(MAIL_FROM_DOMAIN),mail.$(DOMAIN)) \
	TF_VAR_stack_name=$(STACK_NAME) \
	TF_VAR_cloudflare_proxied=$(or $(CLOUDFLARE_PROXIED),false) \
	TF_VAR_google_site_verification=$(GOOGLE_SITE_VERIFICATION) \
	TF_VAR_jwt_secret=$(JWT_SECRET) \
	TF_VAR_google_client_id=$(GOOGLE_CLIENT_ID) \
	TF_VAR_ses_from_email=$(SES_FROM_EMAIL) \
	TF_VAR_ses_from_name="$(SES_FROM_NAME)" \
	TF_VAR_base_site_url=$(BASE_SITE_URL) \
	TF_VAR_media_base_url=$(MEDIA_BASE_URL)
TOFU := $(TOFU_VARS) tofu -chdir=$(TOFU_DIR)
BACKEND_ENV_FILE := $(if $(wildcard .env),--env-file $(CURDIR)/.env,)
BACKEND_COMPOSE := docker compose $(BACKEND_ENV_FILE) -f $(BACKEND_DIR)/compose.yml
NODE_VERSION := $(shell tr -d 'v \n' < $(FRONTEND_DIR)/.nvmrc 2>/dev/null)
NODE_BIN_DIR := $(HOME)/.nvm/versions/node/v$(NODE_VERSION)/bin
CDK_ACCOUNT := $(if $(filter CHANGE-ME,$(AWS_ACCOUNT_ID)),,$(AWS_ACCOUNT_ID))
STACK_OUTPUT = $$(python3 -c "import json;print(json.load(open('$(CDK_DIR)/cdk-outputs.json'))['$(STACK_NAME)-app'].get('$(1)', ''))")
PRODUCTION_CLI = TABLE_NAME=$(TABLE_NAME) MEDIA_BUCKET=$$media CATALOGUE_BUCKET=$$catalogue \
	MEDIA_BASE_URL=$(MEDIA_BASE_URL) JWT_SECRET=$(JWT_SECRET) SES_USE_LOCAL_SMTP=false \
	uv run python -m app.cli

.DEFAULT_GOAL := help

help:
	@awk 'BEGIN {FS = ":.*## "} /^[a-zA-Z_-]+:.*## / {printf "\033[36m%-22s\033[0m %s\n", $$1, $$2}' $(MAKEFILE_LIST)

.PHONY: help install dev frontend down seed seed-production export-production index-users superuser credentials test lint typecheck format ci build build-backend build-frontend bootstrap infra-check synth deploy deploy-check deploy-certs deploy-aws deploy-dns deploy-catalogue diff destroy logs e2e e2e-api e2e-ui

install: ## Install backend, frontend and infrastructure dependencies
	@cd $(BACKEND_DIR) && uv sync
	@cd $(FRONTEND_DIR) && pnpm install
	@cd $(CDK_DIR) && uv sync

dev: ## Start local DynamoDB, MinIO and Mailpit, then the backend
	@$(BACKEND_COMPOSE) up -d
	@echo "DynamoDB local on http://localhost:$(LOCAL_DYNAMODB_PORT), MinIO console on http://localhost:$(LOCAL_MINIO_CONSOLE_PORT), Mailpit on http://localhost:$(LOCAL_MAILPIT_UI_PORT)"

frontend: ## Start the Next.js development server on http://localhost:$(FRONTEND_PORT)
	@cd $(FRONTEND_DIR) && pnpm dev

down: ## Stop the local services
	@cd $(BACKEND_DIR) && docker compose down

seed: ## Load content/fixtures into the local DynamoDB
	@$(BACKEND_COMPOSE) run --rm backend uv run python -m app.cli import-content \
		--fixtures /content/fixtures --media /content/fixtures/flags

superuser: ## Create the panel superuser from the .env values
	@$(BACKEND_COMPOSE) run --rm backend uv run python -m app.cli create-superuser

credentials: ## Show the local panel superuser credentials from .env
	@echo "Panel:      http://localhost:$(FRONTEND_PORT)/es/admin"
	@echo "Usuario:    $(SUPERUSER_EMAIL)"
	@echo "Contraseña: $(SUPERUSER_PASSWORD)"

seed-production: ## Import the fixtures and create the superuser in the deployed stack
	@media=$(call STACK_OUTPUT,MediaBucketName); catalogue=$(call STACK_OUTPUT,CatalogueBucketName); \
	cd $(BACKEND_DIR) && \
	$(PRODUCTION_CLI) import-content --fixtures ../content/fixtures --media ../content/fixtures/flags && \
	$(PRODUCTION_CLI) create-superuser

export-production: ## Bring the connected catalogue edited in the panel back to content/fixtures
	@media=$(call STACK_OUTPUT,MediaBucketName); catalogue=; \
	cd $(BACKEND_DIR) && \
	$(PRODUCTION_CLI) export-content --output ../content/fixtures/13_connected_catalogue.json

index-users: ## Add to the panel listing the accounts created before it existed (once)
	@media=$(call STACK_OUTPUT,MediaBucketName); catalogue=; \
	cd $(BACKEND_DIR) && $(PRODUCTION_CLI) index-users

test: ## Run the backend, frontend and infrastructure test suites
	@$(BACKEND_COMPOSE) run --rm backend sh -c "uv run coverage run -m unittest discover -s tests -t . && uv run coverage report"
	@cd $(FRONTEND_DIR) && pnpm run test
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

ci: lint typecheck test ## Run every check before sending a change

build: build-backend build-frontend ## Build every artifact consumed by CDK

build-backend: ## Package the API artifact (backend/dist/api.zip)
	@$(BACKEND_DIR)/scripts/build_lambda.sh

build-frontend: ## Build the OpenNext bundle with the production environment
	@if [ -x "$(NODE_BIN_DIR)/node" ]; then export PATH="$(NODE_BIN_DIR):$$PATH"; fi; \
	cd $(FRONTEND_DIR) && \
	if [ "$$(npm --version | cut -d. -f1)" -ge 12 ]; then \
		echo "npm $$(npm --version) cannot install the sharp bundle used by OpenNext."; \
		echo "Install Node v$(NODE_VERSION) (see $(FRONTEND_DIR)/.nvmrc) and run make again."; \
		exit 1; \
	fi; \
	NEXT_PUBLIC_API_BASE_URL="https://$(API_HOST)" \
	NEXT_PUBLIC_API_VERSION="$(NEXT_PUBLIC_API_VERSION)" \
	NEXT_PUBLIC_GOOGLE_CLIENT_ID="$(GOOGLE_CLIENT_ID)" \
	NEXT_PUBLIC_MEDIA_BASE_URL="https://$(MEDIA_HOST)" \
	NEXT_PUBLIC_MEDIA_HOST="$(MEDIA_HOST)" \
	NEXT_PUBLIC_HERO_IMAGE_URL="$(NEXT_PUBLIC_HERO_IMAGE_URL)" \
	NEXT_PUBLIC_GITHUB_URL="$(NEXT_PUBLIC_GITHUB_URL)" \
	pnpm build:opennext

bootstrap: ## Bootstrap CDK in the configured account and region
	@account="$(CDK_ACCOUNT)"; \
	if [ -z "$$account" ]; then account=$$(aws sts get-caller-identity --query Account --output text); fi; \
	echo "Bootstrapping account $$account in $(AWS_REGION)"; \
	$(CDK) bootstrap aws://$$account/$(AWS_REGION)

infra-check: ## Run the CDK tests and the OpenTofu checks
	@cd $(CDK_DIR) && uv run python -m unittest discover -s tests -t .
	@$(TOFU) init -input=false -backend=false
	@$(TOFU) fmt -check -recursive
	@$(TOFU) validate

synth: ## Synthesize the CloudFormation templates (requires make build)
	@$(CDK) synth

deploy: deploy-check build deploy-certs deploy-aws deploy-dns deploy-catalogue ## Full deployment from the local machine

deploy-check: ## Refuse to deploy a copy that lacks commits of origin/main (SKIP_DEPLOY_CHECK=1 to skip)
	@if [ -n "$(SKIP_DEPLOY_CHECK)" ]; then exit 0; fi; \
	if ! git fetch --quiet origin main; then \
		echo "origin/main could not be read, so this copy may be outdated. Nothing was deployed."; \
		exit 1; \
	fi; \
	missing=$$(git rev-list --count HEAD..FETCH_HEAD); \
	if [ "$$missing" -gt 0 ]; then \
		echo "This copy lacks $$missing commits of origin/main and would undo them in production."; \
		echo "Run 'git pull' and deploy again."; \
		exit 1; \
	fi

deploy-certs: ## Issue the ACM certificates and publish the SSM parameters before CDK
	@$(TOFU) init -input=false
	@$(TOFU) apply -input=false -auto-approve \
		-target=aws_acm_certificate.frontend \
		-target=aws_acm_certificate.media \
		-target=aws_acm_certificate.api \
		-target=aws_acm_certificate_validation.frontend \
		-target=aws_acm_certificate_validation.media \
		-target=aws_acm_certificate_validation.api \
		-target=aws_sesv2_email_identity.main \
		-target=aws_sesv2_email_identity_mail_from_attributes.main \
		-target=aws_ssm_parameter.cert_frontend_arn \
		-target=aws_ssm_parameter.cert_media_arn \
		-target=aws_ssm_parameter.cert_api_arn \
		-target=aws_ssm_parameter.jwt_secret \
		-target=aws_ssm_parameter.google_client_id \
		-target=aws_ssm_parameter.ses_from_email \
		-target=aws_ssm_parameter.ses_from_name \
		-target=aws_ssm_parameter.base_site_url \
		-target=aws_ssm_parameter.media_base_url

deploy-aws: ## Deploy the AWS infrastructure with CDK
	@$(CDK) deploy --all --require-approval never --outputs-file cdk-outputs.json

deploy-catalogue: ## Prepare the private catalogue snapshot so that no visitor waits for it
	@output=$$(mktemp); \
	failure=$$(aws lambda invoke --region $(AWS_REGION) --function-name $(STACK_NAME)-worker \
		--cli-read-timeout 310 --cli-binary-format raw-in-base64-out \
		--payload '{"action":"build_catalogue"}' --query FunctionError --output text $$output) || exit 1; \
	if [ "$$failure" != "None" ]; then cat $$output; echo; exit 1; fi; \
	echo "Catalogue snapshot ready"

deploy-dns: ## Publish the final DNS records in Cloudflare
	@$(TOFU) apply -input=false -auto-approve

diff: ## Show infrastructure and DNS differences
	@$(CDK) diff --all
	@$(TOFU) plan -input=false

logs: ## Tail the API logs in CloudWatch
	@aws logs tail /aws/lambda/$(STACK_NAME)-api --follow --since 1h

e2e-api: ## API E2E suite against the local backend (run by the developer)
	@cd $(BACKEND_DIR) && E2E_ADMIN_EMAIL="$(SUPERUSER_EMAIL)" E2E_ADMIN_PASSWORD="$(SUPERUSER_PASSWORD)" \
		uv run python ../e2e/api/test_e2e_api.py

e2e-ui: ## Browser E2E suite with Playwright (run by the developer)
	@cd e2e/ui && pnpm install --silent && E2E_ADMIN_EMAIL="$(SUPERUSER_EMAIL)" E2E_ADMIN_PASSWORD="$(SUPERUSER_PASSWORD)" \
		pnpm test

e2e: e2e-api e2e-ui ## Run every E2E suite

destroy: ## Destroy the AWS infrastructure and the managed records
	@$(CDK) destroy --all --force
	@$(TOFU) destroy -input=false -auto-approve
