"""What the rest of the app needs from a database. BigQuery and SQLite both provide it.

Queries are written once, in the SQL that both understand, and always use @named parameters.
"""
import threading
from abc import ABC, abstractmethod
from functools import lru_cache

from .. import config

TABLES = {
    "files": {
        "file_id": "STRING", "kind": "STRING", "name": "STRING", "version": "STRING",
        "sheets": "STRING", "warnings": "STRING", "row_count": "INT64", "ingested_at": "STRING",
    },
    "mother_matrix": {
        "file_id": "STRING", "sheet": "STRING", "excel_row": "INT64", "segment": "STRING",
        "product_class": "STRING", "av_link": "STRING", "av_file_id": "STRING",
        "frequency": "STRING", "index_row": "INT64",
    },
    "cross_category": {
        "file_id": "STRING", "sheet": "STRING", "excel_row": "INT64", "attribute": "STRING",
        "class_1": "STRING", "class_2": "STRING", "relationship": "STRING", "remarks": "STRING",
    },
    # AV files can have any columns, so each row is kept as JSON.
    "av_rows": {
        "file_id": "STRING", "sheet": "STRING", "excel_row": "INT64", "data": "STRING",
        "search_text": "STRING",
    },
}


class Warehouse(ABC):
    @abstractmethod
    def query(self, sql: str, **params) -> list[dict]:
        """Run a read query."""

    @abstractmethod
    def replace(self, file_ids: list[str], rows: dict[str, list[dict]]) -> None:
        """Remove everything stored for these files, then add the new rows."""


_lock = threading.Lock()


@lru_cache
def _create():
    if config.BACKEND == "gcp":
        from .bigquery import BigQueryWarehouse
        return BigQueryWarehouse(config.PROJECT, config.DATASET, config.BQ_LOCATION,
                                 config.MAX_BYTES_BILLED)
    from .sqlite import SQLiteWarehouse
    return SQLiteWarehouse(config.LOCAL_DATA_DIR / "warehouse.db")


def get_warehouse() -> Warehouse:
    with _lock:
        return _create()
