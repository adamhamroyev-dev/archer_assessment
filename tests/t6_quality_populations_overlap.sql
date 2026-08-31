-- Inverted test. Asserts the quality rules still overlap (~3.9x records_received),
-- which is why failure rates are per-rule only.
-- Fires if they ever become a clean partition, when a combined denominator would be valid.
with summed as (
    select
        q.event_date,
        q.site_id,
        sum(q.records_evaluated) as evaluated_across_rules,
        count(distinct q.rule_id) as rules_run
    from fct_quality_daily q
    group by all
)
select
    'quality rules no longer overlap -- a combined denominator may now be valid' as check_name,
    s.event_date,
    s.site_id,
    s.evaluated_across_rules,
    t.records_received,
    s.rules_run
from summed s
join fct_transfer_daily t
  on s.event_date = t.event_date
 and s.site_id    = t.site_id
where s.evaluated_across_rules <= t.records_received
