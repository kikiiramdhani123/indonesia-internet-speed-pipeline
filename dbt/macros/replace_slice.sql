{#
  Strategi incremental buatan sendiri: ganti seluruh isi satu "irisan" data
  (di sini: kuartal x jenis jaringan) dengan hasil run terbaru.

  Strategi bawaan delete+insert mencocokkan setiap baris lama dengan setiap baris
  baru yang key-nya sama. Karena satu irisan berisi ratusan ribu baris, run ulang
  jadi tidak selesai-selesai. Di sini key irisannya dibuat unik dulu.
#}
{% macro get_incremental_replace_slice_sql(arg_dict) %}
    {%- set target = arg_dict['target_relation'] -%}
    {%- set source = arg_dict['temp_relation'] -%}
    {%- set keys = arg_dict['unique_key'] | join(', ') -%}
    {%- set columns = arg_dict['dest_columns'] | map(attribute='quoted') | join(', ') -%}

    delete from {{ target }}
    where ({{ keys }}) in (select distinct {{ keys }} from {{ source }});

    insert into {{ target }} ({{ columns }})
    select {{ columns }} from {{ source }};
{% endmacro %}
