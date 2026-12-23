with quarters as (

    select distinct quarter_start
    from {{ ref('int_country_performance') }}

)

select
    cast({{ quarter_key('quarter_start') }} as int) as quarter_key,
    quarter_start,
    cast(extract(year from quarter_start) as int) as year,
    cast(extract(quarter from quarter_start) as int) as quarter,
    concat(
        cast(extract(year from quarter_start) as {{ dbt.type_string() }}), ' Q',
        cast(extract(quarter from quarter_start) as {{ dbt.type_string() }})
    ) as quarter_name
from quarters
