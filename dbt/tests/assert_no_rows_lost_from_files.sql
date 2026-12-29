{{ config(enabled=target.type == 'duckdb') }}

-- Jumlah baris di staging harus sama dengan metadata file Parquet mentahnya.
with files as (
    select sum(num_rows) as expected_rows
    from parquet_file_metadata({{ ookla_files() }})
),
staging as (
    select count(*) as actual_rows from {{ ref('stg_ookla__performance') }}
)
select *
from files
cross join staging
where expected_rows is distinct from actual_rows
