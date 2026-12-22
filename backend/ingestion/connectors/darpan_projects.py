"""DARPAN project list, Planning Department: the public table, page by page.

The CSV export leaves out the site's own project id, and project codes repeat, so the table is
read instead. Project report pages are linked but never read: they name officials.
"""

from urllib.parse import urljoin

from ingestion.contract import RawDocument
from ingestion.http import fetch_paged
from ingestion.loaders.projects import load_projects as load
from ingestion.parsers.darpan import (
    district_name,
    page_count,
    page_url,
    parse_amount,
    parse_day,
    read_table,
)
from ingestion.registry import SourceConfig
from ingestion.validators.projects import validate_projects as validate

__all__ = ["fetch", "parse", "validate", "load"]

HEADINGS = {
    "code": "project_code",
    "name": "project_name",
    "department": "department",
    "district": "district",
    # The unit is part of the heading, so a change of unit stops the run.
    "approved project cost in lakhs": "approved_project_cost",
    "fund utilized so far in lakhs": "fund_utilized",
    "source of funding": "source_of_funding",
    "physical progress": "physical_progress",
    "financial progress": "financial_progress",
    "sector": "sector",
    "create date": "listed_on",
    "financial year": "financial_year",
    "project start date": "project_start_date",
    "status": "status",
}


def fetch(source: SourceConfig) -> RawDocument:
    return fetch_paged(source, lambda n: page_url(source, n), page_count)


def parse(raw: RawDocument) -> list[dict]:
    projects: dict[str, dict] = {}
    total = 0
    for page in (raw, *raw.attachments):
        page_total, rows = read_table(page.body, HEADINGS)
        total = total or page_total
        for site_id, values, row in rows:
            link = row.find("a", href=True)
            projects[site_id] = {
                **values,
                "source_record_id": site_id,
                "district": district_name(values["district"]),
                "amount_unit": "lakh",
                "approved_project_cost": parse_amount(values["approved_project_cost"]),
                "fund_utilized": parse_amount(values["fund_utilized"]),
                "listed_on": parse_day(values["listed_on"]),
                "project_start_date": parse_day(values["project_start_date"]),
                "source_id": raw.source_id,
                "source_url": urljoin(raw.url, link["href"]) if link else raw.url,
                "fetched_at": page.fetched_at,
            }
    # Loading marks every other project as no longer listed, so a partial read must not load.
    if len(projects) < total:
        raise ValueError(f"read {len(projects)} of the {total} projects the site lists")
    return list(projects.values())
