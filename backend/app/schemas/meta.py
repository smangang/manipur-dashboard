from datetime import date, datetime

from pydantic import BaseModel, Field

from app.schemas.common import ResponseMeta


class LastRun(BaseModel):
    started_at: datetime
    status: str | None
    error: str | None


class SourceStatus(BaseModel):
    id: str
    name: str
    module: str
    url: str
    enabled: bool
    cadence: str | None
    robots_status: str
    tos_status: str
    owner_approved: date | None
    checked: date | None
    public_note: str | None
    last_success_at: datetime | None
    is_stale: bool
    last_run: LastRun | None


class SourceList(BaseModel):
    items: list[SourceStatus]
    meta: ResponseMeta = Field(default_factory=ResponseMeta)


class ModuleFreshness(BaseModel):
    module: str
    record_count: int
    newest_record_at: datetime | None = Field(
        description="When the newest record shown was read from its source, by hand or by a run"
    )
    last_success_at: datetime | None = Field(description="Last successful automated run")
    automated: bool = Field(description="Whether any source in the module is switched on")
    is_stale: bool = Field(description="Whether any source in the module is past its cadence")
    stale_sources: list[str]
    failed_sources: list[str] = Field(description="Sources whose latest run failed")


class FreshnessReport(BaseModel):
    modules: list[ModuleFreshness]
    meta: ResponseMeta = Field(default_factory=ResponseMeta)
