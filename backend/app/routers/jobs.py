from typing import Literal
from uuid import UUID

from fastapi import APIRouter, HTTPException
from sqlalchemy import text

from app.db import get_engine
from app.schemas.common import FilterText, PageNumber, PageSize, RecordMeta, RecordResponseMeta
from app.schemas.jobs import Job, JobDetail, JobFacets, JobList, JobPage

router = APIRouter(prefix="/jobs", tags=["jobs"])

# marts.jobs works out the status from the date in India, so notices expire by themselves.
TODAY = "(now() AT TIME ZONE 'Asia/Kolkata')::date"
WHERE = """
    WHERE status = :status
      AND (CAST(:department AS text) IS NULL OR department = :department)
      AND (CAST(:district AS text) IS NULL OR district = :district)
      AND (CAST(:qualification AS text) IS NULL
           OR strpos(lower(qualification), lower(:qualification)) > 0)
      AND (CAST(:q AS text) IS NULL
           OR strpos(lower(concat_ws(' ', post_name, department, qualification)), lower(:q)) > 0)
"""
# Active: soonest closing first. Expired: most recently closed first. No date goes last.
ORDER = {"active": "last_date ASC NULLS LAST", "expired": "last_date DESC"}


def _job(row: dict) -> Job:
    return Job.model_validate({**row, "meta": RecordMeta.from_row(row)})


@router.get("")
def list_jobs(
    status: Literal["active", "expired"] = "active",
    department: FilterText | None = None,
    district: FilterText | None = None,
    qualification: FilterText | None = None,
    q: FilterText | None = None,
    page: PageNumber = 1,
    page_size: PageSize = 20,
) -> JobPage:
    params = {
        "status": status,
        "department": department or None,
        "district": district or None,
        "qualification": (qualification or "").strip() or None,
        "q": (q or "").strip() or None,
    }
    with get_engine().connect() as conn:
        total = conn.execute(text(f"SELECT count(*) FROM marts.jobs {WHERE}"), params).scalar_one()
        rows = conn.execute(
            text(f"""
                SELECT * FROM marts.jobs {WHERE}
                ORDER BY {ORDER[status]}, post_name, id LIMIT :limit OFFSET :offset
            """),
            {**params, "limit": page_size, "offset": (page - 1) * page_size},
        ).mappings()
        items = [_job(row) for row in rows]
        facets = (
            conn.execute(
                text("""
                    SELECT
                      coalesce(array_agg(DISTINCT department ORDER BY department)
                               FILTER (WHERE department IS NOT NULL), '{}') AS departments,
                      coalesce(array_agg(DISTINCT district ORDER BY district)
                               FILTER (WHERE district IS NOT NULL), '{}') AS districts
                    FROM core.jobs
                """)
            )
            .mappings()
            .one()
        )
    return JobPage(
        items=items,
        total=total,
        page=page,
        page_size=page_size,
        facets=JobFacets.model_validate(dict(facets)),
    )


@router.get("/expiring")
def list_expiring_jobs() -> JobList:
    """Jobs closing within 7 days, today included."""
    with get_engine().connect() as conn:
        rows = conn.execute(
            text(f"""
                SELECT * FROM marts.jobs WHERE last_date BETWEEN {TODAY} AND {TODAY} + 7
                ORDER BY last_date, post_name, id
            """)
        ).mappings()
        return JobList(items=[_job(row) for row in rows])


@router.get("/{job_id}")
def get_job(job_id: UUID) -> JobDetail:
    with get_engine().connect() as conn:
        row = (
            conn.execute(text("SELECT * FROM marts.jobs WHERE id = :id"), {"id": job_id})
            .mappings()
            .first()
        )
    if row is None:
        raise HTTPException(404, "Job not found")
    return JobDetail.model_validate({**row, "meta": RecordResponseMeta.from_row(row)})
