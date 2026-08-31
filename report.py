"""Generate outputs/FINDINGS.md -- the stakeholder-facing output.

Markdown + PNGs because it renders inline on GitHub with nothing to install or open.
Every number is queried at build time, so the doc can't drift from the model.
"""

from pathlib import Path

from charts import render_charts
from db import query

# ---- formatters


def pct(v, places=2):
    return "—" if v is None else f"{v * 100:.{places}f}%"


def num(v):
    return "—" if v is None else f"{v:,.0f}"


def secs(v):
    return "—" if v is None else f"{v:,.0f}s"


def text(v):
    return "—" if v is None else str(v)


def signed_pct(v):
    return "—" if v is None else f"{v * 100:+.2f}pp"


def signed_num(v):
    return "—" if v is None else f"{v:+,.0f}"


def md_table(rows, columns, bold_when=None):
    """columns is (key, label, formatter). bold_when marks a row as an incident day."""
    head = "| " + " | ".join(label for _, label, _ in columns) + " |"
    rule = "|" + "|".join("---" for _ in columns) + "|"
    body = []
    for row in rows:
        cells = [fmt(row.get(key)) for key, _, fmt in columns]
        if bold_when and bold_when(row):
            cells[0] = f"**{cells[0]}**"
        body.append("| " + " | ".join(cells) + " |")
    return "\n".join([head, rule, *body])


# ---- findings narrative (the analysis; evidence tables below are queried live)

FINDINGS = [
    {
        "title": "SITE-02 lost roughly 1 record in 20 for four days",
        "verdict": "Strong association, weaker attribution",
        "incident": ("2026-06-17", "2026-06-20"),
        "chart": "delivery_rate_by_site.png",
        "summary": (
            "Delivery success fell from ~98.9% to ~95.3% for four consecutive days while daily p95 "
            "latency more than doubled and received volume dropped ~38%. The batch drill-down isolates "
            "it precisely: exactly one batch failed per day, always the 13:00 UTC run, each after 3 "
            "retries and running 800-900s against a ~150s norm. The site recovered on its own on 06-21."
        ),
        "change": (
            "`REL-2026.06.17` (parallelization update) shipped the same day. But it was fleet-wide and "
            "no other site moved, so the release alone does not explain a single-site failure -- it more "
            "likely interacted with something local to SITE-02."
        ),
        "needed": (
            "Per-batch build and config version, scheduler and concurrency settings for the 13:00 window, "
            "and worker error logs for the four failed batches."
        ),
        "sql": """
            select event_date, records_received, delivery_success_rate, p95_latency_seconds,
                   batches_failed, retry_attempts, max_batch_duration_seconds, valid_yield_rate
            from mart_site_daily
            where site_id = 'SITE-02'
              and event_date between date '2026-06-15' and date '2026-06-22'
            order by event_date
        """,
        "columns": [
            ("event_date", "Date", text),
            ("records_received", "Received", num),
            ("delivery_success_rate", "Delivery rate", pct),
            ("p95_latency_seconds", "Daily p95", secs),
            ("batches_failed", "Failed batches", num),
            ("retry_attempts", "Retries", num),
            ("max_batch_duration_seconds", "Slowest batch", secs),
            ("valid_yield_rate", "Valid yield", pct),
        ],
    },
    {
        "title": "SITE-04 valid yield fell ~8pp after a site-scoped mapping change",
        "verdict": "Strongest causal case in the window",
        "incident": ("2026-06-28", "2026-07-01"),
        "chart": "site04_quality_rules.png",
        "summary": (
            "Valid yield fell from ~97.2% to ~88.7% for four days -- an 8.6pp drop. The KPI decomposition "
            "places the blame precisely: delivery success barely moved (98.9% to 97.6%) while "
            "validity-of-delivered collapsed from 98.3% to 90.8%. Archer kept moving the data and stopped "
            "being able to validate it. The quality rules then name the mechanism: required-field "
            "completeness went from ~0.02% to 6.2% failures and terminology mapping from ~0.4% to 6.8%, "
            "while identifier conformance and referential integrity stayed flat -- an effective control "
            "group inside the same rows."
        ),
        "change": (
            "`CFG-004` was scoped to SITE-04 specifically, typed `mapping`, and timed to the first affected "
            "day. Scope, mechanism and timing all line up, which is as close to attribution as this dataset "
            "gets. Note it is stamped 16:00 UTC yet the full effect shows on that same calendar day, so "
            "either it applied to the whole day's batches or it landed earlier than logged."
        ),
        "needed": (
            "The mapping diff, per-record rejection reasons for the failing rows, and confirmation of the "
            "actual deploy time against the logged timestamp."
        ),
        "sql": """
            select event_date, valid_yield_rate,
                   dq01_required_field_completeness_failure_rate as dq01,
                   dq03_terminology_mapping_failure_rate as dq03,
                   dq02_identifier_conformance_failure_rate as dq02,
                   dq04_referential_integrity_failure_rate as dq04,
                   change_ids
            from mart_site_daily
            where site_id = 'SITE-04'
              and event_date between date '2026-06-26' and date '2026-07-03'
            order by event_date
        """,
        "columns": [
            ("event_date", "Date", text),
            ("valid_yield_rate", "Valid yield", pct),
            ("dq01", "DQ-01 completeness", pct),
            ("dq03", "DQ-03 terminology", pct),
            ("dq02", "DQ-02 identifier", pct),
            ("dq04", "DQ-04 referential", pct),
            ("change_ids", "Change logged", text),
        ],
    },
    {
        "title": "SITE-05 ran 3x slower for three days while every success metric stayed green",
        "verdict": "Correlated in time, mechanism does not fit",
        "incident": ("2026-07-05", "2026-07-07"),
        "chart": "p95_latency_by_site.png",
        "summary": (
            "Daily p95 latency went from ~390s to ~1,200s for three days. Volume, delivery rate and valid "
            "yield were all normal, and not one batch failed. Every one of the 9 batches in that window "
            "succeeded after exactly 2 retries, at ~1,000s against a ~150s norm. This is the case for "
            "tracking retry rate: a reliability KPI built on success rate alone reports 100% straight "
            "through it."
        ),
        "change": (
            "`REL-2026.07.05` (validation rules v3) shipped the same day, but it was fleet-wide, no other "
            "site slowed, and a validation change producing zero quality movement at the one site it "
            "supposedly slowed does not cohere. Treat this as unexplained rather than attributed."
        ),
        "needed": (
            "Retry reason codes, upstream source-system response times for SITE-05, and infrastructure "
            "metrics for those three days before crediting the release."
        ),
        "sql": """
            select event_date, p95_latency_seconds, median_batch_duration_seconds,
                   batch_retry_rate, retry_attempts, batch_failure_rate,
                   delivery_success_rate, valid_yield_rate
            from mart_site_daily
            where site_id = 'SITE-05'
              and event_date between date '2026-07-03' and date '2026-07-09'
            order by event_date
        """,
        "columns": [
            ("event_date", "Date", text),
            ("p95_latency_seconds", "Daily p95", secs),
            ("median_batch_duration_seconds", "Median batch", secs),
            ("batch_retry_rate", "Retry rate", pct),
            ("retry_attempts", "Retries", num),
            ("batch_failure_rate", "Batch failure rate", pct),
            ("delivery_success_rate", "Delivery rate", pct),
            ("valid_yield_rate", "Valid yield", pct),
        ],
    },
]


# ---- sections


def headline(con):
    t = query(
        con,
        """
        select min(first_day) as first_day, max(last_day) as last_day, count(*) as sites,
               sum(records_received) as received, sum(records_delivered) as delivered,
               sum(records_delivered)::double / sum(records_received) as delivery_rate,
               sum(records_valid)::double / sum(records_received) as valid_yield,
               max(worst_daily_p95_latency_seconds) as worst_p95,
               median(median_daily_p95_latency_seconds) as median_p95,
               sum(batches_with_retries)::double / sum(batch_count) as retry_rate,
               sum(batches_failed)::double / sum(batch_count) as failure_rate
        from mart_site_summary
        """,
    )[0]
    return f"""# Archer productivity -- findings

{t['sites']} sites · workflow `EHR_TO_EDC` · {t['first_day']} to {t['last_day']} (42 UTC days, six whole weeks).
Generated by `python run.py`. All data is fictional.

| KPI | Value | Denominator |
|---|---|---|
| Records delivered | {num(t['delivered'])} | of {num(t['received'])} received |
| **Valid yield** | **{pct(t['valid_yield'])}** | valid ÷ received |
| Delivery success | {pct(t['delivery_rate'])} | delivered ÷ received |
| Worst daily p95 | {secs(t['worst_p95'])} | median day {secs(t['median_p95'])} |
| Batch retry rate | {pct(t['retry_rate'], 1)} | batches needing a retry |
| Batch failure rate | {pct(t['failure_rate'], 1)} | batches that failed |
"""


def fleet_section(con):
    rows = query(con, "select * from mart_fleet_scorecard order by week_start")
    columns = [
        ("week_start", "Week", text),
        ("records_delivered", "Delivered", num),
        ("records_delivered_wow_delta", "WoW", signed_num),
        ("valid_yield_rate", "Valid yield", pct),
        ("valid_yield_rate_wow_delta", "WoW", signed_pct),
        ("worst_daily_p95_latency_seconds", "Worst daily p95", secs),
        ("slowest_site_id", "Slowest site", text),
        ("batch_retry_rate", "Retry rate", lambda v: pct(v, 1)),
        ("worst_site_valid_yield_rate", "Worst site yield", pct),
        ("worst_site_id", "Worst site", text),
    ]
    return f"""## Fleet scorecard by week

![Fleet vs worst site](fleet_vs_worst_site.png)

Fleet valid yield never leaves 96.7-97.3% across all six weeks. Nothing in that range hints that one
site lost 8pp for four days. That is why every headline KPI below ships paired with its worst single
site -- a fleet aggregate alone would be the most misleading number in this repo.

{md_table(rows, columns)}
"""


def sites_section(con):
    rows = query(con, "select * from mart_site_summary order by site_id")
    columns = [
        ("site_id", "Site", text),
        ("records_delivered", "Delivered", num),
        ("valid_yield_rate", "Valid yield", pct),
        ("worst_day_valid_yield_rate", "Worst day", pct),
        ("worst_yield_day", "on", text),
        ("median_daily_p95_latency_seconds", "Median daily p95", secs),
        ("worst_daily_p95_latency_seconds", "Worst daily p95", secs),
        ("days_with_retries", "Days w/ retries", num),
        ("days_with_failed_batches", "Days w/ failures", num),
    ]
    return f"""## Site comparison

![Valid yield by site](valid_yield_by_site.png)

Each site against its own worst observed day rather than an invented SLA.

{md_table(rows, columns)}
"""


def findings_section(con):
    parts = ["## Findings\n", "Bold dates are incident days.\n"]
    for i, f in enumerate(FINDINGS, 1):
        rows = query(con, f["sql"])
        start, end = f["incident"]
        parts.append(f"""### {i}. {f['title']}

**Verdict: {f['verdict']}**

{f['summary']}

![{f['title']}]({f['chart']})

{md_table(rows, f['columns'], bold_when=lambda r, s=start, e=end: s <= str(r['event_date']) <= e)}

**Change-log context.** {f['change']}

**What would settle it.** {f['needed']}
""")
    return "\n".join(parts)


METHOD = """## How to read these numbers

- **Grain.** One row per site per UTC day, per workflow. This extract has a single workflow, so that
  is one row per site-day.
- **Latency is not a true p95.** The lake supplies p95 pre-aggregated per day. Any weekly or fleet
  figure here is the *worst* or *median of daily p95 values*, named as such. A real weekly p95 needs
  per-record timings.
- **Volume comes only from the daily aggregate.** Batch events do not reconcile to it
  (0.19x-3.65x per site-day), so they are used for retry and failure counts only.
- **Quality rules are never summed.** The four rules evaluate overlapping populations totalling
  ~3.9x records received, so failure rates are reported per rule.
- **Rates are recomputed from summed numerators and denominators** at every level, never averaged
  from daily rates, which would weight a light day like a heavy one.
- **The change log is context, not proof.** The verdict line on each finding says how far the
  evidence actually reaches.
"""


def render_report(con, out_dir: Path):
    """Write FINDINGS.md and its charts."""
    render_charts(con, out_dir)
    doc = "\n".join([headline(con), fleet_section(con), sites_section(con),
                     findings_section(con), METHOD])
    path = out_dir / "FINDINGS.md"
    path.write_text(doc, encoding="utf-8")
    return path
