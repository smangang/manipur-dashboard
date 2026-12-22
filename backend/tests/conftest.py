import os

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import text

from app.config import BACKEND_DIR
from app.db import get_engine


@pytest.fixture(scope="session")
def migrated_engine():
    """A migrated database. Uses TEST_DATABASE_URL, whose portal schemas are dropped first."""
    url = os.environ.get("TEST_DATABASE_URL")
    if not url:
        if os.environ.get("CI"):
            pytest.fail("TEST_DATABASE_URL must be set in CI")
        pytest.skip("TEST_DATABASE_URL is not set")
    os.environ["DATABASE_URL"] = url
    get_engine.cache_clear()
    engine = get_engine()
    with engine.begin() as conn:
        conn.execute(text("DROP SCHEMA IF EXISTS raw, staging, core, marts, ops CASCADE"))
        conn.execute(text("DROP TABLE IF EXISTS alembic_version"))
    command.upgrade(Config(BACKEND_DIR / "alembic.ini"), "head")
    return engine


@pytest.fixture
def engine(migrated_engine, tmp_path, monkeypatch):
    monkeypatch.setenv("RAW_STORAGE_PATH", str(tmp_path / "raw"))
    with migrated_engine.begin() as conn:
        tables = conn.execute(
            text("""
                SELECT string_agg(format('%I.%I', schemaname, tablename), ', ')
                FROM pg_tables WHERE schemaname IN ('raw','staging','core','marts','ops')
            """)
        ).scalar_one()
        conn.execute(text(f"TRUNCATE {tables} RESTART IDENTITY CASCADE"))
    return migrated_engine
