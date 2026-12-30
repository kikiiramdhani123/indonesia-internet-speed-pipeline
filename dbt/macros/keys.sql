{# 1 July 2026 becomes 20263 (year 2026, quarter 3) #}
{% macro quarter_key(column) -%}
    extract(year from {{ column }}) * 10 + extract(quarter from {{ column }})
{%- endmacro %}

{% macro network_type_key(column) -%}
    case {{ column }} when 'mobile' then 1 when 'fixed' then 2 end
{%- endmacro %}

{# Average weighted by the number of tests #}
{% macro weighted_avg(column, weight='tests') -%}
    sum({{ column }} * {{ weight }}) / sum({{ weight }})
{%- endmacro %}

{# Text "latitude,longitude", which Data Studio reads as a point on the map #}
{% macro coordinates(latitude, longitude) -%}
    {%- set to_text = 'format' if target.type == 'bigquery' else 'printf' -%}
    {{ to_text }}('%.5f,%.5f', {{ latitude }}, {{ longitude }})
{%- endmacro %}
