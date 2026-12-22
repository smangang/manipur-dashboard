from datetime import datetime
from typing import Annotated, Self

from fastapi import Query
from pydantic import BaseModel, Field, StringConstraints

from app.config import get_settings
from app.registry import source_name

# PostgreSQL text cannot hold NUL, so reject it here rather than fail in the query.
FilterText = Annotated[str, StringConstraints(max_length=200, pattern=r"^[^\x00]*$")]
PageNumber = Annotated[int, Query(ge=1, le=10_000)]
PageSize = Annotated[int, Query(ge=1, le=100)]


class ResponseMeta(BaseModel):
    disclaimer: str = Field(default_factory=lambda: get_settings().disclaimer_text)


class RecordMeta(BaseModel):
    """Where one record came from."""

    source_id: str
    source_name: str
    source_url: str
    fetched_at: datetime
    is_verified: bool
    is_derived: bool

    @classmethod
    def from_row(cls, row: dict) -> Self:
        return cls.model_validate({**row, "source_name": source_name(row["source_id"])})


class RecordResponseMeta(RecordMeta, ResponseMeta):
    """For a response that holds a single record."""


class Page(BaseModel):
    total: int
    page: int
    page_size: int
    meta: ResponseMeta = Field(default_factory=ResponseMeta)
