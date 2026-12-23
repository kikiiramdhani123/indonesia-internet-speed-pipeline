select
    shapeID as region_id,
    trim(shapeName) as source_name,
    st_makevalid(geom) as geom
from st_read({{ boundary_file('idn_adm2.geojson') }})
