-- One row per hour and city.
-- The temperature comes from the history file where there is one, otherwise from the newest hourly file.

with latest as (

    select *
    from {{ ref('stg_weather') }}
    qualify row_number() over (
        partition by hour_utc, city_number, dataset
        order by fetched_at desc, file_name desc
    ) = 1

),

side_by_side as (

    select
        hour_utc,
        city_number,
        max(iff(dataset = 'temperature_history', temperature_f, null)) as history_f,
        max(iff(dataset = 'temperature', temperature_f, null)) as recent_f,
        max(iff(dataset = 'temperature', fetched_at, null)) as recent_fetched_at,
        max(iff(dataset = 'temperature_day_ahead', temperature_f, null)) as day_ahead_f
    from latest
    group by hour_utc, city_number

)

select
    weather.hour_utc,
    location.city,
    coalesce(weather.history_f, weather.recent_f) as temperature_f,
    -- Demand covers a whole hour, so this averages the temperatures at its start and end
    (
        temperature_f
        + lag(temperature_f) over (partition by location.city order by weather.hour_utc)
    ) / 2 as hour_average_f,
    weather.day_ahead_f,
    weather.history_f is null
        and weather.hour_utc > convert_timezone('UTC', weather.recent_fetched_at)::timestamp_ntz as is_forecast
from side_by_side as weather
left join {{ ref('dim_location') }} as location on location.city_number = weather.city_number
