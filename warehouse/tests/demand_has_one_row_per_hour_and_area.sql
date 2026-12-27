select hour_utc, area, count(*) as copies
from {{ ref('fct_demand') }}
group by hour_utc, area
having count(*) > 1
