"""Load reference data: python -m ingestion.seed"""

from datetime import timedelta

from sqlalchemy import Connection, text

from app.db import get_engine
from ingestion.loaders.schemes import load_schemes
from ingestion.registry import SourceConfig, load_registry


def sync_freshness(conn: Connection, registry: dict[str, SourceConfig]) -> None:
    """Give every registered source a freshness row, keeping its last success."""
    conn.execute(
        text("DELETE FROM ops.data_freshness WHERE NOT source_id = ANY(:ids)"),
        {"ids": list(registry)},
    )
    conn.execute(
        text("""
            INSERT INTO ops.data_freshness (source_id, module, expected_cadence, stale_after)
            VALUES (:source_id, :module, :cadence, :stale_after)
            ON CONFLICT (source_id) DO UPDATE
            SET module = excluded.module, expected_cadence = excluded.expected_cadence,
                stale_after = excluded.stale_after
        """),
        [
            {
                "source_id": source.id,
                "module": source.module,
                "cadence": source.cadence,
                "stale_after": source.stale_after_hours
                and timedelta(hours=source.stale_after_hours),
            }
            for source in registry.values()
        ],
    )


def seed(conn: Connection, registry: dict[str, SourceConfig]) -> int:
    sync_freshness(conn, registry)
    return load_schemes(conn, registry)


def main() -> None:
    registry = load_registry()
    with get_engine().begin() as conn:
        schemes = seed(conn, registry)
    print(f"Seeded {len(registry)} sources and {schemes} schemes.")


if __name__ == "__main__":
    main()
