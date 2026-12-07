-- Category performance for the reporting window (used by run_report.py).

WITH category_orders AS (
    SELECT
        COALESCE(t.product_category_name_english, p.product_category_name, 'unknown') AS category,
        o.order_id,
        o.order_delivered_customer_date AS delivered,
        o.order_estimated_delivery_date AS promised,
        SUM(oi.price)                   AS gmv
    FROM order_items oi
    JOIN orders   o ON o.order_id   = oi.order_id
    JOIN products p ON p.product_id = oi.product_id
    LEFT JOIN category_translation t ON t.product_category_name = p.product_category_name
    WHERE o.order_purchase_timestamp >= :start
      AND o.order_purchase_timestamp <  :end
    GROUP BY category, o.order_id
),
order_reviews AS (
    SELECT order_id, AVG(review_score) AS score FROM reviews GROUP BY order_id
)
SELECT
    co.category,
    COUNT(*)                                                      AS orders,
    ROUND(SUM(co.gmv), 0)                                         AS gmv,
    ROUND(100.0 * SUM(DATE(co.delivered) <= DATE(co.promised))
          / NULLIF(SUM(co.delivered IS NOT NULL), 0), 1)          AS on_time_pct,
    ROUND(AVG(r.score), 2)                                        AS avg_review
FROM category_orders co
LEFT JOIN order_reviews r ON r.order_id = co.order_id
GROUP BY co.category
HAVING COUNT(*) >= 50
ORDER BY gmv DESC;
