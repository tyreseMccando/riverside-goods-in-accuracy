-- Measure 3. Discrepancy mix
-- Pareto of shortage, overage, damage, wrong item and paperwork error.
-- Annual value share and the cumulative share are the Pareto.
-- Month rows carry LAG so each reason has a period-on-period change.
-- A paperwork line can have a zero quantity gap; it still sits in the mix.
-- PostgreSQL.

WITH line AS (
    SELECT
        date_trunc('month', r.received_date::timestamp)::date AS month_start,
        r.variance_reason,
        ABS(po.qty_ordered - r.qty_received) * r.unit_cost_gbp AS variance_value_gbp
    FROM receipts AS r
    JOIN purchase_orders AS po
        ON po.po_line_id = r.po_line_id
    WHERE r.variance_reason IS NOT NULL
),
months AS (
    SELECT generate_series(
        DATE '2025-11-01',
        DATE '2026-11-01',
        INTERVAL '1 month'
    )::date AS month_start
),
reasons AS (
    SELECT reason AS variance_reason
    FROM (
        VALUES
            ('shortage'),
            ('overage'),
            ('damage'),
            ('wrong item'),
            ('paperwork error')
    ) AS listed (reason)
),
grid AS (
    SELECT
        m.month_start,
        r.variance_reason
    FROM months AS m
    CROSS JOIN reasons AS r
),
monthly AS (
    SELECT
        g.month_start,
        g.variance_reason,
        COUNT(l.variance_reason) AS lines,
        COALESCE(SUM(l.variance_value_gbp), 0) AS variance_value_gbp
    FROM grid AS g
    LEFT JOIN line AS l
        ON l.month_start = g.month_start
        AND l.variance_reason = g.variance_reason
    GROUP BY g.month_start, g.variance_reason
),
annual AS (
    SELECT
        variance_reason,
        SUM(lines) AS annual_lines,
        SUM(variance_value_gbp) AS annual_variance_value_gbp
    FROM monthly
    GROUP BY variance_reason
),
annual_ranked AS (
    SELECT
        variance_reason,
        annual_lines,
        annual_variance_value_gbp,
        SUM(annual_variance_value_gbp) OVER () AS total_variance_value_gbp,
        ROUND(
            annual_variance_value_gbp / NULLIF(SUM(annual_variance_value_gbp) OVER (), 0),
            4
        ) AS annual_value_share,
        ROUND(
            SUM(annual_variance_value_gbp) OVER (
                ORDER BY annual_variance_value_gbp DESC, variance_reason
            ) / NULLIF(SUM(annual_variance_value_gbp) OVER (), 0),
            4
        ) AS annual_cumulative_value_share,
        RANK() OVER (
            ORDER BY annual_variance_value_gbp DESC, variance_reason
        ) AS value_rank
    FROM annual
)
SELECT
    m.month_start,
    m.variance_reason,
    m.lines,
    m.variance_value_gbp,
    LAG(m.variance_value_gbp) OVER (
        PARTITION BY m.variance_reason
        ORDER BY m.month_start
    ) AS prev_month_variance_value_gbp,
    m.variance_value_gbp - LAG(m.variance_value_gbp) OVER (
        PARTITION BY m.variance_reason
        ORDER BY m.month_start
    ) AS variance_value_mom_gbp,
    a.annual_lines,
    a.annual_variance_value_gbp,
    a.annual_value_share,
    a.annual_cumulative_value_share,
    a.value_rank,
    a.total_variance_value_gbp
FROM monthly AS m
JOIN annual_ranked AS a
    ON a.variance_reason = m.variance_reason
ORDER BY m.variance_reason, m.month_start;
