"""The interface every connector module implements (PRD section 8.1)."""

from dataclasses import dataclass, field
from datetime import datetime
from typing import Protocol

from sqlalchemy import Connection

from ingestion.registry import SourceConfig


@dataclass(frozen=True)
class RawDocument:
    source_id: str
    url: str
    fetched_at: datetime
    body: bytes
    content_type: str | None
    http_status: int | None
    is_fixture: bool = False
    # Documents the page links to, such as advertisement PDFs, fetched in the same run.
    attachments: tuple["RawDocument", ...] = ()


@dataclass
class ValidationReport:
    rows: list[dict]
    warnings: list[str] = field(default_factory=list)


class Connector(Protocol):
    def fetch(self, source: SourceConfig) -> RawDocument: ...

    def parse(self, raw: RawDocument) -> list[dict]: ...

    def validate(self, rows: list[dict]) -> ValidationReport:
        """Raise on schema violations; return anomalies as warnings."""
        ...

    def load(self, rows: list[dict], conn: Connection) -> int: ...
