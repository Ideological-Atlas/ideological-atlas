# Ideological Atlas

Serverless monorepo for Ideological Atlas: ideology catalog, affinity test and content management.

## Architecture

| Component | Technology |
| --- | --- |
| `backend/` | FastAPI + Mangum on AWS Lambda, DynamoDB for data, SES for email |
| `frontend/` | Next.js 16 with OpenNext on Lambda + CloudFront |
| `content/` | Content fixtures and flag images (seed data) |
| `infra/cdk/` | AWS infrastructure in CDK (Python), deployed to eu-west-3 |
| `infra/tofu/` | ACM certificates, SES identity and Cloudflare DNS with OpenTofu |

The whole system is serverless: there are no permanent servers and no relational database. With low
traffic the cost stays inside the AWS free tiers.

### Data model

A single DynamoDB table named `ideological_atlas` (PK/SK + GSI1) with partitions per item type:

| Prefix | Content |
| --- | --- |
| `COMPLEXITY#`, `SECTION#`, `AXIS#`, `CONDITIONER#`, `IDEOLOGY#`, `TAG#`, `RELIGION#`, `COUNTRY#`, `REGION#`, `CONTENT#RULE` | Catalog, with es/en translations |
| `USER#` | Profile, axis answers and conditioner answers |
| `ANSWER#` | Completed answer snapshots |
| `LOOKUP#` | Email, username, verification token, reset token and answer hash indexes |
| `STATUS#UNVERIFIED` | Index of accounts pending verification |
| `AUDIT#LOG` | Panel change history |

The in-memory content cache is invalidated through the `CONTENT/VERSION` counter, so catalog reads do
not hit DynamoDB on every request.

## Local setup

```bash
cp .env-dist .env
make install
make dev
make seed
```

The backend runs on `http://localhost:3141`, DynamoDB local on `8010`, MinIO on `9010` (console on
`9011`) and Mailpit on `8025`. `make seed` loads the content from `content/fixtures`.

Run the frontend with `pnpm dev` inside `frontend/`, pointing at `NEXT_PUBLIC_API_BASE_URL`.

## Tests and quality

```bash
make test
make lint
make typecheck
```

Every suite uses `unittest`, never `pytest`. The backend suite covers the affinity calculation,
authentication, answers, administration, content import and the scheduled tasks. The infrastructure
suite validates the CloudFormation templates.

## Deployment

Deployment always runs **from the local machine**, with the credentials and tokens from `.env`
(never from GitHub Actions, which only runs checks):

```bash
./backend/scripts/build_lambda.sh
cd frontend && pnpm run build:opennext
make deploy
```

`make deploy` chains three steps: ACM certificate issuance and DNS validation with OpenTofu,
`cdk deploy` of the whole AWS infrastructure, and publication of the final DNS records in Cloudflare
pointing at CloudFront and API Gateway.

### Before the first deployment

1. Register the domain in Cloudflare and create an API token with `Zone:DNS:Edit` and `Zone:Zone:Read`.
2. Fill `.env` with `AWS_ACCOUNT_ID`, `CF_API_TOKEN` and `CF_ZONE_ID`.
3. Run `cdk bootstrap` in the account and region (`eu-west-3`).
4. Request SES production access in the AWS console so email can be sent to unverified recipients.
5. Add the new domain to the authorized origins of the Google OAuth client. No GCP service is needed.

### CI

`.github/workflows/ci.yml` runs lint, type checks, tests with coverage, dependency audit, `gitleaks`
and `codespell`. It contains no deployment step.

## E2E

The end-to-end suites live in `e2e/` and are always run by the developer:

```bash
make e2e-api   # full HTTP journey against the real backend, including emails read from Mailpit
make e2e-ui    # browser journeys with Playwright against the real frontend
```

Before running them, start the local environment (`make dev`), load the content (`make seed`), create
the superuser (`make superuser`) and start the frontend with `pnpm dev`. See `e2e/README.md` for
details.

The API contract is also guarded by the unit tests: `backend/tests/test_api_contract.py` checks that
every call made by the generated frontend client has a matching backend route and that the OpenAPI
schema has no duplicate `operationId` values.
