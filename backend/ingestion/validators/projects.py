from collections import Counter
from datetime import date
from decimal import Decimal

import pandas as pd
import pandera.pandas as pa

from ingestion.contract import ValidationReport

HTTPS = r"^https://\S+$"


def _is(kind: type) -> pa.Column:
    return pa.Column(
        object, pa.Check(lambda v: isinstance(v, kind), element_wise=True), nullable=True
    )


_required = pa.Column(str, pa.Check.str_length(min_value=1))
_amount = pa.Column(
    object,
    pa.Check(lambda v: isinstance(v, Decimal) and v >= 0, element_wise=True),
    nullable=True,
)
_COMMON = {
    "source_record_id": pa.Column(str, pa.Check.str_matches(r"^\d+$"), unique=True),
    "project_code": _required,
    "project_name": _required,
    "department": _is(str),
    "district": _is(str),
    "source_id": pa.Column(str),
    "source_url": pa.Column(str, pa.Check.str_matches(HTTPS)),
    "fetched_at": pa.Column(object, nullable=False),
}
PROJECTS_SCHEMA = pa.DataFrameSchema(
    {
        **_COMMON,
        "sector": _is(str),
        "amount_unit": pa.Column(str, pa.Check.isin(["lakh"])),
        "approved_project_cost": _amount,
        "fund_utilized": _amount,
        "source_of_funding": _is(str),
        "physical_progress": _is(str),
        "financial_progress": _is(str),
        "status": _is(str),
        "financial_year": _is(str),
        "project_start_date": _is(date),
        "listed_on": _is(date),
    },
    strict=True,
)
UPDATES_SCHEMA = pa.DataFrameSchema(
    {
        **_COMMON,
        "phase": _is(str),
        "progress_status": _is(str),
        "approve_date": _is(date),
    },
    strict=True,
)

# DARPAN labels every amount in lakhs, but some offices enter rupees: a community toilet is listed
# at 200,000 lakh, or Rs 2,000 crore. Real projects also reach this size, so no rule can tell them
# apart. Anything from 10,000 lakh (Rs 100 crore) up is marked doubtful: shown as published, left
# out of totals. So is spending of more than ten times the approved cost.
DOUBTFUL_FROM = Decimal(10_000)
DOUBTFUL_OVERSPEND = 10


def amounts_doubtful(cost: Decimal | None, used: Decimal | None) -> bool:
    if max(cost or 0, used or 0) >= DOUBTFUL_FROM:
        return True
    return bool(cost and used and used > cost * DOUBTFUL_OVERSPEND)


def _check(rows: list[dict], schema: pa.DataFrameSchema) -> None:
    if rows:
        schema.validate(pd.DataFrame(rows, dtype=object), lazy=True)


def _warn(warnings: list[str], ids: list[str], problem: str) -> None:
    if ids:
        sample = ", ".join(ids[:5]) + (", ..." if len(ids) > 5 else "")
        warnings.append(f"{len(ids)} {problem} (site ids {sample})")


def validate_projects(rows: list[dict]) -> ValidationReport:
    """Raise if a row breaks the schema. Doubtful amounts are flagged, never changed."""
    _check(rows, PROJECTS_SCHEMA)
    rows = [
        {**r, "amounts_doubtful": amounts_doubtful(r["approved_project_cost"], r["fund_utilized"])}
        for r in rows
    ]
    warnings: list[str] = []
    codes = Counter(row["project_code"] for row in rows)
    repeats = [r["source_record_id"] for r in rows if codes[r["project_code"]] > 1]
    overspent = [
        r["source_record_id"]
        for r in rows
        if None not in (r["fund_utilized"], r["approved_project_cost"])
        and r["fund_utilized"] > r["approved_project_cost"]
    ]
    doubtful = [r["source_record_id"] for r in rows if r["amounts_doubtful"]]
    _warn(warnings, doubtful, "projects with doubtful amounts, left out of totals")
    _warn(warnings, overspent, "projects show more spent than approved")
    _warn(warnings, repeats, "projects share a project code with another")
    return ValidationReport(rows, warnings)


def validate_updates(rows: list[dict]) -> ValidationReport:
    _check(rows, UPDATES_SCHEMA)
    warnings: list[str] = []
    undated = [r["source_record_id"] for r in rows if r["approve_date"] is None]
    _warn(warnings, undated, "updates have no approval date")
    return ValidationReport(rows, warnings)
