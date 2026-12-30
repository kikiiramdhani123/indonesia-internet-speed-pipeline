{{ config(enabled=target.type == 'duckdb') }}

-- Tests per quarter in the country fact table must equal the source data exactly.
with source_totals as (
    select
        cast({{ quarter_key('quarter_start') }} as int) as quarter_key,
        {{ network_type_key('network_type') }} as network_type_key,
        sum(tests) as tests,
        count(*) as tiles
    from {{ ref('stg_ookla__performance') }}
    group by 1, 2
),
fact_totals as (
    select quarter_key, network_type_key, sum(tests) as tests, sum(tiles) as tiles
    from {{ ref('fct_country_quarter') }}
    group by 1, 2
)
select source_totals.*, fact_totals.tests as fact_tests, fact_totals.tiles as fact_tiles
from source_totals
left join fact_totals using (quarter_key, network_type_key)
where source_totals.tests is distinct from fact_totals.tests
    or source_totals.tiles is distinct from fact_totals.tiles
