{#
  A quadkey is the address of a map tile. Each digit (0-3) holds one bit of the X
  position and one bit of the Y position. The tile center is calculated from it
  because the 2019 and Q3 2021 files have no tile_x and tile_y columns.
#}
{% macro quadkey_x(column) -%}
    list_sum(list_transform(range(1, 17), i -> (substr({{ column }}, i, 1)::int & 1) << (16 - i)))
{%- endmacro %}

{% macro quadkey_y(column) -%}
    list_sum(list_transform(range(1, 17), i -> (substr({{ column }}, i, 1)::int >> 1) << (16 - i)))
{%- endmacro %}

{% macro quadkey_longitude(column) -%}
    ({{ quadkey_x(column) }} + 0.5) / 65536 * 360 - 180
{%- endmacro %}

{% macro quadkey_latitude(column) -%}
    degrees(atan(sinh(pi() * (1 - 2 * ({{ quadkey_y(column) }} + 0.5) / 65536))))
{%- endmacro %}
