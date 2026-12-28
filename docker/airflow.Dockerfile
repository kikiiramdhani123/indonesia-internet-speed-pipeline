FROM apache/airflow:3.4.1-python3.13

# git is required by dbt
USER root
RUN apt-get update && apt-get install -y --no-install-recommends git && rm -rf /var/lib/apt/lists/*
USER airflow

# dbt and Airflow need different versions of the same packages,
# so the pipeline gets its own virtual environment.
COPY docker/requirements.txt /tmp/requirements.txt
RUN python -m venv /opt/airflow/pipeline-venv \
    && /opt/airflow/pipeline-venv/bin/pip install --no-cache-dir -r /tmp/requirements.txt \
    && /opt/airflow/pipeline-venv/bin/python -c "import duckdb; duckdb.connect().execute('INSTALL spatial')"
