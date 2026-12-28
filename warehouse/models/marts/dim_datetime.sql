-- One row per hour from 2019 to 2030, with its Eastern date and time.
-- Hours are named by when they end, so midnight belongs to the day before.

with hours as (

    select dateadd('hour', row_number() over (order by null) - 1, '2019-01-01'::timestamp_ntz) as hour_utc
    from table(generator(rowcount => 105192)) -- 12 years of hours

)

select
    hour_utc,
    convert_timezone('UTC', 'America/New_York', dateadd('hour', -1, hour_utc)) as starts_eastern,
    convert_timezone('UTC', 'America/New_York', hour_utc) as ends_eastern,
    starts_eastern::date as date_eastern,
    year(starts_eastern) as year,
    month(starts_eastern) as month,
    monthname(starts_eastern) as month_name,
    dayname(starts_eastern) as day_name,
    hour(starts_eastern) as start_hour,
    dayofweekiso(starts_eastern) >= 6 as is_weekend,
    case
        when month in (12, 1, 2) then 'winter'
        when month in (3, 4, 5) then 'spring'
        when month in (6, 7, 8) then 'summer'
        else 'autumn'
    end as season
from hours
