-- PJM's demand is always between these, and so are temperatures in these cities (Fahrenheit).
select 'forecast' as source, area as series, hour_utc, forecast_mwh as value
from {{ ref('fct_forecast') }}
where forecast_mwh is null or forecast_mwh not between 30000 and 250000
union all
select 'weather', city, hour_utc, temperature_f
from {{ ref('fct_weather') }}
where temperature_f is null or temperature_f not between -50 and 125
