"""Loads the curated scheme seed. Safe to run repeatedly."""

from pathlib import Path

import pandas as pd
from sqlalchemy import Connection, text

from app.config import BACKEND_DIR
from ingestion.registry import SourceConfig
from ingestion.validators.schemes import scheme_seed_schema

SEEDS_DIR = BACKEND_DIR / "seeds"


def _read(path: Path) -> pd.DataFrame:
    return pd.read_csv(path, dtype=object, keep_default_na=False, na_values=[""])


def _records(frame: pd.DataFrame) -> list[dict]:
    return frame.astype(object).where(frame.notna(), None).to_dict("records")


def read_scheme_seed(registry: dict[str, SourceConfig]) -> tuple[list[dict], list[dict]]:
    """Return (categories, schemes) after validation. Raises on any invalid row."""
    categories = _read(SEEDS_DIR / "scheme_categories.csv")
    source_ids = {source.id for source in registry.values() if source.module == "schemes"}
    schema = scheme_seed_schema(set(categories["slug"]), source_ids)
    schemes = schema.validate(_read(SEEDS_DIR / "schemes_seed.csv"), lazy=True)
    return _records(categories), _records(schemes)


def load_schemes(conn: Connection, registry: dict[str, SourceConfig]) -> int:
    """Make the database match the seed files.

    A row with a verified_on date loads as verified. A row verified in the database but not in
    the seed is left untouched. Schemes removed from the seed are deleted.
    """
    categories, schemes = read_scheme_seed(registry)
    conn.execute(
        text("""
            INSERT INTO core.scheme_categories (slug, name, description)
            VALUES (:slug, :name, :description)
            ON CONFLICT (slug) DO UPDATE
            SET name = excluded.name, description = excluded.description, updated_at = now()
        """),
        categories,
    )
    conn.execute(
        text("""
            INSERT INTO core.schemes AS s
              (scheme_name, slug, category_id, department, level, eligibility, benefits,
               documents_required, apply_url, official_page_url, status, source_id, source_url,
               fetched_at, review_note, last_verified, is_verified)
            VALUES
              (:scheme_name, :slug,
               (SELECT id FROM core.scheme_categories WHERE slug = :category_slug),
               :department, :level, :eligibility, :benefits, :documents_required, :apply_url,
               :official_page_url, :status, :source_id, :source_url, :retrieved_on,
               :review_note, :verified_on, CAST(:verified_on AS date) IS NOT NULL)
            ON CONFLICT (slug) DO UPDATE SET
              scheme_name = excluded.scheme_name, category_id = excluded.category_id,
              department = excluded.department, level = excluded.level,
              eligibility = excluded.eligibility, benefits = excluded.benefits,
              documents_required = excluded.documents_required, apply_url = excluded.apply_url,
              official_page_url = excluded.official_page_url, status = excluded.status,
              source_id = excluded.source_id, source_url = excluded.source_url,
              fetched_at = excluded.fetched_at, review_note = excluded.review_note,
              last_verified = excluded.last_verified, is_verified = excluded.is_verified,
              updated_at = now()
            WHERE excluded.is_verified OR NOT s.is_verified
        """),
        schemes,
    )
    conn.execute(
        text("DELETE FROM core.schemes WHERE NOT slug = ANY(:slugs)"),
        {"slugs": [scheme["slug"] for scheme in schemes]},
    )
    return len(schemes)
