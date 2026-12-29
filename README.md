# Indonesia Internet Speed Pipeline

A batch data pipeline that turns 301 million rows of open Speedtest by Ookla data (Q1 2019 – Q3 2026) into a star schema of internet speed for all 514 Indonesian regencies and cities.

**Status:** stage 6 of 7 (dashboard in Data Studio). Next: CI and the final README.

## Dashboard

[Open the live dashboard in Data Studio](https://datastudio.google.com/reporting/a67bdbd6-e508-474e-879c-4d1ebc6e41cf)

![Dashboard with download speed by quarter, a map of regencies and cities, the slowest areas, and a comparison with ASEAN countries](docs/dashboard/dashboard.png)

The line chart covers every quarter since 2019. The other charts show the latest quarter only. The live version reads BigQuery sandbox tables, which expire after 60 days, so there is also a [PDF copy](docs/dashboard/dashboard.pdf) from 29 December 2026.

## How it works

```
Ookla open data (S3, Parquet) + administrative boundaries
        │  Airflow: one run per quarter, with backfill
        ▼
Raw Parquet files, checked against their own metadata
        │  dbt + DuckDB: unify schemas, spatial join, tests
        ▼
Star schema: 2 fact tables, 4 dimensions, 2 reporting tables
        │  load jobs, one table per quarter and network type
        ▼
BigQuery: the same dbt marts, checked against DuckDB
        │
        ▼
Data Studio dashboard, reading the 2 reporting tables
```

Design decisions and their reasons are in [docs/design.md](docs/design.md) (in Indonesian for now).

## Run it

You need Docker with at least 7 GB of memory, and about 40 GB of free disk space for the full history.

1. Copy `.env.example` to `.env`.
2. Start Airflow:

   ```powershell
   docker compose build
   docker compose up -d
   ```

3. Open http://localhost:8080 and turn on the `internet_speed_quarterly` DAG. The latest quarter runs automatically.
4. To load the full history, choose **Trigger → Backfill** with the dates 2019/01/01 to 2026/07/01.
5. Look at the results after all runs have finished:

   ```powershell
   docker compose build pipeline
   docker compose run --rm pipeline python scripts/preview_marts.py
   ```

Stop Airflow with `docker compose down`. The data and run history are kept.

The Airflow UI has no login page. This is safe only because its port is open to your own computer and nothing else.

## Publish to BigQuery

You need a free BigQuery sandbox project and a service account with the roles BigQuery Job User and BigQuery Data Editor. Put its key in `secrets/gcp-key.json`.

1. Check the plan first. This loads nothing:

   ```powershell
   docker compose run --rm pipeline python -m ingestion.publish_bigquery --dry-run
   ```

2. In Airflow, turn on the `publish_to_bigquery` DAG and choose **Trigger**.

The sandbox has 10 GiB of storage for the lifetime of a project, and a full load uses about 0.65 GiB. Tables that did not change are skipped. Tables expire after 60 days, so trigger the DAG again to rebuild them.

## Run a single step without Airflow

```powershell
docker compose run --rm pipeline python -m ingestion.download_boundaries
docker compose run --rm pipeline python -m ingestion.download_ookla --year 2026 --quarter 3
docker compose run --rm pipeline dbt build --vars '{year: 2026, quarter: 3}'
```

DuckDB allows one writer at a time, so do not run dbt this way while an Airflow run is active.

## Data sources and licenses

- Speedtest® by Ookla® Global Fixed and Mobile Network Performance Maps, CC BY-NC-SA 4.0.
- Regency and city boundaries: geoBoundaries (sources: BPS, WFP, and OCHA), CC BY 3.0 IGO.
- Province boundaries: geoBoundaries (source: OpenStreetMap, Wambacher), ODbL 1.0.
- Country boundaries: Made with Natural Earth, public domain.
