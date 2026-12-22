import pytest
from pydantic import ValidationError

from ingestion.registry import SourceConfig, load_registry


def test_registry_is_valid_and_all_sources_are_off():
    registry = load_registry()
    assert len(registry) >= 8
    assert not any(source.enabled for source in registry.values())


@pytest.mark.parametrize(
    ("robots", "tos"),
    [
        ("unverified", "allowed"),
        ("unclear", "allowed"),
        ("allowed", "manual_only"),
        ("allowed", "restricted"),
        ("error", "allowed"),
    ],
)
def test_uncleared_source_cannot_be_enabled(robots, tos):
    source = load_registry()["empSc_notices"].model_dump()
    source |= {"enabled": True, "robots_status": robots, "tos_status": tos}
    with pytest.raises(ValidationError, match="enabled needs"):
        SourceConfig.model_validate(source)
