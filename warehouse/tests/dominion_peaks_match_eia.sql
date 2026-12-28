-- EIA published these peaks for the DOM zone. Ours should be within 1%.
-- https://www.eia.gov/todayinenergy/detail.php?id=67664
with published (season, first_day, last_day, peak_mw) as (
    select * from values
        ('summer 2025', '2025-06-01'::date, '2025-09-30'::date, 23905),
        ('winter 2025-26', '2025-12-01'::date, '2026-02-28'::date, 25413)
),

ours as (
    select published.season, published.peak_mw, max(demand.demand_mwh) as our_peak
    from published
    left join {{ ref('fct_demand') }} as demand
        on demand.area = 'DOM'
        and demand.quality = 'ok'
        and demand.hour_utc::date between published.first_day and published.last_day
    group by published.season, published.peak_mw
)

select *
from ours
where our_peak is null or abs(our_peak - peak_mw) > 0.01 * peak_mw
