{#
  Cut polygons into cells of cell_size degrees.
  Country polygons are very detailed. After cutting, each tile is compared only
  with the pieces in its own cell instead of with whole countries.
#}
{% macro clip_to_grid(relation, cell_size) %}
    select
        country_code,
        cell_x,
        cell_y,
        st_intersection(geom, cell) as geom,
        st_covers(geom, cell) as is_full_cell
    from (
        select
            country_code,
            geom,
            cell_x,
            cell_y,
            st_makeenvelope(
                cell_x * {{ cell_size }}, cell_y * {{ cell_size }},
                (cell_x + 1) * {{ cell_size }}, (cell_y + 1) * {{ cell_size }}
            ) as cell
        from (
            select country_code, geom, cell_x, unnest(range(y_min, y_max + 1)) as cell_y
            from (
                select
                    country_code,
                    geom,
                    unnest(range(
                        floor(st_xmin(geom) / {{ cell_size }})::int,
                        floor(st_xmax(geom) / {{ cell_size }})::int + 1
                    )) as cell_x,
                    floor(st_ymin(geom) / {{ cell_size }})::int as y_min,
                    floor(st_ymax(geom) / {{ cell_size }})::int as y_max
                from (
                    select country_code, unnest(st_dump(geom)).geom as geom
                    from {{ relation }}
                )
                where st_dimension(geom) = 2
            )
        )
    )
    where st_intersects(geom, cell)
{% endmacro %}
