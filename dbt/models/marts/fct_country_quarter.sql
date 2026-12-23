-- Grain: satu negara x kuartal x jenis jaringan.

select
    country_code,
    cast({{ quarter_key('quarter_start') }} as int) as quarter_key,
    {{ network_type_key('network_type') }} as network_type_key,
    avg_download_mbps,
    avg_upload_mbps,
    avg_latency_ms,
    tests,
    tiles
from {{ ref('int_country_performance') }}
