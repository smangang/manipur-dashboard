"""Raw zone: immutable snapshots of fetched bodies."""

import hashlib
import mimetypes

from app.config import get_settings
from ingestion.contract import RawDocument


def store_raw(raw: RawDocument) -> tuple[str, str]:
    """Write the body once and return (storage_path, sha256). Never overwrites a snapshot."""
    settings = get_settings()
    if settings.raw_storage_backend != "local":
        raise NotImplementedError(f"RAW_STORAGE_BACKEND={settings.raw_storage_backend}")
    media_type = (raw.content_type or "").split(";")[0].strip()
    extension = mimetypes.guess_extension(media_type) or ".bin"
    folder = settings.raw_storage_path / raw.source_id
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / f"{raw.fetched_at:%Y%m%dT%H%M%S%fZ}{extension}"
    with path.open("xb") as handle:
        handle.write(raw.body)
    return str(path), hashlib.sha256(raw.body).hexdigest()
