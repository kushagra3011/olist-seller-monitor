-- 07 How concentrated are late deliveries?
-- Ranks sellers by how many late orders they caused, then checks what share
-- of ALL late orders comes from the worst 10% of sellers - and, to be fair,
-- what share of all delivered orders those same sellers handle.

WITH seller_orders AS (            -- delivered orders, one row per (order, seller)
    SELECT
        oi.seller_id,
        o.order_id,
        DATE(o.order_delivered_customer_date) > DATE(o.order_estimated_delivery_date) AS is_late
    FROM order_items oi
    JOIN orders o ON o.order_id = oi.order_id
    WHERE o.order_delivered_customer_date IS NOT NULL
      AND o.order_purchase_timestamp >= '2017-01-01'
      AND o.order_purchase_timestamp <  '2018-09-01'
    GROUP BY oi.seller_id, o.order_id
),
per_seller AS (
    SELECT seller_id, COUNT(*) AS delivered_orders, SUM(is_late) AS late_orders
    FROM seller_orders
    GROUP BY seller_id
),
ranked AS (
    SELECT
        *,
        ROW_NUMBER() OVER (ORDER BY late_orders DESC) AS rnk,
        COUNT(*)              OVER ()                 AS n_sellers,
        SUM(late_orders)      OVER ()                 AS total_late,
        SUM(delivered_orders) OVER ()                 AS total_delivered
    FROM per_seller
)
SELECT
    MAX(n_sellers)                                                              AS sellers,
    CAST(MAX(n_sellers) * 0.10 AS INTEGER)                                      AS worst_10pct_sellers,
    MAX(total_late)                                                             AS total_late_orders,
    ROUND(100.0 * SUM(CASE WHEN rnk <= n_sellers * 0.10 THEN late_orders END)
          / MAX(total_late), 1)                                                 AS pct_of_late_orders,
    ROUND(100.0 * SUM(CASE WHEN rnk <= n_sellers * 0.10 THEN delivered_orders END)
          / MAX(total_delivered), 1)                                            AS pct_of_all_orders
FROM ranked;
