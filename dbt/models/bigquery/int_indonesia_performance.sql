-- BigQuery version of the DuckDB model with the same name.
-- The quarter and network type are read from the table name, for example 20263_mobile.

select
    quadkey,
    date(
        cast(substr(_table_suffix, 1, 4) as int64),
        cast(substr(_table_suffix, 5, 1) as int64) * 3 - 2,
        1
    ) as quarter_start,
    substr(_table_suffix, 7) as network_type,
    region_key,
    avg_download_mbps,
    avg_upload_mbps,
    avg_latency_ms,
    avg_latency_download_ms,
    avg_latency_upload_ms,
    tests,
    devices
from {{ source('internet_speed_raw', 'indonesia_performance') }}
