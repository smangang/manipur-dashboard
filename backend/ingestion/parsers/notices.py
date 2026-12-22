"""Helpers shared by the job notice connectors. All pure."""

import io
import re
from datetime import date, datetime

import pdfplumber
from pdfplumber.utils.exceptions import PdfminerException

MAX_PDF_PAGES = 30

_MONTHS = "january|february|march|april|may|june|july|august|september|october|november|december"
_DATE = (
    r"\d{1,2}\s*[-/.]\s*\d{1,2}\s*[-/.]\s*\d{4}"
    rf"|\d{{1,2}}(?:st|nd|rd|th)?\s+(?:{_MONTHS})\s*,?\s*\d{{4}}"
)
# "w.e.f. 7th February, 2026 to 05:30 PM of 28th February, 2026": the second date is the last.
_WINDOW = re.compile(
    rf"\bw\.?\s*e\.?\s*f\.?\s*(?:{_DATE})\s*,?\s*(?:up\s*)?to\b.{{0,30}}?({_DATE})", re.I | re.S
)
_LAST_DATE = re.compile(rf"\blast\s+date\b.{{0,120}}?({_DATE})", re.I | re.S)
_VACANCIES = re.compile(r"\b(\d{1,4})\s*(?:\([a-z ]+\)\s*)?(?:posts?|vacanc(?:y|ies))\b", re.I)

# Notices about people who already applied. Their documents list candidates by name or roll
# number, so they are never read (PRD section 3).
_NOT_A_VACANCY = re.compile(
    r"\b(results?|admit\s+cards?|answer\s+keys?|(?<!walk.in.)interview|roll\s+n(?:o|umber)s?|marks|syllabus"
    r"|candidates?|short\s*-?\s*list(?:ed)?|selected|recommended|rejected|eligible|ineligible"
    r"|exam(?:ination)?\s+(?:schedule|programme|centres?)|time\s*-?\s*table)\b",
    re.I,
)


def is_vacancy_notice(title: str) -> bool:
    return not _NOT_A_VACANCY.search(title)


def clean(value: str | None) -> str | None:
    """Collapse whitespace; blank and dash-only cells become None."""
    value = " ".join((value or "").split())
    return None if value in ("", "-", "--", "N/A", "NA") else value


def parse_date(value: str | None) -> date | None:
    """Day-first dates, as Indian notices write them. None if missing or not a real date."""
    if not value:
        return None
    value = re.sub(r"(?<=\d)(st|nd|rd|th)\b", "", value.lower()).replace(",", " ")
    value = re.sub(r"\s*[-/.]\s*", "-", value)
    value = " ".join(value.split())
    for pattern in ("%d-%m-%Y", "%d %B %Y", "%d-%b-%Y", "%d %b %Y", "%d-%B-%Y"):
        try:
            return datetime.strptime(value, pattern).date()
        except ValueError:
            continue
    return None


def pdf_text(body: bytes) -> str:
    """Text of a PDF. Empty for a scan or a file that cannot be read."""
    try:
        with pdfplumber.open(io.BytesIO(body)) as pdf:
            return "\n".join(page.extract_text() or "" for page in pdf.pages[:MAX_PDF_PAGES])
    except PdfminerException:
        return ""


def _only(values: list):
    """The value, if every match agrees on one. Several posts or dates need a person."""
    distinct = set(values)
    return distinct.pop() if len(distinct) == 1 else None


def advert_last_date(content: str) -> date | None:
    """The last date to apply, if the text gives exactly one. The text of a scan may be misread."""
    found = _WINDOW.findall(content) or _LAST_DATE.findall(content)
    return _only([parse_date(value) for value in found])


def title_vacancies(title: str) -> int | None:
    return _only([int(n) for n in _VACANCIES.findall(title)]) or None
