# Riverside DC goods-in accuracy

What goods-in gaps cost a simulated pharmaceutical distribution centre, where they start, and which suppliers and shifts to act on first.

![Overview](./docs/preview.png)

![Suppliers](./docs/suppliers.png)

![Discrepancies](./docs/discrepancies.png)

![Expiry](./docs/expiry.png)

## Live

- [Open the dashboard](https://tyresemccando.github.io/riverside-goods-in-accuracy/)

**Business question.** What is inbound non-conformance costing a simulated pharmaceutical distribution centre, where does it originate, and which suppliers and shifts should we act on first?

**Answer, from the reconciled measures.** Receipt accuracy is 93.59% on 15,000 lines. Annual leakage is **£241,733.22**, which is 2.10% of £11,527,925.87 receipted. Sable Peak Biologics, Calder Labs and Harrowfield Pharma account for **46.7%** of that variance value (£112,986.76). Night handles 16.3% of lines and 36.4% of the value. 10.02% of on-hand stock value, £385,930.08, expires within 90 days.

The goods-in layer is simulated. Variance reason, shift, expiry date and unit cost are simulated fields on the receipt. The suppliers, the catalogue, the purchase orders, the receipts and the stock movements are synthetic too. No Alliance Healthcare data was used, and no other wholesaler extract was used. Generator notes, including the knobs that must not be quoted as measurements, are in `data/SIMULATION_NOTES.md`.

## How to reproduce

From this directory:

```bash
python3 analysis/run_measures.py
```

The script uses only the Python standard library. It rewrites `data/*.csv`, runs the five measures, loads them into PostgreSQL, and rewrites the memo, the report, the CV bullets, this README and the HTML dashboard. Seed is 42.

PostgreSQL 16 is what this project was reconciled on. The check drops and recreates a database named `inbound_accuracy`, loads the CSVs, and compares each query to `analysis/measures.py`.

## What you are reading

| Path | What it is |
| --- | --- |
| `memo/findings-memo.md` | One-page memo. Three recommendations, each with a figure. |
| `report/four-page-report.md` | Four-page operations note. |
| `cv-bullets.md` | Three CV bullets using these counts. |
| `queries/01_receipt_accuracy.sql` | Receipt accuracy, left join for lines that never arrived, four-week window, LAG. |
| `queries/02_variance_value.sql` | Variance value and the rolling four-week variance rate. |
| `queries/03_discrepancy_mix.sql` | Pareto and month-on-month LAG by reason. |
| `queries/04_supplier_scorecard.sql` | Accuracy and value at risk, `RANK` by volume. |
| `queries/05_short_dated_exposure.sql` | Expiry buckets with `CASE`, short-dated share. |
| `sql/schema.sql` | PostgreSQL tables. |
| `analysis/run_measures.py` | Generates the extract, runs the measures, reconciles SQL, writes the pages. |
| `dashboard/dashboard.html` | Self-contained four-page dashboard. Open it in a browser. It does not call a server. |
| `docs/` | Screenshots of the four dashboard pages, shown above. |
| `dashboard/measures.dax` | DAX for a Power BI model of the same tables. |
| `data/` | The synthetic CSVs and the simulation notes. |
| `outputs/` | KPI JSON, CSV extracts, and the SQL result sets used in the check. |

## Measures

1. **Receipt accuracy.** Conforming lines divided by receipt lines. A line conforms when `qty_received = qty_ordered` and `variance_reason` is null. Never-arrived lines (purchase order left-joined to receipts, no receipt, expected date on or before the as-of date) are counted beside accuracy, not inside the denominator. Open lines, expected after the as-of date, are not failures.
2. **Variance value.** `abs(qty_ordered - qty_received) * unit_cost_gbp` on receipt lines. The annual sum is the leakage figure. The rolling four-week variance rate divides the four-week sum of variance value by the four-week sum of ordered value.
3. **Discrepancy mix.** Lines and variance value for shortage, overage, damage, wrong item and paperwork error, with a cumulative value share. A paperwork line can match the quantity and still carry the code; its variance value is then zero.
4. **Supplier scorecard.** Accuracy and value at risk per supplier. Value at risk uses the variance-value definition. `volume_rank` is `RANK` by receipt lines. `value_rank` is the same function on value at risk.
5. **Short-dated exposure.** On-hand quantity is the signed sum of `stock_movements` by batch. Value is that quantity times unit cost. The share is value with `expiry_date` on or before the as-of date plus 90 days, divided by on-hand value. The `CASE` buckets are Expired, 1-30, 31-90, 91-180, 181-365, and over 365 days. Expired stock is inside the 90-day share.

As-of date, period and the 90-day horizon live in `report_parameters` (one row): 2026-11-29, period 2025-11-30 to 2026-11-29.

## Dataset

| File | Grain |
| --- | --- |
| `data/suppliers.csv` | 40 fictional suppliers |
| `data/skus.csv` | 6,000 synthetic catalogue labels |
| `data/purchase_orders.csv` | One row per purchase-order line |
| `data/receipts.csv` | One row per goods-in line. At most one receipt per purchase-order line |
| `data/stock_movements.csv` | Signed movements: `GOODS_IN`, `PICK`, `WRITE_OFF` |
| `data/report_parameters.csv` | The as-of date and the 90-day horizon |

Receipt columns that are the simulated goods-in layer: `shift`, `variance_reason`, `expiry_date`, `unit_cost_gbp`. Unit cost is also stored on the purchase order; the receipt copy is the cost the measures use, and in this extract the two match.

## Power BI

Power BI Desktop is not available on this machine, so there is no `.pbix` and the measures have not been calculated inside Power BI. The model is written as a Power BI project at `power-bi/Riverside.pbip`: the six CSV tables, the date table, the relationships, and the DAX from `dashboard/measures.dax`. `dashboard/dashboard.html` is the viewable four-page pack. It was written from the same figures the PostgreSQL check agreed with `analysis/measures.py`. It is a self-contained HTML file: charts are inline SVG, and it does not fetch data.

Open `power-bi/Riverside.pbip` in Power BI Desktop on Windows. In Power Query, set the `DataFolder` parameter to the folder that contains these CSVs (the default is `C:\inbound-accuracy\data\`), then refresh. The cards should show 15,000 receipt lines, accuracy 93.59%, leakage £241,733.22, and short-dated exposure 10.02%. File, Save as, writes the `.pbix`.

## Verification

`analysis/run_measures.py` fails if any weekly accuracy, weekly variance value, reason total, supplier rank, expiry bucket or the short-dated share disagrees between Python and PostgreSQL. After a clean run, `outputs/sql_verification.json` has `"status": "pass"`.

Headline figures from this run:

- Receipt lines: 15,000
- Receipt accuracy: 93.59%
- Annual leakage: £241,733.22
- Top 3 share of variance value: 46.7% (£112,986.76)
- Short-dated share of stock value: 10.02% (£385,930.08)
