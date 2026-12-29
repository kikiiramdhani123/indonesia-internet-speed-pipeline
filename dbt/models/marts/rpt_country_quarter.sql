-- Tabel siap pakai untuk dashboard: satu negara x kuartal x jenis jaringan.

select
    quarters.quarter_start,
    quarters.quarter_name,
    network_types.network_type,
    countries.country_name,
    countries.continent,
    countries.is_asean,
    countries.country_code = 'IDN' as is_indonesia,
    fact.avg_download_mbps,
    fact.avg_upload_mbps,
    fact.avg_latency_ms,
    fact.tests,
    fact.tests < {{ var('min_reliable_tests') }} as is_low_sample,
    quarters.quarter_start = max(quarters.quarter_start) over () as is_latest_quarter
from {{ ref('fct_country_quarter') }} as fact
inner join {{ ref('dim_country') }} as countries
    on fact.country_code = countries.country_code
inner join {{ ref('dim_quarter') }} as quarters
    on fact.quarter_key = quarters.quarter_key
inner join {{ ref('dim_network_type') }} as network_types
    on fact.network_type_key = network_types.network_type_key
where fact.country_code <> 'UNK'
