FROM python:3.13-slim

ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1

# git dibutuhkan dbt (dbt debug dan dbt deps)
RUN apt-get update && apt-get install -y --no-install-recommends git && rm -rf /var/lib/apt/lists/*

WORKDIR /app
COPY docker/requirements.txt /tmp/requirements.txt
RUN pip install --no-cache-dir -r /tmp/requirements.txt

# Extension spatial dipakai untuk mencocokkan petak ke wilayah
RUN python -c "import duckdb; duckdb.connect().execute('INSTALL spatial')"
