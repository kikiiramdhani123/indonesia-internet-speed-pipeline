select
    ADM0_A3 as country_code,
    NAME_LONG as country_name,
    CONTINENT as continent,
    st_makevalid(geom) as geom
from st_read('/vsizip/' || {{ boundary_file('ne_10m_admin_0_countries.zip') }})
