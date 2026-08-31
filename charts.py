"""Charts for the findings report. PNGs on a baked light background so they look
the same in GitHub light and dark themes."""

from pathlib import Path

import matplotlib

matplotlib.use("Agg")  # no display needed
import matplotlib.dates as mdates
import matplotlib.pyplot as plt
from matplotlib.ticker import FuncFormatter

from db import query

SURFACE = "#fcfcfb"
INK = "#0b0b0b"
SOFT_INK = "#52514e"
BLUE = "#2a78d6"
ORANGE = "#eb6834"
GREY = "#9b9a96"
GRID = "#e5e4e1"
BAND = "#efe7d9"

# incident windows we shade on the per-site charts
INCIDENTS = {
    "SITE-02": ("2026-06-17", "2026-06-20"),
    "SITE-04": ("2026-06-28", "2026-07-01"),
    "SITE-05": ("2026-07-05", "2026-07-07"),
}

as_pct = FuncFormatter(lambda v, _: f"{v * 100:.0f}%")
as_pct1 = FuncFormatter(lambda v, _: f"{v * 100:.1f}%")
as_secs = FuncFormatter(lambda v, _: f"{v:,.0f}s")


def _style(ax, formatter):
    """Recessive grid, no top/right spines, short date labels."""
    ax.set_facecolor(SURFACE)
    ax.grid(True, color=GRID, linewidth=0.8, zorder=0)
    ax.set_axisbelow(True)
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)
    for side in ("left", "bottom"):
        ax.spines[side].set_color(GRID)
    ax.tick_params(colors=SOFT_INK, labelsize=9, length=0)
    ax.yaxis.set_major_formatter(formatter)
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%b %d"))


def _save(fig, path):
    fig.savefig(path, dpi=150, facecolor=SURFACE, bbox_inches="tight")
    plt.close(fig)
    return path


def _shade(ax, site, dates):
    """Grey band over a site's incident days."""
    window = INCIDENTS.get(site)
    if not window:
        return
    start, end = window
    lo = min(d for d in dates if str(d) >= start)
    hi = max(d for d in dates if str(d) <= end)
    ax.axvspan(lo, hi, color=BAND, zorder=1)


def small_multiples(con, column, title, note, formatter, path):
    """One panel per site, shared y so sites compare directly."""
    rows = query(
        con,
        f"select site_id, list(event_date order by event_date) as days,"
        f" list({column} order by event_date) as values from mart_site_daily group by site_id",
    )
    rows.sort(key=lambda r: r["site_id"])

    fig, axes = plt.subplots(2, 3, figsize=(12, 5.6), sharey=True, sharex=True)
    for ax, row in zip(axes.flat, rows):
        _style(ax, formatter)
        _shade(ax, row["site_id"], row["days"])
        ax.plot(row["days"], row["values"], color=BLUE, linewidth=1.8, zorder=3)
        ax.set_title(row["site_id"], color=INK, fontsize=11, loc="left", pad=6)
        ax.xaxis.set_major_locator(mdates.DayLocator(interval=14))

    fig.autofmt_xdate(rotation=0, ha="center")
    fig.tight_layout(rect=(0, 0, 1, 0.90))
    fig.text(0.004, 0.995, title, color=INK, fontsize=14, ha="left", va="top")
    fig.text(0.004, 0.945, note, color=SOFT_INK, fontsize=9.5, ha="left", va="top")
    return _save(fig, path)


def fleet_vs_worst_site(con, path):
    """The point of the whole scorecard: the fleet line hides the site line."""
    rows = query(
        con,
        "select week_start, valid_yield_rate, worst_site_valid_yield_rate, worst_site_id"
        " from mart_fleet_scorecard order by week_start",
    )
    weeks = [r["week_start"] for r in rows]
    fleet = [r["valid_yield_rate"] for r in rows]
    worst = [r["worst_site_valid_yield_rate"] for r in rows]

    fig, ax = plt.subplots(figsize=(9.5, 4.6))
    _style(ax, as_pct1)
    ax.plot(weeks, fleet, color=BLUE, linewidth=2.2, marker="o", markersize=6,
            zorder=3, label="Fleet valid yield")
    ax.plot(weeks, worst, color=ORANGE, linewidth=2.2, marker="o", markersize=6,
            zorder=3, label="Worst single site")

    # headroom below so the site labels clear the axis
    pad = (max(fleet) - min(worst)) * 0.22
    ax.set_ylim(min(worst) - pad, max(fleet) + pad * 0.35)
    ax.set_xticks(weeks)

    for row in rows:
        ax.annotate(row["worst_site_id"],
                    (row["week_start"], row["worst_site_valid_yield_rate"]),
                    textcoords="offset points", xytext=(0, -15), ha="center",
                    fontsize=8.5, color=SOFT_INK)

    gap = max(f - w for f, w in zip(fleet, worst))
    ax.legend(frameon=False, fontsize=9.5, labelcolor=SOFT_INK, loc="lower left")
    ax.set_title(f"Fleet valid yield stays flat while its worst site swings {gap * 100:.1f}pp below it",
                 color=INK, fontsize=13, loc="left", pad=10)
    fig.tight_layout()
    return _save(fig, path)


def site04_quality_rules(con, path):
    """Two rules spike, two stay flat -- the control group that makes CFG-004 credible."""
    rows = query(
        con,
        "select event_date, rule_id, rule_failure_rate from fct_quality_daily"
        " where site_id = 'SITE-04' order by event_date",
    )
    days = sorted({r["event_date"] for r in rows})
    series = {rid: [r["rule_failure_rate"] for r in rows if r["rule_id"] == rid]
              for rid in ("DQ-01", "DQ-02", "DQ-03", "DQ-04")}

    # the two that moved get colour; the flat pair stays grey, split by dash so
    # they aren't told apart by colour alone
    styles = {
        "DQ-02": (GREY, 1.2, "-", "DQ-02 identifier (flat)"),
        "DQ-04": (GREY, 1.2, "--", "DQ-04 referential (flat)"),
        "DQ-01": (BLUE, 2.2, "-", "DQ-01 completeness"),
        "DQ-03": (ORANGE, 2.2, "-", "DQ-03 terminology"),
    }

    fig, ax = plt.subplots(figsize=(9.5, 4.4))
    _style(ax, as_pct)
    _shade(ax, "SITE-04", days)
    for rule, (color, width, dash, label) in styles.items():
        ax.plot(days, series[rule], color=color, linewidth=width,
                linestyle=dash, zorder=3, label=label)

    ax.xaxis.set_major_locator(mdates.DayLocator(interval=7))
    ax.legend(frameon=False, fontsize=9, labelcolor=SOFT_INK, loc="upper left", ncol=2)
    ax.set_title("SITE-04: only the two mapping-related rules moved",
                 color=INK, fontsize=13, loc="left", pad=10)
    fig.autofmt_xdate(rotation=0, ha="center")
    fig.tight_layout()
    return _save(fig, path)


def render_charts(con, out_dir: Path):
    """Build every chart, return their paths in report order."""
    out_dir.mkdir(exist_ok=True)
    return [
        fleet_vs_worst_site(con, out_dir / "fleet_vs_worst_site.png"),
        small_multiples(con, "valid_yield_rate", "Valid yield by site",
                        "Shaded bands mark the incident windows. SITE-04 loses ~8pp for four days.",
                        as_pct, out_dir / "valid_yield_by_site.png"),
        small_multiples(con, "delivery_success_rate", "Delivery success rate by site",
                        "SITE-02 drops to ~95% for four days, then recovers unaided.",
                        as_pct, out_dir / "delivery_rate_by_site.png"),
        small_multiples(con, "p95_latency_seconds", "Daily p95 latency by site",
                        "SITE-05 triples for three days with no failures and no quality impact.",
                        as_secs, out_dir / "p95_latency_by_site.png"),
        site04_quality_rules(con, out_dir / "site04_quality_rules.png"),
    ]
