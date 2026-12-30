"""Summary of the star schema in the local DuckDB file (read-only)."""

import os

import duckdb

QUERIES = {
    "Table contents": """
        SELECT 'fct_network_performance' AS table_name, COUNT(*) AS row_count, SUM(tests)::BIGINT AS tests
        FROM main_marts.fct_network_performance
        UNION ALL
        SELECT 'fct_country_quarter', COUNT(*), SUM(tests)::BIGINT FROM main_marts.fct_country_quarter
        UNION ALL
        SELECT 'rpt_region_quarter', COUNT(*), SUM(tests)::BIGINT FROM main_marts.rpt_region_quarter
    """,
    "Indonesia per quarter (Mbps)": """
        SELECT quarter_name AS quarter, network_type AS network,
               ROUND(avg_download_mbps, 1) AS download, ROUND(avg_upload_mbps, 1) AS upload,
               ROUND(avg_latency_ms, 1) AS latency_ms, tests AS tests
        FROM main_marts.fct_country_quarter
        JOIN main_marts.dim_quarter USING (quarter_key)
        JOIN main_marts.dim_network_type USING (network_type_key)
        WHERE country_code = 'IDN' ORDER BY quarter_key, network_type
    """,
    "ASEAN, mobile, latest quarter": """
        SELECT country_name AS country, ROUND(avg_download_mbps, 1) AS download, tests AS tests
        FROM main_marts.fct_country_quarter
        JOIN main_marts.dim_country USING (country_code)
        WHERE is_asean AND network_type_key = 1
          AND quarter_key = (SELECT MAX(quarter_key) FROM main_marts.dim_quarter)
        ORDER BY avg_download_mbps DESC
    """,
    "10 slowest regencies and cities on mobile, latest quarter (at least 100 tests)": """
        SELECT region_name AS region, province_name AS province,
               ROUND(avg_download_mbps, 1) AS download,
               ROUND(download_growth_yoy * 100, 1) AS growth_percent, tests::BIGINT AS tests
        FROM main_marts.rpt_region_quarter
        WHERE network_type = 'mobile' AND NOT is_low_sample
          AND quarter_start = (SELECT MAX(quarter_start) FROM main_marts.dim_quarter)
        ORDER BY avg_download_mbps LIMIT 10
    """,
}

with duckdb.connect(os.environ["DUCKDB_PATH"], read_only=True) as connection:
    for title, sql in QUERIES.items():
        print(title)
        connection.sql(sql).show(max_rows=60, max_width=140)
