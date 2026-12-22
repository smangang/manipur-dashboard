"""Foundations: raw, staging, core, marts and ops schemas (PRD section 7).

Where this differs from the PRD's SQL, docs/prd-departures.md says why.
"""

from alembic import op

revision = "0001"
down_revision = None
branch_labels = None
depends_on = None

# Required on every core and marts table. Tables whose rows are never derived still carry
# is_derived so that the API can report it uniformly.
PROVENANCE = """
  source_id TEXT NOT NULL,
  source_url TEXT NOT NULL,
  fetched_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  effective_date DATE,
  is_verified BOOLEAN NOT NULL DEFAULT false,
  is_derived BOOLEAN NOT NULL DEFAULT false,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
"""

# Categories are the portal's own taxonomy, so they have no external source page.
CATEGORY_PROVENANCE = PROVENANCE.replace(
    "source_id TEXT NOT NULL", "source_id TEXT NOT NULL DEFAULT 'portal'"
).replace("source_url TEXT NOT NULL", "source_url TEXT")

# MGNREGA was replaced on 1 July 2026, so 2026-27 has figures from two schemes.
EMPLOYMENT_SCHEME = "scheme TEXT NOT NULL CHECK (scheme IN ('MGNREGA','VB-G RAM G'))"

# Mapping rows are always derived.
DERIVED_PROVENANCE = PROVENANCE.replace(
    "is_derived BOOLEAN NOT NULL DEFAULT false",
    "is_derived BOOLEAN NOT NULL DEFAULT true CHECK (is_derived)",
)

RAW_AND_OPS = """
CREATE TABLE ops.ingestion_runs (
  id BIGSERIAL PRIMARY KEY,
  source_id TEXT NOT NULL,
  started_at TIMESTAMPTZ NOT NULL,
  finished_at TIMESTAMPTZ,
  status TEXT CHECK (status IN ('success','partial','failed')),  -- NULL while running
  rows_written INT,
  error TEXT,
  is_fixture BOOLEAN NOT NULL DEFAULT false
);
CREATE INDEX ON ops.ingestion_runs (source_id, started_at DESC);

CREATE TABLE raw.source_documents (
  id BIGSERIAL PRIMARY KEY,
  run_id BIGINT REFERENCES ops.ingestion_runs(id),
  source_id TEXT NOT NULL,
  url TEXT NOT NULL,
  fetched_at TIMESTAMPTZ NOT NULL,
  http_status INT,
  content_sha256 TEXT NOT NULL,
  content_type TEXT,
  storage_path TEXT NOT NULL,
  parser_version TEXT,
  row_count INT,
  is_fixture BOOLEAN NOT NULL DEFAULT false
);
CREATE INDEX ON raw.source_documents (source_id, fetched_at DESC);

CREATE TABLE ops.data_freshness (
  source_id TEXT PRIMARY KEY,
  module TEXT NOT NULL,
  last_success_at TIMESTAMPTZ,
  last_effective_date DATE,
  expected_cadence TEXT,
  stale_after INTERVAL  -- NULL when no update is expected
);

CREATE VIEW ops.data_freshness_status AS
SELECT f.*,
       coalesce(last_success_at IS NULL OR last_success_at < now() - stale_after, false) AS is_stale
FROM ops.data_freshness f;
"""

CORE = f"""
CREATE TABLE core.scheme_categories (
  id SERIAL PRIMARY KEY,
  slug TEXT UNIQUE NOT NULL,
  name TEXT NOT NULL,
  description TEXT,
  {CATEGORY_PROVENANCE}
);

CREATE TABLE core.schemes (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  scheme_name TEXT NOT NULL,
  slug TEXT UNIQUE NOT NULL,
  category_id INT NOT NULL REFERENCES core.scheme_categories(id),
  department TEXT,
  level TEXT CHECK (level IN ('state','central','both')),
  eligibility TEXT,
  benefits TEXT,
  documents_required TEXT,
  apply_url TEXT,
  official_page_url TEXT,
  status TEXT NOT NULL DEFAULT 'unknown' CHECK (status IN ('active','closed','unknown')),
  last_verified DATE,
  {PROVENANCE}
);
CREATE INDEX ON core.schemes (category_id);
CREATE INDEX ON core.schemes
  USING gin (to_tsvector('english', scheme_name || ' ' || coalesce(eligibility,'')));

CREATE TABLE core.jobs (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  post_name TEXT NOT NULL,
  department TEXT,
  district TEXT,
  vacancies INT,
  qualification TEXT,
  pay_scale TEXT,
  notification_date DATE,
  last_date DATE,
  apply_url TEXT,
  notification_url TEXT,
  needs_review BOOLEAN NOT NULL DEFAULT false,
  {PROVENANCE},
  UNIQUE NULLS NOT DISTINCT (post_name, department, notification_date, source_id)
);
CREATE INDEX ON core.jobs (last_date);

CREATE VIEW marts.jobs AS
SELECT j.*,
       CASE WHEN last_date < (now() AT TIME ZONE 'Asia/Kolkata')::date
            THEN 'expired' ELSE 'active' END AS status
FROM core.jobs j;

CREATE TABLE core.mgnrega_financials (
  id BIGSERIAL PRIMARY KEY,
  {EMPLOYMENT_SCHEME},
  financial_year TEXT NOT NULL,
  period TEXT,
  district TEXT NOT NULL,
  block TEXT,
  gram_panchayat TEXT,
  village TEXT,
  opening_balance NUMERIC(14,2),
  releases NUMERIC(14,2),
  total_availability NUMERIC(14,2),
  cumulative_expenditure NUMERIC(14,2),
  utilisation_pct NUMERIC(6,2),
  balance NUMERIC(14,2),
  payment_due NUMERIC(14,2),
  {PROVENANCE},
  UNIQUE NULLS NOT DISTINCT
    (scheme, financial_year, period, district, block, gram_panchayat, village, source_id)
);

CREATE TABLE core.mgnrega_works (
  id BIGSERIAL PRIMARY KEY,
  {EMPLOYMENT_SCHEME},
  financial_year TEXT NOT NULL,
  work_code TEXT NOT NULL,
  work_name TEXT NOT NULL,
  district TEXT NOT NULL,
  block TEXT,
  gram_panchayat TEXT,
  work_status TEXT,
  execution_level TEXT,
  estimated_labour_cost NUMERIC(14,2),
  estimated_material_cost NUMERIC(14,2),
  sanctioned_amount NUMERIC(14,2),
  {PROVENANCE},
  UNIQUE (scheme, financial_year, work_code, source_id)
);
CREATE INDEX ON core.mgnrega_works (financial_year, district, work_status);

CREATE TABLE core.mgnrega_employment (
  id BIGSERIAL PRIMARY KEY,
  {EMPLOYMENT_SCHEME},
  financial_year TEXT NOT NULL,
  period TEXT,
  district TEXT NOT NULL,
  block TEXT,
  households_provided INT,
  person_days_generated BIGINT,
  {PROVENANCE},
  UNIQUE NULLS NOT DISTINCT 
    (scheme, financial_year, period, district, block, source_id)
);

CREATE TABLE core.geo_mapping (
  id BIGSERIAL PRIMARY KEY,
  district TEXT NOT NULL,
  block TEXT,
  gram_panchayat TEXT,
  village TEXT,
  assembly_constituency TEXT,
  gp_ward TEXT,
  mapping_source TEXT NOT NULL,
  boundary_version TEXT NOT NULL,  -- which delimitation the constituency belongs to
  confidence TEXT NOT NULL CHECK (confidence IN ('validated','provisional')),
  {DERIVED_PROVENANCE},
  UNIQUE NULLS NOT DISTINCT
    (district, block, gram_panchayat, village, assembly_constituency, boundary_version)
);

CREATE TABLE core.projects (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  source_record_id TEXT NOT NULL,  -- the source site's own id; project codes repeat
  project_code TEXT NOT NULL,
  project_name TEXT NOT NULL,
  department TEXT,
  district TEXT,
  sector TEXT,
  amount_unit TEXT,  -- as labelled by the source; amounts are stored as published
  approved_project_cost NUMERIC(16,2),
  fund_utilized NUMERIC(16,2),
  utilisation_pct NUMERIC GENERATED ALWAYS AS (
    CASE WHEN approved_project_cost > 0
         THEN ROUND((fund_utilized / approved_project_cost) * 100, 2)
         ELSE NULL END
  ) STORED,
  source_of_funding TEXT,
  physical_progress TEXT,
  financial_progress TEXT,
  status TEXT,
  financial_year TEXT,
  project_start_date DATE,
  latest_update_date DATE,
  {PROVENANCE},
  UNIQUE (source_id, source_record_id)
);
CREATE INDEX ON core.projects (project_code);
CREATE INDEX ON core.projects (status, district);

CREATE TABLE core.project_updates (
  id BIGSERIAL PRIMARY KEY,
  project_id UUID REFERENCES core.projects(id) ON DELETE CASCADE,  -- NULL if the code is ambiguous
  project_code TEXT NOT NULL,
  project_name TEXT,
  district TEXT,
  phase TEXT,
  progress_status TEXT,
  approve_date DATE,
  update_text TEXT,
  {PROVENANCE},
  UNIQUE NULLS NOT DISTINCT
    (project_code, project_name, district, phase, approve_date, source_id)
);
"""


def upgrade() -> None:
    for schema in ("raw", "staging", "core", "marts", "ops"):
        op.execute(f"CREATE SCHEMA {schema}")
    op.execute(RAW_AND_OPS)
    op.execute(CORE)


def downgrade() -> None:
    op.execute("DROP SCHEMA raw, staging, core, marts, ops CASCADE")
