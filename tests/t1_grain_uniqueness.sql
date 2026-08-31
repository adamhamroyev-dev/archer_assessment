-- Stated grain must hold. Clean today, so this is a regression detector.
select
    'stg_transfer_daily grain (event_date, site_id, workflow)' as check_name,
    event_date::varchar || ' / ' || site_id || ' / ' || workflow as offending_key,
    count(*) as rows_found
from stg_transfer_daily
group by all
having count(*) > 1

union all
select
    'stg_quality_results grain (event_date, site_id, rule_id)',
    event_date::varchar || ' / ' || site_id || ' / ' || rule_id,
    count(*)
from stg_quality_results
group by all
having count(*) > 1

union all
select
    'stg_transfer_events grain (transfer_id)',
    transfer_id,
    count(*)
from stg_transfer_events
group by all
having count(*) > 1
