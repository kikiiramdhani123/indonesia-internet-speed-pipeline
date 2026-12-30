select * from {{ source('internet_speed_raw', 'countries') }}
