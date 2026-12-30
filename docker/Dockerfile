FROM python:3.13-slim

ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 HOME=/home/pipeline

# git is required by dbt
RUN apt-get update && apt-get install -y --no-install-recommends git && rm -rf /var/lib/apt/lists/*

COPY docker/requirements.txt /tmp/requirements.txt
RUN pip install --no-cache-dir -r /tmp/requirements.txt

# The home folder is open because docker-compose decides which user runs the container
RUN mkdir "$HOME" \
    && python -c "import duckdb; duckdb.connect().execute('INSTALL spatial')" \
    && chmod -R a+rwX "$HOME"

WORKDIR /app
USER 50000:0
