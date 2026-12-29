"""Check that the star schema in BigQuery is identical to the one in DuckDB."""

import os
import sys

import duckdb
from google.cloud import bigquery

# Averages can differ in the last digits because floats are summed in another order
TOLERANCE = 1e-6

FACT_SQL = """
    SELECT quarter_key, network_type_key, COUNT(*) AS n, COUNT(DISTINCT region_key) AS regions,
           SUM(tests) AS tests, SUM(devices) AS devices,
           SUM(avg_download_mbps * tests) / SUM(tests) AS download,
           SUM(avg_upload_mbps * tests) / SUM(tests) AS upload,
           SUM(avg_latency_ms * tests) / SUM(tests) AS latency,
           SUM(avg_latency_download_ms) AS latency_download,
           SUM(avg_latency_upload_ms) AS latency_upload
    FROM {table} GROUP BY quarter_key, network_type_key ORDER BY 1, 2
"""
# Compared row by row. The value is the list of key columns, used for sorting.
SMALL_TABLES = {
    "dim_region": "region_key",
    "dim_country": "country_code",
    "dim_quarter": "quarter_key",
    "dim_network_type": "network_type_key",
    "fct_country_quarter": "country_code, quarter_key, network_type_key",
    "rpt_region_quarter": "region_name, quarter_start, network_type",
    "rpt_country_quarter": "country_name, quarter_start, network_type",
}


def same(left, right) -> bool:
    if isinstance(left, float) and right is not None:
        return abs(left - float(right)) <= TOLERANCE * max(1.0, abs(left))
    return left == right


def main() -> int:
    project = os.environ["GCP_PROJECT_ID"]
    client = bigquery.Client(project=project, location=os.environ.get("BQ_LOCATION", "US"))
    failed = False

    with duckdb.connect(os.environ["DUCKDB_PATH"], read_only=True) as connection:
        checks = {"fct_network_performance": FACT_SQL}
        for name, keys in SMALL_TABLES.items():
            columns = [row[0] for row in connection.execute(f"DESCRIBE main_marts.{name}").fetchall()]
            checks[name] = f"SELECT {', '.join(columns)} FROM {{table}}"

        for name, sql in checks.items():
            keys = SMALL_TABLES.get(name)
            local = connection.execute(sql.format(table=f"main_marts.{name}"))
            names = [column[0] for column in local.description]
            left = [tuple(row) for row in local.fetchall()]
            table = f"`{project}.internet_speed_marts.{name}`"
            right = [tuple(row.values()) for row in client.query(sql.format(table=table)).result()]
            if keys:
                # Sorted here, because the two databases may order text differently
                positions = [names.index(key.strip()) for key in keys.split(",")]
                left.sort(key=lambda row: [row[i] for i in positions])
                right.sort(key=lambda row: [row[i] for i in positions])

            different = sum(
                not all(same(a, b) for a, b in zip(row_left, row_right))
                for row_left, row_right in zip(left, right)
            )
            ok = len(left) == len(right) and different == 0
            failed |= not ok
            what = "quarter x network groups" if name == "fct_network_performance" else "rows"
            print(f"{'OK  ' if ok else 'DIFF'} | {name:<24} | DuckDB {len(left):>6,} | BigQuery {len(right):>6,} {what} | {different} different")

    print("BOTH WAREHOUSES MATCH" if not failed else "THE WAREHOUSES ARE DIFFERENT")
    return int(failed)


if __name__ == "__main__":
    sys.exit(main())
