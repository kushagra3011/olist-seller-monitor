"""
config.py - every number the report uses to judge sellers lives here.
Change a value, re-run run_report.py, and the report follows.
"""

# How many months of orders each report looks at (ending with the report month).
WINDOW_MONTHS = 3

# A seller needs at least this many orders in the window to get a score.
MIN_ORDERS = 10

# ---- Health score (0-100) -------------------------------------------------
# Each metric is turned into a 0-100 sub-score between a "worst" and a "best"
# value, then the sub-scores are combined with these weights (they sum to 1).
WEIGHTS = {
    "on_time": 0.40,   # share of orders delivered by the promised date
    "review": 0.30,    # average customer review (1-5 stars)
    "cancel": 0.15,    # share of orders cancelled or unavailable
    "delay": 0.15,     # average days late, for the orders that were late
}
SCALES = {             # (value that scores 0, value that scores 100)
    "on_time_pct": (80.0, 100.0),
    "avg_review": (3.0, 5.0),
    "cancel_pct": (5.0, 0.0),
    "avg_days_late": (15.0, 0.0),
}

# Tiers by score
HEALTHY_FROM = 80      # 80-100  -> Healthy
WATCH_FROM = 60        # 60-79   -> Watch;  below 60 -> At risk

# ---- Alert rules (any one puts a seller on the action list) ---------------
ALERT_ON_TIME_BELOW = 85.0      # on-time %
ALERT_REVIEW_BELOW = 3.5        # average stars
ALERT_CANCEL_ABOVE = 2.0        # cancellation %
ALERT_DAYS_LATE_ABOVE = 10.0    # average days late on late orders
ALERT_SCORE_DROP = 15           # score fell by this many points vs last month's window
