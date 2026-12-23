"""Ringkasan star schema dari DuckDB lokal (hanya membaca)."""

import os

import duckdb

QUERIES = {
    "Isi tabel": """
        SELECT 'fct_network_performance' AS tabel, COUNT(*) AS baris, SUM(tests)::BIGINT AS tes
        FROM main_marts.fct_network_performance
        UNION ALL
        SELECT 'fct_country_quarter', COUNT(*), SUM(tests)::BIGINT FROM main_marts.fct_country_quarter
        UNION ALL
        SELECT 'rpt_region_quarter', COUNT(*), SUM(tests)::BIGINT FROM main_marts.rpt_region_quarter
    """,
    "Indonesia per kuartal (download Mbps)": """
        SELECT quarter_name AS kuartal, network_type AS jaringan,
               ROUND(avg_download_mbps, 1) AS download, ROUND(avg_upload_mbps, 1) AS upload,
               ROUND(avg_latency_ms, 1) AS latency_ms, tests AS tes
        FROM main_marts.fct_country_quarter
        JOIN main_marts.dim_quarter USING (quarter_key)
        JOIN main_marts.dim_network_type USING (network_type_key)
        WHERE country_code = 'IDN' ORDER BY quarter_key, network_type
    """,
    "ASEAN, jaringan mobile, kuartal terbaru": """
        SELECT country_name AS negara, ROUND(avg_download_mbps, 1) AS download, tests AS tes
        FROM main_marts.fct_country_quarter
        JOIN main_marts.dim_country USING (country_code)
        WHERE is_asean AND network_type_key = 1
          AND quarter_key = (SELECT MAX(quarter_key) FROM main_marts.dim_quarter)
        ORDER BY avg_download_mbps DESC
    """,
    "10 kabupaten/kota dengan mobile paling lambat, kuartal terbaru (minimal 100 tes)": """
        SELECT region_name AS wilayah, province_name AS provinsi,
               ROUND(avg_download_mbps, 1) AS download,
               ROUND(download_growth_yoy * 100, 1) AS pertumbuhan_persen, tests::BIGINT AS tes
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
