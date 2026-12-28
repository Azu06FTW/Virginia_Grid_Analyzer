-- Between the first and last hour of each series, every hour should be there,
-- apart from the gaps that EIA itself has (seeds/known_gaps.csv).
with found as (
    select 'demand' as source, area as series, iff(area = 'PJM', 'PJM', 'ZONES') as series_group, hour_utc
    from {{ ref('fct_demand') }}
    union all
    select 'generation', fuel_type, 'FUELS', hour_utc from {{ ref('fct_generation') }}
    union all
    select 'forecast', area, 'FORECAST', hour_utc from {{ ref('fct_forecast') }}
    union all
    select 'weather', city, 'WEATHER', hour_utc from {{ ref('fct_weather') }}
),

series as (
    select source, series, series_group, min(hour_utc) as first_hour, max(hour_utc) as last_hour
    from found
    group by source, series, series_group
)

select series.source, series.series, hours.hour_utc
from series
inner join {{ ref('dim_datetime') }} as hours
    on hours.hour_utc between series.first_hour and series.last_hour
left join found
    on found.source = series.source
    and found.series = series.series
    and found.hour_utc = hours.hour_utc
left join {{ ref('known_gaps') }} as gaps
    on (gaps.series = series.series_group or (series.source = 'generation' and gaps.series = series.series))
    and hours.hour_utc between gaps.first_hour and gaps.last_hour
where found.series is null and gaps.series is null
