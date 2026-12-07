-- 01 Seller KPIs
-- One row per seller: volume, revenue (GMV), on-time delivery %, average
-- delay on late orders, cancellation rate and average review score.
-- Only sellers with at least 20 orders, so small sellers don't distort it.
-- Analysis window: Jan 2017 - Aug 2018 (the complete months in the data).

WITH seller_orders AS (            -- one row per (order, seller) pair
    SELECT
        oi.seller_id,
        o.order_id,
        o.order_status,
        o.order_delivered_customer_date AS delivered,
        o.order_estimated_delivery_date AS promised,
        SUM(oi.price)                   AS gmv
    FROM order_items oi
    JOIN orders o ON o.order_id = oi.order_id
    WHERE o.order_purchase_timestamp >= '2017-01-01'
      AND o.order_purchase_timestamp <  '2018-09-01'
    GROUP BY oi.seller_id, o.order_id
),
order_reviews AS (                 -- some orders have 2+ reviews: average them
    SELECT order_id, AVG(review_score) AS score
    FROM reviews
    GROUP BY order_id
)
SELECT
    so.seller_id,
    s.seller_state,
    COUNT(*)                                                    AS orders,
    ROUND(SUM(so.gmv), 0)                                       AS gmv,
    ROUND(100.0 * SUM(DATE(so.delivered) <= DATE(so.promised))
          / SUM(so.delivered IS NOT NULL), 1)                   AS on_time_pct,
    ROUND(AVG(CASE WHEN DATE(so.delivered) > DATE(so.promised)
                   THEN JULIANDAY(DATE(so.delivered)) - JULIANDAY(DATE(so.promised)) END), 1)
                                                                AS avg_days_late,
    ROUND(100.0 * SUM(so.order_status IN ('canceled', 'unavailable'))
          / COUNT(*), 1)                                        AS cancel_pct,
    ROUND(AVG(r.score), 2)                                      AS avg_review
FROM seller_orders so
JOIN sellers s            ON s.seller_id = so.seller_id
LEFT JOIN order_reviews r ON r.order_id  = so.order_id
GROUP BY so.seller_id
HAVING COUNT(*) >= 20
ORDER BY gmv DESC;
