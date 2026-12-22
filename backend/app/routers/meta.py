import logging

import redis
from fastapi import APIRouter
from sqlalchemy import Connection, text

from app.config import get_settings
from app.db import get_engine
from app.registry import get_registry
from app.schemas.meta import (
    FreshnessReport,
    LastRun,
    ModuleFreshness,
    SourceList,
    SourceStatus,
)

router = APIRouter(tags=["meta"])
log = logging.getLogger(__name__)


def response_meta() -> dict:
    return {"disclaimer": get_settings().disclaimer_text}


def _database_ok() -> bool:
    try:
        with get_engine().connect() as conn:
            conn.execute(text("SELECT 1"))
        return True
    except Exception:
        log.exception("database check failed")
        return False


def _cache_ok() -> bool:
    try:
        with redis.Redis.from_url(get_settings().redis_url, socket_timeout=2) as client:
            return bool(client.ping())
    except Exception:
        log.exception("cache check failed")
        return False


@router.get("/health")
def health() -> dict:
    """Liveness. Answers 200 while the process runs; dependencies are reported, not required."""
    return {
        "status": "ok",
        "database": "ok" if _database_ok() else "unavailable",
        "cache": "ok" if _cache_ok() else "unavailable",
        "meta": response_meta(),
    }


@router.get("/meta/disclaimer")
def disclaimer() -> dict:
    return {"disclaimer": get_settings().disclaimer_text, "meta": response_meta()}


MAX_ERROR_LENGTH = 300


def _source_statuses(conn: Connection) -> list[SourceStatus]:
    """Registry entries joined with their freshness and latest live run."""
    freshness = {
        row["source_id"]: row
        for row in conn.execute(text("SELECT * FROM ops.data_freshness_status")).mappings()
    }
    runs = {
        row["source_id"]: row
        for row in conn.execute(
            text("""
                SELECT DISTINCT ON (source_id) source_id, started_at, status, error
                FROM ops.ingestion_runs WHERE NOT is_fixture
                ORDER BY source_id, started_at DESC, id DESC
            """)
        ).mappings()
    }
    statuses = []
    for source in get_registry().values():
        fresh, run = freshness.get(source.id), runs.get(source.id)
        if run and run["error"]:
            # First line only: database errors go on to quote SQL and row values.
            run = {**run, "error": run["error"].splitlines()[0][:MAX_ERROR_LENGTH]}
        statuses.append(
            SourceStatus(
                **source.model_dump(include=SourceStatus.model_fields.keys() - {"url"}),
                url=str(source.url),
                last_success_at=fresh and fresh["last_success_at"],
                is_stale=fresh["is_stale"] if fresh else True,
                last_run=LastRun.model_validate(dict(run)) if run else None,
            )
        )
    return statuses


@router.get("/meta/sources")
def sources() -> SourceList:
    with get_engine().connect() as conn:
        return SourceList(items=_source_statuses(conn))


@router.get("/meta/freshness")
def freshness() -> FreshnessReport:
    with get_engine().connect() as conn:
        statuses = _source_statuses(conn)
        records = {
            row["module"]: row
            for row in conn.execute(
                text("""
                    SELECT 'schemes' AS module, count(*) AS n, max(fetched_at) AS newest
                    FROM core.schemes
                    UNION ALL SELECT 'jobs', count(*), max(fetched_at) FROM core.jobs
                    UNION ALL SELECT 'projects', count(*), max(fetched_at) FROM core.projects
                    WHERE is_listed
                    UNION ALL SELECT 'mgnrega', count(*), max(fetched_at) FROM (
                      SELECT fetched_at FROM core.mgnrega_financials
                      UNION ALL SELECT fetched_at FROM core.mgnrega_works
                      UNION ALL SELECT fetched_at FROM core.mgnrega_employment
                    ) m
                """)
            ).mappings()
        }
    modules = []
    for module, counts in records.items():
        members = [s for s in statuses if s.module == module]
        stale = [s.id for s in members if s.is_stale]
        modules.append(
            ModuleFreshness(
                module=module,
                record_count=counts["n"],
                newest_record_at=counts["newest"],
                last_success_at=max(
                    (s.last_success_at for s in members if s.last_success_at), default=None
                ),
                automated=any(s.enabled for s in members),
                is_stale=bool(stale),
                stale_sources=stale,
                failed_sources=[
                    s.id for s in members if s.last_run and s.last_run.status == "failed"
                ],
            )
        )
    return FreshnessReport(modules=modules)
