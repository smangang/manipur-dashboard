"""Reads the paged tables of the DARPAN site. All pure."""

import math
import re
from datetime import date, datetime
from decimal import Decimal, InvalidOperation

from bs4 import BeautifulSoup, Tag

from ingestion.contract import RawDocument
from ingestion.parsers.notices import clean
from ingestion.registry import SourceConfig

PAGE_SIZE = 50  # The most the site gives. Fewer, larger pages mean fewer requests.
_SUMMARY = re.compile(r"of\s+([\d,]+)\s+items?")
_AMOUNT = re.compile(r"-?\d+(\.\d+)?")


def page_url(source: SourceConfig, number: int) -> str:
    return f"{source.url}?per-page={PAGE_SIZE}&page={number}"


def page_count(first_page: RawDocument) -> int:
    return math.ceil(read_table(first_page.body, {})[0] / PAGE_SIZE)


def _heading(cell: Tag) -> str:
    return re.sub(r"\W+", " ", cell.get_text(" ")).strip().lower()


def read_table(body: bytes, headings: dict[str, str]) -> tuple[int, list[tuple[str, dict, Tag]]]:
    """The site's own total, and (site id, {field: text}, row) for each row of one page.

    headings maps a column heading, lower case and without punctuation, to a field.
    """
    soup = BeautifulSoup(body, "lxml")
    grid = soup.select_one(".grid-view")
    summary = grid and _SUMMARY.search(grid.get_text(" "))
    if not summary:
        raise ValueError("table not found; the page layout may have changed")
    found = [_heading(cell) for cell in grid.select("thead tr:first-child th")]
    if missing := headings.keys() - set(found):
        raise ValueError(f"no column {sorted(missing)}; the page layout may have changed")
    columns = {field: found.index(heading) for heading, field in headings.items()}
    rows = []
    for row in grid.select("tbody tr[data-key]"):
        cells = row.find_all("td", recursive=False)
        if len(cells) != len(found):
            raise ValueError(f"row {row['data-key']} has {len(cells)} cells, not {len(found)}")
        values = {field: clean(cells[i].get_text(" ")) for field, i in columns.items()}
        rows.append((row["data-key"], values, row))
    return int(summary[1].replace(",", "")), rows


def parse_amount(value: str | None) -> Decimal | None:
    """The published figure, unchanged. None if blank or not a plain number."""
    value = (value or "").replace(",", "")
    if not _AMOUNT.fullmatch(value):
        return None
    try:
        return Decimal(value)
    except InvalidOperation:
        return None


def parse_day(value: str | None) -> date | None:
    """31/12/2026 or 2026-12-31. The site writes a zero date for an unknown one."""
    for pattern in ("%d/%m/%Y", "%Y-%m-%d"):
        try:
            return datetime.strptime(value or "", pattern).date()
        except ValueError:
            continue
    return None


def district_name(value: str | None) -> str | None:
    """Imphal-East is written Imphal East elsewhere on the portal."""
    return value.replace("-", " ") if value else None
