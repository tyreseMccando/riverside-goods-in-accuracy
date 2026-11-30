-- Measure 1. Receipt accuracy
-- Share of receipt lines with zero variance versus the purchase order.
-- A line conforms when qty_received = qty_ordered and variance_reason is null.
-- The denominator is receipt lines only.
-- Never-arrived: purchase-order line, no receipt, expected_date on or before the as-of date.
-- Open: purchase-order line, no receipt, expected_date after the as-of date.
-- Grain: ISO week (Monday), with a continuous week spine so the 4-week window is calendar weeks.
-- PostgreSQL.

WITH params AS (
    SELECT as_of_date, period_start, period_end
    FROM report_parameters
),
po_receipt AS (
    SELECT
        po.po_line_id,
        CASE
            WHEN r.receipt_line_id IS NULL AND po.expected_date > p.as_of_date THEN 'open'
            WHEN r.receipt_line_id IS NULL THEN 'never_arrived'
            WHEN r.qty_received = po.qty_ordered AND r.variance_reason IS NULL THEN 'conforming'
            ELSE 'variance'
        END AS line_status,
        CASE
            WHEN r.receipt_line_id IS NOT NULL THEN r.received_date
            WHEN po.expected_date <= p.as_of_date THEN po.expected_date
            ELSE po.order_date
        END AS bucket_date
    FROM purchase_orders AS po
    CROSS JOIN params AS p
    LEFT JOIN receipts AS r
        ON r.po_line_id = po.po_line_id
),
weekly AS (
    SELECT
        date_trunc('week', bucket_date::timestamp)::date AS week_start,
        COUNT(*) FILTER (WHERE line_status IN ('conforming', 'variance')) AS receipt_lines,
        COUNT(*) FILTER (WHERE line_status = 'conforming') AS conforming_lines,
        COUNT(*) FILTER (WHERE line_status = 'never_arrived') AS never_arrived_lines,
        COUNT(*) FILTER (WHERE line_status = 'open') AS open_lines
    FROM po_receipt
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
        COALESCE(w.conforming_lines, 0) AS conforming_lines,
        COALESCE(w.never_arrived_lines, 0) AS never_arrived_lines,
        COALESCE(w.open_lines, 0) AS open_lines
    FROM spine AS s
    LEFT JOIN weekly AS w
        ON w.week_start = s.week_start
),
windowed AS (
    SELECT
        week_start,
        receipt_lines,
        conforming_lines,
        never_arrived_lines,
        open_lines,
        SUM(conforming_lines) OVER rolling AS conforming_4w,
        SUM(receipt_lines) OVER rolling AS receipt_4w,
        SUM(receipt_lines) OVER () AS receipt_lines_total,
        SUM(conforming_lines) OVER () AS conforming_lines_total
    FROM joined
    WINDOW rolling AS (
        ORDER BY week_start
        ROWS BETWEEN 3 PRECEDING AND CURRENT ROW
    )
)
SELECT
    week_start,
    receipt_lines,
    conforming_lines,
    ROUND(conforming_lines::numeric / NULLIF(receipt_lines, 0), 4) AS receipt_accuracy,
    never_arrived_lines,
    open_lines,
    ROUND(conforming_4w::numeric / NULLIF(receipt_4w, 0), 4) AS rolling_4w_accuracy,
    ROUND(conforming_lines::numeric / NULLIF(receipt_lines, 0), 4)
        - LAG(ROUND(conforming_lines::numeric / NULLIF(receipt_lines, 0), 4))
            OVER (ORDER BY week_start) AS accuracy_wow_change,
    receipt_lines_total,
    conforming_lines_total
FROM windowed
ORDER BY week_start;
