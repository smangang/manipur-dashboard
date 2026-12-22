from datetime import date

import pandas as pd
import pandera.pandas as pa

from ingestion.contract import ValidationReport

HTTPS = r"^https://\S+$"
KEY = ("post_name", "department", "notification_date", "source_id")
OPTIONAL = (
    "department",
    "district",
    "vacancies",
    "qualification",
    "pay_scale",
    "notification_date",
    "last_date",
    "apply_url",
    "notification_url",
)

_text = pa.Column(object, pa.Check(lambda v: isinstance(v, str), element_wise=True), nullable=True)
_url = pa.Column(
    object,
    pa.Check(lambda v: isinstance(v, str) and v.startswith("https://"), element_wise=True),
    nullable=True,
)
_date = pa.Column(object, pa.Check(lambda v: isinstance(v, date), element_wise=True), nullable=True)

JOBS_SCHEMA = pa.DataFrameSchema(
    {
        "post_name": pa.Column(str, pa.Check.str_length(min_value=1)),
        "department": _text,
        "district": _text,
        "vacancies": pa.Column(
            object,
            pa.Check(lambda v: isinstance(v, int) and v > 0, element_wise=True),
            nullable=True,
        ),
        "qualification": _text,
        "pay_scale": _text,
        "notification_date": _date,
        "last_date": _date,
        "apply_url": _url,
        "notification_url": _url,
        "needs_review": pa.Column(bool),
        "source_id": pa.Column(str),
        "source_url": pa.Column(str, pa.Check.str_matches(HTTPS)),
        "fetched_at": pa.Column(object, nullable=False),
    },
    strict=True,
)


def validate_jobs(rows: list[dict]) -> ValidationReport:
    """Raise if a row breaks the schema. Report duplicates and odd dates as warnings."""
    rows = [{**dict.fromkeys(OPTIONAL), **row} for row in rows]
    if rows:
        frame = pd.DataFrame(rows, dtype=object).astype({"needs_review": bool})
        JOBS_SCHEMA.validate(frame, lazy=True)
    warnings: list[str] = []
    unique: dict[tuple, dict] = {}
    for row in rows:
        key = tuple(row[column] for column in KEY)
        if key in unique:
            warnings.append(f"duplicate notice skipped: {row['post_name']}")
            continue
        notified, last = row["notification_date"], row["last_date"]
        if notified and last and last < notified:
            warnings.append(f"last date is before the notice date: {row['post_name']}")
            row["needs_review"] = True
        if last is None:
            warnings.append(f"no closing date: {row['post_name']}")
        unique[key] = row
    return ValidationReport(list(unique.values()), warnings)
