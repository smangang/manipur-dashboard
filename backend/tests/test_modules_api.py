import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text

from app.main import app
from ingestion.registry import load_registry
from ingestion.seed import seed

client = TestClient(app)
TODAY = "(now() AT TIME ZONE 'Asia/Kolkata')::date"


def get(path, **params):
    response = client.get(f"/api/v1{path}", params=params)
    assert response.status_code == 200, response.text
    body = response.json()
    assert "not affiliated" in body["meta"]["disclaimer"]
    return body


@pytest.fixture
def seeded(engine):
    with engine.begin() as conn:
        seed(conn, load_registry())
    return engine


@pytest.fixture
def jobs(seeded):
    with seeded.begin() as conn:
        conn.execute(
            text(f"""
                INSERT INTO core.jobs
                  (post_name, department, district, qualification, last_date, source_id, source_url)
                SELECT name, dept, district, qualification, {TODAY} + days, 'mpsc_advertisements',
                       'https://a.test/'
                FROM (VALUES ('Later', 'Health', 'Thoubal', 'Degree', 30),
                             ('Soon', 'Health', 'Kakching', 'Class X', 7),
                             ('Today', 'Power', NULL, NULL, 0),
                             ('Undated', NULL, NULL, NULL, NULL),
                             ('Old', 'Power', NULL, NULL, -9),
                             ('Older', 'Power', NULL, NULL, -90)
                ) v (name, dept, district, qualification, days)
            """)
        )


def names(body, field="post_name"):
    return [item[field] for item in body["items"]]


def test_schemes_are_paged_with_provenance(seeded):
    body = get("/schemes", page_size=50)
    assert (body["total"], len(body["items"])) == (60, 50)
    assert len(get("/schemes", page_size=50, page=2)["items"]) == 10
    for item in body["items"]:
        assert item["meta"]["source_url"].startswith("https://")
        assert item["meta"]["fetched_at"] and item["meta"]["source_name"]
        assert item["last_verified"] is None and item["meta"]["is_verified"] is False
    assert "Department of Agriculture" in body["facets"]["departments"]


def test_scheme_filters(seeded):
    for params in ({"category": "disability"}, {"level": "state"}, {"q": "pension"}):
        assert 0 < get("/schemes", **params)["total"] < 60
    assert {i["category"]["slug"] for i in get("/schemes", category="disability")["items"]} == {
        "disability"
    }
    department = get("/schemes", department="Department of Fisheries")
    assert {i["department"] for i in department["items"]} == {"Department of Fisheries"}
    assert get("/schemes", category="none")["total"] == 0


@pytest.mark.parametrize("q", ["CMHT", "hakshel", "ration OR hawkers"])
def test_scheme_search_finds_words_parts_and_eligibility(seeded, q):
    assert "chief-minister-gi-hakshelgi-tengbang-cmht" in names(get("/schemes", q=q), "slug")


@pytest.mark.parametrize("q", ["%", "'", "((", '"', "a & | !"])
def test_scheme_search_survives_punctuation(seeded, q):
    get("/schemes", q=q)


def test_blank_filters_are_ignored(seeded):
    assert get("/schemes", q=" ", category="", department="")["total"] == 60


def test_categories_count_every_scheme(seeded):
    items = get("/schemes/categories")["items"]
    assert len(items) == 11
    assert sum(item["scheme_count"] for item in items) == 60


def test_scheme_detail_and_not_found(seeded):
    body = get("/schemes/chief-minister-gi-hakshelgi-tengbang-cmht")
    assert "Rs 2 lakh" in body["review_note"]
    assert body["category"] == {"slug": "health", "name": "Health"}
    assert client.get("/api/v1/schemes/none").status_code == 404


@pytest.mark.parametrize(
    "path", ["/schemes?level=x", "/schemes?page=0", "/schemes?q=%00", "/jobs?status=x", "/jobs/1"]
)
def test_bad_parameters_are_rejected(path):
    assert client.get(f"/api/v1{path}").status_code == 422


def test_jobs_are_empty_until_a_source_is_read(seeded):
    assert get("/jobs")["total"] == 0


def test_active_jobs_sort_by_last_date_and_old_ones_are_archived(jobs):
    assert names(get("/jobs")) == ["Today", "Soon", "Later", "Undated"]
    assert names(get("/jobs", status="expired")) == ["Old", "Older"]


def test_expiring_jobs_close_within_seven_days(jobs):
    assert names(get("/jobs/expiring")) == ["Today", "Soon"]


def test_job_filters_and_facets(jobs):
    assert names(get("/jobs", department="Health", district="Thoubal")) == ["Later"]
    assert names(get("/jobs", qualification="class x")) == ["Soon"]
    assert names(get("/jobs", q="LATE")) == ["Later"]
    assert get("/jobs")["facets"] == {
        "departments": ["Health", "Power"],
        "districts": ["Kakching", "Thoubal"],
    }


def test_job_detail_and_not_found(jobs):
    job = get("/jobs")["items"][0]
    assert get(f"/jobs/{job['id']}")["post_name"] == "Today"
    assert client.get("/api/v1/jobs/00000000-0000-0000-0000-000000000000").status_code == 404


def module(name):
    return next(m for m in get("/meta/freshness")["modules"] if m["module"] == name)


def test_freshness_flags_follow_runs(seeded):
    assert {m["module"] for m in get("/meta/freshness")["modules"]} == {
        "schemes",
        "jobs",
        "mgnrega",
        "projects",
    }
    schemes = module("schemes")
    assert (schemes["record_count"], schemes["automated"]) == (60, False)
    assert schemes["newest_record_at"] and schemes["last_success_at"] is None
    assert "empSc_notices" in module("jobs")["stale_sources"]
    with seeded.begin() as conn:
        conn.execute(
            text("""
                UPDATE ops.data_freshness SET last_success_at = now()
                WHERE module = 'jobs' AND source_id <> 'mssc_notices'
            """)
        )
        conn.execute(
            text("""
                INSERT INTO ops.ingestion_runs (source_id, started_at, status, error) VALUES
                ('mssc_notices', now(), 'failed', E'Boom\\n[SQL: secret]')
            """)
        )
    jobs = module("jobs")
    assert jobs["stale_sources"] == jobs["failed_sources"] == ["mssc_notices"]
    source = next(s for s in get("/meta/sources")["items"] if s["id"] == "mssc_notices")
    assert source["last_run"]["error"] == "Boom"


def test_sources_report_robots_and_terms(seeded):
    items = get("/meta/sources")["items"]
    assert len(items) == len(load_registry())
    assert all(i["robots_status"] and i["tos_status"] and i["url"] for i in items)
    assert [i["id"] for i in items if i["enabled"]] == [
        s.id for s in load_registry().values() if s.enabled
    ]
