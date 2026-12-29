{{ config(enabled=target.type == 'duckdb') }}

-- Petak pesisir bisa bertitik tengah di laut. Wajar kalau sedikit, bukan kalau banyak.
select sum(performance.tests) filter (where locations.country_code is null) / sum(performance.tests) as share
from {{ ref('stg_ookla__performance') }} as performance
inner join {{ ref('int_tile_locations') }} as locations on performance.quadkey = locations.quadkey
having share > 0.03
