-- Every site reports every day. A gap would quietly drag every sum down.
with bounds as (
    select min(event_date) as first_day, max(event_date) as last_day
    from stg_transfer_daily
),
calendar as (
    select unnest(generate_series(first_day, last_day, interval 1 day))::date as event_date
    from bounds
),
sites as (
    select distinct site_id from stg_transfer_daily
),
spine as (
    select event_date, site_id from calendar cross join sites
)
select
    'missing site-day in mart_site_daily' as check_name,
    spine.event_date,
    spine.site_id
from spine
left join mart_site_daily m
       on spine.event_date = m.event_date
      and spine.site_id    = m.site_id
where m.event_date is null
