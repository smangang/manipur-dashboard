"""MPSC recruitment advertisements: a list of adverts, each with a PDF.

Most PDFs are scans. Their closing dates come from seeds/advert_readings.csv, where a reader has
recorded them. Until then the text layer is tried, and the notice is marked needs_review.
"""

import hashlib
import re
from urllib.parse import urljoin, urlsplit

from bs4 import BeautifulSoup

from ingestion.contract import RawDocument
from ingestion.http import fetch_source
from ingestion.loaders.jobs import load_jobs as load
from ingestion.loaders.jobs import read_advert_readings
from ingestion.parsers.notices import (
    advert_last_date,
    clean,
    is_vacancy_notice,
    pdf_text,
    title_vacancies,
)
from ingestion.registry import SourceConfig
from ingestion.validators.jobs import validate_jobs as validate

__all__ = ["fetch", "parse", "validate", "load"]


def _adverts(page: RawDocument, soup: BeautifulSoup) -> list[tuple[str, str]]:
    """(title, PDF URL) for each vacancy advert on the source's own host."""
    adverts = []
    for card in soup.select("li.advertisement-card"):
        number = card.select_one(".advertisement-number")
        title = card.select_one(".advertisement-title")
        link = card.find("a", href=re.compile(r"\.pdf($|[?#])", re.I))
        if not (number and title and link):
            raise ValueError("advert without a number, title or PDF; the layout may have changed")
        url = urljoin(page.url, link["href"])
        name = f"{clean(number.get_text(' '))}: {clean(title.get_text(' '))}"
        if urlsplit(url).netloc == urlsplit(page.url).netloc and is_vacancy_notice(name):
            adverts.append((name, url))
    return adverts


def _apply_url(page: RawDocument, soup: BeautifulSoup) -> str | None:
    link = soup.find("a", href=True, string=re.compile(r"^\s*Apply Online\s*$", re.I))
    url = urljoin(page.url, link["href"]) if link else ""
    return url if url.startswith("https://") else None


def fetch(source: SourceConfig) -> RawDocument:
    def links(page: RawDocument) -> list[str]:
        return [url for _, url in _adverts(page, BeautifulSoup(page.body, "lxml"))]

    return fetch_source(source, find_links=links)


def _facts(title: str, document: RawDocument | None, readings: dict[str, dict]) -> dict:
    facts = {"vacancies": title_vacancies(title), "last_date": None, "needs_review": True}
    if document is None:
        return facts
    reading = readings.get(hashlib.sha256(document.body).hexdigest())
    if reading:
        return {**reading, "needs_review": False}
    return {**facts, "last_date": advert_last_date(pdf_text(document.body))}


def parse(raw: RawDocument) -> list[dict]:
    soup = BeautifulSoup(raw.body, "lxml")
    adverts = _adverts(raw, soup)
    if not adverts:
        raise ValueError("no adverts found; the page layout may have changed")
    readings = read_advert_readings()
    documents = {
        document.url: document
        for document in raw.attachments
        if document.http_status is None or document.http_status < 400
    }
    return [
        {
            "post_name": title,
            **_facts(title, documents.get(url), readings),
            "apply_url": _apply_url(raw, soup),
            "notification_url": url,
            "source_id": raw.source_id,
            "source_url": raw.url,
            "fetched_at": raw.fetched_at,
        }
        for title, url in adverts
    ]
