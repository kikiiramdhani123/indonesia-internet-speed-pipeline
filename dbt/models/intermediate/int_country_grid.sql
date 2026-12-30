-- Cutting in two steps is much faster than going to 1 degree directly

with coarse as (
    {{ clip_to_grid(ref('stg_natural_earth__countries'), 10) }}
)

{{ clip_to_grid('coarse', 1) }}
