-- Each table has one row per hour and series.
select 'demand' as source, area as series, hour_utc, count(*) as copies
from {{ ref('fct_demand') }} group by area, hour_utc having copies > 1
union all
select 'generation', fuel_type, hour_utc, count(*) as copies
from {{ ref('fct_generation') }} group by fuel_type, hour_utc having copies > 1
union all
select 'forecast', area || forecaster, hour_utc, count(*) as copies
from {{ ref('fct_forecast') }} group by area, forecaster, hour_utc having copies > 1
union all
select 'weather', city, hour_utc, count(*) as copies
from {{ ref('fct_weather') }} group by city, hour_utc having copies > 1
