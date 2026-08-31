-- Batch drill-down. Grain: transfer_id.
-- record_count does NOT tie back to the daily table -- see tests/t5.
select
    transfer_id,
    cast(event_ts_utc as timestamptz)                       as event_ts_utc,
    (cast(event_ts_utc as timestamptz) at time zone 'UTC')::date as event_date,
    site_id,
    workflow,
    cast(record_count as bigint)             as record_count,
    cast(duration_seconds as double)         as duration_seconds,
    status,
    cast(retry_count as integer)             as retry_count,
    cast(validation_error_count as bigint)   as validation_error_count
from read_csv('data/lake_transfer_events.csv', header = true)
