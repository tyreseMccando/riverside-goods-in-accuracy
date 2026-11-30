-- Measure 5. Short-dated exposure
-- Share of on-hand stock value whose expiry is on or before the as-of date
-- plus short_dated_days (90). Expired stock is inside that share and is also
-- shown as its own bucket.
-- On-hand quantity is the signed sum of stock_movements by batch.
-- PostgreSQL.

WITH params AS (
    SELECT as_of_date, short_dated_days
    FROM report_parameters
),
batch AS (
    SELECT
        sku_id,
        batch_number,
        expiry_date,
        SUM(qty) AS qty_on_hand,
        MAX(unit_cost_gbp) AS unit_cost_gbp
    FROM stock_movements
    GROUP BY sku_id, batch_number, expiry_date
    HAVING SUM(qty) > 0
),
valued AS (
    SELECT
        b.qty_on_hand,
        b.qty_on_hand * b.unit_cost_gbp AS stock_value_gbp,
        CASE
            WHEN b.expiry_date <= p.as_of_date THEN 'Expired'
            WHEN b.expiry_date <= p.as_of_date + 30 THEN '1-30 days'
            WHEN b.expiry_date <= p.as_of_date + p.short_dated_days THEN '31-90 days'
            WHEN b.expiry_date <= p.as_of_date + 180 THEN '91-180 days'
            WHEN b.expiry_date <= p.as_of_date + 365 THEN '181-365 days'
            ELSE 'Over 365 days'
        END AS expiry_bucket,
        (b.expiry_date <= p.as_of_date + p.short_dated_days) AS is_short_dated
    FROM batch AS b
    CROSS JOIN params AS p
),
bucketed AS (
    SELECT
        expiry_bucket,
        SUM(qty_on_hand) AS units,
        SUM(stock_value_gbp) AS stock_value_gbp,
        COALESCE(SUM(stock_value_gbp) FILTER (WHERE is_short_dated), 0) AS short_dated_in_bucket_gbp
    FROM valued
    GROUP BY expiry_bucket
),
names AS (
    SELECT sort_key, expiry_bucket
    FROM (
        VALUES
            (1, 'Expired'),
            (2, '1-30 days'),
            (3, '31-90 days'),
            (4, '91-180 days'),
            (5, '181-365 days'),
            (6, 'Over 365 days')
    ) AS listed (sort_key, expiry_bucket)
),
filled AS (
    SELECT
        n.sort_key,
        n.expiry_bucket,
        COALESCE(b.units, 0) AS units,
        COALESCE(b.stock_value_gbp, 0) AS stock_value_gbp,
        COALESCE(b.short_dated_in_bucket_gbp, 0) AS short_dated_in_bucket_gbp
    FROM names AS n
    LEFT JOIN bucketed AS b
        ON b.expiry_bucket = n.expiry_bucket
)
SELECT
    sort_key,
    expiry_bucket,
    units,
    stock_value_gbp,
    SUM(stock_value_gbp) OVER () AS total_stock_value_gbp,
    SUM(short_dated_in_bucket_gbp) OVER () AS short_dated_value_gbp,
    ROUND(
        SUM(short_dated_in_bucket_gbp) OVER ()
            / NULLIF(SUM(stock_value_gbp) OVER (), 0),
        4
    ) AS short_dated_share
FROM filled
ORDER BY sort_key;
