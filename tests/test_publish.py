from datetime import UTC, date, datetime, timedelta
from types import SimpleNamespace

import duckdb
import pytest

from ingestion.publish_bigquery import Table, is_current, list_tables


@pytest.fixture
def connection():
    with duckdb.connect() as connection:
        connection.execute("""
            CREATE SCHEMA main_intermediate;
            CREATE SCHEMA main_staging;
            CREATE TABLE main_intermediate.int_indonesia_performance (
                quadkey VARCHAR, quarter_start DATE, network_type VARCHAR, region_key INTEGER,
                avg_download_mbps DOUBLE, avg_upload_mbps DOUBLE, avg_latency_ms DOUBLE,
                avg_latency_download_ms DOUBLE, avg_latency_upload_ms DOUBLE, tests BIGINT, devices BIGINT
            );
            CREATE TABLE main_intermediate.int_country_performance (country_code VARCHAR);
            CREATE TABLE main_intermediate.int_regions (region_key INTEGER, geom VARCHAR);
            CREATE TABLE main_staging.stg_natural_earth__countries (country_code VARCHAR, geom VARCHAR);
        """)
        yield connection


def add_tile(connection, network_type):
    connection.execute(
        "INSERT INTO main_intermediate.int_indonesia_performance VALUES (?, ?, ?, 1, 10, 5, 20, NULL, NULL, 3, 2)",
        ["0123", date(2026, 7, 1), network_type],
    )


def test_one_table_per_quarter_and_network_type(connection):
    add_tile(connection, "mobile")
    add_tile(connection, "fixed")

    rows = {table.name: table.rows for table in list_tables(connection)}

    assert rows["indonesia_performance_20263_mobile"] == 1
    assert rows["indonesia_performance_20263_fixed"] == 1


def test_values_are_never_run_as_sql(connection):
    add_tile(connection, "mobile")
    add_tile(connection, "x' OR '1'='1")

    injected = next(table for table in list_tables(connection) if "OR" in table.name)

    assert injected.rows == 1


def test_only_changed_or_expiring_tables_are_loaded_again():
    data = duckdb.sql("SELECT 1 AS tests")
    table = Table("small", data)

    def published(fingerprint=table.fingerprint, days_left=30):
        expires = datetime.now(UTC) + timedelta(days=days_left)
        return SimpleNamespace(num_rows=1, labels={"fingerprint": fingerprint}, expires=expires)

    assert is_current(published(), table)
    assert not is_current(published(fingerprint="other"), table)
    assert not is_current(published(days_left=3), table)
    assert not is_current(None, table)
