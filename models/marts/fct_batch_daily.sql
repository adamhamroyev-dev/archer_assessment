-- Batch reliability. Grain: date x site x workflow.
-- Diagnostics only: no volume KPI is ever sourced from here.
with batches as (
    select
        event_date,
        site_id,
        workflow,
        count(*)                                          as batch_count,
        count(*) filter (where status = 'success')        as batches_succeeded,
        count(*) filter (where status <> 'success')       as batches_failed,
        count(*) filter (where retry_count > 0)           as batches_with_retries,
        sum(retry_count)                                  as retry_attempts,
        sum(validation_error_count)                       as validation_error_count,
        median(duration_seconds)                          as median_batch_duration_seconds,
        max(duration_seconds)                             as max_batch_duration_seconds,
        sum(record_count)                                 as events_record_count_do_not_use_for_volume
    from stg_transfer_events
    group by all
)
select
    *,
    batches_failed::double       / nullif(batch_count, 0) as batch_failure_rate,
    batches_with_retries::double / nullif(batch_count, 0) as batch_retry_rate
from batches
