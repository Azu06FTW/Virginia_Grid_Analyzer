-- One row per hour, area and forecaster, keeping the value that was fetched last.
-- PJM's own day-ahead forecast is the only forecaster for now.

select
    hour_utc,
    area,
    'PJM' as forecaster,
    forecast_mwh,
    fetched_at
from {{ ref('stg_forecast') }}
qualify row_number() over (
    partition by hour_utc, area
    order by fetched_at desc, file_name desc
) = 1
