-- Measure 2. Variance value
-- abs(qty_ordered - qty_received) * unit_cost_gbp on receipt lines.
-- This total is the annual leakage used in the memo.
-- Rolling four-week variance rate = variance value over the four weeks
-- divided by ordered value over the same four weeks.
-- Grain: ISO week. PostgreSQL.

WITH params AS (
    SELECT period_start, period_end
    FROM report_parameters
),
lines AS (
    SELECT
        date_trunc('week', r.received_date::timestamp)::date AS week_start,
        ABS(po.qty_ordered - r.qty_received) * r.unit_cost_gbp AS variance_value_gbp,
        po.qty_ordered * r.unit_cost_gbp AS ordered_value_gbp
    FROM receipts AS r
    JOIN purchase_orders AS po
        ON po.po_line_id = r.po_line_id
),
weekly AS (
    SELECT
        week_start,
        COUNT(*) AS receipt_lines,
        SUM(variance_value_gbp) AS variance_value_gbp,
        SUM(ordered_value_gbp) AS ordered_value_gbp
    FROM lines
    GROUP BY 1
),
spine AS (
    SELECT generate_series(
        date_trunc('week', p.period_start::timestamp)::date,
        date_trunc('week', p.period_end::timestamp)::date,
        INTERVAL '1 week'
    )::date AS week_start
    FROM params AS p
),
joined AS (
    SELECT
        s.week_start,
        COALESCE(w.receipt_lines, 0) AS receipt_lines,
        COALESCE(w.variance_value_gbp, 0) AS variance_value_gbp,
        COALESCE(w.ordered_value_gbp, 0) AS ordered_value_gbp
    FROM spine AS s
    LEFT JOIN weekly AS w
        ON w.week_start = s.week_start
),
windowed AS (
    SELECT
        week_start,
        receipt_lines,
        variance_value_gbp,
        ordered_value_gbp,
        SUM(variance_value_gbp) OVER rolling AS rolling_4w_variance_value_gbp,
        SUM(ordered_value_gbp) OVER rolling AS rolling_4w_ordered_value_gbp,
        SUM(variance_value_gbp) OVER () AS annual_variance_value_gbp
    FROM joined
    WINDOW rolling AS (
        ORDER BY week_start
        ROWS BETWEEN 3 PRECEDING AND CURRENT ROW
    )
)
SELECT
    week_start,
    receipt_lines,
    variance_value_gbp,
    ordered_value_gbp,
    ROUND(variance_value_gbp / NULLIF(ordered_value_gbp, 0), 4) AS weekly_variance_rate,
    rolling_4w_variance_value_gbp,
    rolling_4w_ordered_value_gbp,
    ROUND(
        rolling_4w_variance_value_gbp / NULLIF(rolling_4w_ordered_value_gbp, 0),
        4
    ) AS rolling_4w_variance_rate,
    variance_value_gbp
        - LAG(variance_value_gbp) OVER (ORDER BY week_start) AS variance_value_wow_gbp,
    annual_variance_value_gbp
FROM windowed
ORDER BY week_start;
