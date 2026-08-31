-- The analysis-ready model. Grain: date x site x workflow -- one row per site-day in this extract.
-- The three source grains join here as dimensions, never merged at record level.
with quality_by_site_day as (
    select
        event_date,
        site_id,
        max(case when rule_id = 'DQ-01' then rule_failure_rate end) as dq01_required_field_completeness_failure_rate,
        max(case when rule_id = 'DQ-02' then rule_failure_rate end) as dq02_identifier_conformance_failure_rate,
        max(case when rule_id = 'DQ-03' then rule_failure_rate end) as dq03_terminology_mapping_failure_rate,
        max(case when rule_id = 'DQ-04' then rule_failure_rate end) as dq04_referential_integrity_failure_rate,
        max(rule_failure_rate)                                      as worst_rule_failure_rate,
        arg_max(rule_id, rule_failure_rate)                         as worst_rule_id
    from fct_quality_daily
    group by all
),

-- fleet-wide changes hit every site, scoped ones only their own
applicable_changes as (
    select
        c.change_date         as event_date,
        s.site_id,
        string_agg(c.change_id, ' | ' order by c.change_ts_utc)   as change_ids,
        string_agg(c.description, ' | ' order by c.change_ts_utc) as change_descriptions
    from stg_change_log c
    join (select distinct site_id from stg_transfer_daily) s
      on c.is_fleet_wide or c.site_id = s.site_id
    group by all
)

select
    t.event_date,
    t.site_id,
    t.workflow,

    -- KPI 1: volume
    t.records_received,
    t.records_delivered,
    t.records_valid,
    t.records_not_delivered,
    t.records_delivered_invalid,

    -- KPI 2/3: reliability and business outcome
    t.delivery_success_rate,
    t.valid_yield_rate,
    t.validity_of_delivered_rate,

    -- KPI 4: speed (daily p95 as given by the lake)
    t.p95_latency_seconds,

    -- KPI 5: batch reliability
    b.batch_count,
    b.batches_failed,
    b.batches_with_retries,
    b.retry_attempts,
    b.batch_failure_rate,
    b.batch_retry_rate,
    b.median_batch_duration_seconds,
    b.max_batch_duration_seconds,

    -- KPI 6: quality, per rule only
    q.dq01_required_field_completeness_failure_rate,
    q.dq02_identifier_conformance_failure_rate,
    q.dq03_terminology_mapping_failure_rate,
    q.dq04_referential_integrity_failure_rate,
    q.worst_rule_failure_rate,
    q.worst_rule_id,

    -- context, not proof
    c.change_ids,
    c.change_descriptions,
    t.bytes_per_record
from fct_transfer_daily t
left join fct_batch_daily b
       on t.event_date = b.event_date
      and t.site_id    = b.site_id
      and t.workflow   = b.workflow
left join quality_by_site_day q
       on t.event_date = q.event_date
      and t.site_id    = q.site_id
left join applicable_changes c
       on t.event_date = c.event_date
      and t.site_id    = c.site_id
