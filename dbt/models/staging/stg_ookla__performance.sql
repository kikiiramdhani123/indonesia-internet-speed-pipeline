-- Satu baris = satu petak x kuartal x jenis jaringan, seluruh dunia.

with column_template as (

    -- Schema drift: file 2019 dan Q3 2021 tidak punya kolom latency ini.
    -- Template kosong menjamin kolomnya selalu ada (isinya NULL).
    select
        null::double as avg_lat_down_ms,
        null::double as avg_lat_up_ms
    where false

),

files as (

    select *
    from read_parquet({{ ookla_files() }}, hive_partitioning = true, union_by_name = true)

),

unioned as (

    select * from column_template
    union all by name
    select * from files

)

select
    quadkey,
    make_date(year::int, (quarter::int - 1) * 3 + 1, 1) as quarter_start,
    type as network_type,
    avg_d_kbps / 1000.0 as avg_download_mbps,
    avg_u_kbps / 1000.0 as avg_upload_mbps,
    avg_lat_ms::double as avg_latency_ms,
    avg_lat_down_ms as avg_latency_download_ms,
    avg_lat_up_ms as avg_latency_upload_ms,
    tests::bigint as tests,
    devices::bigint as devices
from unioned
