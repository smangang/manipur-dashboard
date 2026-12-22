"""Watch the official page behind each scheme: python -m ingestion.link_monitor

Reads each page a scheme cites and compares it with the last read. A changed page flags its
schemes for review; nothing about a scheme is rewritten. Only enabled sources are read.
"""

import hashlib
import sys

from bs4 import BeautifulSoup
from sqlalchemy import Engine, text

from app.db import get_engine
from ingestion.contract import RawDocument
from ingestion.http import PoliteClient, fetch_url
from ingestion.registry import SourceConfig, load_registry
from ingestion.run import finish_run, record_document, start_run


def content_hash(raw: RawDocument) -> str:
    """Hash of the visible text for HTML, whose markup carries tokens that change every time."""
    if "html" not in (raw.content_type or ""):
        return hashlib.sha256(raw.body).hexdigest()
    soup = BeautifulSoup(raw.body, "lxml")
    for tag in soup(["script", "style", "noscript"]):
        tag.decompose()
    return hashlib.sha256(" ".join(soup.get_text(" ").split()).encode()).hexdigest()


def _urls(engine: Engine, source: SourceConfig) -> list[str]:
    with engine.connect() as conn:
        return list(
            conn.execute(
                text("""
                    SELECT source_url FROM core.schemes WHERE source_id = :id
                    UNION SELECT official_page_url FROM core.schemes
                    WHERE source_id = :id AND official_page_url IS NOT NULL
                    ORDER BY 1
                """),
                {"id": source.id},
            ).scalars()
        )


def _check(
    engine: Engine, run_id: int, source: SourceConfig, url: str, client: PoliteClient
) -> str | None:
    """Read one page and record what was found. Returns a problem, or None."""
    raw = fetch_url(source, url, client)
    record_document(engine, run_id, raw)
    readable = raw.http_status is not None and raw.http_status < 400
    with engine.begin() as conn:
        # A failed read keeps the last good hash, so an outage never looks like a change.
        conn.execute(
            text("""
                INSERT INTO ops.link_status AS l
                  (url, source_id, last_checked_at, http_status, content_sha256)
                VALUES (:url, :source_id, :checked, :status, :sha256)
                ON CONFLICT (url) DO UPDATE SET
                  source_id = excluded.source_id,
                  last_checked_at = excluded.last_checked_at,
                  http_status = excluded.http_status,
                  content_sha256 = coalesce(excluded.content_sha256, l.content_sha256),
                  changed_at = CASE WHEN excluded.content_sha256 <> l.content_sha256
                                    THEN excluded.last_checked_at ELSE l.changed_at END
            """),
            {
                "url": url,
                "source_id": source.id,
                "checked": raw.fetched_at,
                "status": raw.http_status,
                "sha256": content_hash(raw) if readable else None,
            },
        )
    return None if readable else f"HTTP {raw.http_status} from {url}"


def monitor_source(source: SourceConfig, engine: Engine, client: PoliteClient) -> str:
    """Check every page of one source as one recorded run. Returns the run's status."""
    run_id = start_run(engine, source)
    problems, checked = [], 0
    try:
        for url in _urls(engine, source):
            try:
                problem = _check(engine, run_id, source, url, client)
            except Exception as exc:  # One bad page must not stop the others.
                problem = f"{url}: {type(exc).__name__}: {exc}"
            checked += problem is None
            if problem:
                problems.append(problem)
        status = "success" if not problems else "partial" if checked else "failed"
    except Exception as exc:
        status, problems = "failed", [f"{type(exc).__name__}: {exc}"]
    finish_run(engine, run_id, source, status, 0, "; ".join(problems) or None)
    return status


def main() -> int:
    sources = [s for s in load_registry().values() if s.module == "schemes"]
    enabled = [s for s in sources if s.enabled]
    print(f"{len(enabled)} of {len(sources)} scheme sources are enabled.")
    if not enabled:
        return 0
    with PoliteClient() as client:
        statuses = [monitor_source(source, get_engine(), client) for source in enabled]
    return 1 if "failed" in statuses else 0


if __name__ == "__main__":
    sys.exit(main())
