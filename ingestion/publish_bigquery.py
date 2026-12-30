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
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from pathlib import Path

import duckdb
from google.cloud import bigquery

DATASET = "internet_speed_raw"
SIXTY_DAYS_MS = 60 * 24 * 60 * 60 * 1000  # the longest table lifetime in the sandbox
RELOAD_BEFORE_EXPIRY = timedelta(days=7)
BIGQUERY_TYPES = {
    "VARCHAR": "STRING",
    "DATE": "DATE",
    "DOUBLE": "FLOAT64",
    "INTEGER": "INT64",
    "BIGINT": "INT64",
}
EXPECTED_QUARTERS = 31  # Q1 2019 to Q3 2026

TILES = """
    SELECT quadkey, region_key, avg_download_mbps, avg_upload_mbps, avg_latency_ms,
           avg_latency_download_ms, avg_latency_upload_ms, tests, devices
    FROM main_intermediate.int_indonesia_performance
    WHERE quarter_start = ? AND network_type = ?
"""
SMALL_TABLES = {
    "country_performance": "SELECT * FROM main_intermediate.int_country_performance",
    "regions": "SELECT * EXCLUDE (geom) FROM main_intermediate.int_regions",
    "countries": "SELECT * EXCLUDE (geom) FROM main_staging.stg_natural_earth__countries",
}


@dataclass
class Table:
    name: str
    data: duckdb.DuckDBPyRelation
    rows: int = 0
    fingerprint: str = ""

    def __post_init__(self) -> None:
        # The fingerprint changes whenever any value changes
        self.rows, self.fingerprint = self.data.query(
            "t", "SELECT COUNT(*), md5(SUM(hash(t))::VARCHAR) FROM t"
        ).fetchone()


def list_tables(connection: duckdb.DuckDBPyConnection) -> list[Table]:
    slices = connection.execute(
        "SELECT DISTINCT quarter_start, network_type FROM main_intermediate.int_indonesia_performance ORDER BY ALL"
    ).fetchall()
    tables = []
    for quarter_start, network_type in slices:
        quarter = (quarter_start.month - 1) // 3 + 1
        name = f"indonesia_performance_{quarter_start.year}{quarter}_{network_type}"
        tables.append(Table(name, connection.sql(TILES, params=[quarter_start, network_type])))
    tables += [Table(name, connection.sql(query)) for name, query in SMALL_TABLES.items()]
    return tables


def is_current(published: bigquery.Table | None, table: Table) -> bool:
    if published is None or published.num_rows != table.rows:
        return False
    if published.labels.get("fingerprint") != table.fingerprint:
        return False
    return published.expires is None or published.expires - datetime.now(UTC) > RELOAD_BEFORE_EXPIRY


def find_changes(client: bigquery.Client, tables: list[Table]) -> list[Table]:
    existing = set()
    if any(dataset.dataset_id == DATASET for dataset in client.list_datasets()):
        existing = {item.table_id for item in client.list_tables(DATASET)}
    return [
        table
        for table in tables
        if not is_current(client.get_table(f"{DATASET}.{table.name}") if table.name in existing else None, table)
    ]


def load(client: bigquery.Client, table: Table) -> int:
    """Replace one table in BigQuery and return its size in bytes."""
    config = bigquery.LoadJobConfig(
        source_format=bigquery.SourceFormat.PARQUET,
        write_disposition=bigquery.WriteDisposition.WRITE_TRUNCATE,
        schema=[
            bigquery.SchemaField(column, BIGQUERY_TYPES[str(data_type)])
            for column, data_type in zip(table.data.columns, table.data.types, strict=True)
        ],
    )
    if table.name.startswith("indonesia_performance_"):
        config.clustering_fields = ["region_key"]

    table_id = f"{client.project}.{DATASET}.{table.name}"
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / "part.parquet"
        table.data.write_parquet(str(path), compression="zstd")
        with path.open("rb") as file:
            client.load_table_from_file(file, table_id, job_config=config).result()

    published = client.get_table(table_id)
    if published.num_rows != table.rows:
        raise ValueError(f"{table_id}: {published.num_rows:,} rows in BigQuery, expected {table.rows:,}")
    published.labels = {"fingerprint": table.fingerprint}
    client.update_table(published, ["labels"])
    return published.num_bytes or 0


def publish(client: bigquery.Client, changes: list[Table]) -> None:
    dataset = bigquery.Dataset(f"{client.project}.{DATASET}")
    dataset.location = client.location
    dataset.default_table_expiration_ms = SIXTY_DAYS_MS
    client.create_dataset(dataset, exists_ok=True)

    loaded_bytes = 0
    for number, table in enumerate(changes, start=1):
        size = load(client, table)
        loaded_bytes += size
        print(f"[{number}/{len(changes)}] {table.name} | {table.rows:,} rows | {size / 1e6:,.1f} MB", flush=True)
    print(f"Loaded in this run: {loaded_bytes / 1024**3:.2f} GiB of the 10 GiB lifetime quota")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dry-run", action="store_true", help="show the plan without loading")
    parser.add_argument("--allow-partial", action="store_true", help="publish even if quarters are missing")
    args = parser.parse_args()

    client = bigquery.Client(project=os.environ["GCP_PROJECT_ID"], location=os.environ.get("BQ_LOCATION", "US"))
    with duckdb.connect(os.environ["DUCKDB_PATH"], read_only=True) as connection:
        connection.execute("LOAD spatial")
        tables = list_tables(connection)
        slices = len(tables) - len(SMALL_TABLES)
        if slices < EXPECTED_QUARTERS * 2 and not args.allow_partial:
            print(f"STOPPED: found {slices} of {EXPECTED_QUARTERS * 2} quarter tables. Finish the backfill first.")
            return 1

        changes = find_changes(client, tables)
        print(f"Tables: {len(tables)} total, {len(tables) - len(changes)} up to date, {len(changes)} to load")
        print(f"Rows to load: {sum(table.rows for table in changes):,}")
        if args.dry_run:
            print("DRY RUN: nothing was loaded")
            return 0
        publish(client, changes)

    print("PUBLISH SUCCEEDED")
    return 0


if __name__ == "__main__":
    sys.exit(main())
