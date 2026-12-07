-- Platform-wide trend by month for the 12 months up to the report month.
-- :start and :end are filled in by Python.

WITH order_gmv AS (
    SELECT order_id, SUM(price) AS gmv FROM order_items GROUP BY order_id
),
order_reviews AS (
    SELECT order_id, AVG(review_score) AS score FROM reviews GROUP BY order_id
)
SELECT
    STRFTIME('%Y-%m', o.order_purchase_timestamp)                         AS month,
    COUNT(*)                                                              AS orders,
    ROUND(SUM(g.gmv), 0)                                                  AS gmv,
    ROUND(100.0 * SUM(DATE(o.order_delivered_customer_date) <= DATE(o.order_estimated_delivery_date))
          / NULLIF(SUM(o.order_delivered_customer_date IS NOT NULL), 0), 1) AS on_time_pct,
    ROUND(AVG(r.score), 2)                                                AS avg_review
FROM orders o
LEFT JOIN order_gmv g     ON g.order_id = o.order_id
LEFT JOIN order_reviews r ON r.order_id = o.order_id
WHERE o.order_purchase_timestamp >= :start
  AND o.order_purchase_timestamp <  :end
  AND o.order_status NOT IN ('canceled', 'unavailable')
GROUP BY month
ORDER BY month;
