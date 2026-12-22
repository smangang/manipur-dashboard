"""DARPAN project updates: the public table of approved progress reports, newest first."""

from datetime import timedelta

from sqlalchemy import text

from app.db import get_engine
from ingestion.contract import RawDocument
from ingestion.http import fetch_paged
from ingestion.loaders.projects import load_updates as load
from ingestion.parsers.darpan import district_name, page_count, page_url, parse_day, read_table
from ingestion.registry import SourceConfig
from ingestion.validators.projects import validate_updates as validate

__all__ = ["fetch", "parse", "validate", "load"]

HEADINGS = {
    "project code": "project_code",
    "project name": "project_name",
    "department": "department",
    "district": "district",
    "phase": "phase",
    "progress status": "progress_status",
    "approve date": "approve_date",
}
OVERLAP = timedelta(days=7)


def fetch(source: SourceConfig) -> RawDocument:
    """Everything the first time, then back to a week before the newest update already held."""
    with get_engine().connect() as conn:
        newest = conn.execute(
            text("SELECT max(approve_date) FROM core.project_updates WHERE source_id = :id"),
            {"id": source.id},
        ).scalar_one()

    def already_held(page: RawDocument) -> bool:
        _, rows = read_table(page.body, HEADINGS)
        dates = [parse_day(values["approve_date"]) for _, values, _ in rows]
        return newest is not None and all(d and d < newest - OVERLAP for d in dates)

    return fetch_paged(source, lambda n: page_url(source, n), page_count, already_held)


def parse(raw: RawDocument) -> list[dict]:
    updates: dict[str, dict] = {}
    for page in (raw, *raw.attachments):
        for site_id, values, _ in read_table(page.body, HEADINGS)[1]:
            updates[site_id] = {
                **values,
                "source_record_id": site_id,
                "district": district_name(values["district"]),
                "approve_date": parse_day(values["approve_date"]),
                "source_id": raw.source_id,
                "source_url": raw.url.split("?")[0],
                "fetched_at": page.fetched_at,
            }
    return list(updates.values())
