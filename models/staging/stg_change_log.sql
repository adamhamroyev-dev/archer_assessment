-- Context for metric movement, not proof. scope is 'Archer' (fleet-wide) or a site_id.
select
    cast(change_ts_utc as timestamptz)                        as change_ts_utc,
    (cast(change_ts_utc as timestamptz) at time zone 'UTC')::date as change_date,
    change_id,
    scope,
    case when scope = 'Archer' then true else false end       as is_fleet_wide,
    case when scope like 'SITE-%' then scope end              as site_id,
    change_type,
    description,
    environment
from read_csv('data/lake_change_log.csv', header = true)
