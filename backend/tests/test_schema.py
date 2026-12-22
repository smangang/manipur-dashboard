import pytest
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError

PROVENANCE = {
    "source_id",
    "source_url",
    "fetched_at",
    "effective_date",
    "is_verified",
    "is_derived",
    "created_at",
    "updated_at",
}
SRC = "'s', 'https://a.test/'"


def test_every_core_and_marts_relation_has_provenance(engine):
    with engine.connect() as conn:
        rows = conn.execute(
            text("""
                SELECT table_schema || '.' || table_name, array_agg(column_name::text)
                FROM information_schema.columns
                WHERE table_schema IN ('core', 'marts') GROUP BY 1
            """)
        ).all()
    assert len(rows) == 10
    assert {name: PROVENANCE - set(columns) for name, columns in rows} == {
        name: set() for name, _ in rows
    }


def test_job_status_follows_the_date_in_india(engine):
    today = "(now() AT TIME ZONE 'Asia/Kolkata')::date"
    with engine.begin() as conn:
        conn.execute(
            text(f"""
                INSERT INTO core.jobs (post_name, last_date, source_id, source_url) VALUES
                ('past', {today} - 1, {SRC}), ('today', {today}, {SRC}), ('unknown', NULL, {SRC})
            """)
        )
        statuses = dict(conn.execute(text("SELECT post_name, status FROM marts.jobs")).all())
    assert statuses == {"past": "expired", "today": "active", "unknown": "active"}


@pytest.mark.parametrize(
    "insert",
    [
        f"core.jobs (post_name, source_id, source_url) VALUES ('p', {SRC})",
        "core.mgnrega_financials (scheme, financial_year, district, source_id, source_url) "
        f"VALUES ('MGNREGA', '2024-25', 'd', {SRC})",
        "core.mgnrega_employment (scheme, financial_year, district, source_id, source_url) "
        f"VALUES ('MGNREGA', '2024-25', 'd', {SRC})",
        "core.geo_mapping (district, mapping_source, confidence, boundary_version, source_id, "
        f"source_url) VALUES ('d', 'm', 'validated', '2008', {SRC})",
    ],
)
def test_reloading_a_row_with_blank_keys_does_not_duplicate_it(engine, insert):
    with engine.begin() as conn:
        conn.execute(text(f"INSERT INTO {insert}"))
    with pytest.raises(IntegrityError), engine.begin() as conn:
        conn.execute(text(f"INSERT INTO {insert}"))


def test_projects_may_share_a_code_but_not_a_site_id(engine):
    insert = f"""
        INSERT INTO core.projects
          (source_record_id, project_code, project_name, source_id, source_url)
        VALUES (:id, 'SAME', :name, {SRC})
    """
    with engine.begin() as conn:
        conn.execute(text(insert), [{"id": "1", "name": "a"}, {"id": "2", "name": "b"}])
    with pytest.raises(IntegrityError), engine.begin() as conn:
        conn.execute(text(insert), {"id": "1", "name": "a"})


def test_extreme_project_overspend_is_kept(engine):
    with engine.begin() as conn:
        pct = conn.execute(
            text(f"""
                INSERT INTO core.projects
                  (source_record_id, project_code, project_name, approved_project_cost,
                   fund_utilized, source_id, source_url)
                VALUES ('1', 'p', 'p', 1, 1000000, {SRC}) RETURNING utilisation_pct
            """)
        ).scalar_one()
    assert pct == 100_000_000


def test_staleness_uses_each_source_window(engine):
    with engine.begin() as conn:
        conn.execute(
            text("""
                INSERT INTO ops.data_freshness VALUES
                ('daily', 'jobs', now() - interval '3 days', NULL, 'daily', '2 days'),
                ('weekly', 'jobs', now() - interval '3 days', NULL, 'weekly', '9 days'),
                ('legacy', 'mgnrega', now() - interval '900 days', NULL, NULL, NULL),
                ('never', 'mgnrega', NULL, NULL, NULL, NULL)
            """)
        )
        stale = dict(
            conn.execute(text("SELECT source_id, is_stale FROM ops.data_freshness_status")).all()
        )
    assert stale == {"daily": True, "weekly": False, "legacy": False, "never": True}
