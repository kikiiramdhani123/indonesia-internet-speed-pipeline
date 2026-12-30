-- One row = the piece of one country inside one 1 x 1 degree cell.
-- Cut in two steps (10 degrees, then 1 degree) because that is faster.

with coarse as (
    {{ clip_to_grid(ref('stg_natural_earth__countries'), 10) }}
)

{{ clip_to_grid('coarse', 1) }}
