"""
run_report.py - Step 3 of the Seller Health Monitor.

Builds the monthly Seller Health report as a formatted Excel file:
  1. pulls seller metrics for the last WINDOW_MONTHS months with SQL,
  2. scores every seller 0-100 and puts them in a tier,
  3. compares with last month's window to catch sellers getting worse,
  4. writes reports/seller_health_<month>.xlsx with a summary, an action
     list, all sellers, categories, a monthly trend and the method.

Run it from the project folder:
    python run_report.py                  (latest complete month: 2018-08)
    python run_report.py --month 2018-03  (any month)
"""

import argparse
import sqlite3
from pathlib import Path

import numpy as np
import pandas as pd
from openpyxl import Workbook
from openpyxl.chart import BarChart, LineChart, Reference
from openpyxl.formatting.rule import FormulaRule
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

import config as cfg

DB_PATH = Path("olist.db")
SQL_DIR = Path("sql/report")
OUT_DIR = Path("reports")

# ---------------------------------------------------------------------------
# 1. Data
# ---------------------------------------------------------------------------

def month_window(month: str, months: int) -> tuple[str, str]:
    """'2018-08', 3 -> ('2018-06-01', '2018-09-01'): start inclusive, end exclusive."""
    end = pd.Period(month, freq="M") + 1
    start = end - months
    return f"{start}-01", f"{end}-01"


def run_sql(conn, name: str, start: str, end: str) -> pd.DataFrame:
    query = (SQL_DIR / name).read_text(encoding="utf-8")
    return pd.read_sql_query(query, conn, params={"start": start, "end": end})


# ---------------------------------------------------------------------------
# 2. Scoring
# ---------------------------------------------------------------------------

def sub_score(values: pd.Series, worst: float, best: float) -> pd.Series:
    """Map a metric onto 0-100 between its worst and best value, clipped."""
    return (np.clip((values - worst) / (best - worst), 0, 1) * 100).fillna(0)


def score_sellers(df: pd.DataFrame) -> pd.DataFrame:
    df = df[df["orders"] >= cfg.MIN_ORDERS].copy()
    parts = {
        "on_time": sub_score(df["on_time_pct"], *cfg.SCALES["on_time_pct"]),
        "review": sub_score(df["avg_review"], *cfg.SCALES["avg_review"]),
        "cancel": sub_score(df["cancel_pct"], *cfg.SCALES["cancel_pct"]),
        "delay": sub_score(df["avg_days_late"], *cfg.SCALES["avg_days_late"]),
    }
    for k, v in parts.items():
        df[f"sub_{k}"] = v
    df["health_score"] = sum(cfg.WEIGHTS[k] * v for k, v in parts.items()).round(0).astype(int)
    df["tier"] = np.select(
        [df["health_score"] >= cfg.HEALTHY_FROM, df["health_score"] >= cfg.WATCH_FROM],
        ["Healthy", "Watch"],
        default="At risk",
    )
    return df


def reasons(row) -> str:
    """Plain-English list of the rules a seller broke."""
    out = []
    if row["on_time_pct"] < cfg.ALERT_ON_TIME_BELOW:
        out.append(f"On-time {row['on_time_pct']:.0f}% (target {cfg.ALERT_ON_TIME_BELOW:.0f}%)")
    if pd.notna(row["avg_review"]) and row["avg_review"] < cfg.ALERT_REVIEW_BELOW:
        out.append(f"Reviews {row['avg_review']:.1f}★ (target {cfg.ALERT_REVIEW_BELOW}★)")
    if row["cancel_pct"] > cfg.ALERT_CANCEL_ABOVE:
        out.append(f"Cancellations {row['cancel_pct']:.1f}% (limit {cfg.ALERT_CANCEL_ABOVE:.0f}%)")
    if row["avg_days_late"] > cfg.ALERT_DAYS_LATE_ABOVE:
        out.append(f"Late orders avg {row['avg_days_late']:.0f} days late")
    if pd.notna(row["score_change"]) and row["score_change"] <= -cfg.ALERT_SCORE_DROP:
        out.append(f"Score fell {abs(row['score_change']):.0f} pts vs last month")
    if row["tier"] == "At risk":
        labels = {"on_time": "on-time delivery", "review": "reviews",
                  "cancel": "cancellations", "delay": "delay length"}
        weakest = min(labels, key=lambda k: row[f"sub_{k}"])
        out.append(f"Score {row['health_score']} (below {cfg.WATCH_FROM}); weakest area: {labels[weakest]}")
    return "; ".join(out)


def action(row) -> str:
    """Suggested next step, based on the seller's weakest area."""
    if row["tier"] == "At risk":
        weakest = min(("on_time", "delay", "review", "cancel"), key=lambda k: row[f"sub_{k}"])
        return {
            "on_time": "Call seller: review dispatch times and courier",
            "delay": "Call seller: review dispatch times and courier",
            "review": "Call seller: check product quality and listing accuracy",
            "cancel": "Call seller: check stock levels before listing",
        }[weakest]
    if pd.notna(row["score_change"]) and row["score_change"] <= -cfg.ALERT_SCORE_DROP:
        return "Check in: find out what changed this month"
    return "Monitor next month"


# ---------------------------------------------------------------------------
# 3. Excel helpers
# ---------------------------------------------------------------------------

FONT = "Arial"
HEADER_FILL = PatternFill("solid", fgColor="1F3864")
TIER_FILLS = {"Healthy": "D9EAD3", "Watch": "FFF2CC", "At risk": "F4CCCC"}
THIN = Side(style="thin", color="D9D9D9")


def style_header(ws, row: int, ncols: int) -> None:
    for col in range(1, ncols + 1):
        cell = ws.cell(row=row, column=col)
        cell.font = Font(name=FONT, bold=True, color="FFFFFF")
        cell.fill = HEADER_FILL
        cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
    ws.row_dimensions[row].height = 30


def write_table(ws, df: pd.DataFrame, start_row: int, formats: dict, widths: dict) -> None:
    headers = list(df.columns)
    for j, h in enumerate(headers, 1):
        ws.cell(row=start_row, column=j, value=h)
    style_header(ws, start_row, len(headers))
    for i, rec in enumerate(df.itertuples(index=False), start_row + 1):
        for j, val in enumerate(rec, 1):
            if isinstance(val, float) and np.isnan(val):
                val = None
            cell = ws.cell(row=i, column=j, value=val.item() if hasattr(val, "item") else val)
            cell.font = Font(name=FONT, size=10)
            cell.border = Border(bottom=THIN)
            fmt = formats.get(headers[j - 1])
            if fmt:
                cell.number_format = fmt
    for h, w in widths.items():
        if h in headers:
            ws.column_dimensions[get_column_letter(headers.index(h) + 1)].width = w
    ws.freeze_panes = ws.cell(row=start_row + 1, column=1)
    last = start_row + len(df)
    ws.auto_filter.ref = f"A{start_row}:{get_column_letter(len(headers))}{max(last, start_row + 1)}"


def tier_colours(ws, col_letter: str, first: int, last: int) -> None:
    for tier, colour in TIER_FILLS.items():
        ws.conditional_formatting.add(
            f"{col_letter}{first}:{col_letter}{last}",
            FormulaRule(formula=[f'${col_letter}{first}="{tier}"'], fill=PatternFill("solid", fgColor=colour)),
        )


SELLER_COLUMNS = {
    "seller_id": "Seller ID", "seller_city": "City", "seller_state": "State",
    "main_category": "Main category", "orders": "Orders", "gmv": "GMV (R$)",
    "on_time_pct": "On-time %", "avg_days_late": "Avg days late", "cancel_pct": "Cancel %",
    "avg_review": "Avg review", "health_score": "Health score", "prev_score": "Last month's score",
    "score_change": "Change", "tier": "Tier",
}
SELLER_FORMATS = {
    "Orders": "#,##0", "GMV (R$)": "#,##0", "On-time %": '0.0"%"', "Avg days late": "0.0",
    "Cancel %": '0.0"%"', "Avg review": "0.00", "Health score": "0", "Last month's score": "0",
    "Change": "+0;-0;0",
}
SELLER_WIDTHS = {
    "Seller ID": 34, "City": 18, "State": 7, "Main category": 22, "Orders": 9, "GMV (R$)": 12,
    "On-time %": 10, "Avg days late": 10, "Cancel %": 9, "Avg review": 9, "Health score": 10,
    "Last month's score": 11, "Change": 9, "Tier": 10,
}


# ---------------------------------------------------------------------------
# 4. Build the workbook
# ---------------------------------------------------------------------------

def build_report(month: str) -> Path:
    start, end = month_window(month, cfg.WINDOW_MONTHS)
    prev_month = str(pd.Period(month, freq="M") - 1)
    p_start, p_end = month_window(prev_month, cfg.WINDOW_MONTHS)
    t_start, t_end = month_window(month, 12)

    with sqlite3.connect(DB_PATH) as conn:
        current = score_sellers(run_sql(conn, "seller_metrics.sql", start, end))
        previous = score_sellers(run_sql(conn, "seller_metrics.sql", p_start, p_end))
        trend = run_sql(conn, "monthly_trend.sql", t_start, t_end)
        categories = run_sql(conn, "category_window.sql", start, end)

    if current.empty:
        raise SystemExit(f"No seller has {cfg.MIN_ORDERS}+ orders in the window {start} to {end}.")

    current = current.merge(
        previous[["seller_id", "health_score"]].rename(columns={"health_score": "prev_score"}),
        on="seller_id", how="left",
    )
    current["score_change"] = current["health_score"] - current["prev_score"]
    current["flags"] = current.apply(reasons, axis=1)
    current["action"] = current.apply(action, axis=1)
    current = current.sort_values(["health_score", "gmv"], ascending=[True, False])

    flagged = current[(current["tier"] == "At risk") | (current["score_change"] <= -cfg.ALERT_SCORE_DROP)]
    flagged = flagged.sort_values("gmv", ascending=False)

    wb = Workbook()
    period = f"{pd.Period(start[:7]).strftime('%b %Y')} – {pd.Period(month).strftime('%b %Y')}"

    # ---- Sheet: All sellers (built first so Summary formulas can point at it)
    ws_all = wb.active
    ws_all.title = "All sellers"
    all_df = current[list(SELLER_COLUMNS)].rename(columns=SELLER_COLUMNS)
    write_table(ws_all, all_df, 1, SELLER_FORMATS, SELLER_WIDTHS)
    n = len(all_df)
    tier_col = get_column_letter(list(all_df.columns).index("Tier") + 1)
    gmv_col = get_column_letter(list(all_df.columns).index("GMV (R$)") + 1)
    tier_colours(ws_all, tier_col, 2, n + 1)

    # ---- Sheet: Action list
    ws_act = wb.create_sheet("Action list", 0)
    ws_act["A1"] = f"Sellers needing action – {period}"
    ws_act["A1"].font = Font(name=FONT, size=14, bold=True)
    ws_act["A2"] = ("At-risk sellers and sellers whose score dropped sharply, largest GMV first. "
                    "Reasons list every rule the seller broke; thresholds are set in config.py.")
    ws_act["A2"].font = Font(name=FONT, size=10, italic=True, color="595959")
    act_df = flagged[["seller_id", "seller_state", "main_category", "orders", "gmv", "health_score",
                      "score_change", "tier", "flags", "action"]].rename(columns={
        **SELLER_COLUMNS, "flags": "Why flagged", "action": "Suggested action"})
    write_table(ws_act, act_df, 4, SELLER_FORMATS,
                {**SELLER_WIDTHS, "Why flagged": 60, "Suggested action": 44})
    for r in range(5, 5 + len(act_df)):
        for c in (9, 10):
            ws_act.cell(row=r, column=c).alignment = Alignment(wrap_text=True, vertical="top")
    tier_colours(ws_act, "H", 5, 4 + len(act_df))

    # ---- Sheet: Summary (first tab)
    ws = wb.create_sheet("Summary", 0)
    ws["A1"] = "Seller Health Report"
    ws["A1"].font = Font(name=FONT, size=18, bold=True, color="1F3864")
    ws["A2"] = f"Window: {period}  ·  sellers with {cfg.MIN_ORDERS}+ orders  ·  source: Olist marketplace data"
    ws["A2"].font = Font(name=FONT, size=10, color="595959")

    rng_tier = f"'All sellers'!${tier_col}$2:${tier_col}${n + 1}"
    rng_gmv = f"'All sellers'!${gmv_col}$2:${gmv_col}${n + 1}"
    kpis = [
        ("Sellers scored", f"=COUNTA({rng_tier})", "#,##0"),
        ("Healthy", f'=COUNTIF({rng_tier},"Healthy")', "#,##0"),
        ("Watch", f'=COUNTIF({rng_tier},"Watch")', "#,##0"),
        ("At risk", f'=COUNTIF({rng_tier},"At risk")', "#,##0"),
        ("GMV at risk (R$)", f'=SUMIF({rng_tier},"At risk",{rng_gmv})', "#,##0"),
        ("Share of GMV at risk", f'=IFERROR(SUMIF({rng_tier},"At risk",{rng_gmv})/SUM({rng_gmv}),0)', "0.0%"),
        ("Sellers on action list", f"=COUNTA('Action list'!A5:A{4 + max(len(act_df), 1)})", "#,##0"),
    ]
    ws["A4"], ws["B4"] = "Key numbers", ""
    style_header(ws, 4, 2)
    for i, (label, formula, fmt) in enumerate(kpis, 5):
        ws.cell(row=i, column=1, value=label).font = Font(name=FONT, size=11)
        cell = ws.cell(row=i, column=2, value=formula)
        cell.font = Font(name=FONT, size=11, bold=True)
        cell.number_format = fmt
    for label, row in (("Healthy", 6), ("Watch", 7), ("At risk", 8)):
        ws.cell(row=row, column=1).fill = PatternFill("solid", fgColor=TIER_FILLS[label])
    ws.column_dimensions["A"].width = 26
    ws.column_dimensions["B"].width = 16

    # Tier chart
    bar = BarChart()
    bar.type = "col"
    bar.title = "Sellers by tier"
    bar.legend = None
    bar.add_data(Reference(ws, min_col=2, min_row=6, max_row=8))
    bar.set_categories(Reference(ws, min_col=1, min_row=6, max_row=8))
    bar.height, bar.width = 7, 11
    bar.roundedCorners = False
    bar.x_axis.delete = False
    bar.y_axis.delete = False
    ws.add_chart(bar, "G2")

    # Monthly trend table + chart
    top = 14
    ws.cell(row=top - 1, column=1, value="Platform trend, last 12 months").font = Font(name=FONT, size=12, bold=True)
    trend_df = trend.rename(columns={"month": "Month", "orders": "Orders", "gmv": "GMV (R$)",
                                     "on_time_pct": "On-time %", "avg_review": "Avg review"})
    for j, h in enumerate(trend_df.columns, 1):
        ws.cell(row=top, column=j, value=h)
    style_header(ws, top, len(trend_df.columns))
    for i, rec in enumerate(trend_df.itertuples(index=False), top + 1):
        for j, val in enumerate(rec, 1):
            cell = ws.cell(row=i, column=j, value=val.item() if hasattr(val, "item") else val)
            cell.font = Font(name=FONT, size=10)
            cell.number_format = {2: "#,##0", 3: "#,##0", 4: '0.0"%"', 5: "0.00"}.get(j, "General")
    for col, w in zip("CDE", (12, 10, 10)):
        ws.column_dimensions[col].width = max(ws.column_dimensions[col].width or 0, w)
    last = top + len(trend_df)

    line = LineChart()
    line.title = "On-time delivery % by month"
    line.add_data(Reference(ws, min_col=4, min_row=top, max_row=last), titles_from_data=True)
    line.set_categories(Reference(ws, min_col=1, min_row=top + 1, max_row=last))
    line.legend = None
    for series in line.series:
        series.smooth = False
    line.height, line.width = 7, 16
    line.roundedCorners = False
    line.x_axis.delete = False
    line.y_axis.delete = False
    ws.add_chart(line, "G18")

    # ---- Sheet: Categories
    ws_cat = wb.create_sheet("Categories")
    cat_df = categories.rename(columns={"category": "Category", "orders": "Orders", "gmv": "GMV (R$)",
                                        "on_time_pct": "On-time %", "avg_review": "Avg review"})
    write_table(ws_cat, cat_df, 1, {"Orders": "#,##0", "GMV (R$)": "#,##0", "On-time %": '0.0"%"',
                                    "Avg review": "0.00"},
                {"Category": 30, "Orders": 10, "GMV (R$)": 14, "On-time %": 11, "Avg review": 11})

    # ---- Sheet: Method
    ws_m = wb.create_sheet("Method")
    lines = [
        ("How the health score works", True),
        (f"Each seller with {cfg.MIN_ORDERS}+ orders in the {cfg.WINDOW_MONTHS}-month window gets four sub-scores (0-100):", False),
    ]
    names = {"on_time": ("On-time delivery %", "on_time_pct"), "review": ("Average review", "avg_review"),
             "cancel": ("Cancellation %", "cancel_pct"), "delay": ("Average days late", "avg_days_late")}
    for key, (label, metric) in names.items():
        worst, best = cfg.SCALES[metric]
        lines.append((f"  • {label}: {worst} scores 0, {best} scores 100 — weight {cfg.WEIGHTS[key]:.0%}", False))
    lines += [
        ("The weighted sum is the health score.", False),
        (f"Tiers: Healthy {cfg.HEALTHY_FROM}+, Watch {cfg.WATCH_FROM}–{cfg.HEALTHY_FROM - 1}, At risk below {cfg.WATCH_FROM}.", False),
        ("", False),
        ("Action list rules (any one flags a seller)", True),
        (f"  • On-time below {cfg.ALERT_ON_TIME_BELOW:.0f}%", False),
        (f"  • Average review below {cfg.ALERT_REVIEW_BELOW}★", False),
        (f"  • Cancellations above {cfg.ALERT_CANCEL_ABOVE:.0f}%", False),
        (f"  • Late orders more than {cfg.ALERT_DAYS_LATE_ABOVE:.0f} days late on average", False),
        (f"  • Score fell {cfg.ALERT_SCORE_DROP}+ points versus the window ending last month", False),
        ("", False),
        ("Notes", True),
        ("  • On-time = delivered on or before the promised date shown to the customer.", False),
        ("  • GMV = item price, excluding freight. Currency: Brazilian real (R$).", False),
        ("  • All thresholds and weights are set in config.py.", False),
    ]
    for i, (text, bold) in enumerate(lines, 1):
        cell = ws_m.cell(row=i, column=1, value=text)
        cell.font = Font(name=FONT, size=12 if bold else 10, bold=bold)
    ws_m.column_dimensions["A"].width = 100

    OUT_DIR.mkdir(exist_ok=True)
    out = OUT_DIR / f"seller_health_{month}.xlsx"
    wb.save(out)

    at_risk = (current["tier"] == "At risk").sum()
    gmv_risk = current.loc[current["tier"] == "At risk", "gmv"].sum()
    print(f"Window {start} to {end}: {len(current)} sellers scored")
    print(f"  Healthy {(current['tier'] == 'Healthy').sum()}, Watch {(current['tier'] == 'Watch').sum()}, At risk {at_risk}")
    print(f"  GMV at risk: R$ {gmv_risk:,.0f} ({gmv_risk / current['gmv'].sum():.1%} of GMV)")
    print(f"  Action list: {len(flagged)} sellers")
    print(f"Saved {out}")
    return out


def main() -> None:
    parser = argparse.ArgumentParser(description="Build the monthly Seller Health report.")
    parser.add_argument("--month", default="2018-08", help="report month as YYYY-MM (default 2018-08)")
    args = parser.parse_args()
    if not DB_PATH.exists():
        raise SystemExit("olist.db not found. Run 'python load.py' first.")
    build_report(args.month)


if __name__ == "__main__":
    main()
