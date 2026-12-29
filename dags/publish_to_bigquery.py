"""Publish the star schema from DuckDB to the BigQuery sandbox.

Started by hand on purpose: the sandbox has 10 GiB of storage for the lifetime
of the project. Run it after a new quarter, or when the 60-day table lifetime ends.
"""

from datetime import timedelta

import pendulum
from airflow.providers.standard.operators.bash import BashOperator
from airflow.sdk import DAG

VENV = "/opt/airflow/pipeline-venv/bin"

with DAG(
    dag_id="publish_to_bigquery",
    description="DuckDB star schema to BigQuery, then compare both",
    start_date=pendulum.datetime(2026, 1, 1, tz="UTC"),
    schedule=None,
    max_active_runs=1,
    default_args={
        "retries": 2,
        "retry_delay": timedelta(minutes=1),
        "cwd": "/app",
        "execution_timeout": timedelta(hours=1),
    },
    tags=["dbt", "bigquery"],
    doc_md=__doc__,
) as dag:
    # The pool keeps these tasks away from a dbt run that is writing to DuckDB
    load_to_bigquery = BashOperator(
        task_id="load_to_bigquery",
        bash_command=f"{VENV}/python -m ingestion.publish_bigquery",
        pool="duckdb",
    )
    dbt_build_bigquery = BashOperator(
        task_id="dbt_build_bigquery",
        bash_command=f"{VENV}/dbt --no-use-colors build --target bigquery",
        pool="duckdb",
    )
    compare_warehouses = BashOperator(
        task_id="compare_warehouses",
        bash_command=f"{VENV}/python scripts/compare_warehouses.py",
        pool="duckdb",
    )
    load_to_bigquery >> dbt_build_bigquery >> compare_warehouses
