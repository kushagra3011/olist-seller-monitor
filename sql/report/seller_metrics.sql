-- Seller metrics for one reporting window (used by run_report.py).
-- :start and :end are filled in by Python, e.g. '2018-06-01' and '2018-09-01'.
-- One row per seller with at least one order in the window.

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
    WHERE o.order_purchase_timestamp >= :start
      AND o.order_purchase_timestamp <  :end
    GROUP BY oi.seller_id, o.order_id
),
order_reviews AS (
    SELECT order_id, AVG(review_score) AS score
    FROM reviews
    GROUP BY order_id
),
main_category AS (                 -- each seller's biggest category by GMV
    SELECT seller_id, category
    FROM (
        SELECT
            oi.seller_id,
            COALESCE(t.product_category_name_english, p.product_category_name, 'unknown') AS category,
            ROW_NUMBER() OVER (PARTITION BY oi.seller_id ORDER BY SUM(oi.price) DESC)     AS rn
        FROM order_items oi
        JOIN orders   o ON o.order_id   = oi.order_id
        JOIN products p ON p.product_id = oi.product_id
        LEFT JOIN category_translation t ON t.product_category_name = p.product_category_name
        WHERE o.order_purchase_timestamp >= :start
          AND o.order_purchase_timestamp <  :end
        GROUP BY oi.seller_id, category
    )
    WHERE rn = 1
)
SELECT
    so.seller_id,
    s.seller_city,
    s.seller_state,
    mc.category                                                   AS main_category,
    COUNT(*)                                                      AS orders,
    ROUND(SUM(so.gmv), 2)                                         AS gmv,
    SUM(so.delivered IS NOT NULL)                                 AS delivered_orders,
    ROUND(100.0 * SUM(DATE(so.delivered) <= DATE(so.promised))
          / NULLIF(SUM(so.delivered IS NOT NULL), 0), 1)          AS on_time_pct,
    ROUND(COALESCE(AVG(CASE WHEN DATE(so.delivered) > DATE(so.promised)
                   THEN JULIANDAY(DATE(so.delivered)) - JULIANDAY(DATE(so.promised)) END), 0), 1)
                                                                  AS avg_days_late,
    ROUND(100.0 * SUM(so.order_status IN ('canceled', 'unavailable'))
          / COUNT(*), 1)                                          AS cancel_pct,
    ROUND(AVG(r.score), 2)                                        AS avg_review
FROM seller_orders so
JOIN sellers s            ON s.seller_id = so.seller_id
LEFT JOIN order_reviews r ON r.order_id  = so.order_id
LEFT JOIN main_category mc ON mc.seller_id = so.seller_id
GROUP BY so.seller_id;
