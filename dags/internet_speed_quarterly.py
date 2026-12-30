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
    schedule=CronDataIntervalTimetable("0 0 1 */3 *", timezone="UTC"),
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
    # Ookla publishes a quarter several weeks after it ends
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

    # One task on purpose: the staging view points at one quarter, and parallel runs would overwrite it
    dbt_build = BashOperator(
        task_id="dbt_build",
        bash_command=f"{DBT} --no-use-colors build --vars '{{year: {YEAR}, quarter: {QUARTER}}}'",
        cwd="/app",
        pool="duckdb",
        execution_timeout=timedelta(hours=1),
    )

    wait_for_ookla >> downloads >> dbt_build
    download_boundaries >> dbt_build
