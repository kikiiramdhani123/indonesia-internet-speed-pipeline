{#
  Quadkey adalah alamat petak peta. Setiap digit (0-3) menyimpan satu bit posisi X
  dan satu bit posisi Y. Titik tengah petak dihitung dari sini karena file 2019
  dan Q3 2021 tidak punya kolom tile_x dan tile_y.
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
