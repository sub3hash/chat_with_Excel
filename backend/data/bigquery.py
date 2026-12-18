from google.cloud import bigquery

from .warehouse import TABLES, Warehouse

TYPES = {str: "STRING", int: "INT64", float: "FLOAT64"}


class BigQueryWarehouse(Warehouse):
    def __init__(self, project, dataset, location, max_bytes_billed, client=None):
        self.client = client or bigquery.Client(project=project, location=location)
        self.dataset = bigquery.DatasetReference(project, dataset)
        self.max_bytes_billed = max_bytes_billed
        info = bigquery.Dataset(self.dataset)
        info.location = location
        self.client.create_dataset(info, exists_ok=True)
        for name, columns in TABLES.items():
            table = bigquery.Table(self.dataset.table(name),
                                   schema=[bigquery.SchemaField(c, t) for c, t in columns.items()])
            # Clustering lets BigQuery read only the blocks of the file being asked about.
            table.clustering_fields = ["file_id", "excel_row"] if "excel_row" in columns else ["file_id"]
            self.client.create_table(table, exists_ok=True)

    def _run(self, sql, params, **options):
        job = self.client.query(sql, job_config=bigquery.QueryJobConfig(
            default_dataset=self.dataset, query_parameters=params, **options))
        return job.result()

    def query(self, sql, **params):
        typed = [bigquery.ScalarQueryParameter(k, TYPES[type(v)], v) for k, v in params.items()]
        return [dict(r) for r in self._run(sql, typed, maximum_bytes_billed=self.max_bytes_billed)]

    def replace(self, file_ids, rows):
        # "files" is cleared first and loaded last. If anything fails in between, the file counts
        # as not loaded, and the next sync loads it again.
        ids = [bigquery.ArrayQueryParameter("ids", "STRING", file_ids)]
        for table in TABLES:
            self._run(f"DELETE FROM {table} WHERE file_id IN UNNEST(@ids)", ids)
        for table in reversed(TABLES):
            if rows.get(table):
                # Load jobs are free, and the rows can be changed straight away.
                self.client.load_table_from_json(
                    rows[table], self.dataset.table(table),
                    job_config=bigquery.LoadJobConfig(
                        schema=[bigquery.SchemaField(c, t) for c, t in TABLES[table].items()],
                        write_disposition="WRITE_APPEND")).result()
