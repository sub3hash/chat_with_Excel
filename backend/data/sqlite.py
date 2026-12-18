"""Local stand-in for BigQuery. It adds the few BigQuery functions that the queries use."""
import json
import re
import sqlite3
from contextlib import closing

from .warehouse import TABLES, Warehouse


def _json_value(data, path):
    value = json.loads(data).get(path.removeprefix("$."))
    return None if value is None else str(value)


def to_number(value):
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


class _StringAgg:
    def __init__(self):
        self.items = []

    def step(self, value, separator):
        self.separator = separator
        if value is not None:
            self.items.append(str(value))

    def finalize(self):
        return self.separator.join(self.items) if self.items else None


class SQLiteWarehouse(Warehouse):
    def __init__(self, path):
        self.path = path
        path.parent.mkdir(parents=True, exist_ok=True)
        with closing(self._connect()) as db, db:
            for name, columns in TABLES.items():
                fields = ", ".join(f"{c} {'INTEGER' if t == 'INT64' else 'TEXT'}"
                                   for c, t in columns.items())
                db.execute(f"CREATE TABLE IF NOT EXISTS {name} ({fields})")
                db.execute(f"CREATE INDEX IF NOT EXISTS {name}_file ON {name} (file_id)")

    def _connect(self):
        db = sqlite3.connect(self.path, timeout=30)
        db.row_factory = sqlite3.Row
        db.create_function("JSON_VALUE", 2, _json_value, deterministic=True)
        db.create_function("TO_NUMBER", 1, to_number, deterministic=True)
        db.create_function("LOWER", 1, lambda v: None if v is None else str(v).lower(),
                           deterministic=True)
        db.create_aggregate("STRING_AGG", 2, _StringAgg)
        return db

    def query(self, sql, **params):
        sql = re.sub(r"SAFE_CAST\((.+?) AS FLOAT64\)", r"TO_NUMBER(\1)", sql)
        sql = sql.replace(" AS STRING)", " AS TEXT)")
        with closing(self._connect()) as db:
            return [dict(r) for r in db.execute(sql, params)]

    def replace(self, file_ids, rows):
        with closing(self._connect()) as db, db:
            for name, columns in TABLES.items():
                db.executemany(f"DELETE FROM {name} WHERE file_id = ?", [(i,) for i in file_ids])
                marks = ", ".join("?" * len(columns))
                db.executemany(f"INSERT INTO {name} ({', '.join(columns)}) VALUES ({marks})",
                               [[r.get(c) for c in columns] for r in rows.get(name, [])])
