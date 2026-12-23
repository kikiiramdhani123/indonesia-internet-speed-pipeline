select
    country_code,
    country_name,
    continent,
    country_code in (
        'BRN', 'IDN', 'KHM', 'LAO', 'MMR', 'MYS', 'PHL', 'SGP', 'THA', 'TLS', 'VNM'
    ) as is_asean
from {{ ref('stg_natural_earth__countries') }}

union all

select 'UNK', 'Tidak diketahui (titik tengah petak di laut)', 'Tidak diketahui', false
