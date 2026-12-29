-- One row per day for the DOM zone: what demand was, and what 2019 would have used in that weather.
-- "2019 would have used" is the average of the 10 days of 2019 closest in temperature,
-- comparing weekdays with weekdays and weekends with weekends.

with temperatures as (

    select weather.hour_utc, avg(weather.hour_average_f) as temperature_f
    from {{ ref('fct_weather') }} as weather
    inner join {{ ref('dim_location') }} as location on location.city = weather.city
    where location.in_dom_zone and not weather.is_forecast
    group by weather.hour_utc

),

days as (

    select
        dates.date_eastern,
        dates.is_weekend,
        avg(demand.demand_mwh) as average_mwh,
        avg(temperatures.temperature_f) as temperature_f
    from {{ ref('fct_demand') }} as demand
    inner join {{ ref('dim_datetime') }} as dates on dates.hour_utc = demand.hour_utc
    inner join temperatures on temperatures.hour_utc = demand.hour_utc
    where demand.area = 'DOM' and demand.quality = 'ok' and dates.year >= 2019
    group by dates.date_eastern, dates.is_weekend
    having count(*) >= 23 -- Skip days with missing hours. A day has 23 hours when the clocks go forward

),

similar_days as (

    select
        days.date_eastern,
        days.is_weekend,
        days.temperature_f,
        days.average_mwh,
        past.average_mwh as past_mwh,
        abs(past.temperature_f - days.temperature_f) as difference_f
    from days
    inner join days as past
        on past.is_weekend = days.is_weekend
        and year(past.date_eastern) = 2019
        -- Days in 2019 may not use their own month, so 2019 shows how well this works
        and date_trunc('month', past.date_eastern) != date_trunc('month', days.date_eastern)
    qualify row_number() over (
        partition by days.date_eastern order by difference_f, past.date_eastern
    ) <= 10

)

select
    date_eastern,
    is_weekend,
    temperature_f,
    average_mwh,
    avg(past_mwh) as expected_mwh,
    avg(difference_f) as average_difference_f
from similar_days
group by date_eastern, is_weekend, temperature_f, average_mwh
