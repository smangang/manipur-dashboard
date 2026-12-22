from datetime import date
from decimal import Decimal
from typing import Annotated

from pydantic import BaseModel, Field, PlainSerializer

from app.schemas.common import Page, RecordMeta, RecordResponseMeta, ResponseMeta

# Amounts have two decimals, well within what a JSON number holds exactly.
Number = Annotated[Decimal, PlainSerializer(float, return_type=float, when_used="json")]


class Project(BaseModel):
    id: str = Field(description="DARPAN's own id. Project codes repeat, so they cannot be one.")
    project_code: str
    project_name: str
    department: str | None
    district: str | None
    sector: str | None
    amount_unit: str | None = Field(description="As labelled by the source")
    approved_project_cost: Number | None
    fund_utilized: Number | None
    utilisation_pct: Number | None
    amounts_doubtful: bool = Field(
        description="Too large to trust in the labelled unit; as published, left out of totals"
    )
    source_of_funding: str | None
    physical_progress: str | None
    financial_progress: str | None
    status: str | None
    financial_year: str | None
    project_start_date: date | None
    listed_on: date | None
    latest_update_date: date | None
    latest_progress: str | None = Field(description="Status text of the latest progress report")
    meta: RecordMeta


class ProjectUpdate(BaseModel):
    approve_date: date | None
    phase: str | None
    progress_status: str | None


class ProjectDetail(Project):
    updates: list[ProjectUpdate]
    same_code_count: int = Field(description="Other listed projects with the same project code")
    meta: RecordResponseMeta


class ProjectFacets(BaseModel):
    departments: list[str]
    districts: list[str]
    sectors: list[str]
    financial_years: list[str]
    sources_of_funding: list[str]


class ProjectPage(Page):
    items: list[Project]
    facets: ProjectFacets


class ProjectTotals(BaseModel):
    project_count: int
    counted: int = Field(description="Projects whose amounts are in the totals")
    doubtful: int = Field(description="Projects left out of the totals for doubtful amounts")
    approved_project_cost: Number | None
    fund_utilized: Number | None
    utilisation_pct: Number | None


class DistrictTotals(ProjectTotals):
    district: str | None


class ProjectSummary(ProjectTotals):
    amount_unit: str = "lakh"
    districts: list[DistrictTotals]
    meta: ResponseMeta = Field(default_factory=ResponseMeta)
