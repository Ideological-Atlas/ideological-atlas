# Performance changes and validation

Implemented on 14 September 2026. No production deployment was performed.

## Measured results

Five local runs against identical catalogue data, with 150 ms of simulated latency per HTTP request.
The baseline API ran in a separate process using the previous committed implementations of the
application entrypoint, content cache, content repository and affinity calculator. Other code and
fixtures were shared with the current workspace. The new API ran in the existing local container.
Both read the same local DynamoDB table. The first affinity run includes loading target definitions.

| Journey | Previous median | New median | Requests | Response bytes, previous → new |
| --- | ---: | ---: | ---: | ---: |
| Complete atlas structure | 546 ms | 166 ms (70% faster) | 40 → 1 | 324,457 → 89,322 |
| Affinities for 76 ideologies | 1,961 ms | 340 ms (83% faster) | 76 → 4 | 6,720,245 → 4,942 |

Response sizes use HTTP `Content-Length`, so they include the benefit of newly enabled gzip
compression. Request bodies and HTTP headers are not included. Process CPU time for the median
samples fell from 90 to 10 ms for structure and from 1,890 to 40 ms for affinities, measured through
Linux `/proc` at a 10 ms resolution. These are local CPU measurements, not Lambda billed duration.
Raw samples and the benchmark configuration are in [performance-results.json](performance-results.json).

The original production audit observed 43 structure requests and 13–15.2 seconds for their completion.
Production contained different visible levels from the current local fixtures. Those observations
must not be compared directly with local timings or presented as post-deployment results.

The shared header logo now transfers 6,767 bytes instead of 897,402 bytes; the favicon is 2,220 bytes.
A local mobile viewport check (390 × 844, scale 2) showed content at 176 ms, no horizontal overflow,
and no Google Sign-In script request on the home page. This is a smoke check, not a mobile field metric.

## Catalogue snapshot and discovery cards

Implemented on 22 December 2026 and not deployed. Local runs of the calculation alone, without network,
over the real fixtures (723 published entities, 726 profiles) and 289 answers:

| Step | Previous | New |
| --- | ---: | ---: |
| Complete discovery | 5,374 ms | 286 ms |
| Discovery of one small level | 2,145 ms | 23 ms |
| Discovery response | 4,206 KB (812 KB gzip) | 786 KB (130 KB gzip) |
| Preparing the catalogue in a new instance | not measured (2,760 ms with the new code when the snapshot is missing) | 345 ms from the snapshot |

The 20 rankings compared (two sets of answers, two languages, every level) are identical to the
previous ones. The snapshot is two objects of 1.1 MB and 0.9 MB in a private bucket, each marked with
the version it was built from. The network time of DynamoDB and S3 is not included.

## Faster comparisons and cold starts

Measured on 25 December 2026 over the production catalogue (750 published profiles), as processor time
of one local core, with every question answered:

| Step | Previous | New |
| --- | ---: | ---: |
| Complete discovery request | 217 ms | 64 ms |
| Ranking of the most detailed level | 191 ms | 34 ms |
| Importing the API in a new instance | 2,870 ms | 900 ms |

- 48 rankings (twelve sets of answers, both languages, every level) are byte for byte identical to the
  previous ones. The affinity of two whole numbers can only take 401 values, so a ranking looks them up.
- The Lambda package includes its bytecode. Without it, every cold start compiled all the code again.
- A comparison does not read the profiles from DynamoDB. After a publication the worker prepares the new
  index (`make deploy-catalogue`) and visitors keep the previous one meanwhile, instead of reading more
  than 200 MB each. If nobody prepares it in 15 minutes, the instance that needs it does.

## Behaviour and API contracts

- `GET /api/structure/bootstrap/` returns the localized catalogue structure and its version in one
  response. Anonymous users receive visible levels; superusers keep their existing visibility.
- `GET /api/answers/me/` returns both answer collections for the verified current user. Responses are
  private and are not retained in the shared read cache.
- `POST /api/ideologies/affinities/` accepts 1–25 ideology IDs and either inline answers, a saved
  source UUID, or the verified current user's answers. Inline answers and a saved UUID are mutually
  exclusive. It returns relevant, total and per-level scores, a content version, and unavailable IDs.
  The frontend schedules at most two batches concurrently. Detailed comparisons use existing APIs.
- Anonymous list calculations no longer create snapshots. Sharing continues to use the existing
  snapshot flow. Scores retain the existing calculation, rounding, margins and indifference rules.
- Failed calculations are displayed as unavailable. Discovery only announces a winner after every
  ideology has a successful result. A failed structure load exposes a retry action.
- Catalogue reads are retained in frontend memory for 30 seconds and deduplicated. Their keys include
  language and account/permission scope. Account transitions clear the cache. Version checks in each
  backend instance have a separate 30-second limit, bounding staleness at the next read to one minute
  during normal operation. Slow reads do not restart the freshness window. There is no polling job.
- Prepared ideology data is retained under its content version, with at most 128 entries per backend
  instance. Administrative writes invalidate the local content cache immediately; other instances
  detect the change at their next version check. Personal answers never enter this cache.
- Search and catalogue filters run locally over the loaded list. Filter options are fetched only when
  opened. Detail links include the locale and prefetch on hover/focus instead of prefetching every card.

The additional generated client lives in `frontend/src/lib/performance-client`, sharing the existing
request and authentication infrastructure. Regenerate it with `pnpm regenerateClient:performance`
inside `frontend/`, after starting the updated backend. This preserves the existing legacy client.

## Rendering, infrastructure and cost

Public informational pages are prerendered in Spanish and English. Their titles and navigation are
visible without JavaScript. The global API provider no longer hides the application during hydration.
Google OAuth is scoped to authentication routes. Public HTML does not carry a locale/session cookie.

CloudFront caching is enabled only for exact localized home, about, features, contribute and legal
paths. TTL is at most 60 seconds, minimum/default TTL are zero, and RSC variants plus query strings
are part of the key. Account, API and other dynamic paths retain their previous uncached behaviour.
Only GET/HEAD responses are cacheable; Server Actions still receive cookies. Image cache keys include
source URL, width, quality and the accepted format. The frontend function depends on the API function
so its new calls are available before its code update.

Lambda memory allocations, schedules, distributions, databases and service tiers are unchanged. The
new resources are cache policies, not additional running services. No provisioned concurrency or
warming schedule was added. Existing build tooling still emits an unused warmer bundle.

A regression test proves that a warm inline affinity batch performs **zero DynamoDB reads or writes**.
Fewer invocations, less serialization, lower measured CPU and fewer transferred bytes support the
cost constraint. Actual AWS billed GB-seconds and the monthly bill have not been measured: production
has not been deployed. Compare those existing metrics at equal traffic after release; no paid
monitoring service is needed.

## Checks and reproduction

Passed:

- 159 backend tests; 91% total coverage; Ruff and mypy.
- 21 frontend tests, ESLint and TypeScript checks.
- 24 browser tests against `next start`, including admin, login, saved answers, both languages,
  public HTML without JavaScript, batching, reuse across navigation, and failed-load retries.
- CDK template tests; OpenTofu formatting and validation.
- Next.js production build, OpenNext AWS bundle and backend Lambda ZIP.

Run the local HTTP benchmark from `e2e/ui`:

```sh
BENCHMARK_LEGACY_API_BASE_URL=http://localhost:3142 node benchmark-performance.mjs
```

Start the baseline API separately on port 3142 against the same local DynamoDB table. Without that
variable, both journeys use the current backend, so the old endpoints also benefit from the new
backend caching and compression. The script refuses non-local API hosts and creates one local answer
snapshot before measurement. Optional `BENCHMARK_API_PID` and `BENCHMARK_LEGACY_API_PID` record Linux
process CPU time; `BENCHMARK_RUNS` and `BENCHMARK_LATENCY_MS` control sampling.

The usual local `make build-frontend` and `make build-backend` commands produce deployment artifacts.
No database migration or content reimport is required for these changes. Existing endpoints remain
available for older clients. Release through the existing deployment process when authorised, then
verify CloudFront hits/headers, image variants, private-page isolation and equal-traffic AWS metrics.
Existing unrelated workspace changes were preserved and should be reviewed independently before a
release; this work was neither committed nor deployed.
