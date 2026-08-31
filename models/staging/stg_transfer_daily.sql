-- Authoritative source for volume and latency. Grain: date x site x workflow.
select
    cast(event_date as date)            as event_date,
    site_id,
    workflow,
    cast(records_received as bigint)    as records_received,
    cast(records_delivered as bigint)   as records_delivered,
    cast(records_valid as bigint)       as records_valid,
    cast(p95_latency_seconds as double) as p95_latency_seconds,
    cast(bytes_per_record as bigint)    as bytes_per_record
from read_csv('data/lake_transfer_daily.csv', header = true)
