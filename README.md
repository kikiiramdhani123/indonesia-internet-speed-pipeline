# Indonesia Internet Speed Pipeline

[![CI](https://github.com/kikiiramdhani123/indonesia-internet-speed-pipeline/actions/workflows/ci.yml/badge.svg)](https://github.com/kikiiramdhani123/indonesia-internet-speed-pipeline/actions/workflows/ci.yml)

How fast is the internet in each part of Indonesia, and is it catching up? Ookla publishes its Speedtest results as open data, but one row is a map tile of about 600 x 600 meters, not a place name. This pipeline processes 301 million of those rows (Q1 2019 to Q3 2026), finds the regency or city for each tile, and builds a star schema and a dashboard from the result.

Everything runs on free tools: Docker on a laptop, the BigQuery sandbox, and Data Studio. No credit card is needed.

[Live dashboard](https://datastudio.google.com/reporting/a67bdbd6-e508-474e-879c-4d1ebc6e41cf) | [dbt docs](https://kikiiramdhani123.github.io/indonesia-internet-speed-pipeline/) | [Design decisions](docs/design.md)

![Dashboard with the latest mobile and fixed speeds, a map of regencies and cities, download speed by quarter, the slowest areas, and a comparison with ASEAN countries](docs/dashboard/dashboard.png)

The live dashboard reads BigQuery sandbox tables, which expire after 60 days, so there is also a [PDF copy](docs/dashboard/dashboard.pdf) from 31 December 2026.

## What the data shows

- Average mobile download speed in Indonesia went from 10.4 Mbps in Q1 2019 to 79.3 Mbps in Q3 2026.
- In Q3 2026 that puts Indonesia 8th out of 11 ASEAN countries on mobile. Brunei is first with 295.6 Mbps.
- The gap inside the country is large. Kota Metro in Lampung reached 139.8 Mbps on mobile, Kabupaten Tambrauw in Papua Barat 12.1 Mbps.

These are averages weighted by the number of tests, so they differ from the medians that Ookla reports.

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

Three things needed extra work:

- **The columns change over time.** The 2019 and Q3 2021 files have no tile coordinates, so I calculate them from the tile ID (quadkey) for every quarter.
- **Matching millions of tiles to country borders was too slow.** I stopped the first version after 9 minutes. After cutting the borders into 1 x 1 degree cells, the same join took 14 seconds.
- **Rerunning a quarter did not finish.** dbt's built-in `delete+insert` compared every old row with every new row, and I stopped it after 8 minutes. With a small custom strategy that replaces one quarter at a time, the whole `dbt build` takes 28 seconds.

The other decisions and their reasons are in [docs/design.md](docs/design.md).

## Tests

On every push, GitHub Actions runs the unit tests, downloads one real quarter (10.1 million rows), builds all models, and runs the dbt tests. One of them checks that no row is lost between the raw files and staging. Others check that the number of tests in the fact tables equals the source. Another job starts Airflow and checks that both DAGs load.

After publishing to BigQuery, `scripts/compare_warehouses.py` compares every mart with DuckDB and fails if anything differs.

## Security

- Keys and passwords are read from `.env` and `secrets/`, which Git and Docker both ignore.
- Values go into SQL as parameters, not as text. Only table names from a fixed list in the code are written into a query.
- Files are downloaded over HTTPS from three known hosts, and their size and contents are checked before use.
- The pipeline and Airflow run as a normal user. Only the short setup step that prepares the folders runs as root.
- CI has read-only access to the repository, uses no secrets, and checks the code (Ruff security rules) and the dependencies (pip-audit).

This setup is meant for one person on one computer. The Airflow UI has no login page, so its port is only open to your own machine. On a server it would need user accounts, HTTPS, and a secret manager instead of a key file.

## Project structure

```
dags/           Airflow DAGs
ingestion/      Python: download the raw files, load the results into BigQuery
dbt/            models, tests, and macros
scripts/        checks and a quick look at the results
tests/          unit tests for the Python code
docker/         images for the pipeline and for Airflow
docs/           design decisions and the dashboard copy
```

## Run it

You need Docker with at least 7 GB of memory. One quarter needs about 6 GB of free disk space, the full history about 40 GB.

**One quarter, without Airflow:**

```powershell
Copy-Item .env.example .env
docker compose build pipeline
docker compose run --rm pipeline python -m ingestion.download_boundaries
docker compose run --rm pipeline python -m ingestion.download_ookla --year 2026 --quarter 3
docker compose run --rm pipeline dbt build --vars '{year: 2026, quarter: 3}'
docker compose run --rm pipeline python scripts/preview_marts.py
```

On macOS or Linux, use `cp` instead of `Copy-Item`. On Linux, also set `AIRFLOW_UID` in `.env` to the output of `id -u`.

**The full history, with Airflow:**

1. Copy `.env.example` to `.env` and change `POSTGRES_PASSWORD`. Then run `docker compose build` and `docker compose up -d`.
2. Open http://localhost:8080 and turn on the `internet_speed_quarterly` DAG. The latest quarter runs automatically.
3. Choose **Trigger → Backfill** with the dates 2019/01/01 to 2026/07/01.

Stop Airflow with `docker compose down`. The data and run history are kept. DuckDB allows one writer at a time, so do not run dbt by hand while an Airflow run is active.

## Publish to BigQuery

You need the full history, a free BigQuery sandbox project, and a service account with the roles BigQuery Job User and BigQuery Data Editor. Put your project ID in `.env` and the key in `secrets/gcp-key.json`. Git ignores both files.

1. Check the plan first. This loads nothing:

   ```powershell
   docker compose run --rm pipeline python -m ingestion.publish_bigquery --dry-run
   ```

2. In Airflow, turn on the `publish_to_bigquery` DAG and choose **Trigger**.

The sandbox has 10 GiB of storage for the lifetime of a project, and a full load uses about 0.65 GiB. Tables that did not change are skipped. Tables expire after 60 days, so trigger the DAG again to rebuild them.

## Limits of the data

- Fixed broadband before Q1 2022 cannot be compared with later quarters, because the data started to cover about four times more tiles in Indonesia. The dashboard leaves those quarters out.
- Mobile speed jumped from 58.4 to 79.3 Mbps in Q3 2026. The jump is in Ookla's raw files, and I have not found the cause.
- Regency boundaries are from 2020, so the Papua provinces created in 2022 are missing.
- About 1.9% of tests worldwide have no country, because the center of their tile is in the sea.
- The data does not say which operator was tested.

## Data sources and licenses

- Speedtest® by Ookla® Global Fixed and Mobile Network Performance Maps, CC BY-NC-SA 4.0.
- Regency and city boundaries: geoBoundaries (sources: BPS, WFP, and OCHA), CC BY 3.0 IGO.
- Province boundaries: geoBoundaries (source: OpenStreetMap, Wambacher), ODbL 1.0.
- Country boundaries: Made with Natural Earth, public domain.
