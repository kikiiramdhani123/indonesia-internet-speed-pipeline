"""Quick look at the intermediate tables in the local DuckDB file (read-only)."""

import os

import duckdb

SQL_COVERAGE = """
    SELECT quarter_start, network_type,
           COUNT(*) AS tiles_worldwide,
           COUNT(*) FILTER (country_code = 'IDN') AS tiles_indonesia,
           COUNT(*) FILTER (region_id IS NOT NULL) AS tiles_with_region,
           COUNT(DISTINCT region_id) AS regencies_cities,
           SUM(tests) FILTER (region_id IS NOT NULL)::BIGINT AS tests_indonesia
    FROM main_staging.stg_ookla__performance
    JOIN main_intermediate.int_tile_locations USING (quadkey)
    GROUP BY ALL ORDER BY ALL
"""

SQL_PROVINCES = """
    SELECT province_name AS province,
           ROUND(SUM(avg_download_mbps * tests) FILTER (network_type = 'mobile')
                 / SUM(tests) FILTER (network_type = 'mobile'), 1) AS mobile_mbps,
           ROUND(SUM(avg_download_mbps * tests) FILTER (network_type = 'fixed')
                 / SUM(tests) FILTER (network_type = 'fixed'), 1) AS fixed_mbps,
           SUM(tests)::BIGINT AS tests
    FROM main_staging.stg_ookla__performance
    JOIN main_intermediate.int_tile_locations USING (quadkey)
    JOIN main_intermediate.int_regions USING (region_id)
    WHERE quarter_start = (SELECT MAX(quarter_start) FROM main_staging.stg_ookla__performance)
    GROUP BY 1 ORDER BY mobile_mbps DESC
"""

with duckdb.connect(os.environ["DUCKDB_PATH"], read_only=True) as connection:
    connection.execute("LOAD spatial")
    print("Data coverage")
    connection.sql(SQL_COVERAGE).show(max_width=140)
    print("Average download speed per province, latest quarter (weighted by tests)")
    connection.sql(SQL_PROVINCES).show(max_rows=40, max_width=140)
