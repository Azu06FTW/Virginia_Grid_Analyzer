-- Between an area's first and last hour, every hour should be there,
-- apart from the gaps that EIA itself has (seeds/known_gaps.csv).
with areas as (
    select area, min(hour_utc) as first_hour, max(hour_utc) as last_hour
    from {{ ref('fct_demand') }}
    group by area
),

hours as (
    select dateadd('hour', row_number() over (order by null) - 1, '2019-01-01'::timestamp_ntz) as hour_utc
    from table(generator(rowcount => 200000))
)

select areas.area, hours.hour_utc
from areas
inner join hours on hours.hour_utc between areas.first_hour and areas.last_hour
left join {{ ref('fct_demand') }} as demand
    on demand.area = areas.area and demand.hour_utc = hours.hour_utc
left join {{ ref('known_gaps') }} as gaps
    on gaps.area_group = iff(areas.area = 'PJM', 'PJM', 'ZONES')
    and hours.hour_utc between gaps.first_hour and gaps.last_hour
where demand.area is null and gaps.area_group is null
