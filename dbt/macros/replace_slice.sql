{#
  Custom incremental strategy: replace one whole "slice" of the data
  (here: quarter x network type) with the result of the latest run.

  The built-in delete+insert strategy matches every old row with every new row that
  has the same key. One slice holds hundreds of thousands of rows, so a rerun did
  not finish. Here the slice keys are made distinct first.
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
