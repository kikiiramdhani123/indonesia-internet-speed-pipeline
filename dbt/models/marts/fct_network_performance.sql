-- Grain: satu petak di Indonesia x kuartal x jenis jaringan.

select
    quadkey,
    region_key,
    cast({{ quarter_key('quarter_start') }} as int) as quarter_key,
    {{ network_type_key('network_type') }} as network_type_key,
    avg_download_mbps,
    avg_upload_mbps,
    avg_latency_ms,
    avg_latency_download_ms,
    avg_latency_upload_ms,
    tests,
    devices
from {{ ref('int_indonesia_performance') }}
