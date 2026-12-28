-- Opens each Open-Meteo file: one row per hour, city and dataset, for every time it was fetched.
-- The reply has no city names. Cities come in the order they were asked for (dim_location).

with files as (

    select
        file_name,
        content:dataset::string as dataset,
        content:fetched_at::timestamp_tz as fetched_at,
        parse_json(content:reply::string) as cities
    from {{ source('raw', 'replies') }}
    where content:source = 'open_meteo'

)

select
    to_timestamp_ntz(hour.value::string, 'YYYY-MM-DD"T"HH24:MI') as hour_utc,
    city.index as city_number,
    files.dataset,
    coalesce(
        city.value:hourly:temperature_2m,
        city.value:hourly:temperature_2m_previous_day1
    )[hour.index]::float as temperature_f,
    files.fetched_at,
    files.file_name
from files,
    lateral flatten(input => files.cities) as city,
    lateral flatten(input => city.value:hourly:time) as hour
