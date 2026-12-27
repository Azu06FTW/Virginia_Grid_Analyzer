select *
from {{ ref('fct_demand') }}
where demand_mwh <= 0
