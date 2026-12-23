select
    region_key,
    region_name,
    region_type,
    province_name,
    longitude,
    latitude
from {{ ref('int_regions') }}
