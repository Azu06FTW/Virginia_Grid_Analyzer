-- One row per hour and area, keeping the value that was fetched last.

select
    hour_utc,
    area,
    demand_mwh,
    fetched_at
from {{ ref('stg_demand') }}
qualify row_number() over (
    partition by hour_utc, area
    order by fetched_at desc, file_name desc
) = 1
