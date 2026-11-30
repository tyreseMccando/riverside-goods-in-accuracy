-- Measure 4. Supplier scorecard
-- Accuracy and value at risk per supplier.
-- Value at risk uses the same definition as variance value.
-- volume_rank is RANK by receipt lines, so ties share a rank.
-- Never-arrived value comes from a left join: purchase orders with no receipt.
-- PostgreSQL.

WITH params AS (
    SELECT as_of_date
    FROM report_parameters
),
receipt_side AS (
    SELECT
        po.supplier_id,
        COUNT(*) AS receipt_lines,
        COUNT(*) FILTER (
            WHERE r.qty_received = po.qty_ordered
                AND r.variance_reason IS NULL
        ) AS conforming_lines,
        SUM(ABS(po.qty_ordered - r.qty_received) * r.unit_cost_gbp) AS value_at_risk_gbp,
        SUM(po.qty_ordered * r.unit_cost_gbp) AS ordered_value_gbp,
        SUM(po.qty_ordered) AS units_ordered,
        SUM(r.qty_received) AS units_received
    FROM receipts AS r
    JOIN purchase_orders AS po
        ON po.po_line_id = r.po_line_id
    GROUP BY po.supplier_id
),
unreceived AS (
    SELECT
        po.supplier_id,
        COUNT(*) FILTER (WHERE po.expected_date <= p.as_of_date) AS never_arrived_lines,
        COALESCE(
            SUM(po.qty_ordered * po.unit_cost_gbp) FILTER (WHERE po.expected_date <= p.as_of_date),
            0
        ) AS never_arrived_value_gbp,
        COUNT(*) FILTER (WHERE po.expected_date > p.as_of_date) AS open_lines
    FROM purchase_orders AS po
    CROSS JOIN params AS p
    LEFT JOIN receipts AS r
        ON r.po_line_id = po.po_line_id
    WHERE r.receipt_line_id IS NULL
    GROUP BY po.supplier_id
)
SELECT
    s.supplier_id,
    s.supplier_name,
    s.supplier_type,
    s.country,
    rs.receipt_lines,
    rs.conforming_lines,
    ROUND(rs.conforming_lines::numeric / NULLIF(rs.receipt_lines, 0), 4) AS receipt_accuracy,
    rs.value_at_risk_gbp,
    rs.ordered_value_gbp,
    ROUND(rs.value_at_risk_gbp / NULLIF(rs.ordered_value_gbp, 0), 4) AS variance_rate,
    rs.units_ordered,
    rs.units_received,
    COALESCE(u.never_arrived_lines, 0) AS never_arrived_lines,
    COALESCE(u.never_arrived_value_gbp, 0) AS never_arrived_value_gbp,
    COALESCE(u.open_lines, 0) AS open_lines,
    RANK() OVER (ORDER BY rs.receipt_lines DESC) AS volume_rank,
    RANK() OVER (ORDER BY rs.value_at_risk_gbp DESC) AS value_rank
FROM suppliers AS s
JOIN receipt_side AS rs
    ON rs.supplier_id = s.supplier_id
LEFT JOIN unreceived AS u
    ON u.supplier_id = s.supplier_id
ORDER BY volume_rank, s.supplier_id;
