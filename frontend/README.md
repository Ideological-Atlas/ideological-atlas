# Frontend

Ideological Atlas frontend: Next.js 16 (App Router) with `next-intl`, Tailwind 4 and serverless deployment through
OpenNext on AWS Lambda + CloudFront.

## Development

```bash
pnpm install
pnpm dev
```

The admin panel lives at `/[locale]/admin` and is only available to users with `is_superuser`. It manages complexities,
sections, axes, conditioners (with their rules), ideologies, definitions, tags, religions and geography, and shows the
change history.

## Quality

```bash
pnpm run lint
pnpm run typecheck
pnpm exec prettier --check .
```

## Deployment

The production build is launched by the developer from the local machine and consumed by CDK:

```bash
pnpm run build:opennext
```

The output lands in `.open-next/`, and `infra/cdk` packages it into Lambda and CloudFront.

## API client

The TypeScript client is generated from the backend OpenAPI schema:

```bash
pnpm run regenerateClient:local
```

It requires the backend to be running on `http://localhost:3141`.
