# Manipur Public Awareness Portal

An independent, read-only portal that brings together official public information for Manipur: government schemes, job notices, rural employment spending and development projects. Every fact links to its source.

This portal is not affiliated with the Government of Manipur. Data is compiled from publicly available official sources. Verify with the original source before acting.

**Status:** Milestone 1 (foundations). The database, seed data, ingestion command, API and site shell run. The pages do not show data yet, and every source is switched off until its robots.txt and terms are cleared.

## Run it

```sh
cp .env.example .env
docker compose up --build
```

- Site: http://localhost:3000
- API: http://localhost:8000/api/v1/health and http://localhost:8000/docs

The `migrate` service applies migrations and loads the seed data on every start.

Record one ingestion run from the synthetic test page, without touching the network:

```sh
docker compose exec api python -m ingestion.run --source empSc_notices \
  --fixture tests/fixtures/empSc_notices/notices.html
```

The run is recorded as `partial` because the parser arrives in Milestone 2. Without `--fixture`, a disabled source records a `failed` run and fetches nothing.

## Develop

```sh
cd backend
uv sync
uv run ruff check . && uv run ruff format --check .
TEST_DATABASE_URL=postgresql://portal:portal@localhost:5432/portal_test uv run pytest
```

The tests drop and recreate the portal's schemas in `TEST_DATABASE_URL`. Use a separate PostgreSQL 15 database, never the one holding your data. Tests never use the network.

```sh
cd frontend
npm ci
npm run typecheck && npm run build
```

## Where things are

| Path | Contents |
|---|---|
| `source_registry.yaml` | Every source URL, schedule, and robots.txt and terms status |
| `backend/ingestion/` | Ingestion command, polite HTTP client, raw storage, seed loader |
| `backend/seeds/` | Scheme categories and the curated scheme list |
| `backend/migrations/` | Database schema |
| `backend/app/` | Read API |
| `frontend/` | Next.js site |
| `docs/prd-departures.md` | Where the build differs from the PRD, and why |
| `docs/scheme-seed.md` | How the scheme list was compiled and what needs review |

## Rules for sources

- A source can be enabled only when `robots_status` is `allowed` or `none` and `tos_status` is `allowed` or `api_only`. The registry loader rejects anything else.
- The HTTP client checks robots.txt on every host, including redirects, and waits at least 2 seconds between requests to a host.
- Never fetch beneficiary, student or applicant lists, or anything behind a login or CAPTCHA.
