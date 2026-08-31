-- Weekly rollup. Grain: week x site x workflow. Weeks start Monday, UTC.
-- Rates recomputed from sums, not averaged. p95 columns are max/median of DAILY p95, not a real weekly p95.
select
    date_trunc('week', event_date)::date as week_start,
    site_id,
    workflow,
    count(*)                             as days_in_week,

    sum(records_received)                as records_received,
    sum(records_delivered)               as records_delivered,
    sum(records_valid)                   as records_valid,

    sum(records_delivered)::double / nullif(sum(records_received), 0)  as delivery_success_rate,
    sum(records_valid)::double     / nullif(sum(records_received), 0)  as valid_yield_rate,
    sum(records_valid)::double     / nullif(sum(records_delivered), 0) as validity_of_delivered_rate,

    max(p95_latency_seconds)             as worst_daily_p95_latency_seconds,
    median(p95_latency_seconds)          as median_daily_p95_latency_seconds,

    sum(batch_count)                     as batch_count,
    sum(batches_failed)                  as batches_failed,
    sum(batches_with_retries)            as batches_with_retries,
    sum(retry_attempts)                  as retry_attempts,
    sum(batches_failed)::double       / nullif(sum(batch_count), 0) as batch_failure_rate,
    sum(batches_with_retries)::double / nullif(sum(batch_count), 0) as batch_retry_rate,

    max(worst_rule_failure_rate)         as worst_rule_failure_rate,
    arg_max(worst_rule_id, worst_rule_failure_rate) as worst_rule_id
from mart_site_daily
group by all
