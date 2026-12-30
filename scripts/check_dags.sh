#!/usr/bin/env bash
# Wait for the running Airflow to load both DAGs, and fail on any import error.
set -euo pipefail

airflow() { docker compose exec -T airflow-scheduler airflow "$@" 2>/dev/null; }

for _ in $(seq 1 30); do
    dags=$(airflow dags list --output plain || true)
    if grep -q internet_speed_quarterly <<< "$dags" && grep -q publish_to_bigquery <<< "$dags"; then
        errors=$(airflow dags list-import-errors --output json)
        if [ "$(tr -d '[:space:]' <<< "$errors")" = "[]" ] || grep -q "No data found" <<< "$errors"; then
            echo "BOTH DAGS LOADED"
            exit 0
        fi
        echo "$errors"
        exit 1
    fi
    sleep 5
done

echo "THE DAGS DID NOT LOAD"
airflow dags list-import-errors || true
exit 1
