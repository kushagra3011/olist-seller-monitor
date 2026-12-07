-- 06 Delivery performance by customer state
-- Average days from purchase to delivery, and on-time %, for each state.

SELECT
    c.customer_state                                                       AS state,
    COUNT(*)                                                               AS delivered_orders,
    ROUND(AVG(JULIANDAY(o.order_delivered_customer_date)
            - JULIANDAY(o.order_purchase_timestamp)), 1)                   AS avg_days_to_deliver,
    ROUND(100.0 * SUM(DATE(o.order_delivered_customer_date) <= DATE(o.order_estimated_delivery_date))
          / COUNT(*), 1)                                                   AS on_time_pct
FROM orders o
JOIN customers c ON c.customer_id = o.customer_id
WHERE o.order_status = 'delivered'
  AND o.order_delivered_customer_date IS NOT NULL
  AND o.order_purchase_timestamp >= '2017-01-01'
  AND o.order_purchase_timestamp <  '2018-09-01'
GROUP BY c.customer_state
ORDER BY on_time_pct;
