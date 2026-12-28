-- PJM and the DOM zone are the ones we study, so bad values there should stay very rare.
select area, count_if(quality != 'ok') / count(*) as flagged_share
from {{ ref('fct_demand') }}
where area in ('PJM', 'DOM')
group by area
having flagged_share > 0.005
