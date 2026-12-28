"""Download one quarter of Ookla data, then rebuild the star schema in DuckDB.

Each run handles one quarter: the run for 2026-07-01 processes Q3 2026.
"""

from datetime import timedelta

import pendulum
from airflow.providers.standard.operators.bash import BashOperator
from airflow.providers.standard.sensors.bash import BashSensor
from airflow.sdk import DAG
from airflow.timetables.interval import CronDataIntervalTimetable

PYTHON = "/opt/airflow/pipeline-venv/bin/python"
DBT = "/opt/airflow/pipeline-venv/bin/dbt"

YEAR = "{{ data_interval_start.year }}"
QUARTER = "{{ data_interval_start.quarter }}"
OOKLA = f"{PYTHON} -m ingestion.download_ookla --year {YEAR} --quarter {QUARTER}"

with DAG(
    dag_id="internet_speed_quarterly",
    description="Ookla Speedtest open data to a star schema, one quarter per run",
    start_date=pendulum.datetime(2019, 1, 1, tz="UTC"),
    # Runs on 1 Jan, 1 Apr, 1 Jul, and 1 Oct for the quarter that just ended
    schedule=CronDataIntervalTimetable("0 0 1 */3 *", timezone="UTC"),
    # Only the latest quarter runs automatically; older ones are started with a backfill
    catchup=False,
    max_active_runs=2,
    max_active_tasks=3,
    default_args={
        "retries": 3,
        "retry_delay": timedelta(minutes=1),
        "retry_exponential_backoff": True,
    },
    tags=["ookla", "dbt", "duckdb"],
    doc_md=__doc__,
) as dag:
    # Ookla publishes a quarter several weeks after it ends, so check once a day
    wait_for_ookla = BashSensor(
        task_id="wait_for_ookla",
        bash_command=f"cd /app && {OOKLA} --check",
        mode="reschedule",
        poke_interval=timedelta(days=1),
        timeout=timedelta(days=100),
    )

    downloads = [
        BashOperator(
            task_id=f"download_{network_type}",
            bash_command=f"{OOKLA} --type {network_type}",
            cwd="/app",
            execution_timeout=timedelta(hours=2),
        )
        for network_type in ("mobile", "fixed")
    ]

    download_boundaries = BashOperator(
        task_id="download_boundaries",
        bash_command=f"{PYTHON} -m ingestion.download_boundaries",
        cwd="/app",
        execution_timeout=timedelta(minutes=30),
    )

    # A single task on purpose. The staging view points at one quarter, so splitting
    # the layers would let two runs overwrite each other's view halfway through.
    dbt_build = BashOperator(
        task_id="dbt_build",
        bash_command=f"{DBT} --no-use-colors build --vars '{{year: {YEAR}, quarter: {QUARTER}}}'",
        cwd="/app",
        pool="duckdb",
        execution_timeout=timedelta(hours=1),
    )

    wait_for_ookla >> downloads >> dbt_build
    download_boundaries >> dbt_build
