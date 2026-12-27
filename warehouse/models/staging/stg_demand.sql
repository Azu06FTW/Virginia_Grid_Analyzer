-- Opens each EIA demand file and makes one row per hour and area, for every time it was fetched.

with files as (

    select
        file_name,
        content:dataset::string as dataset,
        content:fetched_at::timestamp_tz as fetched_at,
        parse_json(content:reply::string):response:data as items
    from {{ source('raw', 'replies') }}
    where content:dataset in ('pjm_region', 'pjm_zones')

)

select
    to_timestamp_ntz(item.value:period::string, 'YYYY-MM-DD"T"HH24') as hour_utc,
    coalesce(item.value:subba, item.value:respondent)::string as area,
    item.value:value::number as demand_mwh,
    files.fetched_at,
    files.file_name
from files,
    lateral flatten(input => files.items) as item
where files.dataset = 'pjm_zones'
    or item.value:type = 'D' -- The PJM file also holds PJM's forecast and generation
