{{ config(enabled=target.type == 'duckdb') }}

-- Total tes Indonesia di fact table harus sama persis dengan data sumbernya.
with source_totals as (
    select
        cast({{ quarter_key('performance.quarter_start') }} as int) as quarter_key,
        {{ network_type_key('performance.network_type') }} as network_type_key,
        sum(performance.tests) as tests
    from {{ ref('stg_ookla__performance') }} as performance
    where performance.quadkey in (
        select quadkey from {{ ref('int_tile_locations') }} where region_id is not null
    )
    group by 1, 2
),
fact_totals as (
    select quarter_key, network_type_key, sum(tests) as tests
    from {{ ref('fct_network_performance') }}
    group by 1, 2
)
select source_totals.*, fact_totals.tests as fact_tests
from source_totals
left join fact_totals using (quarter_key, network_type_key)
where source_totals.tests is distinct from fact_totals.tests
