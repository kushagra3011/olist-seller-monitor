# Seller Health Monitor

**An automated weekly report that scores every seller on a 100,000-order e-commerce marketplace and tells the operations team which sellers to call first, and why.**

Built with Python, SQL (SQLite) and Excel automation on real marketplace data from Olist, a Brazilian e-commerce platform.

![Summary sheet of the report](docs/summary.png)

---

## The problem

On a marketplace, the platform owns the customer experience but the sellers ship the orders. A few unreliable sellers can quietly drag down delivery times and reviews for everyone. A category or seller-operations team needs to know, every week:

- Which sellers are hurting customers right now?
- Which ones are getting worse before they become a problem?
- How much revenue sits with those sellers?
- What should we do about each one?

This project answers those four questions automatically.

## What it does

```
9 raw CSV files ──► load.py ──► olist.db (SQLite) ──► SQL metrics ──► health score ──► Excel report
                                                                                      (scheduled weekly)
```

1. **`load.py`** loads 9 related tables (orders, items, sellers, reviews, products, customers, payments, categories, geolocation) into a SQLite database, standardises dates, adds indexes and runs data-quality checks.
2. **`sql/`** holds the analysis queries: seller KPIs, monthly growth (`LAG`), seller ranking (`RANK`, `NTILE`), delivery delay vs review score, category and state performance, and late-delivery concentration (running totals with `SUM() OVER`).
3. **`run_report.py`** pulls each seller's last 3 months of metrics, scores them 0-100, compares each seller with the previous month's window, and writes a formatted Excel report:
   - **Summary**: sellers by tier, GMV at risk, 12-month on-time trend (live Excel formulas and charts)
   - **Action list**: at-risk and fast-declining sellers, largest GMV first, with the reasons and a suggested action
   - **All sellers**, **Categories**, and **Method** (how the score works)
4. **`run_weekly.bat`** runs the report every Monday through Windows Task Scheduler and keeps a run log.

![Action list sheet](docs/action_list.png)

## Key findings

**Late delivery is what drives bad reviews.** Orders delivered on time average 4.29★, with 9% rated 1-2 stars. Orders 1-3 days late fall to 3.29★, and orders 4-7 days late average 2.11★ with **68% rated 1-2 stars**.

| Delivery | Orders | Avg review | 1-2 star reviews |
|---|---:|---:|---:|
| On time or early | 89,443 | 4.29 | 9.2% |
| 1-3 days late | 1,852 | 3.29 | 32.2% |
| 4-7 days late | 1,748 | 2.11 | 67.6% |
| 8-14 days late | 1,446 | 1.67 | 80.1% |
| 15+ days late | 1,335 | 1.73 | 78.2% |

**A short, actionable list.** In June-August 2018, **54 of 429** active sellers scored "At risk", holding **R$ 200,907 (11.3% of GMV)**. With sellers whose score dropped sharply, **79 sellers** went on the action list.

**The score picks up peak-season stress.** In October-December 2017, around Black Friday, at-risk sellers jumped to **146 of 375**, holding about **50% of GMV**.

**Delivery quality varies a lot by region.** On-time delivery ranged from **78.5%** in Alagoas to **97%** in the best states.

**Counts can mislead; rates don't.** The 10% of sellers with the most late orders cause 74% of all late orders, but they also handle 63% of all orders. Most of that is volume, not poor performance. That is why the health score uses rates (on-time %, cancellation %), not raw counts.

## Recommendations

1. **Call the at-risk sellers with the highest GMV first.** The action list is already sorted that way, with each seller's weakest area.
2. **Act at 1-2 days late, not 7.** Reviews drop sharply after only a couple of days, so dispatch delays should trigger a seller check-in early.
3. **Plan extra courier and seller support before peak season.** The share of at-risk sellers roughly tripled around Black Friday 2017.
4. **Set region-specific delivery promises** for the slowest states instead of one national estimate.

## How the health score works

Each seller with 10+ orders in the last 3 months gets four sub-scores from 0 to 100, combined with these weights:

| Metric | Scores 0 at | Scores 100 at | Weight |
|---|---:|---:|---:|
| On-time delivery % | 80% | 100% | 40% |
| Average review | 3.0★ | 5.0★ | 30% |
| Cancellation % | 5% | 0% | 15% |
| Average days late (late orders) | 15 days | 0 days | 15% |

**Tiers:** Healthy 80+, Watch 60-79, At risk below 60.

**A seller goes on the action list** if it is At risk, or its score fell 15+ points versus last month's window. The reasons column also flags on-time below 85%, reviews below 3.5★, cancellations above 2% and average delays over 10 days.

Every threshold and weight lives in `config.py`, and they were set from the distribution of seller metrics in the data.

## Project structure

```
olist-seller-monitor/
├── load.py              # CSVs -> SQLite, with data-quality checks
├── run_queries.py       # runs every query in sql/ and saves results to outputs/
├── run_report.py        # builds the Excel seller health report
├── config.py            # all thresholds and score weights
├── ask.py               # run any SQL query from the terminal
├── run_weekly.bat       # launcher for Windows Task Scheduler
├── sql/                 # 7 analysis queries
│   └── report/          # queries used by the report
└── docs/                # screenshots for this README
```

## How to run it

1. Download the [Brazilian E-Commerce Public Dataset by Olist](https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce) and put the 9 CSV files in a `data/` folder.
2. Install the libraries: `pip install -r requirements.txt`
3. Build the database: `python load.py`
4. Build the report: `python run_report.py` (or `python run_report.py --month 2017-12` for any month)
5. Optional, to schedule it weekly on Windows:
   `schtasks /create /tn "Seller Health Report" /tr "<full path>\run_weekly.bat" /sc weekly /d MON /st 09:00`

## Tools

Python (pandas, NumPy, openpyxl) · SQL (SQLite: CTEs, joins, window functions) · Excel (formulas, conditional formatting, charts) · Windows Task Scheduler

## Notes and limitations

- The dataset covers September 2016 to October 2018, so the report defaults to August 2018, the last complete month. In production it would pick last month automatically and read from a live database.
- "On time" means delivered on or before the delivery date promised to the customer.
- GMV is the item price excluding freight, in Brazilian reais (R$).
