from fastapi import APIRouter, HTTPException
from sqlalchemy import text

from app.db import get_engine
from app.schemas.common import FilterText, PageNumber, PageSize, RecordMeta, RecordResponseMeta
from app.schemas.schemes import (
    Category,
    CategoryList,
    CategoryRef,
    Level,
    Scheme,
    SchemeDetail,
    SchemeFacets,
    SchemePage,
)

router = APIRouter(prefix="/schemes", tags=["schemes"])

# A source page that changed after the scheme was last verified needs another look.
SELECT = """
    SELECT s.*, c.slug AS category_slug, c.name AS category_name,
           EXISTS (
             SELECT 1 FROM ops.link_status l
             WHERE l.url IN (s.source_url, s.official_page_url) AND l.changed_at IS NOT NULL
               AND (s.last_verified IS NULL
                    OR s.last_verified < (l.changed_at AT TIME ZONE 'Asia/Kolkata')::date)
           ) AS source_changed
    FROM core.schemes s JOIN core.scheme_categories c ON c.id = s.category_id
"""
# The first q condition repeats the expression of the full-text index. The second finds parts
# of words in the name.
WHERE = """
    WHERE (CAST(:category AS text) IS NULL OR c.slug = :category)
      AND (CAST(:department AS text) IS NULL OR s.department = :department)
      AND (CAST(:level AS text) IS NULL OR s.level = :level)
      AND (CAST(:q AS text) IS NULL
           OR to_tsvector('english', s.scheme_name || ' ' || coalesce(s.eligibility,''))
              @@ websearch_to_tsquery('english', :q)
           OR strpos(lower(s.scheme_name), lower(:q)) > 0)
"""


def _fields(row: dict) -> dict:
    return {**row, "category": CategoryRef(slug=row["category_slug"], name=row["category_name"])}


@router.get("")
def list_schemes(
    category: FilterText | None = None,
    department: FilterText | None = None,
    level: Level | None = None,
    q: FilterText | None = None,
    page: PageNumber = 1,
    page_size: PageSize = 20,
) -> SchemePage:
    params = {
        "category": category or None,
        "department": department or None,
        "level": level,
        "q": (q or "").strip() or None,
    }
    with get_engine().connect() as conn:
        total = conn.execute(
            text(
                "SELECT count(*) FROM core.schemes s "
                f"JOIN core.scheme_categories c ON c.id = s.category_id {WHERE}"
            ),
            params,
        ).scalar_one()
        rows = conn.execute(
            text(f"{SELECT} {WHERE} ORDER BY s.scheme_name, s.id LIMIT :limit OFFSET :offset"),
            {**params, "limit": page_size, "offset": (page - 1) * page_size},
        ).mappings()
        items = [
            Scheme.model_validate({**_fields(row), "meta": RecordMeta.from_row(row)})
            for row in rows
        ]
        departments = conn.execute(
            text("""
                SELECT DISTINCT department FROM core.schemes
                WHERE department IS NOT NULL ORDER BY 1
            """)
        ).scalars()
        facets = SchemeFacets(departments=list(departments))
    return SchemePage(items=items, total=total, page=page, page_size=page_size, facets=facets)


@router.get("/categories")
def list_categories() -> CategoryList:
    with get_engine().connect() as conn:
        rows = conn.execute(
            text("""
                SELECT c.slug, c.name, c.description, count(s.id) AS scheme_count
                FROM core.scheme_categories c LEFT JOIN core.schemes s ON s.category_id = c.id
                GROUP BY c.id ORDER BY c.id
            """)
        ).mappings()
        return CategoryList(items=[Category.model_validate(dict(row)) for row in rows])


@router.get("/{slug}")
def get_scheme(slug: FilterText) -> SchemeDetail:
    with get_engine().connect() as conn:
        row = (
            conn.execute(text(f"{SELECT} WHERE s.slug = :slug"), {"slug": slug}).mappings().first()
        )
    if row is None:
        raise HTTPException(404, "Scheme not found")
    return SchemeDetail.model_validate({**_fields(row), "meta": RecordResponseMeta.from_row(row)})
