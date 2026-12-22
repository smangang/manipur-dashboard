from datetime import date
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, Field

from app.schemas.common import Page, RecordMeta, RecordResponseMeta, ResponseMeta

Level = Literal["state", "central", "both"]


class CategoryRef(BaseModel):
    slug: str
    name: str


class Category(CategoryRef):
    description: str | None
    scheme_count: int


class CategoryList(BaseModel):
    items: list[Category]
    meta: ResponseMeta = Field(default_factory=ResponseMeta)


class Scheme(BaseModel):
    id: UUID
    scheme_name: str
    slug: str
    category: CategoryRef
    department: str | None
    level: Level | None
    eligibility: str | None
    benefits: str | None
    documents_required: str | None
    apply_url: str | None
    official_page_url: str | None
    status: Literal["active", "closed", "unknown"]
    last_verified: date | None
    review_note: str | None
    source_changed: bool
    meta: RecordMeta


class SchemeDetail(Scheme):
    meta: RecordResponseMeta


class SchemeFacets(BaseModel):
    departments: list[str]


class SchemePage(Page):
    items: list[Scheme]
    facets: SchemeFacets
