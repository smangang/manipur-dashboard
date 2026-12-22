from datetime import date
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, Field

from app.schemas.common import Page, RecordMeta, RecordResponseMeta, ResponseMeta


class Job(BaseModel):
    id: UUID
    post_name: str
    department: str | None
    district: str | None
    vacancies: int | None
    qualification: str | None
    pay_scale: str | None
    notification_date: date | None
    last_date: date | None
    apply_url: str | None
    notification_url: str | None
    status: Literal["active", "expired"]
    needs_review: bool
    meta: RecordMeta


class JobDetail(Job):
    meta: RecordResponseMeta


class JobFacets(BaseModel):
    departments: list[str]
    districts: list[str]


class JobPage(Page):
    items: list[Job]
    facets: JobFacets


class JobList(BaseModel):
    items: list[Job]
    meta: ResponseMeta = Field(default_factory=ResponseMeta)
