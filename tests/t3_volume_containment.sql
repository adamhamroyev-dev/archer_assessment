-- valid <= delivered <= received, no negatives. Otherwise rates break 100%.
select
    'records_delivered exceeds records_received' as check_name,
    event_date, site_id, records_received, records_delivered, records_valid
from stg_transfer_daily
where records_delivered > records_received

union all
select
    'records_valid exceeds records_delivered',
    event_date, site_id, records_received, records_delivered, records_valid
from stg_transfer_daily
where records_valid > records_delivered

union all
select
    'negative volume',
    event_date, site_id, records_received, records_delivered, records_valid
from stg_transfer_daily
where records_received < 0 or records_delivered < 0 or records_valid < 0

union all
select
    'quality records_failed exceeds records_evaluated',
    event_date, site_id, records_evaluated, records_failed, null
from stg_quality_results
where records_failed > records_evaluated
