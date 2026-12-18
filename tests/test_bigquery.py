"""Checks what is sent to BigQuery, without connecting to it."""
import re

import sqlglot
from google.cloud import bigquery

from backend.data import repository, warehouse
from backend.data.bigquery import BigQueryWarehouse


class FakeClient:
    def __init__(self):
        self.calls = []

    def create_dataset(self, *_, **__): pass

    def create_table(self, *_, **__): pass

    def result(self): return []

    def query(self, sql, job_config):
        self.calls.append(("query", sql, job_config))
        return self

    def load_table_from_json(self, rows, table, job_config):
        self.calls.append(("load", table.table_id, rows))
        return self


def test_replace_clears_files_first_and_loads_files_last():
    client = FakeClient()
    BigQueryWarehouse("p", "d", "US", 10, client).replace(
        ["av/a.xlsx"], {"files": [{"file_id": "av/a.xlsx"}], "av_rows": [{"file_id": "av/a.xlsx"}]})
    assert client.calls[0][1].startswith("DELETE FROM files ")
    assert [c[1] for c in client.calls if c[0] == "load"] == ["av_rows", "files"]


def test_every_query_is_valid_bigquery_sql(data_dir, monkeypatch):
    local, seen = warehouse.get_warehouse(), []
    client = FakeClient()
    remote = BigQueryWarehouse("p", "d", "US", 10, client)

    class Both:
        def query(self, sql, **params):
            remote.query(sql, **params)
            seen.append((sql, params))
            return local.query(sql, **params)

    monkeypatch.setattr(repository, "get_warehouse", lambda: Both())
    repository.clear_cache()
    section = repository.open_section("Dryers")
    repository.problems()
    repository.cross_category()
    repository.av_rows(section, ["Attribute = Capacity", "Product Count > 1", "Unit ~ k"], "Product Count")
    for operation in repository.OPERATIONS:
        repository.av_summary(section, operation, "Product Count", "Value")
    repository.search_av("hepa")
    repository.view_rows("av/av_laundry.xlsx", "Laundry", 1, 10)
    assert len(seen) >= 12
    for sql, params in seen:
        sqlglot.parse_one(sql, read="bigquery")
        assert set(re.findall(r"@(\w+)", sql)) == set(params)
    for _, _, options in client.calls:
        assert isinstance(options, bigquery.QueryJobConfig) and options.maximum_bytes_billed == 10
