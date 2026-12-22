# Manipur Public Awareness Portal

An independent, read-only portal that brings together official public information for Manipur: government schemes, job notices, rural employment spending and development projects. Every fact links to its source.

This portal is not affiliated with the Government of Manipur. Data is compiled from publicly available official sources. Verify with the original source before acting.

**Status:** schemes, jobs and projects. The site shows 60 schemes, none yet verified by a person, the recruitment adverts of the Manipur Public Service Commission, and the projects on DARPAN, the state's project monitoring site. MGNREGA comes next. Every other source is switched off; `source_registry.yaml` says why.

## Run it

```sh
cp .env.example .env
docker compose up --build
```

- Site: http://localhost:3000
- API: http://localhost:8000/api/v1/health and http://localhost:8000/docs

The `migrate` service applies migrations and loads the seed data on every start.

Load the current job adverts from the official site. Run it daily to stay up to date; nothing schedules it yet:

```sh
docker compose exec api python -m ingestion.run --source mpsc_advertisements
```

Load the projects, then their progress updates. Run both weekly. They read the site slowly on purpose: about 10 minutes for projects, and half an hour for the first read of updates. Later update runs take a minute or two:

```sh
docker compose exec api python -m ingestion.run --source darpan_projects
docker compose exec api python -m ingestion.run --source darpan_project_updates
```

Try the other jobs parser on a synthetic page, without touching the network:

```sh
docker compose exec api python -m ingestion.run --source empSc_notices \
  --fixture tests/fixtures/empSc_notices/notices.html
```

Rows from a fixture are checked but never loaded. Without `--fixture`, a disabled source records a `failed` run and fetches nothing.

## Maintain the data

**Verify a scheme.** Compare its row in `backend/seeds/schemes_seed.csv` with the source, correct it, and put the date in `verified_on`. The same file adds, edits and removes schemes. Changes load when the stack starts, or with `python -m ingestion.seed`.

**Read a scanned advert.** Most adverts are scans. When a run reports `no closing date`, or a notice says its date was read automatically, open the PDF and add a row to `backend/seeds/advert_readings.csv`. `document_sha256` is the hash of that exact PDF (`sha256sum advert.pdf`, or `content_sha256` in `raw.source_documents`), so a replaced PDF needs a new reading. Then run the source again.

**Watch scheme pages for changes.** `python -m ingestion.link_monitor` flags schemes whose official page changed. It reads enabled sources only, and no scheme source is enabled yet.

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

- A source can be enabled only when `robots_status` is `allowed` or `none` and `tos_status` is `allowed` or `api_only`, or `none_published` with an `owner_approved` date. The registry loader rejects anything else.
- The HTTP client checks robots.txt on every host, including redirects, and waits at least 2 seconds between requests to a host.
- Never fetch beneficiary, student or applicant lists, or anything behind a login or CAPTCHA.
