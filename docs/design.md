# Design

This document explains what the pipeline is built for, how the data is modeled, and why each choice was made.

## Questions

1. Which regencies and cities have the slowest internet, and how fast are they catching up since 2019?
2. How large is the gap between mobile and fixed networks in each area?
3. Where does Indonesia stand compared with other countries?

## Data sources

| Source | Content | License |
|---|---|---|
| Ookla Open Data (public S3, Parquet) | 62 files: 31 quarters (Q1 2019 – Q3 2026) × mobile and fixed | CC BY-NC-SA 4.0 |
| geoBoundaries IDN ADM2 | 519 polygons from 2020: 514 regencies and cities, and 5 other areas (lakes, a reservoir, a forest) | CC BY 3.0 IGO |
| geoBoundaries IDN ADM1 | 34 province boundaries, 2017 version | ODbL 1.0 |
| Natural Earth 10m | country boundaries | public domain |

Measured on 23 December 2026:

- 301,440,856 rows in total (mobile 117,445,731, fixed 183,995,125), 15.7 GB of Parquet.
- Q3 2026 has 10,118,288 rows worldwide. Of these, 437,126 fall inside an Indonesian regency or city (mobile 181,714, fixed 255,412). They hold 8.9 million tests and cover all 514 regencies and cities.
- Schema drift: the 2019 files and Q3 2021 have no `tile_x`, `tile_y`, `avg_lat_down_ms`, or `avg_lat_up_ms`. Coordinates are calculated from `quadkey` for every quarter. They differ from the official columns only by rounding (0.00005 degrees at most).

## Data model

| Table | Grain (one row =) | Main content |
|---|---|---|
| `fct_network_performance` | one tile in Indonesia × quarter × network type | download, upload, latency, tests, devices |
| `fct_country_quarter` | one country × quarter × network type | weighted averages, tests, tiles |
| `dim_region` | one regency or city | name, province, a point for maps |
| `dim_country` | one country, plus an `UNK` row | name, continent, ASEAN flag |
| `dim_quarter` | one quarter | year, quarter, first day |
| `dim_network_type` | mobile or fixed | name |
| `rpt_region_quarter` | one regency or city × quarter × network type | dashboard table, with growth since last year |
| `rpt_country_quarter` | one country × quarter × network type | dashboard table, without the `UNK` row |

Average speeds are always weighted by `tests`. They are not Ookla's official medians. `devices` must not be summed across tiles or quarters as a number of unique people.

## Decisions

### Processing

| Decision | Reason |
|---|---|
| DuckDB for the heavy work | It is columnar like BigQuery and reads Parquet directly. In a test with 20.4 million rows on 2 cores, it was 5 to 31 times faster than PostgreSQL 16. |
| Tile locations are stored in `int_tile_locations` (incremental) | A tile never moves, so the next quarter only processes new tiles. |
| Country borders are cut into 1 × 1 degree cells | Joining 7.9 million tiles to countries went from more than 9 minutes (stopped) to 14 seconds on 2 cores. |
| A custom incremental strategy, `replace_slice` | The built-in `delete+insert` matches every old row with every new row. Rerunning one quarter took more than 8 minutes (stopped). Now a full `dbt build` takes 28 seconds. |
| Tiles without a country go to an `UNK` row | The total number of tests in the fact table stays equal to the source. |
| Areas with fewer than 100 tests get `is_low_sample` | Their averages are less reliable, and they are not used as a comparison for the next year. The limit of 100 is my own assumption. |
| `is_latest_quarter` and `is_trend_comparable` are calculated in dbt | Most dashboard filters follow the newest quarter without manual changes, and the fixed trend starts in Q1 2022. Chart titles and the two cards that compare with last year have fixed dates and need a manual update. |
| Generic tests are written in the project, without dbt_utils | `dbt deps` downloads packages from GitHub, which was blocked on my network. |

### Airflow

| Decision | Reason |
|---|---|
| One `dbt_build` task per run, not one per layer | The staging view points at one quarter. With separate tasks, two runs could overwrite each other's view halfway. |
| An Airflow pool named `duckdb` with 1 slot | DuckDB allows one writer at a time. Downloads can still run in parallel. |
| `catchup=False`, with history loaded by a backfill | Turning on the DAG does not immediately download 15 GB. |
| dbt has its own virtual environment in the Airflow image | Airflow and dbt need different versions of the same packages. |
| The `publish_to_bigquery` DAG is started by hand | A full load uses about 0.65 GiB of a quota that never resets. |

### BigQuery

| Decision | Reason |
|---|---|
| Only Indonesian tiles and country totals are loaded | The sandbox has 10 GiB of storage for the lifetime of a project, and deleting data does not give it back. |
| One raw table per quarter and network type | Reloading replaces one table and needs no DML, which the sandbox does not allow. |
| Clustering instead of date partitions | Partitions of old quarters would pass the 60-day limit of the sandbox immediately. |
| The same mart models run on DuckDB and BigQuery | The BigQuery target only replaces the `int_*` layer with views on the loaded tables. |
| `fct_network_performance` is a view in BigQuery | The 9 million rows are stored once, which saves quota. |
| Tables with unchanged content are not loaded again | A fingerprint of the content is stored as a BigQuery label. |

### Versions and CI

| Decision | Reason |
|---|---|
| dbt Core 1.11.17, not 1.12 or 2.0 | Version 1.12 downloads a file from GitHub Releases during installation, and that connection is blocked on my development laptop. Critical support for 1.11 ended on 18 December 2026, so this should be upgraded once that access is available. |
| CI runs on one real quarter instead of made-up sample data | It uses the same commands as the README, and a clean build of 10.1 million rows takes less than a minute. The raw files are cached between runs. |
| CI does not connect to BigQuery | It would need a key in GitHub and use storage quota on every push. BigQuery is checked by `compare_warehouses.py` after each publish instead. |
