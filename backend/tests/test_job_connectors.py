import hashlib
from dataclasses import replace
from datetime import UTC, date, datetime

import httpx
import pytest
from sqlalchemy import text

from app.config import BACKEND_DIR, Settings
from ingestion import http
from ingestion.connectors import empSc_notices, mpsc_advertisements
from ingestion.contract import RawDocument
from ingestion.http import FetchNotAllowed, PoliteClient
from ingestion.loaders.jobs import read_advert_readings
from ingestion.parsers.notices import (
    advert_last_date,
    is_vacancy_notice,
    parse_date,
    pdf_text,
    title_vacancies,
)
from ingestion.registry import load_registry

FIXTURES = BACKEND_DIR / "tests/fixtures"
NOW = datetime(2026, 1, 1, tzinfo=UTC)
PDF = (FIXTURES / "mpsc_advertisements/advert-a.pdf").read_bytes()
LIST = (FIXTURES / "mpsc_advertisements/adverts.html").read_bytes()


def raw(source_id, body, url="https://a.test/list.html", **extra):
    return RawDocument(source_id, url, NOW, body, "text/html", 200, **extra)


def notices(body=None):
    return raw("empSc_notices", body or (FIXTURES / "empSc_notices/notices.html").read_bytes())


def adverts(status=200):
    document = RawDocument(
        "mpsc_advertisements",
        "https://a.test/docs/advert-a.pdf",
        NOW,
        PDF,
        "application/pdf",
        status,
    )
    return raw("mpsc_advertisements", LIST, attachments=(document,))


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        ("05-01-2026", date(2026, 1, 5)),
        ("5/1/2026", date(2026, 1, 5)),
        ("5 . 1 . 2026", date(2026, 1, 5)),
        ("21st August, 2026", date(2026, 8, 21)),
        ("05-Jan-2026", date(2026, 1, 5)),
        ("31-02-2026", None),
        ("to be announced", None),
        ("", None),
        (None, None),
    ],
)
def test_dates_are_read_day_first(value, expected):
    assert parse_date(value) == expected


@pytest.mark.parametrize(
    "title",
    [
        "Result of Assistant Engineer",
        "List of eligible candidates",
        "Interview schedule for Lecturer",
        "Admit Card for MCS (Prelims)",
    ],
)
def test_notices_about_applicants_are_not_vacancies(title):
    assert not is_vacancy_notice(title)


def test_notice_table_is_parsed():
    first, second = empSc_notices.parse(notices())
    assert first["post_name"] == "Test Post A"
    assert first["notification_date"] == date(2000, 1, 1)
    assert first["last_date"] == date(2000, 1, 31)
    assert not first["needs_review"]
    assert second["last_date"] is None and second["needs_review"]


def test_notice_table_skips_results():
    body = notices().body.replace(b"Test Post B", b"Result of Test Post B")
    assert [j["post_name"] for j in empSc_notices.parse(notices(body))] == ["Test Post A"]


@pytest.mark.parametrize("connector", [empSc_notices, mpsc_advertisements])
def test_a_changed_layout_fails_loudly(connector):
    with pytest.raises(ValueError, match="layout may have changed"):
        connector.parse(raw("x", b"<p>Under maintenance</p>"))


def test_adverts_are_parsed_from_the_list_and_pdf():
    first, second = mpsc_advertisements.parse(adverts())
    assert first["post_name"] == "Advt. No. 1/2000: Recruitment of 12 posts of Test Post A"
    assert first["notification_url"] == "https://a.test/docs/advert-a.pdf"
    assert first["apply_url"] == "https://apply.test"
    assert (first["last_date"], first["vacancies"]) == (date(2000, 1, 31), 12)
    assert first["needs_review"]  # A date read by machine still needs a person.
    # No PDF was read for the second, so its facts stay unknown.
    assert (second["last_date"], second["vacancies"], second["needs_review"]) == (None, None, True)


def test_a_reading_applies_only_to_the_exact_document(monkeypatch):
    digest = hashlib.sha256(PDF).hexdigest()
    reading = {"department": "Test", "last_date": date(2000, 2, 1), "vacancies": 3}
    monkeypatch.setattr(mpsc_advertisements, "read_advert_readings", lambda: {digest: reading})
    job = mpsc_advertisements.parse(adverts())[0]
    assert (job["last_date"], job["vacancies"], job["needs_review"]) == (date(2000, 2, 1), 3, False)
    monkeypatch.setattr(mpsc_advertisements, "read_advert_readings", lambda: {"0" * 64: reading})
    assert mpsc_advertisements.parse(adverts())[0]["last_date"] == date(2000, 1, 31)


def test_committed_readings_are_valid():
    readings = read_advert_readings()
    assert len(readings) == 7
    assert all(r["last_date"] > r["notification_date"] for r in readings.values())


def test_a_missing_pdf_is_not_read():
    assert mpsc_advertisements.parse(adverts(status=404))[0]["last_date"] is None


@pytest.mark.parametrize(
    ("content", "expected"),
    [
        (
            "STARTING AND CLOSING DATE FOR SUBMISSION OF ONLINE APPLICATION: apply at the site "
            "w.e.f. 7th February, 2026 to 05:30 PM of 28th February, 2026 after which",
            date(2026, 2, 28),
        ),
        ("w.e.f. 28.09.2026, to 11:59 PM of 18.10.2026 after", date(2026, 10, 18)),
        ("w.e.f. 29th December 2025\nupto 11:59 PM of 26th January, 2026", date(2026, 1, 26)),
        ("The last date is 31-01-2026.", date(2026, 1, 31)),
        ("Last date to apply: 01-02-2026. Last date for fees: 05-02-2026.", None),
        ("Closing date to be announced. Dated 01-02-2026", None),
    ],
)
def test_last_date_in_advert_text(content, expected):
    assert advert_last_date(content) == expected


def test_vacancies_come_from_an_unambiguous_title():
    assert title_vacancies("Recruitment of 419 posts of Assistant Professor") == 419
    assert title_vacancies("Recruitment of 1 post of A and 4 posts of B") is None
    assert title_vacancies("Recruitment of Law Officer") is None


def test_unreadable_pdf_gives_no_text():
    assert pdf_text(b"not a pdf") == ""


def test_only_vacancy_pdfs_on_the_cleared_host_are_fetched(monkeypatch):
    source = load_registry()["mpsc_advertisements"]
    source = source.model_copy(update={"enabled": True})
    seen = []

    def handler(request):
        seen.append(str(request.url))
        if request.url.path == "/robots.txt":
            return httpx.Response(404)
        body = PDF if request.url.path.endswith(".pdf") else LIST
        return httpx.Response(200, content=body)

    client = PoliteClient(Settings(), httpx.MockTransport(handler), sleep=lambda _: None)
    monkeypatch.setattr(http, "PoliteClient", lambda: client)
    document = mpsc_advertisements.fetch(source)
    assert len(document.attachments) == 2
    assert [url.rsplit("/", 1)[1] for url in seen] == [
        "robots.txt",
        "Recruitment_Advertisement.html",
        "advert-a.pdf",
        "advert-b.pdf",
    ]


def test_disabled_source_is_not_fetched():
    with pytest.raises(FetchNotAllowed, match="disabled"):
        empSc_notices.fetch(load_registry()["empSc_notices"])


def test_duplicates_and_odd_dates_are_reported():
    rows = empSc_notices.parse(notices())
    rows.append(dict(rows[0]))
    rows[1] = {**rows[1], "last_date": date(1999, 1, 1), "needs_review": False}
    report = empSc_notices.validate(rows)
    assert len(report.rows) == 2 and report.rows[1]["needs_review"]
    assert len(report.warnings) == 2


@pytest.mark.parametrize(
    "bad", [{"vacancies": 0}, {"apply_url": "javascript:alert(1)"}, {"last_date": "soon"}]
)
def test_invalid_rows_are_rejected(bad):
    from pandera.errors import SchemaErrors

    row = empSc_notices.parse(notices())[0]
    with pytest.raises(SchemaErrors):
        empSc_notices.validate([{**row, **bad}])


def test_reload_updates_without_duplicates_and_keeps_verified_rows(engine):
    document = adverts()
    rows = mpsc_advertisements.validate(mpsc_advertisements.parse(document)).rows
    with engine.begin() as conn:
        assert mpsc_advertisements.load(rows, conn) == 2
        conn.execute(
            text("UPDATE core.jobs SET is_verified = true, vacancies = 9 WHERE vacancies = 12")
        )
        later = replace(document, fetched_at=datetime(2026, 2, 1, tzinfo=UTC))
        rows = mpsc_advertisements.validate(mpsc_advertisements.parse(later)).rows
        assert mpsc_advertisements.load(rows, conn) == 1
        found = conn.execute(
            text("SELECT vacancies, extract(month FROM fetched_at) FROM core.jobs ORDER BY 1")
        ).all()
    assert found == [(9, 1), (None, 2)]


def test_facts_found_later_update_the_same_notice(engine):
    row = mpsc_advertisements.validate(mpsc_advertisements.parse(adverts())).rows[0]
    with engine.begin() as conn:
        mpsc_advertisements.load([row], conn)
        before = conn.execute(text("SELECT id FROM core.jobs")).scalar_one()
        later = {**row, "department": "Test", "notification_date": date(2000, 1, 1)}
        mpsc_advertisements.load([later], conn)
        found = conn.execute(text("SELECT id, department FROM core.jobs")).one()
    assert tuple(found) == (before, "Test")
