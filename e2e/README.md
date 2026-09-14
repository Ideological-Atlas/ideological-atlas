# End-to-end

End-to-end suites for Ideological Atlas. **The developer always runs them**, never the agent: when
they fail, the failures are reported so they can be diagnosed and fixed.

There are two complementary levels:

| Suite | Runner | Coverage |
| --- | --- | --- |
| `e2e/api` | `unittest` + httpx | Full HTTP contract against a real backend, including real emails read from Mailpit |
| `e2e/ui` | Playwright | Complete user journeys in a browser against the real frontend |

## Prepare the environment

```bash
cp .env-dist .env
make install
make dev          # local DynamoDB, MinIO, Mailpit and the API on :3141
make seed         # real content from content/fixtures
make superuser    # panel superuser built from SUPERUSER_* in .env
```

Then start the frontend in another terminal:

```bash
cd frontend && pnpm dev
```

## API suite

```bash
make e2e-api
```

Environment variables: `E2E_API_BASE_URL` (defaults to `http://localhost:3141`),
`E2E_MAILPIT_URL` (defaults to `http://localhost:8025`). `make e2e-api` forwards
`SUPERUSER_EMAIL` and `SUPERUSER_PASSWORD` from `.env` as the admin credentials.

## UI suite

```bash
cd e2e/ui
pnpm install
pnpm exec playwright install --with-deps chromium chromium-headless-shell
pnpm test
```

Environment variables: `E2E_BASE_URL` (defaults to `http://localhost:3000`),
`E2E_API_BASE_URL`, `E2E_MAILPIT_URL`, `E2E_ADMIN_EMAIL`, `E2E_ADMIN_PASSWORD`.
`make e2e-ui` forwards `SUPERUSER_EMAIL` and `SUPERUSER_PASSWORD` from `.env`.
Set `E2E_BROWSER_CHANNEL=chrome` to drive an installed Google Chrome instead of the bundled
Chromium build.

The UI suite drives the backend against the same local database; every test prepares the state it
needs, so it can be run repeatedly against the development environment.
