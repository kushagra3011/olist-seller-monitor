-- 04 Does late delivery hurt review scores?
-- Buckets delivered orders by how late they were, then compares average
-- review score and the share of 1-2 star reviews in each bucket.

WITH delivered AS (
    SELECT
        o.order_id,
        JULIANDAY(DATE(o.order_delivered_customer_date))
          - JULIANDAY(DATE(o.order_estimated_delivery_date)) AS days_late
    FROM orders o
    WHERE o.order_status = 'delivered'
      AND o.order_delivered_customer_date IS NOT NULL
),
scored AS (
    SELECT d.order_id, d.days_late, AVG(r.review_score) AS score
    FROM delivered d
    JOIN reviews r ON r.order_id = d.order_id
    GROUP BY d.order_id
)
SELECT
    CASE
        WHEN days_late <= 0  THEN '1. On time or early'
        WHEN days_late <= 3  THEN '2. 1-3 days late'
        WHEN days_late <= 7  THEN '3. 4-7 days late'
        WHEN days_late <= 14 THEN '4. 8-14 days late'
        ELSE                      '5. 15+ days late'
    END                                            AS delivery_bucket,
    COUNT(*)                                       AS orders,
    ROUND(AVG(score), 2)                           AS avg_review,
    ROUND(100.0 * SUM(score <= 2) / COUNT(*), 1)   AS pct_1_2_star
FROM scored
GROUP BY delivery_bucket
ORDER BY delivery_bucket;
