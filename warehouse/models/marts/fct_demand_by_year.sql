-- One row per area and Eastern year, using only the hours marked ok.
-- Compare full years only: a year that is still running has no December, or no summer, yet.

with hours as (

    select
        demand.area,
        demand.hour_utc,
        demand.demand_mwh,
        dates.year,
        dates.date_eastern,
        dates.start_hour
    from {{ ref('fct_demand') }} as demand
    inner join {{ ref('dim_datetime') }} as dates on dates.hour_utc = demand.hour_utc
    where demand.quality = 'ok' and dates.year >= 2019

),

years as (

    select
        area,
        year,
        count(*) as hours_used,
        hours_used >= 0.98 * 8760 and max(date_eastern) = date_from_parts(year, 12, 31) as is_full_year,
        avg(demand_mwh) as average_mwh,
        max(demand_mwh) as peak_mwh,
        max_by(hour_utc, demand_mwh) as peak_hour_utc,
        -- Demand is above this level 95% of the time
        percentile_cont(0.05) within group (order by demand_mwh) as base_load_mwh,
        avg(iff(start_hour < 5, demand_mwh, null)) as overnight_mwh,
        average_mwh / peak_mwh as load_factor
    from hours
    group by area, year

)

select
    years.*,
    -- Empty unless both this year and 2019 are full
    iff(years.is_full_year and first.is_full_year, years.average_mwh / first.average_mwh - 1, null)
        as average_growth_since_2019,
    iff(years.is_full_year and first.is_full_year, years.peak_mwh / first.peak_mwh - 1, null)
        as peak_growth_since_2019,
    iff(years.is_full_year and first.is_full_year, years.base_load_mwh / first.base_load_mwh - 1, null)
        as base_load_growth_since_2019,
    iff(years.is_full_year and first.is_full_year, years.overnight_mwh / first.overnight_mwh - 1, null)
        as overnight_growth_since_2019
from years
left join years as first on first.area = years.area and first.year = 2019
