# Archer productivity and business-outcomes analytics

A repeatable transformation from the supplied lake extract into an analysis-ready Archer
productivity model, with six KPIs, six targeted assertions, generated CSV outputs, and a
stakeholder findings report.

All data is fictional and synthetic. 42 UTC days, six sites, one workflow (`EHR_TO_EDC`).

---

## Run it

```bash
python -m venv .venv
.venv/Scripts/activate      # Windows;  source .venv/bin/activate on macOS/Linux
pip install -r requirements.txt
python run.py
```

That single command builds every model, runs every assertion, writes the CSVs, and renders the
report and its charts. It is deterministic and exits non-zero if an assertion fails, so it works
as a CI step unchanged.

### Running the tests on their own

```bash
pytest
```

`pytest` picks up `tests/test_assertions.py`, which parametrises over every `.sql` file in
`tests/` and reports each one as a named test. `conftest.py` builds the model once per session,
so the whole suite runs in well under a second:

```
tests/test_assertions.py::test_assertion[t1_grain_uniqueness] PASSED
tests/test_assertions.py::test_assertion[t2_calendar_completeness] PASSED
...
6 passed
```

The SQL files are the single source of truth for the assertions -- `pytest` and `python run.py`
both execute exactly those files, so the two can never disagree.

Outputs land in `outputs/`:

| File | Grain | Purpose |
|---|---|---|
| `FINDINGS.md` | -- | **Stakeholder-facing output** -- KPI tables, charts, findings |
| `*.png` | -- | Five charts embedded by `FINDINGS.md` |
| `mart_site_daily.csv` | site x day | The analysis-ready model |
| `mart_site_weekly.csv` | site x week | Trend and site variation |
| `mart_site_summary.csv` | site | Whole-window KPI summary |
| `mart_fleet_scorecard.csv` | week | Leader view with site-variation columns |

## Why this stack

**DuckDB + SQL models + a thin Python runner**, with **matplotlib charts and a generated Markdown
report** as the stakeholder output. No server, no warehouse account, no container.

- **SQL carries the transformations** because this is an analytics-engineering problem and the
  logic should be readable by anyone who reviews it -- including the analysts who would own these
  metrics.
- **DuckDB** reads the CSVs in place, so the repo runs anywhere Python does.
- **dbt-shaped layering without dbt.** Staging -> facts -> marts, models named after their files,
  tests as SQL returning offending rows. That is dbt's structure and its testing idiom, minus a
  project skeleton that would have eaten a third of the timebox. Porting to dbt later is mostly
  mechanical -- see *Productionizing*.
- **Markdown + PNG for the stakeholder output.** `outputs/FINDINGS.md` renders inline on GitHub
  with nothing to install, download or open, and stays diffable in review. matplotlib is standard
  data-engineering tooling, so the charts stay maintainable by whoever inherits this.
- **Python only where SQL is awkward**: build ordering, assertions, charts, and the report.
  `run.py` is under 100 lines; `db.py` is three small functions plus the model list.

## The model

```
data/*.csv
  │
  ├── stg_transfer_daily      typing, UTC dates, renames
  ├── stg_transfer_events
  ├── stg_quality_results
  └── stg_change_log
        │
        ├── fct_transfer_daily    date × site × workflow   AUTHORITATIVE volume/speed/yield
        ├── fct_batch_daily       date × site × workflow   batch reliability, diagnostics only
        └── fct_quality_daily     date × site × rule       per-rule failure rates
              │
              ├── mart_site_daily      ← STATED GRAIN
              ├── mart_site_weekly
              ├── mart_site_summary
              └── mart_fleet_scorecard
```

### Stated grain

**`mart_site_daily` is one row per `(event_date, site_id, workflow)`.** This extract contains
a single workflow, so that is exactly one row per site per UTC day: 6 × 42 = 252 rows.

The three sources arrive at **three different grains that do not reconcile**, so the model
keeps them as three separate facts and joins them on `(event_date, site_id)` as *dimensions*.
Nothing is merged at record level. This is the central design decision, and it is what the
data-interpretation guidance in the brief is really testing:

- **Volume and latency come only from the daily aggregate.** Summed batch `record_count`
  ranges from **0.19× to 3.65×** `records_received` per site-day (mean 1.06×). Batch events
  are therefore used for *counts of batches, failures and retries* — never for record volumes.
  The column that holds them is literally named
  `events_record_count_do_not_use_for_volume`.
- **Quality rules are never summed.** The four rules evaluate overlapping populations
  totalling **~3.9×** `records_received`. Failure rate is only ever computed *within* a rule.

## KPIs

Six, chosen to cover volume, speed, reliability, quality, and a business-outcome roll-up.

| # | KPI | Numerator ÷ denominator | Business meaning | Limitation |
|---|---|---|---|---|
| 1 | **Delivered volume** | `sum(records_delivered)` (+ WoW delta) | How much data Archer actually moved | A count, not a rate — always read beside a rate |
| 2 | **Delivery success rate** | `records_delivered ÷ records_received` | Of eligible input, how much moved | Record-level; a site can hit ~99% while individual batches retry hard (see Finding 3) |
| 3 | **Valid yield** | `records_valid ÷ records_received` | **Headline.** Of eligible input, how much landed usable | Moves when volume, reliability *or* quality degrades, so it flags but does not diagnose |
| 4 | **Worst / median daily p95 latency** | `max()` / `median()` of daily p95 | Speed, and its tail | **Not a true weekly or fleet p95** — see below |
| 5 | **Batch retry rate** | `batches with retry_count > 0 ÷ batch count` | Hidden reliability cost | Batch grain, not record grain; a retried batch may still deliver everything |
| 6 | **Rule failure rate** | `records_failed ÷ records_evaluated`, **per `rule_id`** | Which quality dimension is degrading | Populations overlap between rules and differ from `records_valid`; never sum across rules |

**KPI 3 decomposes cleanly:** `valid_yield = delivery_success_rate × validity_of_delivered_rate`.
All three columns ship, so when yield moves you can immediately tell whether Archer failed to
*move* the data or failed to *validate* it.

**KPI 5 exists because of Finding 3.** Success rate alone would have reported 100% through a
three-day, 3× latency degradation. Retry rate is the only KPI in the set that catches it.

### The latency caveat, stated plainly

The lake supplies p95 **pre-aggregated per day**. A percentile cannot be re-aggregated: the
max or median of six daily p95 values is not the p95 of the underlying week. So every rolled-up
column is named for what it actually is — `worst_daily_p95_latency_seconds` and
`median_daily_p95_latency_seconds` — and never `weekly_p95`. A true weekly or fleet p95 needs
per-record or per-batch timings, which the extract does not carry.

### Aggregation rule

Rates are always recomputed from summed numerators and denominators, never averaged from daily
rates. Averaging would weight a 3k-record day the same as a 17k-record day.

## Assumptions

1. `lake_transfer_daily` is authoritative for volume, delivered, valid, and daily p95 — per the brief.
2. Batch events do **not** reconcile to the daily aggregate; they are diagnostic only. Asserted, not assumed — see `t5`.
3. Quality-rule populations overlap and differ from `records_valid`; rules are reported separately. Asserted — see `t6`.
4. All dates are UTC calendar dates. Event timestamps are converted explicitly via `at time zone 'UTC'`.
5. Weeks start Monday. The 42-day window is exactly six whole weeks, so no partial week distorts a WoW comparison. `days_in_week` ships on the weekly model so a future partial week is visible.
6. The change log is contextual evidence only. Scope `Archer` is treated as fleet-wide, `SITE-0x` as site-scoped.
7. A change is attributed to a site-day by UTC calendar date. Intraday timestamps are not used to split a day — see the caveat in Finding 2.

## Tests

Six assertions, in `tests/`. Each returns offending rows; **zero rows means pass**. `run.py`
exits non-zero if any fires.

| Test | Protects |
|---|---|
| `t1_grain_uniqueness` | The stated grain of all three sources actually holds |
| `t2_calendar_completeness` | No missing site-day — a gap would silently drag every sum down |
| `t3_volume_containment` | `valid ≤ delivered ≤ received`, no negatives; otherwise rates exceed 100% |
| `t4_rate_bounds` | Every published rate is non-null and within [0, 1]; no zero denominators |
| `t5_events_do_not_reconcile` | **Assumption lock** — fires if events ever start reconciling, making the diagnostics-only rule stale |
| `t6_quality_populations_overlap` | **Assumption lock** — fires if the rules ever become a clean partition, at which point a combined denominator would be valid |

`t5` and `t6` are deliberately inverted. They assert the *awkward* facts about this data, so a
future contributor cannot quietly start summing batch volumes or rule populations without a
test turning red and pointing at the reason. That is the difference between a documented
assumption and an enforced one.

**These were verified to fail, not just to pass.** Each assertion was run against a
deliberately corrupted copy of the model (duplicate a row, delete a site-day, push a rate to
1.4, force events to reconcile, collapse the rule populations) and each one fired. A test that
cannot fail proves nothing.

## Findings

Full evidence tables and charts are in [`outputs/FINDINGS.md`](outputs/FINDINGS.md). Incident days are bolded there.

### 1. SITE-02 lost roughly 1 record in 20 for four days — *strong association, weaker attribution*

Delivery success fell 98.9% → **95.3%** across 06-17 to 06-20, daily p95 more than doubled
(~300s → **744s**), and received volume dropped ~38%. The batch drill-down isolates it
precisely: **exactly one batch failed per day, always the 13:00 UTC run**, each after 3 retries,
running 800–900s against a ~150s norm. Recovered unaided on 06-21.

`REL-2026.06.17` (parallelization update) shipped the same day. But it was **fleet-wide and no
other site moved**, so the release alone does not explain a single-site failure — more likely it
interacted with something local to SITE-02. *To settle it:* per-batch build/config version,
scheduler and concurrency settings for the 13:00 window, worker error logs for the four failed
batches.

### 2. SITE-04 valid yield fell ~8pp after a site-scoped mapping change — *strongest causal case*

Valid yield fell ~97.2% -> **88.7%** across 06-28 to 07-01, an **8.6pp** drop. The KPI
decomposition places the blame precisely: delivery success barely moved (98.9% -> 97.6%) while
validity-of-delivered collapsed 98.3% -> 90.8%. Archer kept *moving* the data and stopped being
able to *validate* it. The quality rules then name the mechanism: required-field completeness went
0.02% -> **6.2%** and terminology mapping 0.4% -> **6.8%**, while identifier conformance and
referential integrity **stayed flat** -- an effective control group inside the same rows.

`CFG-004` was scoped **to SITE-04 specifically**, typed `mapping`, and timed to the first
affected day. Scope, mechanism and timing all align, which is as close to attribution as this
dataset permits. One caveat: the change is stamped 16:00 UTC yet the full effect appears on that
same calendar day, so either it applied to the whole day's batches or it landed earlier than
logged. *To settle it:* the mapping diff, per-record rejection reasons, and the true deploy time.

### 3. SITE-05 ran 3× slower for three days while every success metric stayed green — *correlated, mechanism does not fit*

Daily p95 went ~390s → **~1,200s** across 07-05 to 07-07. Volume, delivery rate and valid yield
were **all normal, and not one batch failed**. Every one of the 9 batches in that window
succeeded after **exactly 2 retries**, at ~1,000s against a ~150s norm.

`REL-2026.07.05` (validation rules v3) shipped the same day — but it was fleet-wide, no other
site slowed, and a *validation* change producing **zero quality movement** at the one site it
supposedly slowed does not cohere. Timing alone is not evidence of mechanism. This is recorded
as **unexplained**, not attributed. *To settle it:* retry reason codes, upstream source-system
response times, infrastructure metrics for those three days.

### On correlation and causation

All three incidents coincide with a change-log entry, and the honest verdicts differ sharply:
one is well-supported (scope + mechanism + timing), one is suggestive but contradicted by scope,
and one is almost certainly coincidental. Three same-day coincidences in a 42-day window with
three logged changes is roughly what chance would produce. Before attributing any outcome to a
product change I would want, at minimum: **per-batch version stamps** (so exposure is a fact
rather than an inference from a date), **a control group** of sites that did not receive the
change, and **a pre-registered metric and window** rather than a window chosen after seeing the
spike.

### What the fleet view hides

Fleet valid yield stays inside 96.7%–97.3% for all six weeks. Nothing in that range suggests
that one site lost 8pp of yield for four days, or that another tripled its latency. Every
headline KPI in `mart_fleet_scorecard` therefore ships **paired with its worst single site**
(`worst_site_id`, `worst_site_valid_yield_rate`, `slowest_site_id`, `valid_yield_spread_across_sites`).
A fleet aggregate on its own would be the most misleading artifact in this repo.

## Before productionizing

Roughly in priority order:

1. **Port to dbt.** The layering, naming and test idiom already match. This buys dependency
   resolution (removing the hand-ordered `MODELS` list), lineage docs, and `dbt test` in CI.
2. **Incremental builds, partitioned by `event_date`.** Full rebuilds are fine for 252 rows and
   will not be fine at fleet scale. Late-arriving data needs a defined lookback window.
3. **Source freshness and volume anomaly monitors.** The model currently trusts that the lake is
   complete. It should alert on a site that stops reporting, or whose volume deviates materially
   from its own trailing baseline — SITE-02's 38% volume drop should have paged someone.
4. **Compute latency percentiles from raw durations.** This removes the pre-aggregated-p95
   limitation entirely and makes true weekly and fleet percentiles available.
5. **Version-stamp every batch** with build and config ID. This converts change attribution from
   date-based correlation into a real join, and is the single highest-value upstream change for
   the analysis in this repo.
6. **Own the thresholds with stakeholders.** The model is deliberately threshold-free today; it
   reports each site's own worst day rather than scoring against an invented SLA. Real alerting
   needs agreed targets, and they should be data, not hard-coded constants.
7. **Reconciliation as a monitored metric.** The events-to-daily divergence should be tracked
   over time rather than only assumed to persist.
8. **Slowly-changing site dimension.** Site metadata (region, EHR vendor, go-live date) would
   enable the segmentation that makes fleet numbers safe to read.

## Use of AI-assisted development tools

Claude Code was used throughout this assessment. The split of work was as follows.

**What the AI did**

- **Generated the code.** The Python runner, `db.py`, the plotting code in `charts.py` and the
  report generator were written by the AI against my direction.
- **Drafted the SQL.** The staging, fact and mart models, and the six assertion files, started as
  AI drafts.
- **Helped write this README and the findings narrative.** Structure, prose and phrasing were
  drafted with AI assistance.

**What was mine**

- **Design.** The grain, the decision to keep three separate facts rather than one wide table, the
  KPI set, and the choice to denominate valid yield on `records_received`.
- **Decisions.** Every analytical and modelling call in this repo, including the ones recorded as
  assumptions and the ones locked down as inverted tests (`t5`, `t6`).
- **Tools and tech.** DuckDB, SQL-first models, a thin Python runner, matplotlib, and a generated
  Markdown report -- and the decision not to bring in dbt inside the timebox. The rationale is in
  *Why this stack*.
- **Coding direction.** What got written, where it lived, and what shape it took was my call; the
  AI wrote to that spec rather than choosing it.
- **Data review.** I reviewed the source extracts myself and directed the work from what I found --
  the three-grain divergence, the overlapping quality populations and the pre-aggregated p95
  limitation were things I identified in the data and then told the AI to build around.
- **Charts.** Built on top of that review. Which five charts exist, what each one has to show and
  which model each sits on came out of my reading of the data; the AI wrote the matplotlib calls
  to render them.

**What I verified independently**

- **Every figure in this README and the report was recomputed from the built model.** The report's
  tables and charts are generated from live queries at build time, so the narrative and the data
  cannot drift apart.
- **The assertions were verified to fail**, not merely to pass -- by corrupting a copy of the model
  and confirming each one fires. See *Tests* above.
- **Generated output was checked against the model rather than accepted.** Two metric-labelling
  errors in draft narrative were caught and corrected this way; the KPI table above is the
  reference for which denominator each figure uses.
- **The findings were derived by profiling the data before reading the change log**, so the log was
  used to explain movements already found rather than to go looking for them.

I remain responsible for the submitted solution.
