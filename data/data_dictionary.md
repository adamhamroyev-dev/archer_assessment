# Data dictionary

## lake_transfer_daily.csv
Daily aggregate transfer measures by site/workflow. `records_received` is eligible input volume, `records_delivered` is successfully moved output, `records_valid` passed downstream validation, and `p95_latency_seconds` is end-to-end movement latency.

## lake_transfer_events.csv
Batch-level transfer events for drill-down. `status` may be success/failed; `retry_count` counts retries; `validation_error_count` is errors observed for the batch.

## lake_quality_results.csv
Rule-level data-quality checks with evaluated and failed counts.

## lake_change_log.csv
Product releases and configuration changes that may help explain metric movement. It is contextual evidence, not proof that a change caused an outcome.
