-- Whole-window KPI summary. Grain: site.
-- Threshold-free: reports each site's own worst day instead of scoring against an invented SLA.
select
    site_id,
    workflow,
    min(event_date)  as first_day,
    max(event_date)  as last_day,
    count(*)         as days_observed,

    sum(records_received)  as records_received,
    sum(records_delivered) as records_delivered,
    sum(records_valid)     as records_valid,

    sum(records_delivered)::double / nullif(sum(records_received), 0)  as delivery_success_rate,
    sum(records_valid)::double     / nullif(sum(records_received), 0)  as valid_yield_rate,
    sum(records_valid)::double     / nullif(sum(records_delivered), 0) as validity_of_delivered_rate,

    max(p95_latency_seconds)    as worst_daily_p95_latency_seconds,
    median(p95_latency_seconds) as median_daily_p95_latency_seconds,
    arg_max(event_date, p95_latency_seconds) as worst_latency_day,

    min(valid_yield_rate)                    as worst_day_valid_yield_rate,
    arg_min(event_date, valid_yield_rate)    as worst_yield_day,
    min(delivery_success_rate)               as worst_day_delivery_success_rate,
    arg_min(event_date, delivery_success_rate) as worst_delivery_day,

    sum(batch_count)          as batch_count,
    sum(batches_failed)       as batches_failed,
    sum(batches_with_retries) as batches_with_retries,
    sum(retry_attempts)       as retry_attempts,
    sum(batches_failed)::double       / nullif(sum(batch_count), 0) as batch_failure_rate,
    sum(batches_with_retries)::double / nullif(sum(batch_count), 0) as batch_retry_rate,
    count(*) filter (where batches_failed > 0)      as days_with_failed_batches,
    count(*) filter (where batches_with_retries > 0) as days_with_retries,

    max(worst_rule_failure_rate) as worst_rule_failure_rate,
    arg_max(worst_rule_id, worst_rule_failure_rate) as worst_rule_id,
    arg_max(event_date, worst_rule_failure_rate)    as worst_rule_day
from mart_site_daily
group by all
order by site_id
