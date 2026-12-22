from ingestion.connectors import snapshot_only
from ingestion.contract import Connector

# Source id -> connector module. Sources without an entry only keep raw snapshots.
CONNECTORS: dict[str, Connector] = {}


def get_connector(source_id: str) -> Connector:
    return CONNECTORS.get(source_id, snapshot_only)
