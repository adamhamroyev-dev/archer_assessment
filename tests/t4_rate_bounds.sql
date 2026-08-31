-- Every published rate must be non-null and inside [0, 1], with no zero denominators.
select
    'delivery_success_rate out of bounds or null' as check_name,
    event_date, site_id, delivery_success_rate as rate_value
from mart_site_daily
where delivery_success_rate is null
   or delivery_success_rate < 0
   or delivery_success_rate > 1

union all
select 'valid_yield_rate out of bounds or null', event_date, site_id, valid_yield_rate
from mart_site_daily
where valid_yield_rate is null or valid_yield_rate < 0 or valid_yield_rate > 1

union all
select 'validity_of_delivered_rate out of bounds or null', event_date, site_id, validity_of_delivered_rate
from mart_site_daily
where validity_of_delivered_rate is null
   or validity_of_delivered_rate < 0
   or validity_of_delivered_rate > 1

union all
select 'batch_retry_rate out of bounds or null', event_date, site_id, batch_retry_rate
from mart_site_daily
where batch_retry_rate is null or batch_retry_rate < 0 or batch_retry_rate > 1

union all
select 'rule_failure_rate out of bounds or null', event_date, site_id, rule_failure_rate
from fct_quality_daily
where rule_failure_rate is null or rule_failure_rate < 0 or rule_failure_rate > 1

union all
select 'zero or null denominator in daily volume', event_date, site_id, records_received
from stg_transfer_daily
where records_received is null or records_received = 0
