-- Between an area's first and last hour, every hour should be there.
select
    area,
    datediff('hour', min(hour_utc), max(hour_utc)) + 1 as expected_hours,
    count(distinct hour_utc) as found_hours
from {{ ref('fct_demand') }}
group by area
having expected_hours != found_hours
