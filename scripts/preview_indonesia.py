"""Ringkasan cepat hasil tahap 2 dari DuckDB lokal (hanya membaca)."""

import os

import duckdb

SQL_COVERAGE = """
    SELECT quarter_start, network_type,
           COUNT(*) AS petak_dunia,
           COUNT(*) FILTER (country_code = 'IDN') AS petak_indonesia,
           COUNT(*) FILTER (region_id IS NOT NULL) AS petak_terpetakan,
           COUNT(DISTINCT region_id) AS kabupaten_kota,
           SUM(tests) FILTER (region_id IS NOT NULL)::BIGINT AS tes_indonesia
    FROM main_staging.stg_ookla__performance
    JOIN main_intermediate.int_tile_locations USING (quadkey)
    GROUP BY ALL ORDER BY ALL
"""

SQL_PROVINCES = """
    SELECT province_name AS provinsi,
           ROUND(SUM(avg_download_mbps * tests) FILTER (network_type = 'mobile')
                 / SUM(tests) FILTER (network_type = 'mobile'), 1) AS mobile_mbps,
           ROUND(SUM(avg_download_mbps * tests) FILTER (network_type = 'fixed')
                 / SUM(tests) FILTER (network_type = 'fixed'), 1) AS fixed_mbps,
           SUM(tests)::BIGINT AS tes
    FROM main_staging.stg_ookla__performance
    JOIN main_intermediate.int_tile_locations USING (quadkey)
    JOIN main_intermediate.int_regions USING (region_id)
    WHERE quarter_start = (SELECT MAX(quarter_start) FROM main_staging.stg_ookla__performance)
    GROUP BY 1 ORDER BY mobile_mbps DESC
"""

with duckdb.connect(os.environ["DUCKDB_PATH"], read_only=True) as connection:
    connection.execute("LOAD spatial")
    print("Cakupan data")
    connection.sql(SQL_COVERAGE).show(max_width=140)
    print("Rata-rata download per provinsi, kuartal terbaru (ditimbang jumlah tes)")
    connection.sql(SQL_PROVINCES).show(max_rows=40, max_width=140)
