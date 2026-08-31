-- Per-rule failure rates. Grain: date x site x rule. Rates only ever computed within a rule.
select
    event_date,
    site_id,
    rule_id,
    rule_name,
    records_evaluated,
    records_failed,
    records_failed::double / nullif(records_evaluated, 0) as rule_failure_rate
from stg_quality_results
