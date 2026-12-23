{# 1 Juli 2026 menjadi 20263 (tahun 2026, kuartal 3) #}
{% macro quarter_key(column) -%}
    extract(year from {{ column }}) * 10 + extract(quarter from {{ column }})
{%- endmacro %}

{% macro network_type_key(column) -%}
    case {{ column }} when 'mobile' then 1 when 'fixed' then 2 end
{%- endmacro %}

{# Rata-rata yang ditimbang dengan jumlah tes #}
{% macro weighted_avg(column, weight='tests') -%}
    sum({{ column }} * {{ weight }}) / sum({{ weight }})
{%- endmacro %}
