-- Opens each EIA file for PJM: one row per hour of its day-ahead forecast, for every time it was fetched.

with files as (

    select
        file_name,
        content:fetched_at::timestamp_tz as fetched_at,
        parse_json(content:reply::string):response:data as items
    from {{ source('raw', 'replies') }}
    where content:dataset = 'pjm_region'

)

select
    to_timestamp_ntz(item.value:period::string, 'YYYY-MM-DD"T"HH24') as hour_utc,
    item.value:respondent::string as area,
    item.value:value::number as forecast_mwh,
    files.fetched_at,
    files.file_name
from files,
    lateral flatten(input => files.items) as item
where item.value:type = 'DF'
