-- Opens each EIA fuel file: one row per hour and fuel type, for every time it was fetched.
-- Fuel type ALL is EIA's own total, which comes from a separate file.

with files as (

    select
        file_name,
        content:dataset::string as dataset,
        content:fetched_at::timestamp_tz as fetched_at,
        parse_json(content:reply::string):response:data as items
    from {{ source('raw', 'replies') }}
    where content:dataset in ('pjm_region', 'pjm_fuel')

)

select
    to_timestamp_ntz(item.value:period::string, 'YYYY-MM-DD"T"HH24') as hour_utc,
    iff(files.dataset = 'pjm_fuel', item.value:fueltype::string, 'ALL') as fuel_type,
    item.value:value::number as generation_mwh,
    files.fetched_at,
    files.file_name
from files,
    lateral flatten(input => files.items) as item
where files.dataset = 'pjm_fuel'
    or item.value:type = 'NG' -- In the PJM file, NG means net generation, not natural gas
