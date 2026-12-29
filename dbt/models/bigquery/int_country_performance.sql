-- BigQuery version of the DuckDB model with the same name.

select * from {{ source('internet_speed_raw', 'country_performance') }}
