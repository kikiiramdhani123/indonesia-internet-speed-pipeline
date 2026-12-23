"""Cek apakah semua alamat yang dibutuhkan project bisa diakses dari dalam container."""

import urllib.error
import urllib.request

TARGETS = [
    ("PyPI (paket Python)", "https://pypi.org/simple/duckdb/"),
    ("Login Google", "https://oauth2.googleapis.com/token"),
    ("BigQuery API", "https://bigquery.googleapis.com/discovery/v1/apis/bigquery/v2/rest"),
    ("Data Ookla", "https://ookla-open-data.s3.amazonaws.com/parquet/performance/type=mobile/year=2026/quarter=3/2026-07-01_performance_mobile_tiles.parquet"),
    ("Batas wilayah", "https://www.geoboundaries.org/api/current/gbOpen/IDN/ADM2/"),
    ("Extension DuckDB", "http://extensions.duckdb.org/v1.5.5/linux_amd64/spatial.duckdb_extension.gz"),
    ("GitHub", "https://github.com/"),
    ("GitHub Releases", "https://github.com/dbt-labs/dbt/releases/download/v2.0.15/dbt_core_experimental_parser-2.0.15-py3-none-manylinux_2_28_x86_64.whl"),
]


def check(url: str) -> tuple[bool, str]:
    request = urllib.request.Request(url, headers={"Range": "bytes=0-99", "User-Agent": "check-network"})
    try:
        with urllib.request.urlopen(request, timeout=20) as response:
            response.read(100)
            return True, f"HTTP {response.status}"
    except urllib.error.HTTPError as error:
        # 404/405 dari endpoint login berarti server Google tetap bisa dihubungi
        reachable = "oauth2.googleapis.com" in url and error.code in (400, 404, 405)
        return reachable, f"HTTP {error.code}"
    except Exception as error:
        return False, f"{type(error).__name__}: {error}"


for name, url in TARGETS:
    ok, detail = check(url)
    print(f"{'OK   ' if ok else 'GAGAL'} | {name:<20} | {detail}")
