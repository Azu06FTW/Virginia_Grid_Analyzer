-- One row each time an EIA value changes. Most fetches repeat the same value, and those are left out.

with fetched as (

    select 'demand' as measure, area, 'ALL' as fuel_type, hour_utc, demand_mwh as value_mwh, fetched_at, file_name
    from {{ ref('stg_demand') }}
    union all
    select 'generation', 'PJM', fuel_type, hour_utc, generation_mwh, fetched_at, file_name
    from {{ ref('stg_generation') }}
    union all
    select 'forecast', area, 'ALL', hour_utc, forecast_mwh, fetched_at, file_name
    from {{ ref('stg_forecast') }}

),

changes as (

    select
        *,
        row_number() over (
            partition by measure, area, fuel_type, hour_utc order by fetched_at, file_name
        ) as fetch_number,
        lag(value_mwh) over (
            partition by measure, area, fuel_type, hour_utc order by fetched_at, file_name
        ) as value_before
    from fetched
    qualify fetch_number = 1 or value_mwh is distinct from value_before

)

select
    measure,
    area,
    fuel_type,
    hour_utc,
    value_mwh,
    fetched_at,
    row_number() over (
        partition by measure, area, fuel_type, hour_utc order by fetched_at, file_name
    ) as version
from changes
