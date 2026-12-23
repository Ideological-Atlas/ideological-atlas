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
| `EVENTS` | Anonymous daily counters, without address or identifier |

The in-memory content cache is invalidated through the `CONTENT/VERSION` counter, so catalog reads do
not hit DynamoDB on every request. A new Lambda instance reads the catalogue already prepared from a
private S3 bucket (`CATALOGUE_BUCKET`) and goes back to DynamoDB when the copy is missing or belongs
to another version. That copy includes drafts: it must never live in the media bucket.

## Local setup

The catalogue, connected media and fixture archives use Git LFS. Install Git LFS before cloning,
or run `git lfs pull` in an existing checkout to download the complete files.

```bash
cp .env-dist .env
make install
make dev
make seed
```

The backend runs on `http://localhost:3141`, DynamoDB local on `8010`, MinIO on `9010` (console on
`9011`) and Mailpit on `8025`. `make seed` loads the content from `content/fixtures`.

Run the frontend with `make frontend` (or `pnpm dev` inside `frontend/`), pointing at
`NEXT_PUBLIC_API_BASE_URL`.

`make credentials` prints the panel superuser credentials generated in `.env`
(`SUPERUSER_EMAIL` / `SUPERUSER_PASSWORD`; run `make superuser` after changing them).

### Google Sign-In

The login button uses the Google implicit flow: the browser obtains an OAuth access token and the API
validates it against Google, rejecting tokens that were not issued for our own client. No client
secret is involved.

1. In Google Auth Platform create (or reuse) an OAuth client of type *Web application*.
2. Add `http://localhost:3000` to the *Authorized JavaScript origins* for local development, next to
   the production hosts. If the consent screen is still in *Testing*, add your Google account as a
   test user.
3. Paste the client ID into `GOOGLE_CLIENT_ID` in `.env`. That single value feeds the API, the
   OpenTofu SSM parameter and the frontend: `frontend/root-env.ts` loads the repository `.env` (Next
   only reads env files from its own directory) and exposes it as `NEXT_PUBLIC_GOOGLE_CLIENT_ID`.
4. Recreate the backend (`make dev`) and restart the frontend so both pick up the new value.

The OAuth client cannot be managed with OpenTofu: the Google provider only exposes
`google_iam_oauth_client`, which is meant for Workforce Identity Federation. OpenTofu publishes the
client ID to the API (`/ideological-atlas/prod/google_client_id`) and can publish the Google domain
verification TXT record when `GOOGLE_SITE_VERIFICATION` is set.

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

Deployment runs **from the local machine**, with the credentials and tokens from `.env`:

```bash
make bootstrap   # only the first time, per account and region
make deploy
```

`make deploy` stops when the local copy lacks commits of `origin/main`, which would undo them in
production. It builds both artifacts (the Lambda zip and the OpenNext bundle with the production
`NEXT_PUBLIC_*` values) and then chains four steps: ACM certificate issuance and DNS validation with
OpenTofu, `cdk deploy` of the whole AWS infrastructure, publication of the final DNS records in
Cloudflare pointing at CloudFront and API Gateway, and preparation of the catalogue snapshot.

CloudFront keeps the public pages for up to one hour. Each deployment of a new build empties that
cache; an edit in the panel appears when the hour passes, or at once with
`aws cloudfront create-invalidation --distribution-id <FrontendDistributionId> --paths "/*"`.

The OpenNext bundle is built with the Node version pinned in `frontend/.nvmrc`: newer npm releases
reject the flags used to install `sharp`, so the target fails early with a clear message instead of
deploying a broken image optimizer.

### Before the first deployment

1. Register the domain in Cloudflare and create an API token with `Zone:DNS:Edit` and `Zone:Zone:Read`.
2. Fill `.env` with `AWS_ACCOUNT_ID`, `CF_API_TOKEN`, `CF_ZONE_ID`, `JWT_SECRET`,
   `SUPERUSER_PASSWORD` and `GOOGLE_CLIENT_ID`.
3. Run `make bootstrap` to create the CDK toolkit stack in the account and region (`eu-west-3`).
4. Request SES production access in the AWS console so email can be sent to unverified recipients.
5. Add the production hosts to the authorized JavaScript origins of the Google OAuth client.

`make infra-check` runs the CDK suite and the OpenTofu format and validation checks without touching
AWS.

Commands use the `AWS_PROFILE` from `.env`, so the deployment runs against that profile's account.
`make bootstrap` resolves the account with `aws sts get-caller-identity` when `AWS_ACCOUNT_ID` is
left as `CHANGE-ME`. `JWT_SECRET`, `SUPERUSER_PASSWORD` and `MINIO_ROOT_PASSWORD` only need to be
random strings (for example `openssl rand -hex 32`).

### Production content

The Lambda artifact only contains code, so the catalog and the flag images are imported from the
developer machine once the stack exists:

```bash
make seed-production
```

It uploads `content/fixtures/flags` to the media bucket, imports the fixtures into the DynamoDB table
and creates the panel superuser from `SUPERUSER_*`. While the account stays in the SES sandbox, only
verified recipients receive email (registration and password reset messages included).

`make seed-production` overwrites what was edited in the panel. Run `make export-production` first to
bring the connected catalogue back to `content/fixtures` and review the difference with git.

Accounts created before the panel listed them join the list when they sign in. `make index-users`
adds all of them at once; it only needs to run one time.

### CI

It only starts by hand, from the Actions tab or with `gh workflow run CI --ref <branch>`, because each
run uses up the free plan. `make ci` runs the same checks locally.

`.github/workflows/ci.yml` runs lint, type checks, tests with coverage, dependency audit, `gitleaks`
and `codespell`. It contains no deployment step.

### Deployment from GitHub (optional)

`.github/workflows/deploy.yml` deploys `main` when somebody starts it by hand, without stored AWS
keys. It does nothing until it is configured:

1. In IAM, add the identity provider `https://token.actions.githubusercontent.com` with audience
   `sts.amazonaws.com`.
2. Create a role that trusts that provider only for this repository and environment. Its trust policy
   needs these conditions:

   ```json
   {
     "StringEquals": {
       "token.actions.githubusercontent.com:aud": "sts.amazonaws.com",
       "token.actions.githubusercontent.com:sub": "repo:<owner>/<repository>:environment:production"
     }
   }
   ```

   The role needs `sts:AssumeRole` on `arn:aws:iam::<account>:role/cdk-*` and `lambda:InvokeFunction`
   on the `ideological-atlas-worker` function, nothing else.
3. In GitHub, create the environment `production`, add yourself as a required reviewer and limit it
   to the `main` branch.
4. Add the repository variables `AWS_DEPLOY_ROLE_ARN`, `AWS_ACCOUNT_ID`, `GOOGLE_CLIENT_ID`,
   `NEXT_PUBLIC_HERO_IMAGE_URL` and, last, `DEPLOY_ENABLED` with the value `true`.

Certificates and DNS records stay out of this workflow: OpenTofu keeps its state on the local
machine, so changes in `infra/tofu` still need `make deploy`.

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

## Performance

The atlas uses a single structure request and batched affinity summaries. See
[performance changes and measured results](docs/performance.md) for cache limits, API contracts,
local benchmarks and deployment verification.

## License

The code and the project's own content are released under the [MIT License](LICENSE): anybody can use,
change and share them. Photographs, logos, quotations and documents from third parties are not covered
by it. They keep their own licenses and rights, recorded for the images in
`content/fixtures/media-manifest.json`.
