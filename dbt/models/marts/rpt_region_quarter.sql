-- Tabel siap pakai untuk dashboard: satu kabupaten/kota x kuartal x jenis jaringan.

with aggregated as (

    select
        region_key,
        quarter_key,
        network_type_key,
        {{ weighted_avg('avg_download_mbps') }} as avg_download_mbps,
        {{ weighted_avg('avg_upload_mbps') }} as avg_upload_mbps,
        {{ weighted_avg('avg_latency_ms') }} as avg_latency_ms,
        sum(tests) as tests,
        count(*) as tiles
    from {{ ref('fct_network_performance') }}
    group by region_key, quarter_key, network_type_key

),

compared as (

    -- Pembanding diambil dari kuartal yang sama tahun lalu (key dikurangi 10).
    -- Kalau tes tahun lalu terlalu sedikit, pembandingnya sengaja dikosongkan.
    select
        current_quarter.*,
        last_year.avg_download_mbps as avg_download_mbps_last_year
    from aggregated as current_quarter
    left join aggregated as last_year
        on current_quarter.region_key = last_year.region_key
        and current_quarter.network_type_key = last_year.network_type_key
        and current_quarter.quarter_key = last_year.quarter_key + 10
        and last_year.tests >= {{ var('min_reliable_tests') }}

)

select
    quarters.quarter_start,
    quarters.quarter_name,
    network_types.network_type,
    regions.province_name,
    regions.region_name,
    regions.region_type,
    regions.longitude,
    regions.latitude,
    {{ coordinates('regions.latitude', 'regions.longitude') }} as coordinates,
    compared.avg_download_mbps,
    compared.avg_upload_mbps,
    compared.avg_latency_ms,
    compared.avg_download_mbps_last_year,
    compared.avg_download_mbps / compared.avg_download_mbps_last_year - 1 as download_growth_yoy,
    compared.tests,
    compared.tiles,
    compared.tests < {{ var('min_reliable_tests') }} as is_low_sample,
    quarters.quarter_start = max(quarters.quarter_start) over () as is_latest_quarter,
    -- Cakupan petak fixed di data Ookla melonjak sekitar 4 kali lipat di Q1 2022,
    -- jadi kuartal fixed sebelum itu tidak bisa dibandingkan dengan sesudahnya.
    network_types.network_type = 'mobile'
        or quarters.quarter_start >= date '2022-01-01' as is_trend_comparable
from compared
inner join {{ ref('dim_region') }} as regions
    on compared.region_key = regions.region_key
inner join {{ ref('dim_quarter') }} as quarters
    on compared.quarter_key = quarters.quarter_key
inner join {{ ref('dim_network_type') }} as network_types
    on compared.network_type_key = network_types.network_type_key
