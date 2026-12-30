{{ config(
    materialized='incremental',
    incremental_strategy='replace_slice',
    unique_key=['quarter_start', 'network_type']
) }}

-- One row = one country x quarter x network type.
-- Tiles whose center is in the sea go to 'UNK', so no tests are lost.

select
    coalesce(locations.country_code, 'UNK') as country_code,
    performance.quarter_start,
    performance.network_type,
    {{ weighted_avg('performance.avg_download_mbps', 'performance.tests') }} as avg_download_mbps,
    {{ weighted_avg('performance.avg_upload_mbps', 'performance.tests') }} as avg_upload_mbps,
    {{ weighted_avg('performance.avg_latency_ms', 'performance.tests') }} as avg_latency_ms,
    sum(performance.tests)::bigint as tests,
    count(*) as tiles
from {{ ref('stg_ookla__performance') }} as performance
left join {{ ref('int_tile_locations') }} as locations
    on performance.quadkey = locations.quadkey
group by 1, 2, 3
