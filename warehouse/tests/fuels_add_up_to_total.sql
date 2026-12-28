-- Over each month, the fuels marked ok should add up to EIA's own total, within 2%.
-- Only hours where all of the fuels are ok are compared.
with fuels as (
    select hour_utc, sum(generation_mwh) as added_up
    from {{ ref('fct_generation') }}
    group by hour_utc
    having count_if(quality != 'ok') = 0 and count(*) = 8
),

totals as (
    select hour_utc, generation_mwh as total
    from {{ ref('stg_generation') }}
    where fuel_type = 'ALL'
    qualify row_number() over (partition by hour_utc order by fetched_at desc, file_name desc) = 1
)

select date_trunc('month', fuels.hour_utc) as month, sum(fuels.added_up) as added_up, sum(totals.total) as total
from fuels
inner join totals on totals.hour_utc = fuels.hour_utc
where totals.total < 1000000 -- EIA's total has 3 impossible values in October 2021
group by month
having abs(sum(fuels.added_up) - sum(totals.total)) > 0.02 * sum(totals.total)
