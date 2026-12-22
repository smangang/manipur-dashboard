import csv
import io
from dataclasses import replace
from datetime import UTC, date, datetime
from decimal import Decimal

import httpx
import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from pandera.errors import SchemaErrors
from sqlalchemy import text

from app.config import BACKEND_DIR, Settings
from app.main import app
from ingestion import http
from ingestion.connectors import darpan_project_updates, darpan_projects
from ingestion.contract import RawDocument
from ingestion.http import PoliteClient
from ingestion.parsers.darpan import parse_amount, parse_day
from ingestion.registry import load_registry
from ingestion.validators.projects import amounts_doubtful

FIXTURES = BACKEND_DIR / "tests/fixtures"
PAGES = [(FIXTURES / f"darpan_projects/page-{n}.html").read_bytes() for n in (1, 2)]
UPDATES = (FIXTURES / "darpan_project_updates/updates.html").read_bytes()
NOW = datetime(2026, 12, 22, tzinfo=UTC)
client = TestClient(app)


def raw(source_id, body, *more):
    page = RawDocument(source_id, "https://a.test/list?page=1", NOW, body, "text/html", 200)
    return replace(page, attachments=tuple(replace(page, body=b) for b in more))


def project_rows(*bodies):
    document = raw("darpan_projects", *(bodies or PAGES))
    return darpan_projects.validate(darpan_projects.parse(document)).rows


def update_rows(body=UPDATES):
    document = raw("darpan_project_updates", body)
    return darpan_project_updates.validate(darpan_project_updates.parse(document)).rows


@pytest.fixture
def loaded(engine):
    with engine.begin() as conn:
        assert darpan_projects.load(project_rows(), conn) == 4
        assert darpan_project_updates.load(update_rows(), conn) == 4
    return engine


def get(path, **params):
    response = client.get(f"/api/v1{path}", params=params)
    assert response.status_code == 200, response.text
    body = response.json()
    assert "not affiliated" in body["meta"]["disclaimer"]
    return body


def ids(body):
    return [item["id"] for item in body["items"]]


def test_projects_are_parsed_across_pages():
    rows = {row["source_record_id"]: row for row in project_rows()}
    assert list(rows) == ["104", "103", "102", "101"]
    first = rows["104"]
    assert (first["project_name"], first["district"]) == ("Test Road & Drain", "Imphal West")
    assert (first["approved_project_cost"], first["fund_utilized"]) == (
        Decimal("290.00"),
        Decimal("100.5"),
    )
    assert (first["listed_on"], first["project_start_date"]) == (
        date(2026, 12, 18),
        date(2026, 11, 11),
    )
    assert first["source_url"] == "https://a.test/project/report/104"
    # Blank and dash cells are unknown, not empty text.
    assert rows["103"]["sector"] is rows["103"]["project_start_date"] is None
    assert first["physical_progress"] is None


def test_a_partial_read_is_refused():
    with pytest.raises(ValueError, match="read 3 of the 4 projects"):
        project_rows(PAGES[0])


@pytest.mark.parametrize(
    "body",
    [b"<p>Under maintenance</p>", PAGES[0].replace(b"in Lakhs", b"in Crores")],
)
def test_a_changed_layout_or_unit_fails_loudly(body):
    with pytest.raises(ValueError, match="layout may have changed"):
        project_rows(body)


@pytest.mark.parametrize(
    ("value", "expected"),
    [("1,200.50", Decimal("1200.50")), ("0", Decimal(0)), ("12 lakh", None), (None, None)],
)
def test_amounts_are_never_guessed(value, expected):
    assert parse_amount(value) == expected


def test_dates_in_both_formats():
    assert parse_day("05/01/2026") == parse_day("2026-01-05") == date(2026, 1, 5)
    assert parse_day("0000-00-00") is parse_day(None) is None


@pytest.mark.parametrize(
    ("cost", "used", "expected"),
    [
        ("9999.99", "0", False),
        ("10000", "0", True),
        ("5", "10000", True),
        ("5", "50", False),
        ("5", "50.01", True),
        (None, None, False),
        ("0", "5", False),
    ],
)
def test_doubtful_amounts(cost, used, expected):
    assert amounts_doubtful(cost and Decimal(cost), used and Decimal(used)) is expected


def test_odd_values_are_reported_and_kept():
    report = darpan_projects.validate(darpan_projects.parse(raw("darpan_projects", *PAGES)))
    assert len(report.rows) == 4 and len(report.warnings) == 3
    assert [r["source_record_id"] for r in report.rows if r["amounts_doubtful"]] == ["102"]
    assert report.rows[2]["approved_project_cost"] == Decimal("200000.00")


@pytest.mark.parametrize(
    "bad", [{"fund_utilized": Decimal(-1)}, {"project_name": ""}, {"source_url": "http://a.test"}]
)
def test_invalid_rows_are_rejected(bad):
    rows = darpan_projects.parse(raw("darpan_projects", *PAGES))
    with pytest.raises(SchemaErrors):
        darpan_projects.validate([{**rows[0], **bad}])


def fetch_with(monkeypatch, source_id, respond):
    """Run a connector's fetch against respond(page number). Returns (document, pages asked)."""
    asked = []

    def handler(request):
        if request.url.path == "/robots.txt":
            return httpx.Response(404)
        asked.append(int(request.url.params["page"]))
        assert request.url.params["per-page"] == "50"
        return respond(asked[-1], len(asked))

    fake = PoliteClient(Settings(), httpx.MockTransport(handler), sleep=lambda _: None)
    monkeypatch.setattr(http, "PoliteClient", lambda: fake)
    connector = {
        "darpan_projects": darpan_projects,
        "darpan_project_updates": darpan_project_updates,
    }[source_id]
    return connector.fetch(load_registry()[source_id]), asked


def test_every_page_is_fetched(monkeypatch):
    body = PAGES[0].replace(b"of <b>4</b>", b"of <b>1,120</b>")
    document, asked = fetch_with(
        monkeypatch, "darpan_projects", lambda page, _: httpx.Response(200, content=body)
    )
    assert asked == list(range(1, 24))
    assert len(document.attachments) == 22


def paged_source():
    return load_registry()["darpan_projects"]


def paged(responses, waits):
    replies = iter(responses)

    def handler(request):
        return httpx.Response(404) if request.url.path == "/robots.txt" else next(replies)

    fake = PoliteClient(Settings(), httpx.MockTransport(handler), sleep=lambda _: None)
    url = str(paged_source().url)
    return http.fetch_paged(
        paged_source(), lambda n: f"{url}?page={n}", lambda _: 2, client=fake, sleep=waits.append
    )


def test_a_brief_outage_is_waited_out():
    waits = []
    ok = httpx.Response(200, content=b"x")
    document = paged([ok, httpx.Response(503), httpx.Response(200, content=b"y")], waits)
    assert document.attachments[0].body == b"y" and waits == [30]


def test_a_lasting_outage_or_a_refusal_stops_the_run():
    waits = []
    with pytest.raises(httpx.HTTPError, match="HTTP 503"):
        paged([httpx.Response(503)] * 3, waits)
    assert waits == [30, 120]
    with pytest.raises(httpx.HTTPError, match="HTTP 403"):
        paged([httpx.Response(403)], waits)
    assert len(waits) == 2


def test_later_update_runs_stop_at_updates_already_held(loaded, monkeypatch):
    many = UPDATES.replace(b"of <b>4</b>", b"of <b>500</b>")
    old = many.replace(b"20/12/2026", b"01/12/2026").replace(
        b"<td></td></tr>", b"<td>01/12/2026</td></tr>"
    )

    def respond(page, _):
        return httpx.Response(200, content=old if page >= 3 else many)

    assert fetch_with(monkeypatch, "darpan_project_updates", respond)[1] == [1, 2, 3]
    with loaded.begin() as conn:
        conn.execute(text("DELETE FROM core.project_updates"))
    assert len(fetch_with(monkeypatch, "darpan_project_updates", respond)[1]) == 10


def test_updates_attach_only_to_a_certain_match(loaded):
    with loaded.connect() as conn:
        found = conn.execute(
            text("""
                SELECT u.source_record_id, p.source_record_id
                FROM core.project_updates u LEFT JOIN core.projects p ON p.id = u.project_id
                ORDER BY 1
            """)
        ).all()
    # 902 shares its code with two projects, and only the name tells them apart.
    assert found == [("901", None), ("902", "102"), ("903", "104"), ("904", "104")]


def test_an_update_that_fits_two_projects_stays_unattached(loaded):
    rows = project_rows()
    twin = {**rows[2], "source_record_id": "999"}
    with loaded.begin() as conn:
        darpan_projects.load([*rows, twin], conn)
        linked = conn.execute(
            text("SELECT project_id FROM core.project_updates WHERE source_record_id = '902'")
        ).scalar_one()
        latest = conn.execute(
            text("SELECT latest_update_date FROM core.projects WHERE source_record_id = '102'")
        ).scalar_one()
    assert linked is None and latest is None


def test_reload_updates_in_place_and_hides_projects_the_site_dropped(loaded):
    rows = project_rows()
    with loaded.begin() as conn:
        conn.execute(
            text("""
                UPDATE core.projects SET is_verified = true, project_name = 'Checked'
                WHERE source_record_id = '103'
            """)
        )
        changed = [{**rows[0], "fund_utilized": Decimal("150")}, *rows[1:3]]
        assert darpan_projects.load(changed, conn) == 2
    assert get("/projects", status="all")["total"] == 3
    assert get("/projects/104")["fund_utilized"] == 150
    assert get("/projects/103")["project_name"] == "Checked"
    assert client.get("/api/v1/projects/101").status_code == 404
    with loaded.begin() as conn:
        darpan_projects.load(rows, conn)
    assert get("/projects", status="all")["total"] == 4


def test_ongoing_projects_are_listed_by_default_newest_first(loaded):
    body = get("/projects")
    assert ids(body) == ["104", "103", "102"]
    assert body["items"][0]["meta"]["source_url"].endswith("/project/report/104")
    assert body["items"][0]["latest_update_date"] == "2026-12-20"
    assert [i["latest_progress"] for i in body["items"]] == ["in progress", None, "50%"]
    assert ids(get("/projects", status="Completed")) == ["101"]
    assert ids(get("/projects", page=2, page_size=2)) == ["102"]


def test_an_undated_report_is_still_the_latest_if_it_is_the_only_one(loaded):
    with loaded.begin() as conn:
        rows = [{**row, "approve_date": None} for row in update_rows() if row["phase"] == "nil"]
        darpan_project_updates.load(rows, conn)
    item = get("/projects", q="pump b")["items"][0]
    assert (item["latest_progress"], item["latest_update_date"]) == ("50%", None)


def test_project_count_equals_the_unique_ids_loaded(loaded):
    with loaded.connect() as conn:
        unique = conn.execute(
            text("SELECT count(DISTINCT source_record_id) FROM core.projects WHERE is_listed")
        ).scalar_one()
    modules = get("/meta/freshness")["modules"]
    shown = next(m["record_count"] for m in modules if m["module"] == "projects")
    assert get("/projects", status="all")["total"] == unique == shown == 4


@pytest.mark.parametrize(
    ("params", "expected"),
    [
        ({"department": "PHED"}, ["103", "102"]),
        ({"district": "Imphal West"}, ["104"]),
        ({"sector": "Connectivity"}, ["104"]),
        ({"financial_year": "2026-2027"}, ["104"]),
        ({"source_of_funding": "NEC", "district": "Thoubal"}, ["103"]),
        ({"q": "pump b"}, ["102"]),
        ({"q": "t/same"}, ["103", "102"]),
        ({"q": "%"}, []),
        ({"q": " ", "district": ""}, ["104", "103", "102"]),
    ],
)
def test_filters(loaded, params, expected):
    assert ids(get("/projects", **params)) == expected
    assert get("/projects/summary", **params)["project_count"] == len(expected)


def test_facets(loaded):
    facets = get("/projects")["facets"]
    assert facets["departments"] == ["PHED", "PWD"]
    assert facets["financial_years"] == ["2016-2017", "2025-2026", "2026-2027"]
    assert facets["sources_of_funding"] == ["NEC", "Others", "State Plan"]


def test_summary_leaves_out_doubtful_amounts(loaded):
    body = get("/projects/summary")
    assert (body["project_count"], body["counted"], body["doubtful"]) == (3, 2, 1)
    assert (body["approved_project_cost"], body["fund_utilized"]) == (300, 112.5)
    assert body["utilisation_pct"] == 37.5
    districts = {d["district"]: d for d in body["districts"]}
    assert districts["Kakching"]["counted"] == 0
    assert districts["Kakching"]["approved_project_cost"] is None
    assert get("/projects/summary", q="nothing")["approved_project_cost"] is None


def test_detail_has_updates_without_repeats(loaded):
    body = get("/projects/104")
    assert body["updates"] == [
        {"approve_date": "2026-12-20", "phase": "Phase I", "progress_status": "in progress"}
    ]
    assert body["same_code_count"] == 0
    other = get("/projects/102")
    assert (other["same_code_count"], other["amounts_doubtful"]) == (1, True)
    assert other["approved_project_cost"] == 200000


def test_unknown_and_bad_requests(engine):
    assert client.get("/api/v1/projects/1").status_code == 404
    assert client.get("/api/v1/projects?status=x").status_code == 422
    assert get("/projects")["total"] == 0


def test_csv_matches_the_filters_and_is_safe_to_open(loaded):
    with loaded.begin() as conn:
        conn.execute(
            text("""
                UPDATE core.projects SET project_name = '=HYPERLINK("x")'
                WHERE source_record_id = '103'
            """)
        )
    response = client.get("/api/v1/export/projects.csv", params={"department": "PHED"})
    assert response.headers["content-type"].startswith("text/csv")
    rows = list(csv.DictReader(io.StringIO(response.content.decode("utf-8-sig"))))
    assert [row["source_record_id"] for row in rows] == ["103", "102"]
    assert rows[0]["project_name"] == '\'=HYPERLINK("x")'
    assert rows[1]["amounts_doubtful"] == "True"
    assert (
        rows[1]["source_url"].startswith("https://") and "not affiliated" in rows[1]["disclaimer"]
    )


def test_migration_can_be_undone(engine):
    config = Config(BACKEND_DIR / "alembic.ini")
    command.downgrade(config, "0002")
    command.upgrade(config, "head")
