-- One row per hour and fuel type, keeping the value that was fetched last.
-- Values that cannot be right are kept as EIA sent them, and marked in the quality column.

with latest as (

    select hour_utc, fuel_type, generation_mwh, fetched_at
    from {{ ref('stg_generation') }}
    qualify row_number() over (
        partition by hour_utc, fuel_type
        order by fetched_at desc, file_name desc
    ) = 1

),

totals as (

    select
        hour_utc,
        generation_mwh as total,
        median(generation_mwh) over (partition by date_trunc('month', hour_utc)) as usual_total
    from latest
    where fuel_type = 'ALL'

),

compared as (

    select
        *,
        sum(generation_mwh) over (partition by hour_utc) as fuels_added_up,
        generation_mwh - lag(generation_mwh) over (partition by fuel_type order by hour_utc) as from_previous,
        generation_mwh - lead(generation_mwh) over (partition by fuel_type order by hour_utc) as from_next
    from latest
    where fuel_type != 'ALL'

)

select
    compared.hour_utc,
    compared.fuel_type,
    compared.generation_mwh,
    case
        when compared.generation_mwh is null then 'missing'
        -- The fuels are over 5% away from EIA's total, unless that total is itself impossible
        when totals.total < 3 * totals.usual_total
            and abs(compared.fuels_added_up - totals.total) > 0.05 * totals.total then 'does not add up'
        -- A jump of over 5,000 MWh and straight back, within an hour
        when compared.from_previous * compared.from_next > 0
            and least(abs(compared.from_previous), abs(compared.from_next)) > 5000 then 'spike'
        else 'ok'
    end as quality,
    compared.fetched_at
from compared
left join totals on totals.hour_utc = compared.hour_utc
