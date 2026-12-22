import hashlib
from datetime import UTC, datetime
from pathlib import Path

import pytest
from sqlalchemy import text

from app.config import BACKEND_DIR
from ingestion import run
from ingestion.contract import RawDocument, ValidationReport
from ingestion.registry import load_registry
from ingestion.seed import sync_freshness

FIXTURE = BACKEND_DIR / "tests/fixtures/empSc_notices/notices.html"


class FakeConnector:
    """Stands in for a finished connector, without any network."""

    def __init__(self, http_status=200):
        self.http_status = http_status
        self.loaded = 0

    def fetch(self, source):
        return RawDocument(
            source.id, "https://a.test/", datetime.now(UTC), b"x", "text/html", self.http_status
        )

    def parse(self, raw):
        return [{"a": 1}]

    def validate(self, rows):
        return ValidationReport(rows, ["odd value"])

    def load(self, rows, conn):
        self.loaded += len(rows)
        return len(rows)


def one(engine, sql):
    with engine.connect() as conn:
        return conn.execute(text(sql)).mappings().one()


def stale(engine):
    return one(
        engine,
        "SELECT is_stale FROM ops.data_freshness_status WHERE source_id = 'empSc_notices'",
    )["is_stale"]


@pytest.fixture
def source(engine):
    registry = load_registry()
    with engine.begin() as conn:
        sync_freshness(conn, registry)
    return registry["empSc_notices"]


def test_fixture_run_writes_document_and_run(engine, source):
    assert run.main(["--source", "empSc_notices", "--fixture", str(FIXTURE)]) == 0
    document = one(engine, "SELECT * FROM raw.source_documents")
    ingestion_run = one(engine, "SELECT * FROM ops.ingestion_runs")
    assert document["run_id"] == ingestion_run["id"]
    assert document["is_fixture"] and ingestion_run["is_fixture"]
    assert document["content_sha256"] == hashlib.sha256(FIXTURE.read_bytes()).hexdigest()
    assert Path(document["storage_path"]).read_bytes() == FIXTURE.read_bytes()
    assert (ingestion_run["status"], ingestion_run["rows_written"]) == ("success", 0)
    assert (document["parser_version"], document["row_count"]) == ("empSc_notices_v1", 2)
    assert ingestion_run["finished_at"] is not None


def test_disabled_source_records_a_failed_run_and_no_document(engine, source):
    assert run.main(["--source", "empSc_notices"]) == 1
    ingestion_run = one(engine, "SELECT * FROM ops.ingestion_runs")
    assert ingestion_run["status"] == "failed"
    assert "disabled" in ingestion_run["error"]
    assert one(engine, "SELECT count(*) AS n FROM raw.source_documents")["n"] == 0


def test_successful_live_run_loads_and_refreshes(engine, source, monkeypatch):
    connector = FakeConnector()
    monkeypatch.setattr(run, "get_connector", lambda _: connector)
    assert stale(engine)
    assert run.run_source(source, engine) == "success"
    assert not stale(engine)
    ingestion_run = one(engine, "SELECT * FROM ops.ingestion_runs")
    assert (ingestion_run["rows_written"], ingestion_run["error"]) == (1, "odd value")


def test_fixture_run_never_loads_or_refreshes(engine, source, monkeypatch):
    connector = FakeConnector()
    monkeypatch.setattr(run, "get_connector", lambda _: connector)
    assert run.run_source(source, engine, FIXTURE) == "success"
    assert connector.loaded == 0
    assert stale(engine)


def test_http_error_keeps_the_snapshot_but_fails(engine, source, monkeypatch):
    monkeypatch.setattr(run, "get_connector", lambda _: FakeConnector(http_status=503))
    assert run.run_source(source, engine) == "failed"
    assert one(engine, "SELECT http_status FROM raw.source_documents")["http_status"] == 503
    assert stale(engine)


def test_source_without_a_parser_keeps_a_snapshot(engine, source):
    assert run.main(["--source", "eseba_vacancies", "--fixture", str(FIXTURE)]) == 0
    assert one(engine, "SELECT status FROM ops.ingestion_runs")["status"] == "partial"
    assert one(engine, "SELECT row_count FROM raw.source_documents")["row_count"] is None
