"""Loads and validates source_registry.yaml, the only place source URLs are defined."""

from datetime import date
from pathlib import Path
from typing import Literal

import yaml
from pydantic import BaseModel, ConfigDict, Field, HttpUrl, TypeAdapter, model_validator

from app.config import get_settings


class SourceConfig(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    id: str = Field(pattern=r"^[A-Za-z][A-Za-z0-9_]*$")
    name: str
    module: Literal["schemes", "jobs", "mgnrega", "projects"]
    url: HttpUrl
    format: Literal["html", "html_table", "html_list_with_pdf", "js_rendered", "csv_export", "pdf"]
    schedule: str | None
    cadence: Literal["daily", "weekly", "monthly"] | None
    stale_after_hours: int | None = Field(gt=0)
    robots_status: Literal[
        "allowed", "disallowed", "none", "error", "unreachable", "unclear", "unverified"
    ]
    tos_status: Literal["allowed", "restricted", "manual_only", "api_only", "none_published"]
    owner_approved: date | None = None
    checked: date | None
    parser: str
    enabled: bool
    notes: str = ""
    public_note: str | None = None

    @model_validator(mode="after")
    def enabled_needs_clearance(self) -> "SourceConfig":
        terms_cleared = self.tos_status in ("allowed", "api_only") or (
            self.tos_status == "none_published" and self.owner_approved is not None
        )
        cleared = self.robots_status in ("allowed", "none") and terms_cleared
        if self.enabled and not cleared:
            raise ValueError(f"{self.id}: enabled needs cleared robots_status and tos_status")
        return self


def load_registry(path: Path | None = None) -> dict[str, SourceConfig]:
    raw = yaml.safe_load((path or get_settings().source_registry_path).read_text("utf-8"))
    sources = TypeAdapter(list[SourceConfig]).validate_python(raw)
    registry = {source.id: source for source in sources}
    if len(registry) != len(sources):
        raise ValueError("source_registry.yaml contains duplicate ids")
    return registry
