-- Rule checks. Grain: date x site x rule. Populations overlap, never sum across rules -- see tests/t6.
select
    cast(event_date as date)            as event_date,
    site_id,
    rule_id,
    rule_name,
    cast(records_evaluated as bigint)   as records_evaluated,
    cast(records_failed as bigint)      as records_failed
from read_csv('data/lake_quality_results.csv', header = true)
