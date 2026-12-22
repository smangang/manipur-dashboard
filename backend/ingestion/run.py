"""Run one source: python -m ingestion.run --source empSc_notices [--fixture FILE]"""

import argparse
import mimetypes
import sys
from datetime import UTC, datetime
from pathlib import Path

from sqlalchemy import Engine, text

from app.db import get_engine
from ingestion.connectors import get_connector
from ingestion.contract import Connector, RawDocument
from ingestion.registry import SourceConfig, load_registry
from ingestion.storage import store_raw


def read_fixture(source: SourceConfig, path: Path) -> RawDocument:
    """A local file in place of the network. Its rows are marked is_fixture."""
    return RawDocument(
        source_id=source.id,
        url=f"fixture:{path.name}",
        fetched_at=datetime.now(UTC),
        body=path.read_bytes(),
        content_type=mimetypes.guess_type(path.name)[0],
        http_status=None,
        is_fixture=True,
    )


def _record_document(engine: Engine, run_id: int, raw: RawDocument) -> int:
    storage_path, sha256 = store_raw(raw)
    with engine.begin() as conn:
        return conn.execute(
            text("""
                INSERT INTO raw.source_documents
                  (run_id, source_id, url, fetched_at, http_status, content_sha256,
                   content_type, storage_path, is_fixture)
                VALUES (:run_id, :source_id, :url, :fetched_at, :http_status, :sha256,
                        :content_type, :storage_path, :is_fixture)
                RETURNING id
            """),
            {
                "run_id": run_id,
                "source_id": raw.source_id,
                "url": raw.url,
                "fetched_at": raw.fetched_at,
                "http_status": raw.http_status,
                "sha256": sha256,
                "content_type": raw.content_type,
                "storage_path": storage_path,
                "is_fixture": raw.is_fixture,
            },
        ).scalar_one()


def _process(
    engine: Engine, run_id: int, source: SourceConfig, connector: Connector, fixture: Path | None
) -> tuple[str, int, str | None]:
    """Fetch, snapshot, parse, validate, load. Returns (status, rows_written, message)."""
    raw = read_fixture(source, fixture) if fixture else connector.fetch(source)
    document_id = _record_document(engine, run_id, raw)
    if raw.http_status is not None and raw.http_status >= 400:
        return "failed", 0, f"HTTP {raw.http_status} from {raw.url}"
    try:
        rows = connector.parse(raw)
    except NotImplementedError as exc:
        return "partial", 0, str(exc)
    report = connector.validate(rows)
    with engine.begin() as conn:
        conn.execute(
            text("""
                UPDATE raw.source_documents
                SET parser_version = :parser, row_count = :rows WHERE id = :id
            """),
            {"parser": source.parser, "rows": len(rows), "id": document_id},
        )
        # Fixture rows are test data: parsed and validated, never loaded into core tables.
        written = 0 if raw.is_fixture else connector.load(report.rows, conn)
    return "success", written, "; ".join(report.warnings) or None


def run_source(source: SourceConfig, engine: Engine, fixture: Path | None = None) -> str:
    """Run one source and record it in ops.ingestion_runs. Returns the final status."""
    with engine.begin() as conn:
        run_id = conn.execute(
            text("""
                INSERT INTO ops.ingestion_runs (source_id, started_at, is_fixture)
                VALUES (:source_id, now(), :is_fixture) RETURNING id
            """),
            {"source_id": source.id, "is_fixture": fixture is not None},
        ).scalar_one()

    try:
        status, written, message = _process(
            engine, run_id, source, get_connector(source.id), fixture
        )
    except Exception as exc:  # Every failure must reach ops.ingestion_runs.error.
        status, written, message = "failed", 0, f"{type(exc).__name__}: {exc}"

    with engine.begin() as conn:
        conn.execute(
            text("""
                UPDATE ops.ingestion_runs
                SET finished_at = now(), status = :status, rows_written = :rows, error = :error
                WHERE id = :id
            """),
            {"status": status, "rows": written, "error": message, "id": run_id},
        )
        if status == "success" and fixture is None:
            conn.execute(
                text("""
                    UPDATE ops.data_freshness SET last_success_at = now()
                    WHERE source_id = :source_id
                """),
                {"source_id": source.id},
            )
    print(f"{source.id}: {status}, {written} rows" + (f" ({message})" if message else ""))
    return status


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Run one ingestion source.")
    parser.add_argument("--source", required=True, help="id from source_registry.yaml")
    parser.add_argument("--fixture", type=Path, help="read this file instead of the network")
    args = parser.parse_args(argv)

    registry = load_registry()
    if args.source not in registry:
        parser.error(f"unknown source {args.source!r}; known: {', '.join(registry)}")
    if args.fixture and not args.fixture.is_file():
        parser.error(f"fixture not found: {args.fixture}")
    status = run_source(registry[args.source], get_engine(), args.fixture)
    return 1 if status == "failed" else 0


if __name__ == "__main__":
    sys.exit(main())
