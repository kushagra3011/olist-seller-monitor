-- 03 Seller ranking within each state
-- RANK() ranks sellers by GMV inside their own state; NTILE(4) splits all
-- sellers into quartiles by on-time %, so we can see who is in the bottom 25%.

WITH seller_orders AS (            -- one row per (order, seller) pair
    SELECT
        oi.seller_id,
        o.order_id,
        o.order_delivered_customer_date AS delivered,
        o.order_estimated_delivery_date AS promised,
        SUM(oi.price)                   AS gmv
    FROM order_items oi
    JOIN orders o ON o.order_id = oi.order_id
    WHERE o.order_purchase_timestamp >= '2017-01-01'
      AND o.order_purchase_timestamp <  '2018-09-01'
    GROUP BY oi.seller_id, o.order_id
),
seller_stats AS (
    SELECT
        so.seller_id,
        s.seller_state,
        COUNT(*)      AS orders,
        SUM(so.gmv)   AS gmv,
        100.0 * SUM(DATE(so.delivered) <= DATE(so.promised))
              / SUM(so.delivered IS NOT NULL) AS on_time_pct
    FROM seller_orders so
    JOIN sellers s ON s.seller_id = so.seller_id
    GROUP BY so.seller_id
    HAVING COUNT(*) >= 20
)
SELECT
    seller_id,
    seller_state,
    orders,
    ROUND(gmv, 0)                                                   AS gmv,
    ROUND(on_time_pct, 1)                                           AS on_time_pct,
    RANK()   OVER (PARTITION BY seller_state ORDER BY gmv DESC)     AS gmv_rank_in_state,
    NTILE(4) OVER (ORDER BY on_time_pct)                            AS on_time_quartile  -- 1 = worst 25%
FROM seller_stats
ORDER BY seller_state, gmv_rank_in_state;
