-- 02 Monthly GMV and month-on-month growth
-- Uses the LAG() window function to compare each month with the one before.

WITH monthly AS (
    SELECT
        STRFTIME('%Y-%m', o.order_purchase_timestamp) AS month,
        COUNT(DISTINCT o.order_id)                     AS orders,
        SUM(oi.price)                                  AS gmv
    FROM orders o
    JOIN order_items oi ON oi.order_id = o.order_id
    WHERE o.order_status NOT IN ('canceled', 'unavailable')
      AND o.order_purchase_timestamp >= '2017-01-01'
      AND o.order_purchase_timestamp <  '2018-09-01'
    GROUP BY month
)
SELECT
    month,
    orders,
    ROUND(gmv, 0)                                                       AS gmv,
    ROUND(100.0 * (gmv - LAG(gmv) OVER (ORDER BY month))
          / LAG(gmv) OVER (ORDER BY month), 1)                          AS mom_growth_pct
FROM monthly
ORDER BY month;
