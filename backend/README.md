# Backend

FastAPI API on AWS Lambda with Mangum, DynamoDB for data and SES for email delivery.

## Local development

```bash
docker compose up -d --build
docker compose exec backend uv run python -m app.cli import-content \
  --fixtures /content/fixtures --media /content/fixtures/flags
```

The API runs on `http://localhost:3141`, DynamoDB local on `8010`, MinIO on `9010` (console on
`9011`) and Mailpit on `8025`.

## Tests and quality

```bash
make test
make lint
make typecheck
```

Everything runs inside the container and uses `unittest`, never `pytest`.

## Lambda packaging

```bash
./scripts/build_lambda.sh
```

It produces `dist/api.zip` with the application and its dependencies, valid for both functions
(API with the `app.main.handler` handler and scheduled tasks with `app.worker.handler.handler`).

## Content import

```bash
python -m app.cli import-content --fixtures ../content/fixtures --media ../content/fixtures/flags
```

It reads the JSON files from `content/fixtures`, uploads the flags to the media bucket and publishes
a new content version so every cache is invalidated.

## Panel superuser

```bash
python -m app.cli create-superuser --email admin@ideologicalatlas.com --password CHANGE-ME
```

Without arguments it uses `SUPERUSER_EMAIL`, `SUPERUSER_USERNAME` and `SUPERUSER_PASSWORD`.
