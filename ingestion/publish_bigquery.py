"""Load the processed data from DuckDB into BigQuery, one table per quarter and network type.

Example: python -m ingestion.publish_bigquery --dry-run

The BigQuery sandbox gives 10 GiB of storage for the lifetime of a project, and
deleting data does not give it back. So a table is loaded again only when its
content changed or when it is about to expire.
"""

import argparse
import os
import sys
import tempfile
from datetime import datetime, timedelta, timezone
from pathlib import Path

import duckdb
from google.cloud import bigquery

DATASET = "internet_speed_raw"
SIXTY_DAYS_MS = 60 * 24 * 60 * 60 * 1000  # the longest table lifetime in the sandbox
RELOAD_BEFORE_EXPIRY = timedelta(days=7)
BIGQUERY_TYPES = {
    "VARCHAR": "STRING", "DATE": "DATE", "DOUBLE": "FLOAT64", "INTEGER": "INT64", "BIGINT": "INT64",
}
EXPECTED_QUARTERS = 31  # Q1 2019 to Q3 2026

TILE_COLUMNS = """
    quadkey, region_key, avg_download_mbps, avg_upload_mbps, avg_latency_ms,
    avg_latency_download_ms, avg_latency_upload_ms, tests, devices
"""
SMALL_TABLES = {
    "country_performance": "SELECT * FROM main_intermediate.int_country_performance",
    "regions": "SELECT * EXCLUDE (geom) FROM main_intermediate.int_regions",
    "countries": "SELECT * EXCLUDE (geom) FROM main_staging.stg_natural_earth__countries",
}


def list_tables(connection: duckdb.DuckDBPyConnection) -> dict[str, str]:
    """Map every BigQuery table name to the DuckDB query that fills it."""
    slices = connection.execute(
        "SELECT DISTINCT quarter_start, network_type "
        "FROM main_intermediate.int_indonesia_performance ORDER BY ALL"
    ).fetchall()
    tables = {}
    for quarter_start, network_type in slices:
        quarter_key = quarter_start.year * 10 + (quarter_start.month - 1) // 3 + 1
        tables[f"indonesia_performance_{quarter_key}_{network_type}"] = (
            f"SELECT {TILE_COLUMNS} FROM main_intermediate.int_indonesia_performance "
            f"WHERE quarter_start = DATE '{quarter_start}' AND network_type = '{network_type}'"
        )
    return tables | SMALL_TABLES


def describe(connection: duckdb.DuckDBPyConnection, query: str) -> tuple[int, str]:
    """Row count and a fingerprint that changes whenever any value changes."""
    rows, fingerprint = connection.execute(
        f"SELECT COUNT(*), md5(SUM(hash(t))::VARCHAR) FROM ({query}) AS t"
    ).fetchone()
    return rows, fingerprint


def is_current(table: bigquery.Table | None, rows: int, fingerprint: str) -> bool:
    if table is None or table.num_rows != rows or table.labels.get("fingerprint") != fingerprint:
        return False
    return table.expires is None or table.expires - datetime.now(timezone.utc) > RELOAD_BEFORE_EXPIRY


def load(client: bigquery.Client, connection: duckdb.DuckDBPyConnection,
         table_id: str, query: str, rows: int, fingerprint: str) -> int:
    """Replace one table and return its size in bytes."""
    schema = [
        bigquery.SchemaField(column, BIGQUERY_TYPES[data_type])
        for column, data_type, *_ in connection.execute(f"DESCRIBE {query}").fetchall()
    ]
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / "part.parquet"
        connection.execute(f"COPY ({query}) TO '{path}' (FORMAT parquet, COMPRESSION zstd)")
        config = bigquery.LoadJobConfig(
            source_format=bigquery.SourceFormat.PARQUET,
            write_disposition=bigquery.WriteDisposition.WRITE_TRUNCATE,
            schema=schema,
        )
        if "indonesia_performance_" in table_id:
            config.clustering_fields = ["region_key"]
        with path.open("rb") as file:
            client.load_table_from_file(file, table_id, job_config=config).result()

    table = client.get_table(table_id)
    if table.num_rows != rows:
        raise ValueError(f"{table_id}: {table.num_rows:,} rows in BigQuery, expected {rows:,}")
    table.labels = {"fingerprint": fingerprint}
    client.update_table(table, ["labels"])
    return table.num_bytes or 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dry-run", action="store_true", help="show the plan without loading")
    parser.add_argument("--allow-partial", action="store_true", help="publish even if quarters are missing")
    args = parser.parse_args()

    project = os.environ["GCP_PROJECT_ID"]
    location = os.environ.get("BQ_LOCATION", "US")
    client = bigquery.Client(project=project, location=location)
    dataset = bigquery.Dataset(f"{project}.{DATASET}")
    dataset.location = location
    dataset.default_table_expiration_ms = SIXTY_DAYS_MS

    with duckdb.connect(os.environ["DUCKDB_PATH"], read_only=True) as connection:
        connection.execute("LOAD spatial")
        tables = list_tables(connection)
        slices = len(tables) - len(SMALL_TABLES)
        if slices < EXPECTED_QUARTERS * 2 and not args.allow_partial:
            print(f"STOPPED: found {slices} of {EXPECTED_QUARTERS * 2} quarter tables. Finish the backfill first.")
            return 1

        dataset_exists = any(item.dataset_id == DATASET for item in client.list_datasets())
        existing = set()
        if dataset_exists:
            existing = {item.table_id for item in client.list_tables(dataset)}

        plan = []
        for name, query in tables.items():
            rows, fingerprint = describe(connection, query)
            table = client.get_table(f"{project}.{DATASET}.{name}") if name in existing else None
            if not is_current(table, rows, fingerprint):
                plan.append((name, query, rows, fingerprint))

        print(f"Tables: {len(tables)} total, {len(tables) - len(plan)} already up to date, {len(plan)} to load")
        print(f"Rows to load: {sum(item[2] for item in plan):,}")
        if args.dry_run:
            print("DRY RUN: nothing was loaded")
            return 0

        if not dataset_exists:
            client.create_dataset(dataset)
        loaded_bytes = 0
        for number, (name, query, rows, fingerprint) in enumerate(plan, start=1):
            size = load(client, connection, f"{project}.{DATASET}.{name}", query, rows, fingerprint)
            loaded_bytes += size
            print(f"[{number}/{len(plan)}] {name} | {rows:,} rows | {size / 1e6:,.1f} MB", flush=True)

    print(f"Loaded in this run: {loaded_bytes / 1024**3:.2f} GiB of the 10 GiB lifetime quota")
    print("PUBLISH SUCCEEDED")
    return 0


if __name__ == "__main__":
    sys.exit(main())
