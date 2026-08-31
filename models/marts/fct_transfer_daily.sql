-- Volume, speed, yield. Grain: date x site x workflow.
-- valid_yield_rate = delivery_success_rate * validity_of_delivered_rate.
select
    event_date,
    site_id,
    workflow,
    records_received,
    records_delivered,
    records_valid,
    records_received  - records_delivered as records_not_delivered,
    records_delivered - records_valid     as records_delivered_invalid,
    records_delivered::double / nullif(records_received, 0)  as delivery_success_rate,
    records_valid::double     / nullif(records_received, 0)  as valid_yield_rate,
    records_valid::double     / nullif(records_delivered, 0) as validity_of_delivered_rate,
    p95_latency_seconds,
    bytes_per_record
from stg_transfer_daily
