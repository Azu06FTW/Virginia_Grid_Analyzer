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
    ) >= 1

),

compared as (

    select
        *,
        median(demand_mwh) over (partition by area, date_trunc('month', hour_utc)) as usual,
        demand_mwh - lag(demand_mwh) over (partition by area order by hour_utc) as from_previous,
        demand_mwh - lead(demand_mwh) over (partition by area order by hour_utc) as from_next,
        -- Goes up by one each time the value changes, so repeated values share a number
        conditional_change_event(demand_mwh) over (partition by area order by hour_utc) as run_number
    from latest

)

select
    compared.hour_utc,
    compared.area,
    compared.demand_mwh,
    case
        when demand_mwh is null then 'missing'
        when demand_mwh <= 0 then 'not above zero'
        when demand_mwh > 3 * usual then 'spike'
        -- A jump up and straight back down, or the reverse, by over a quarter of the usual level
        when from_previous * from_next > 0
            and least(abs(from_previous), abs(from_next)) > 0.25 * usual then 'spike'
        when count(*) over (partition by compared.area, run_number) >= 6 then 'stuck'
        when errors.area is not null then 'known error'
        else 'ok'
    end as quality,
    compared.fetched_at
from compared
left join {{ ref('known_errors') }} as errors
    on errors.area = compared.area
    and compared.hour_utc between errors.first_hour and errors.last_hour
