import pytest
from pydantic import ValidationError

from ingestion.registry import SourceConfig, load_registry


def test_only_the_approved_sources_are_on():
    registry = load_registry()
    assert len(registry) >= 8
    assert [s.id for s in registry.values() if s.enabled] == [
        "mpsc_advertisements",
        "darpan_projects",
        "darpan_project_updates",
    ]


@pytest.mark.parametrize(
    ("robots", "tos"),
    [
        ("unverified", "allowed"),
        ("unclear", "allowed"),
        ("allowed", "manual_only"),
        ("allowed", "restricted"),
        ("error", "allowed"),
        ("allowed", "none_published"),
    ],
)
def test_uncleared_source_cannot_be_enabled(robots, tos):
    source = load_registry()["empSc_notices"].model_dump()
    source |= {"enabled": True, "robots_status": robots, "tos_status": tos}
    with pytest.raises(ValidationError, match="enabled needs"):
        SourceConfig.model_validate(source)


def test_owner_approval_clears_missing_terms_but_not_robots():
    source = load_registry()["empSc_notices"].model_dump()
    source |= {"enabled": True, "tos_status": "none_published", "owner_approved": "2026-12-22"}
    assert SourceConfig.model_validate(source | {"robots_status": "none"}).enabled
    with pytest.raises(ValidationError, match="enabled needs"):
        SourceConfig.model_validate(source | {"robots_status": "error"})
