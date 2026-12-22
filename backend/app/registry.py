"""The source registry as the API sees it: read once per process."""

from functools import lru_cache

from ingestion.registry import SourceConfig, load_registry


@lru_cache
def get_registry() -> dict[str, SourceConfig]:
    return load_registry()


def source_name(source_id: str) -> str:
    source = get_registry().get(source_id)
    return source.name if source else source_id
