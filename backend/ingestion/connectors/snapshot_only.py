"""Used for a source whose parser is not written yet: keeps the raw snapshot, loads nothing."""

from sqlalchemy import Connection

from ingestion.contract import RawDocument, ValidationReport
from ingestion.http import fetch_source
from ingestion.registry import SourceConfig


def fetch(source: SourceConfig) -> RawDocument:
    return fetch_source(source)


def parse(raw: RawDocument) -> list[dict]:
    raise NotImplementedError(f"no parser for {raw.source_id} yet; raw snapshot kept")


def validate(rows: list[dict]) -> ValidationReport:
    return ValidationReport(rows)


def load(rows: list[dict], conn: Connection) -> int:
    return 0
