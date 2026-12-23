{{ config(
    materialized='incremental',
    incremental_strategy='replace_slice',
    unique_key=['quarter_start', 'network_type']
) }}

-- Satu baris = satu petak di Indonesia x kuartal x jenis jaringan.
-- Menjalankan ulang satu kuartal menghapus lalu mengisi lagi kuartal itu saja.

select
    performance.quadkey,
    performance.quarter_start,
    performance.network_type,
    regions.region_key,
    performance.avg_download_mbps,
    performance.avg_upload_mbps,
    performance.avg_latency_ms,
    performance.avg_latency_download_ms,
    performance.avg_latency_upload_ms,
    performance.tests,
    performance.devices
from {{ ref('stg_ookla__performance') }} as performance
inner join {{ ref('int_tile_locations') }} as locations
    on performance.quadkey = locations.quadkey
inner join {{ ref('int_regions') }} as regions
    on locations.region_id = regions.region_id
