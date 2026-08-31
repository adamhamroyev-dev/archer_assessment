-- Leader view. Grain: week.
-- Every KPI is paired with its worst site, because the fleet number hides them.
with fleet as (
    select
        week_start,
        sum(records_received)   as records_received,
        sum(records_delivered)  as records_delivered,
        sum(records_valid)      as records_valid,
        sum(records_delivered)::double / nullif(sum(records_received), 0) as delivery_success_rate,
        sum(records_valid)::double     / nullif(sum(records_received), 0) as valid_yield_rate,
        max(worst_daily_p95_latency_seconds)    as worst_daily_p95_latency_seconds,
        median(median_daily_p95_latency_seconds) as median_daily_p95_latency_seconds,
        sum(batches_failed)::double       / nullif(sum(batch_count), 0) as batch_failure_rate,
        sum(batches_with_retries)::double / nullif(sum(batch_count), 0) as batch_retry_rate,
        max(worst_rule_failure_rate)            as worst_rule_failure_rate,

        -- what the fleet number conceals
        min(valid_yield_rate)                          as worst_site_valid_yield_rate,
        arg_min(site_id, valid_yield_rate)             as worst_site_id,
        max(valid_yield_rate) - min(valid_yield_rate)  as valid_yield_spread_across_sites,
        arg_max(site_id, worst_daily_p95_latency_seconds) as slowest_site_id,
        count(*) filter (where batches_failed > 0)     as sites_with_failed_batches,
        count(*) filter (where batch_retry_rate > 0)   as sites_with_retries
    from mart_site_weekly
    group by all
)
select
    *,
    valid_yield_rate  - lag(valid_yield_rate)  over (order by week_start) as valid_yield_rate_wow_delta,
    records_delivered - lag(records_delivered) over (order by week_start) as records_delivered_wow_delta,
    worst_daily_p95_latency_seconds
        - lag(worst_daily_p95_latency_seconds) over (order by week_start) as worst_daily_p95_wow_delta
from fleet
