"""MPSC online notices: the public notice table only, never the applicant pages.

Written from a description of the table, because the site's robots.txt answers with an error
and so the page may not be fetched. Compare with the real page before enabling.
"""

from urllib.parse import urljoin

from bs4 import BeautifulSoup, Tag

from ingestion.contract import RawDocument
from ingestion.http import fetch_source
from ingestion.loaders.jobs import load_jobs as load
from ingestion.parsers.notices import clean, is_vacancy_notice, parse_date
from ingestion.registry import SourceConfig
from ingestion.validators.jobs import validate_jobs as validate

__all__ = ["fetch", "parse", "validate", "load"]

# Column heading, lower case and without punctuation -> field. Others, such as the name of the
# authorising officer, are ignored on purpose.
HEADINGS = {
    "subject": "post_name",
    "title": "post_name",
    "subject/title": "post_name",
    "notice date": "notification_date",
    "last date": "last_date",
}


def fetch(source: SourceConfig) -> RawDocument:
    return fetch_source(source)


def _columns(row: Tag) -> dict[str, int]:
    headings = [
        " ".join(cell.get_text(" ").lower().replace(".", "").replace(" / ", "/").split())
        for cell in row.find_all(["th", "td"], recursive=False)
    ]
    return {HEADINGS[text]: i for i, text in enumerate(headings) if text in HEADINGS}


def _notification_url(row: Tag, base: str) -> str | None:
    for link in row.find_all("a", href=True):
        url = urljoin(base, link["href"])
        if url.startswith("https://"):
            return url
    return None


def parse(raw: RawDocument) -> list[dict]:
    soup = BeautifulSoup(raw.body, "lxml")
    for table in soup.find_all("table"):
        header, *rows = table.find_all("tr")
        columns = _columns(header)
        if {"post_name", "notification_date", "last_date"} <= columns.keys():
            break
    else:
        raise ValueError("notice table not found; the page layout may have changed")

    jobs = []
    for row in rows:
        cells = row.find_all("td", recursive=False)
        if len(cells) <= max(columns.values()):
            continue  # Pager and spacer rows.
        values = {field: clean(cells[i].get_text(" ")) for field, i in columns.items()}
        if not values["post_name"] or not is_vacancy_notice(values["post_name"]):
            continue
        last_date = parse_date(values["last_date"])
        jobs.append(
            {
                "post_name": values["post_name"],
                "notification_date": parse_date(values["notification_date"]),
                "last_date": last_date,
                "notification_url": _notification_url(row, raw.url),
                "needs_review": last_date is None,
                "source_id": raw.source_id,
                "source_url": raw.url,
                "fetched_at": raw.fetched_at,
            }
        )
    return jobs
