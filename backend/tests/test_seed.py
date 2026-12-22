from datetime import date

import pandas as pd
from sqlalchemy import text

from ingestion.loaders import schemes
from ingestion.loaders.schemes import load_schemes, read_scheme_seed
from ingestion.registry import load_registry


def test_seed_has_eleven_used_categories_and_fifty_to_sixty_schemes():
    categories, schemes = read_scheme_seed(load_registry())
    assert len(categories) == 11
    assert {c["slug"] for c in categories} == {s["category_slug"] for s in schemes}
    assert 50 <= len(schemes) <= 60


def test_schemes_load_unverified_and_reload_cleanly(engine):
    registry = load_registry()
    for _ in range(2):
        with engine.begin() as conn:
            loaded = load_schemes(conn, registry)
    with engine.connect() as conn:
        total, verified, blank = conn.execute(
            text("""
                SELECT count(*), count(*) FILTER (WHERE s.is_verified OR last_verified IS NOT NULL),
                       count(*) FILTER (WHERE '' IN (eligibility, benefits, level, apply_url))
                FROM core.schemes s JOIN core.scheme_categories c ON c.id = s.category_id
            """)
        ).one()
    assert (total, verified, blank) == (loaded, 0, 0)


def test_reload_keeps_a_row_someone_verified(engine):
    registry = load_registry()
    with engine.begin() as conn:
        load_schemes(conn, registry)
        conn.execute(
            text("""
                UPDATE core.schemes SET benefits = 'checked', is_verified = true
                WHERE slug = 'national-family-benefit-scheme-nfbs'
            """)
        )
        load_schemes(conn, registry)
        kept = conn.execute(
            text("SELECT benefits FROM core.schemes WHERE is_verified")
        ).scalar_one()
    assert kept == "checked"


def test_seed_can_verify_and_remove_schemes(engine, monkeypatch):
    registry = load_registry()
    categories, rows = read_scheme_seed(registry)
    with engine.begin() as conn:
        load_schemes(conn, registry)
        rows = [{**rows[0], "verified_on": pd.Timestamp("2026-12-22")}, *rows[2:]]
        monkeypatch.setattr(schemes, "read_scheme_seed", lambda _: (categories, rows))
        load_schemes(conn, registry)
        found = conn.execute(
            text("""
                SELECT count(*), min(slug) FILTER (WHERE is_verified), max(last_verified)
                FROM core.schemes
            """)
        ).one()
    assert tuple(found) == (len(rows), rows[0]["slug"], date(2026, 12, 22))
