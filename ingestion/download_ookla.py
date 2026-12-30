"""Download one quarter of Ookla Speedtest data to data/raw/ookla.

Example: python -m ingestion.download_ookla --year 2026 --quarter 3
"""

import argparse
import sys
from pathlib import Path

import duckdb
import pyarrow.parquet as pq

from ingestion.download import SourceNotFound, download, is_current, remote_info, write_meta

BASE_URL = "https://ookla-open-data.s3.amazonaws.com/parquet/performance"
RAW_DIR = Path(__file__).resolve().parents[1] / "data" / "raw" / "ookla"
NETWORK_TYPES = ("mobile", "fixed")

# Columns that exist in EVERY quarter. Other columns come and go (schema drift).
REQUIRED_COLUMNS = {
    "quadkey", "tile", "avg_d_kbps", "avg_u_kbps", "avg_lat_ms", "tests", "devices",
}


def relative_path(network_type: str, year: int, quarter: int) -> str:
    first_month = (quarter - 1) * 3 + 1
    file_name = f"{year}-{first_month:02d}-01_performance_{network_type}_tiles.parquet"
    return f"type={network_type}/year={year}/quarter={quarter}/{file_name}"


def verify(path: Path) -> dict:
    """Compare the rows that can really be read with the count in the Parquet metadata."""
    parquet = pq.ParquetFile(path)
    expected_rows = parquet.metadata.num_rows
    columns = parquet.schema_arrow.names
    parquet.close()

    missing = REQUIRED_COLUMNS - set(columns)
    if missing:
        raise ValueError(f"required columns are missing: {sorted(missing)}")

    with duckdb.connect() as connection:
        connection.execute("SET memory_limit = '1GB'")
        rows, unique_tiles, tests = connection.execute(
            "SELECT COUNT(quadkey), COUNT(DISTINCT quadkey), SUM(tests)::BIGINT "
            "FROM read_parquet(?, hive_partitioning = false)",
            [str(path)],
        ).fetchone()

    if rows == 0 or rows != expected_rows:
        raise ValueError(f"read {rows:,} rows, the metadata says {expected_rows:,}")
    if unique_tiles != rows:
        raise ValueError(f"{rows - unique_tiles:,} duplicate quadkeys")
    return {"rows": rows, "tests": tests, "columns": columns}


def is_published(network_type: str, year: int, quarter: int) -> bool:
    try:
        remote_info(f"{BASE_URL}/{relative_path(network_type, year, quarter)}")
    except SourceNotFound:
        print(f"WAIT   | {network_type:<6} {year} Q{quarter} | not published yet")
        return False
    print(f"READY  | {network_type:<6} {year} Q{quarter}")
    return True


def ingest(network_type: str, year: int, quarter: int) -> None:
    relative = relative_path(network_type, year, quarter)
    url = f"{BASE_URL}/{relative}"
    target = RAW_DIR / relative
    label = f"{network_type:<6} {year} Q{quarter}"

    info = remote_info(url)
    if is_current(target, info):
        print(f"SKIP   | {label} | already downloaded and the source has not changed")
        return

    print(f"GET    | {label} | {(info['size'] or 0) / 1e6:,.0f} MB", flush=True)
    download(url, target, info)
    result = verify(target)
    write_meta(target, url, info, **result)
    print(f"OK     | {label} | {result['rows']:,} rows = metadata | {result['tests']:,} tests")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--year", type=int, required=True)
    parser.add_argument("--quarter", type=int, required=True, choices=(1, 2, 3, 4))
    parser.add_argument("--type", choices=NETWORK_TYPES, help="leave out for both mobile and fixed")
    parser.add_argument("--check", action="store_true", help="only check whether the data is published")
    args = parser.parse_args()
    network_types = [args.type] if args.type else NETWORK_TYPES

    if args.check:
        return int(not all(is_published(name, args.year, args.quarter) for name in network_types))

    failed = False
    for network_type in network_types:
        try:
            ingest(network_type, args.year, args.quarter)
        except SourceNotFound as error:
            print(f"FAILED | {network_type} | not available from Ookla yet ({error})")
            failed = True
        except Exception as error:
            print(f"FAILED | {network_type} | {type(error).__name__}: {error}")
            failed = True
    print("OOKLA INGESTION FAILED" if failed else "OOKLA INGESTION SUCCEEDED")
    return int(failed)


if __name__ == "__main__":
    sys.exit(main())
