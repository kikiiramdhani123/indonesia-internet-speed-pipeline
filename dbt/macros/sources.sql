{# Path of the Ookla files for the year and quarter variables #}
{% macro ookla_files() -%}
    '{{ env_var("RAW_DATA_DIR") }}/ookla/type=*/year={{ var("year") }}/quarter={{ var("quarter") }}/*.parquet'
{%- endmacro %}

{% macro boundary_file(file_name) -%}
    '{{ env_var("RAW_DATA_DIR") }}/boundaries/{{ file_name }}'
{%- endmacro %}
