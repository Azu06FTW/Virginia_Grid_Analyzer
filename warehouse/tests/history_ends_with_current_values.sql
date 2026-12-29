-- The last version in the history should be the value in the fact tables, for every hour.
with current_values as (
    select 'demand' as measure, area, 'ALL' as fuel_type, hour_utc, demand_mwh as value_mwh
    from {{ ref('fct_demand') }}
    union all
    select 'generation', 'PJM', fuel_type, hour_utc, generation_mwh from {{ ref('fct_generation') }}
    union all
    select 'forecast', area, 'ALL', hour_utc, forecast_mwh from {{ ref('fct_forecast') }}
),

last_versions as (
    select measure, area, fuel_type, hour_utc, value_mwh
    from {{ ref('eia_value_history') }}
    where not (measure = 'generation' and fuel_type = 'ALL') -- EIA's total is not in fct_generation
    qualify row_number() over (partition by measure, area, fuel_type, hour_utc order by version desc) = 1
)

select measure, area, fuel_type, hour_utc, last_versions.value_mwh as in_history, current_values.value_mwh as in_table
from last_versions
full outer join current_values using (measure, area, fuel_type, hour_utc)
where last_versions.hour_utc is null
    or current_values.hour_utc is null
    or last_versions.value_mwh is distinct from current_values.value_mwh
