{{ config(materialized='incremental', incremental_strategy='append') }}

-- Satu baris = satu petak, dengan negara dan kabupaten/kotanya.
-- Lokasi petak tidak pernah berubah, jadi run berikutnya cukup memproses petak baru.

with new_tiles as (

    select distinct quadkey
    from {{ ref('stg_ookla__performance') }}
    {% if is_incremental() %}
    where quadkey not in (select quadkey from {{ this }})
    {% endif %}

),

points as (

    select
        quadkey,
        {{ quadkey_longitude('quadkey') }} as longitude,
        {{ quadkey_latitude('quadkey') }} as latitude
    from new_tiles

),

in_region as (

    -- min() membuat hasilnya selalu sama kalau titik persis di garis batas
    select points.quadkey, min(regions.region_id) as region_id
    from points
    inner join {{ ref('int_regions') }} as regions
        on st_intersects(st_point(points.longitude, points.latitude), regions.geom)
    where points.longitude between 94 and 142
        and points.latitude between -12 and 7
    group by points.quadkey

),

in_country as (

    select points.quadkey, min(grid.country_code) as country_code
    from points
    inner join {{ ref('int_country_grid') }} as grid
        on floor(points.longitude)::int = grid.cell_x
        and floor(points.latitude)::int = grid.cell_y
        and (
            grid.is_full_cell
            or st_intersects(st_point(points.longitude, points.latitude), grid.geom)
        )
    group by points.quadkey

)

select
    points.quadkey,
    points.longitude,
    points.latitude,
    -- Batas kabupaten/kota lebih rinci, jadi didahulukan daripada batas negara
    case when in_region.region_id is not null then 'IDN' else in_country.country_code end as country_code,
    in_region.region_id
from points
left join in_region on points.quadkey = in_region.quadkey
left join in_country on points.quadkey = in_country.quadkey
