import logging

import redis
from fastapi import APIRouter
from sqlalchemy import text

from app.config import get_settings
from app.db import get_engine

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
