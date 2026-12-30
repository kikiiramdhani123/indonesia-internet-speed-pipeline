{{ config(enabled=target.type == 'duckdb') }}

-- Coastal tiles can have their center in the sea. A few are normal, many are not.
select sum(performance.tests) filter (where locations.country_code is null) / sum(performance.tests) as share
from {{ ref('stg_ookla__performance') }} as performance
inner join {{ ref('int_tile_locations') }} as locations on performance.quadkey = locations.quadkey
having share > 0.03
