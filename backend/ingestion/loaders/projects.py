"""Loads projects and their updates. Safe to run repeatedly."""

from sqlalchemy import Connection, text

PROJECT_FIELDS = (
    "project_code",
    "project_name",
    "department",
    "district",
    "sector",
    "amount_unit",
    "approved_project_cost",
    "fund_utilized",
    "amounts_doubtful",
    "source_of_funding",
    "physical_progress",
    "financial_progress",
    "status",
    "financial_year",
    "project_start_date",
    "listed_on",
    "source_url",
    "fetched_at",
)
UPDATE_FIELDS = (
    "project_code",
    "project_name",
    "department",
    "district",
    "phase",
    "progress_status",
    "approve_date",
    "source_url",
    "fetched_at",
)


def _upsert(conn: Connection, table: str, fields: tuple[str, ...], rows: list[dict]) -> int:
    """Insert or update by the site's own id. Rows a person has verified are left untouched."""
    columns = ("source_id", "source_record_id", *fields)
    return conn.execute(
        text(f"""
            INSERT INTO {table} AS t ({", ".join(columns)})
            VALUES ({", ".join(f":{column}" for column in columns)})
            ON CONFLICT (source_id, source_record_id) DO UPDATE SET
              {", ".join(f"{field} = excluded.{field}" for field in fields)}, updated_at = now()
            WHERE NOT t.is_verified
        """),
        rows,
    ).rowcount


def link_updates(conn: Connection) -> None:
    """Attach each update to its project.

    Updates carry no project id. A code can belong to several projects, so the name, department
    and district must match too, and an update that still fits more than one stays unattached.
    """
    conn.execute(
        text("""
            UPDATE core.project_updates u SET project_id = m.project_id
            FROM (
              SELECT u.id, CASE WHEN count(p.id) = 1 THEN min(p.id::text)::uuid END AS project_id
              FROM core.project_updates u LEFT JOIN core.projects p
                ON p.is_listed AND p.project_code = u.project_code
               AND p.project_name = u.project_name
               AND p.department IS NOT DISTINCT FROM u.department
               AND p.district IS NOT DISTINCT FROM u.district
              GROUP BY u.id
            ) m
            WHERE m.id = u.id AND u.project_id IS DISTINCT FROM m.project_id
        """)
    )
    conn.execute(
        text("""
            UPDATE core.projects p SET latest_update_date = l.latest
            FROM (
              SELECT p.id, max(u.approve_date) AS latest
              FROM core.projects p LEFT JOIN core.project_updates u ON u.project_id = p.id
              GROUP BY p.id
            ) l
            WHERE l.id = p.id AND p.latest_update_date IS DISTINCT FROM l.latest
        """)
    )


def load_projects(rows: list[dict], conn: Connection) -> int:
    """Load a complete list. Projects the site no longer lists are kept but not shown."""
    if not rows:
        return 0
    written = _upsert(conn, "core.projects", PROJECT_FIELDS, rows)
    conn.execute(
        text("""
            UPDATE core.projects SET is_listed = (source_record_id = ANY(:ids))
            WHERE source_id = :source_id AND is_listed <> (source_record_id = ANY(:ids))
        """),
        {"source_id": rows[0]["source_id"], "ids": [row["source_record_id"] for row in rows]},
    )
    link_updates(conn)
    return written


def load_updates(rows: list[dict], conn: Connection) -> int:
    if not rows:
        return 0
    written = _upsert(conn, "core.project_updates", UPDATE_FIELDS, rows)
    link_updates(conn)
    return written
