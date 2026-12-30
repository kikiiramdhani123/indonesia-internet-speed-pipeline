-- One row = one regency or city (514), with its province.

with regencies as (

    select *
    from {{ ref('stg_geoboundaries__regencies') }}
    where source_name not in (select source_name from {{ ref('non_regency_areas') }})

),

-- Province and regency boundaries come from different sources, so their lines do
-- not match exactly. The province with the largest overlap is used.
best_province as (

    select
        regencies.region_id,
        provinces.source_name as province_source_name
    from regencies
    inner join {{ ref('stg_geoboundaries__provinces') }} as provinces
        on st_intersects(regencies.geom, provinces.geom)
    qualify row_number() over (
        partition by regencies.region_id
        order by st_area(st_intersection(regencies.geom, provinces.geom)) desc
    ) = 1

),

named as (

    select
        regencies.region_id,
        case
            when regencies.source_name like 'Kota %' then regencies.source_name
            else 'Kabupaten ' || regencies.source_name
        end as region_name,
        case when regencies.source_name like 'Kota %' then 'Kota' else 'Kabupaten' end as region_type,
        case
            -- These islands are missing from the 2017 province boundaries
            when regencies.source_name = 'Kepulauan Seribu' then 'DKI Jakarta'
            else province_names.province_name
        end as province_name,
        regencies.geom
    from regencies
    left join best_province on regencies.region_id = best_province.region_id
    left join {{ ref('province_names') }} as province_names
        on best_province.province_source_name = province_names.source_name

)

select
    -- Short numeric key for the fact table
    row_number() over (order by province_name, region_name)::int as region_key,
    *,
    -- A point that is always inside the region, for the dashboard map
    st_x(st_pointonsurface(geom)) as longitude,
    st_y(st_pointonsurface(geom)) as latitude
from named
