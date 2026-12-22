import csv
import io
from datetime import date
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException, Response
from sqlalchemy import text

from app.config import get_settings
from app.db import get_engine
from app.registry import source_name
from app.schemas.common import FilterText, PageNumber, PageSize, RecordMeta, RecordResponseMeta
from app.schemas.projects import (
    DistrictTotals,
    Project,
    ProjectDetail,
    ProjectFacets,
    ProjectPage,
    ProjectSummary,
    ProjectTotals,
    ProjectUpdate,
)

router = APIRouter(tags=["projects"])

Status = Literal["In-Progress", "Completed", "all"]
EXACT = ("department", "district", "sector", "financial_year", "source_of_funding")
WHERE = f"""
    WHERE is_listed
      AND (:status = 'all' OR status = :status)
      {" ".join(f"AND (CAST(:{f} AS text) IS NULL OR {f} = :{f})" for f in EXACT)}
      AND (CAST(:q AS text) IS NULL
           OR strpos(lower(concat_ws(' ', project_name, project_code)), lower(:q)) > 0)
"""
# Reports are free text. The status column often still says In-Progress after the last of them.
LATEST_PROGRESS = """(
    SELECT u.progress_status FROM core.project_updates u
    WHERE u.project_id = p.id AND u.approve_date = p.latest_update_date
    ORDER BY u.source_record_id::bigint DESC LIMIT 1
) AS latest_progress"""
# Newest on the site first. Its ids are numbers that grow.
ORDER = "ORDER BY listed_on DESC NULLS LAST, source_record_id::bigint DESC"
# Rows without both amounts would skew the percentage, so they are not counted either.
COUNTED = """NOT amounts_doubtful AND approved_project_cost IS NOT NULL
             AND fund_utilized IS NOT NULL"""
TOTALS = f"""
    count(*) AS project_count,
    count(*) FILTER (WHERE {COUNTED}) AS counted,
    count(*) FILTER (WHERE amounts_doubtful) AS doubtful,
    sum(approved_project_cost) FILTER (WHERE {COUNTED}) AS approved_project_cost,
    sum(fund_utilized) FILTER (WHERE {COUNTED}) AS fund_utilized,
    round(100 * sum(fund_utilized) FILTER (WHERE {COUNTED})
          / nullif(sum(approved_project_cost) FILTER (WHERE {COUNTED}), 0), 1) AS utilisation_pct
"""


def _filters(
    status: Status = "In-Progress",
    department: FilterText | None = None,
    district: FilterText | None = None,
    sector: FilterText | None = None,
    financial_year: FilterText | None = None,
    source_of_funding: FilterText | None = None,
    q: FilterText | None = None,
) -> dict:
    return {
        "status": status,
        "department": department or None,
        "district": district or None,
        "sector": sector or None,
        "financial_year": financial_year or None,
        "source_of_funding": source_of_funding or None,
        "q": (q or "").strip() or None,
    }


Filters = Annotated[dict, Depends(_filters)]


def _fields(row: dict) -> dict:
    return {**row, "id": row["source_record_id"]}


@router.get("/projects")
def list_projects(filters: Filters, page: PageNumber = 1, page_size: PageSize = 20) -> ProjectPage:
    with get_engine().connect() as conn:
        total = conn.execute(
            text(f"SELECT count(*) FROM core.projects {WHERE}"), filters
        ).scalar_one()
        rows = conn.execute(
            text(
                f"SELECT p.*, {LATEST_PROGRESS} FROM core.projects p {WHERE} {ORDER} "
                "LIMIT :limit OFFSET :offset"
            ),
            {**filters, "limit": page_size, "offset": (page - 1) * page_size},
        ).mappings()
        items = [
            Project.model_validate({**_fields(row), "meta": RecordMeta.from_row(row)})
            for row in rows
        ]
        columns = ", ".join(
            f"coalesce(array_agg(DISTINCT {field}) FILTER (WHERE {field} IS NOT NULL), '{{}}') "
            f"AS {name}"
            for field, name in zip(EXACT, ProjectFacets.model_fields, strict=True)
        )
        facets = conn.execute(text(f"SELECT {columns} FROM core.projects WHERE is_listed"))
        facets = ProjectFacets.model_validate(dict(facets.mappings().one()))
    return ProjectPage(items=items, total=total, page=page, page_size=page_size, facets=facets)


@router.get("/projects/summary")
def summarise_projects(filters: Filters) -> ProjectSummary:
    """Totals for the filtered projects. Doubtful amounts are counted, never added."""
    with get_engine().connect() as conn:
        totals = conn.execute(text(f"SELECT {TOTALS} FROM core.projects {WHERE}"), filters)
        totals = ProjectTotals.model_validate(dict(totals.mappings().one()))
        districts = conn.execute(
            text(f"""
                SELECT district, {TOTALS} FROM core.projects {WHERE}
                GROUP BY district ORDER BY count(*) DESC, district
            """),
            filters,
        ).mappings()
        return ProjectSummary(
            **totals.model_dump(),
            districts=[DistrictTotals.model_validate(dict(row)) for row in districts],
        )


@router.get("/projects/{project_id}")
def get_project(project_id: FilterText) -> ProjectDetail:
    with get_engine().connect() as conn:
        row = (
            conn.execute(
                text(f"""
                    SELECT p.*, {LATEST_PROGRESS}, (
                      SELECT count(*) FROM core.projects o
                      WHERE o.project_code = p.project_code AND o.is_listed AND o.id <> p.id
                    ) AS same_code_count
                    FROM core.projects p WHERE source_record_id = :id AND is_listed
                """),
                {"id": project_id},
            )
            .mappings()
            .first()
        )
        if row is None:
            raise HTTPException(404, "Project not found")
        # Offices often file the same report several times on one day.
        updates = conn.execute(
            text("""
                SELECT approve_date, phase, progress_status FROM core.project_updates
                WHERE project_id = :id GROUP BY 1, 2, 3
                ORDER BY approve_date DESC NULLS LAST, max(source_record_id::bigint) DESC
            """),
            {"id": row["id"]},
        ).mappings()
        updates = [ProjectUpdate.model_validate(dict(update)) for update in updates]
    return ProjectDetail.model_validate(
        {**_fields(row), "updates": updates, "meta": RecordResponseMeta.from_row(row)}
    )


CSV_COLUMNS = (
    "source_record_id",
    "project_code",
    "project_name",
    "department",
    "district",
    "sector",
    "status",
    "financial_year",
    "source_of_funding",
    "amount_unit",
    "approved_project_cost",
    "fund_utilized",
    "amounts_doubtful",
    "project_start_date",
    "listed_on",
    "latest_update_date",
    "latest_progress",
    "source_url",
    "fetched_at",
)


def _cell(value: object) -> object:
    """Text that a spreadsheet would run as a formula is quoted, so it stays text."""
    if isinstance(value, str) and value[:1] in ("=", "+", "-", "@", "\t", "\r"):
        return f"'{value}"
    return value


@router.get("/export/projects.csv", response_class=Response)
def export_projects(filters: Filters) -> Response:
    with get_engine().connect() as conn:
        rows = conn.execute(
            text(f"SELECT p.*, {LATEST_PROGRESS} FROM core.projects p {WHERE} {ORDER}"), filters
        )
        rows = rows.mappings().all()
    out = io.StringIO()
    writer = csv.writer(out)
    writer.writerow([*CSV_COLUMNS, "source_name", "disclaimer"])
    disclaimer = get_settings().disclaimer_text
    for row in rows:
        cells = [_cell(row[column]) for column in CSV_COLUMNS]
        writer.writerow([*cells, source_name(row["source_id"]), disclaimer])
    return Response(
        "\ufeff" + out.getvalue(),  # The mark tells Excel that the file is UTF-8.
        media_type="text/csv; charset=utf-8",
        headers={
            "Content-Disposition": f'attachment; filename="manipur-projects-{date.today()}.csv"'
        },
    )
