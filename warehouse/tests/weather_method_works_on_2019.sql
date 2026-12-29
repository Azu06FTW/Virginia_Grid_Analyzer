-- Each 2019 day was worked out without using its own month. If the method works,
-- it should come close to what really happened, and not lean to one side.
select
    avg(abs(expected_mwh - average_mwh)) / avg(average_mwh) as average_error,
    avg(expected_mwh - average_mwh) / avg(average_mwh) as leaning
from {{ ref('fct_weather_adjusted_demand') }}
where year(date_eastern) = 2019
having average_error > 0.05 or abs(leaning) > 0.015 or count(*) < 360
