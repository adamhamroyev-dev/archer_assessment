-- Inverted test. Asserts batch events still DON'T reconcile to the daily aggregate
-- (0.19x-3.65x per site-day today), which is why volume KPIs never come from events.
-- Fires if they ever do reconcile, because then that rule is stale and worth revisiting.
with per_site_day as (
    select
        t.event_date,
        t.site_id,
        t.records_received,
        b.events_record_count_do_not_use_for_volume as events_records
    from fct_transfer_daily t
    join fct_batch_daily b
      on t.event_date = b.event_date
     and t.site_id    = b.site_id
     and t.workflow   = b.workflow
),
divergence as (
    select
        max(abs(events_records - records_received)::double / nullif(records_received, 0)) as max_relative_gap,
        min(events_records::double / nullif(records_received, 0)) as min_ratio,
        max(events_records::double / nullif(records_received, 0)) as max_ratio
    from per_site_day
)
select
    'events now reconcile to daily -- revisit the diagnostics-only rule' as check_name,
    max_relative_gap,
    min_ratio,
    max_ratio
from divergence
where max_relative_gap < 0.02
