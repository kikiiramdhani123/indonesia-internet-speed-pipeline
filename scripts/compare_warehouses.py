"""Check that the star schema in BigQuery is identical to the one in DuckDB."""

import os
import sys

import duckdb
from google.cloud import bigquery

SCHEMA = "internet_speed_marts"
# The two databases add up floats in a different order
TOLERANCE = 1e-6

FACT_SQL = """
    SELECT quarter_key, network_type_key, COUNT(*) AS n, COUNT(DISTINCT region_key) AS regions,
           SUM(tests) AS tests, SUM(devices) AS devices,
           SUM(avg_download_mbps * tests) / SUM(tests) AS download,
           SUM(avg_upload_mbps * tests) / SUM(tests) AS upload,
           SUM(avg_latency_ms * tests) / SUM(tests) AS latency,
           SUM(avg_latency_download_ms) AS latency_download,
           SUM(avg_latency_upload_ms) AS latency_upload
    FROM fct_network_performance
    GROUP BY quarter_key, network_type_key
"""
KEYS = {
    "fct_network_performance": ["quarter_key", "network_type_key"],
    "fct_country_quarter": ["country_code", "quarter_key", "network_type_key"],
    "dim_region": ["region_key"],
    "dim_country": ["country_code"],
    "dim_quarter": ["quarter_key"],
    "dim_network_type": ["network_type_key"],
    "rpt_region_quarter": ["region_name", "quarter_start", "network_type"],
    "rpt_country_quarter": ["country_name", "quarter_start", "network_type"],
}


def same(left, right) -> bool:
    if isinstance(left, float) and right is not None:
        return abs(left - float(right)) <= TOLERANCE * max(1.0, abs(left))
    return left == right


def read_duckdb(connection: duckdb.DuckDBPyConnection, sql: str) -> list[dict]:
    result = connection.execute(sql)
    columns = [column[0] for column in result.description]
    return [dict(zip(columns, row, strict=True)) for row in result.fetchall()]


def read_bigquery(client: bigquery.Client, sql: str) -> list[dict]:
    return [dict(row.items()) for row in client.query(sql).result()]


def count_differences(left: list[dict], right: list[dict], keys: list[str]) -> int:
    left_by_key = {tuple(row[key] for key in keys): row for row in left}
    right_by_key = {tuple(row[key] for key in keys): row for row in right}
    different = len(left_by_key.keys() ^ right_by_key.keys())
    for key in left_by_key.keys() & right_by_key.keys():
        row, other = left_by_key[key], right_by_key[key]
        different += row.keys() != other.keys() or not all(same(row[column], other[column]) for column in row)
    return different


def main() -> int:
    project = os.environ["GCP_PROJECT_ID"]
    client = bigquery.Client(
        project=project,
        location=os.environ.get("BQ_LOCATION", "US"),
        default_query_job_config=bigquery.QueryJobConfig(default_dataset=f"{project}.{SCHEMA}"),
    )
    failed = False

    with duckdb.connect(os.environ["DUCKDB_PATH"], read_only=True) as connection:
        connection.execute("SET schema = 'main_marts'")
        for table, keys in KEYS.items():
            sql = FACT_SQL if table == "fct_network_performance" else f"SELECT * FROM {table}"  # noqa: S608
            left, right = read_duckdb(connection, sql), read_bigquery(client, sql)
            different = count_differences(left, right, keys)
            matches = different == 0 and len(left) == len(right)
            failed |= not matches
            print(
                f"{'OK  ' if matches else 'DIFF'} | {table:<24} | DuckDB {len(left):>6,} rows "
                f"| BigQuery {len(right):>6,} rows | {different} different"
            )

    print("THE WAREHOUSES ARE DIFFERENT" if failed else "BOTH WAREHOUSES MATCH")
    return int(failed)


if __name__ == "__main__":
    sys.exit(main())
