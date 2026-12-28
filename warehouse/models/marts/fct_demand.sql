-- One row per hour and area, keeping the value that was fetched last.
-- Values that cannot be right are kept as EIA sent them, and marked in the quality column.

with latest as (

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

),

compared as (

    select
        *,
        median(demand_mwh) over (partition by area, date_trunc('month', hour_utc)) as usual,
        demand_mwh - lag(demand_mwh) over (partition by area order by hour_utc) as from_previous,
        demand_mwh - lead(demand_mwh) over (partition by area order by hour_utc) as from_next
    from latest

)

select
    hour_utc,
    area,
    demand_mwh,
    case
        when demand_mwh is null then 'missing'
        when demand_mwh <= 0 then 'not above zero'
        when demand_mwh > 3 * usual then 'spike'
        -- A jump up and straight back down, or the reverse, by over a quarter of the usual level
        when from_previous * from_next > 0
            and least(abs(from_previous), abs(from_next)) > 0.25 * usual then 'spike'
        else 'ok'
    end as quality,
    fetched_at
from compared
