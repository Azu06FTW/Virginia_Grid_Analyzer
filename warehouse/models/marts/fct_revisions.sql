-- One row each time EIA changed a value after we had first collected it.

select
    measure,
    area,
    fuel_type,
    hour_utc,
    lag(value_mwh) over (
        partition by measure, area, fuel_type, hour_utc order by version
    ) as old_mwh,
    value_mwh as new_mwh,
    new_mwh - old_mwh as change_mwh,
    round(100 * change_mwh / nullif(old_mwh, 0), 2) as change_percent,
    fetched_at as seen_at
from {{ ref('eia_value_history') }}
qualify version > 1
