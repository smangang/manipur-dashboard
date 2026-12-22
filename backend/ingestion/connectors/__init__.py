from ingestion.connectors import empSc_notices, mpsc_advertisements, snapshot_only
from ingestion.contract import Connector

# Source id -> connector module. Sources without an entry only keep raw snapshots.
CONNECTORS: dict[str, Connector] = {
    "empSc_notices": empSc_notices,
    "mpsc_advertisements": mpsc_advertisements,
}


def get_connector(source_id: str) -> Connector:
    return CONNECTORS.get(source_id, snapshot_only)
