"""Write the README, memo, four-page report, CV bullets and DAX from the measures."""

from __future__ import annotations

from decimal import Decimal

from common import (
    DOCS_MEMO,
    DOCS_REPORT,
    ROOT,
    comma,
    gbp,
    pct,
    uk_long,
    uk_short,
)


def _supplier(kpis, name=None, volume_rank=None, value_rank=None):
    for row in kpis["suppliers"]:
        if name and row["supplier_name"] == name:
            return row
        if volume_rank is not None and row["volume_rank"] == volume_rank:
            return row
        if value_rank is not None and row["value_rank"] == value_rank:
            return row
    raise KeyError(name or volume_rank or value_rank)


def _reason(kpis, name):
    for row in kpis["reasons"]:
        if row["variance_reason"] == name:
            return row
    raise KeyError(name)


def _shift_reason(kpis, shift, reason):
    for row in kpis["shift_reasons"]:
        if row["shift"] == shift and row["variance_reason"] == reason:
            return row["variance_value"]
    return Decimal("0")


def _md_table(headers, rows) -> str:
    head = "| " + " | ".join(headers) + " |"
    rule = "| " + " | ".join("---" for _ in headers) + " |"
    body = ["| " + " | ".join(row) + " |" for row in rows]
    return "\n".join([head, rule, *body])


def write_memo(kpis: dict) -> None:
    DOCS_MEMO.mkdir(parents=True, exist_ok=True)
    first, second, third = kpis["top3"]
    miss = sum((row["never_arrived_value"] for row in kpis["top3"]), Decimal("0"))
    busy_clean = _supplier(kpis, volume_rank=2)
    small = sorted(kpis["suppliers"], key=lambda row: row["receipt_lines"])[:12]
    weak = min(small, key=lambda row: row["receipt_accuracy"])
    night = kpis["night"]
    early = next(row for row in kpis["shifts"] if row["shift"] == "Early")
    wrong = _reason(kpis, "wrong item")
    shortage = _reason(kpis, "shortage")
    night_wrong = _shift_reason(kpis, "Night", "wrong item")
    night_damage = _shift_reason(kpis, "Night", "damage")
    holders = kpis["top_short_suppliers"][:3]
    holder_list = [row["supplier_name"] for row in holders]
    if len(holder_list) == 1:
        holder_names = holder_list[0]
    else:
        holder_names = ", ".join(holder_list[:-1]) + " and " + holder_list[-1]
    text = f"""# Findings memo

**To:** Operations lead, Riverside DC
**From:** Tyrese Mccando
**Date:** {uk_long(kpis['as_of'])}
**Subject:** Inbound non-conformance — cost, origin, and the first three actions
**Site:** Riverside pharmaceutical distribution centre, Helix Gate Logistics (simulated)
**Period:** {uk_long(kpis['period_start'])} to {uk_long(kpis['period_end'])}

Riverside booked in {comma(kpis['receipt_lines_n'])} receipt lines from {comma(kpis['suppliers_n'])} suppliers and {comma(kpis['skus_n'])} SKUs. Receipt accuracy was {pct(kpis['receipt_accuracy'])}: {comma(kpis['conforming_lines'])} lines matched the purchase order with no discrepancy code. Annual leakage, the absolute quantity gap priced at unit cost, was {gbp(kpis['annual_leakage'])} on {gbp(kpis['ordered_value'])} of receipted order value ({pct(kpis['variance_rate'])}). Wrong item is the expensive failure. It is {comma(wrong['lines'])} lines, {pct(wrong['line_share'])} of discrepancy lines, and {gbp(wrong['variance_value'])}, which is {pct(wrong['value_share'])} of the leakage, because a wrong item books in none of the ordered SKU. Shortage is the common failure ({comma(shortage['lines'])} lines) and the second cost ({gbp(shortage['variance_value'])}).

{comma(kpis['never_arrived_lines'])} purchase-order lines that were due, worth {gbp(kpis['never_arrived_value'])}, never arrived. That pool is outside the leakage figure. {comma(kpis['open_lines'])} further lines were still open on {uk_long(kpis['as_of'])}.

## 1. Open corrective action with {first['supplier_name']}, {second['supplier_name']} and {third['supplier_name']}

These three account for {gbp(kpis['top3_value'])} of variance value, {pct(kpis['top3_share'])} of the annual leakage, from {comma(kpis['top3_lines'])} lines ({pct(kpis['top3_line_share'])} of receipts). {first['supplier_name']} is volume rank {first['volume_rank']} and value rank {first['value_rank']}: accuracy {pct(first['receipt_accuracy'])}, {gbp(first['value_at_risk'])} at risk. {second['supplier_name']} is volume rank {second['volume_rank']}, accuracy {pct(second['receipt_accuracy'])}, {gbp(second['value_at_risk'])} at risk, a variance rate of {pct(second['variance_rate'])} against {pct(kpis['variance_rate'])} for the site. {third['supplier_name']} is volume rank {third['volume_rank']} and value rank {third['value_rank']}: accuracy {pct(third['receipt_accuracy'])}, {gbp(third['value_at_risk'])}. The same three left {gbp(miss)} of orders undelivered.

{busy_clean['supplier_name']} shows what a busy supplier looks like when the process holds: volume rank {busy_clean['volume_rank']}, accuracy {pct(busy_clean['receipt_accuracy'])}, {gbp(busy_clean['value_at_risk'])} at risk. {weak['supplier_name']} shows the small-supplier trap: accuracy {pct(weak['receipt_accuracy'])} on {comma(weak['receipt_lines'])} lines and {gbp(weak['value_at_risk'])}. Put an identity check on every line from the three named suppliers before putaway.

## 2. Put a second checker on the Night shift

Night handled {comma(night['receipt_lines'])} lines, {pct(night['line_share'])} of receipts, and {gbp(night['variance_value'])} of variance value, {pct(night['value_share'])} of the annual leakage. Night accuracy was {pct(night['receipt_accuracy'])}. Early, on {comma(early['receipt_lines'])} lines, was {pct(early['receipt_accuracy'])}. On Night, wrong item was {gbp(night_wrong)} and damage was {gbp(night_damage)}. The latest 13 weeks, from the week of {uk_short(kpis['last13']['week_start'])}, cost {gbp(kpis['last13']['variance_value'])} at a {pct(kpis['last13']['variance_rate'])} variance rate, against {gbp(kpis['prior13']['variance_value'])} and {pct(kpis['prior13']['variance_rate'])} in the previous 13. The week of {uk_short(kpis['worst_week']['week_start'])} was the worst of that run, at {gbp(kpis['worst_week']['variance_value'])}.

The second checker covers Night identity and damage.

## 3. Gate putaway at 90 days of remaining life, and clear the short-dated balance

{gbp(kpis['short_dated_value'])} of on-hand stock, {pct(kpis['short_dated_share'])} of {gbp(kpis['total_stock_value'])}, expires within 90 days of {uk_long(kpis['as_of'])}. {gbp(kpis['expired_value'])} of that is already expired, so the write-off movements are keeping the expired pile small. The exposure is stock that will go short. Cold chain is {pct(kpis['cold_stock_share'])} of stock value and {pct(kpis['cold_short_share'])} of the short-dated value. {holders[0]['supplier_name']} holds {gbp(holders[0]['stock_value'])} of the short-dated balance. Across the year, {comma(kpis['inbound_short_lines'])} receipt lines arrived with 90 days of life or fewer, at {gbp(kpis['inbound_short_value'])} of order value.

Refuse putaway under 90 days of remaining life, starting with {holder_names}. Work the {gbp(kpis['short_dated_value'])} already inside the window by earliest expiry this month.

This extract is synthetic. The goods-in layer (variance reason, shift, expiry date and unit cost) is simulated. Variance value is the priced quantity gap, not a closed purchase-ledger entry. The figures match the PostgreSQL queries.
"""
    (DOCS_MEMO / "findings-memo.md").write_text(text)


def write_report(kpis: dict) -> None:
    DOCS_REPORT.mkdir(parents=True, exist_ok=True)
    first, second, third = kpis["top3"]
    wrong = _reason(kpis, "wrong item")
    shortage = _reason(kpis, "shortage")
    damage = _reason(kpis, "damage")
    overage = _reason(kpis, "overage")
    paper = _reason(kpis, "paperwork error")
    busy_clean = _supplier(kpis, volume_rank=2)
    small = sorted(kpis["suppliers"], key=lambda row: row["receipt_lines"])[:12]
    weak = min(small, key=lambda row: row["receipt_accuracy"])
    start13 = kpis["weeks"][-13]
    end13 = kpis["weeks"][-1]
    peak = max(kpis["weeks"][-13:], key=lambda row: row["rolling_4w_variance_rate"])
    dip = min(kpis["weeks"][-13:], key=lambda row: row["receipt_accuracy"])
    night_wrong = _shift_reason(kpis, "Night", "wrong item")
    night_damage = _shift_reason(kpis, "Night", "damage")
    holders = kpis["top_short_suppliers"]

    week_rows = []
    for row in kpis["weeks"][-13:]:
        week_rows.append([
            uk_short(row["week_start"]),
            comma(row["receipt_lines"]),
            pct(row["receipt_accuracy"], 2),
            gbp(row["variance_value"]),
            pct(row["rolling_4w_variance_rate"], 2),
        ])
    shift_rows = []
    for row in kpis["shifts"]:
        shift_rows.append([
            row["shift"],
            comma(row["receipt_lines"]),
            pct(row["line_share"]),
            pct(row["receipt_accuracy"], 2),
            gbp(row["variance_value"]),
            pct(row["value_share"]),
        ])
    value_rows = []
    for row in kpis["suppliers_by_value"][:8]:
        value_rows.append([
            str(row["value_rank"]),
            str(row["volume_rank"]),
            row["supplier_name"],
            comma(row["receipt_lines"]),
            pct(row["receipt_accuracy"], 2),
            gbp(row["value_at_risk"]),
            pct(row["variance_rate"], 2),
            gbp(row["never_arrived_value"]),
        ])
    reason_rows = []
    for row in kpis["reasons"]:
        reason_rows.append([
            row["variance_reason"],
            comma(row["lines"]),
            pct(row["line_share"]),
            gbp(row["variance_value"]),
            pct(row["value_share"]),
            pct(row["cumulative_value_share"]),
        ])
    drill_rows = []
    for row in kpis["drill"][:8]:
        drill_rows.append([
            row["receipt_line_id"],
            uk_short(row["received_date"]),
            row["shift"],
            row["supplier_name"],
            row["variance_reason"],
            comma(row["qty_ordered"]),
            comma(row["qty_received"]),
            gbp(row["variance_value"]),
        ])
    bucket_rows = []
    for row in kpis["expiry_buckets"]:
        bucket_rows.append([
            row["expiry_bucket"],
            comma(row["units"]),
            gbp(row["stock_value"]),
            pct(row["value_share"]),
        ])
    holder_rows = []
    for row in holders:
        holder_rows.append([
            row["supplier_name"],
            comma(row["units"]),
            gbp(row["stock_value"]),
            pct(row["stock_value"] / kpis["short_dated_value"]),
        ])
    inbound_rows = []
    for row in kpis["inbound_short_suppliers"]:
        inbound_rows.append([
            row["supplier_name"],
            comma(row["lines"]),
            gbp(row["ordered_value"]),
        ])

    drill_note = (
        "The eight largest lines are wrong-item rejections: received quantity of the ordered SKU is zero, so the whole order value sits in the gap."
        if all(row["variance_reason"] == "wrong item" for row in kpis["drill"][:8])
        else "The largest lines are the ones where the quantity gap, priced at unit cost, is widest."
    )

    text = f"""# Inbound non-conformance at Riverside DC

Helix Gate Logistics, simulated pharmaceutical distribution centre. Prepared by Tyrese Mccando, {uk_long(kpis['as_of'])}.

This note is four pages: operations, suppliers, discrepancies, expiry. The goods-in layer is simulated. Counts and money are the outputs of the PostgreSQL measures.

# Page 1 — Operations overview

**Question.** What is inbound non-conformance costing Riverside, where does it originate, and which suppliers and shifts should we act on first?

**Window.** {uk_long(kpis['period_start'])} to {uk_long(kpis['period_end'])}. As-of date {uk_long(kpis['as_of'])}. {comma(kpis['receipt_lines_n'])} receipt lines, {comma(kpis['po_lines_n'])} purchase-order lines, {comma(kpis['suppliers_n'])} suppliers, {comma(kpis['skus_n'])} SKUs, one site (`RIV-DC`).

**Definitions used below.**

- Receipt accuracy: receipt lines where quantity received equals quantity ordered and the discrepancy code is blank, divided by receipt lines.
- Annual leakage: sum of absolute quantity gap times unit cost on receipt lines. This is measure 2. It is the priced gap, not a closed ledger entry.
- A due purchase-order line with no receipt is never-arrived. It is outside the leakage total and is shown beside it.
- Short-dated stock: on-hand value with expiry on or before the as-of date plus 90 days. Expired stock is inside that share.

| Measure | Result |
| --- | --- |
| Receipt accuracy | {pct(kpis['receipt_accuracy'], 2)} ({comma(kpis['conforming_lines'])} of {comma(kpis['receipt_lines_n'])}) |
| Annual leakage | {gbp(kpis['annual_leakage'])} |
| Ordered value of receipts | {gbp(kpis['ordered_value'])} |
| Variance rate | {pct(kpis['variance_rate'], 2)} |
| Discrepancy lines | {comma(kpis['variance_lines'])} |
| Never arrived | {comma(kpis['never_arrived_lines'])} lines, {gbp(kpis['never_arrived_value'])} |
| Open at the as-of date | {comma(kpis['open_lines'])} lines |
| On-hand value | {gbp(kpis['total_stock_value'])} |
| Expiring within 90 days | {gbp(kpis['short_dated_value'])} ({pct(kpis['short_dated_share'], 2)}) |

Accuracy of {pct(kpis['receipt_accuracy'])} on its own would look acceptable. The money is concentrated. {pct(wrong['value_share'])} of the leakage is wrong item, from {pct(wrong['line_share'])} of the discrepancy lines. The latest 13 weeks cost more than the 13 before them, and the rate moved as well as the volume: {comma(kpis['last13']['receipt_lines'])} lines and {gbp(kpis['last13']['variance_value'])} ({pct(kpis['last13']['variance_rate'])}) against {comma(kpis['prior13']['receipt_lines'])} lines and {gbp(kpis['prior13']['variance_value'])} ({pct(kpis['prior13']['variance_rate'])}).

The rolling four-week variance rate, which is the measure in `queries/02_variance_value.sql`, was {pct(start13['rolling_4w_variance_rate'])} in the week of {uk_short(start13['week_start'])} and {pct(end13['rolling_4w_variance_rate'])} in the week of {uk_short(end13['week_start'])}. It peaked at {pct(peak['rolling_4w_variance_rate'])} in the week of {uk_short(peak['week_start'])}. The weakest accuracy in the run was {pct(dip['receipt_accuracy'])} in the week of {uk_short(dip['week_start'])}. The single most expensive week was {uk_short(kpis['worst_week']['week_start'])}, at {gbp(kpis['worst_week']['variance_value'])}.

{_md_table(["Week of", "Lines", "Accuracy", "Variance value", "Rolling 4-week rate"], week_rows)}

Night is the shift to act on. It handled {pct(kpis['night']['line_share'])} of lines and {pct(kpis['night']['value_share'])} of variance value. Early ran at {pct(next(row['receipt_accuracy'] for row in kpis['shifts'] if row['shift']=='Early'), 2)} accuracy.

{_md_table(["Shift", "Lines", "Share of lines", "Accuracy", "Variance value", "Share of value"], shift_rows)}

# Page 2 — Supplier scorecard

The SQL league table ranks suppliers by receipt lines (`RANK` in `queries/04_supplier_scorecard.sql`). Value at risk on that table is the same variance value, summed for the supplier. The table below is re-sorted by value at risk so the action list is on top. Volume rank stays on the row.

{first['supplier_name']} is volume rank {first['volume_rank']} and value rank {first['value_rank']}: {comma(first['receipt_lines'])} lines, accuracy {pct(first['receipt_accuracy'], 2)}, {gbp(first['value_at_risk'])}, variance rate {pct(first['variance_rate'], 2)}. {second['supplier_name']} is volume rank {second['volume_rank']} with the weakest accuracy of the three, {pct(second['receipt_accuracy'], 2)}, and {gbp(second['value_at_risk'])}. {third['supplier_name']} would be easy to miss on a volume-only list: volume rank {third['volume_rank']}, value rank {third['value_rank']}, {gbp(third['value_at_risk'])}.

Together they are {gbp(kpis['top3_value'])}, {pct(kpis['top3_share'])} of annual leakage, from {pct(kpis['top3_line_share'])} of receipt lines. They also account for {gbp(sum((row['never_arrived_value'] for row in kpis['top3']), Decimal('0')))} of the {gbp(kpis['never_arrived_value'])} undelivered.

{busy_clean['supplier_name']}, volume rank {busy_clean['volume_rank']}, runs at {pct(busy_clean['receipt_accuracy'], 2)} accuracy and {gbp(busy_clean['value_at_risk'])}. That is the control case: high volume, low value at risk. {weak['supplier_name']} runs at {pct(weak['receipt_accuracy'], 2)} on {comma(weak['receipt_lines'])} lines and {gbp(weak['value_at_risk'])}. The accuracy is poor and the money is small. The first calls are the three suppliers at the top of the value list.

{_md_table(["Value rank", "Volume rank", "Supplier", "Lines", "Accuracy", "Value at risk", "Rate", "Undelivered"], value_rows)}

The full forty-row league, in volume order, is on page 2 of the HTML dashboard and in `outputs/supplier_scorecard.csv`.

# Page 3 — Discrepancy Pareto, with the receipt drill

{comma(kpis['variance_lines'])} lines have a discrepancy code. Ranked by variance value, wrong item and shortage reach a cumulative {pct(kpis['reasons'][1]['cumulative_value_share'])}. Paperwork error is {pct(paper['line_share'])} of discrepancy lines and {pct(paper['value_share'])} of the value: many of those lines match the ordered quantity, so the priced gap is small even though the code is real. Damage is {gbp(damage['variance_value'])}. Overage is {gbp(overage['variance_value'])}.

{_md_table(["Reason", "Lines", "Share of lines", "Variance value", "Share of value", "Cumulative value"], reason_rows)}

{drill_note} A second checker who only counts cases will spend their time on shortages. A checker who stops a wrong item before putaway takes out the larger sum. On the Night shift the same pattern holds: wrong item {gbp(night_wrong)}, damage {gbp(night_damage)}.

{_md_table(["Receipt line", "Date", "Shift", "Supplier", "Reason", "Ordered", "Received", "Variance value"], drill_rows)}

Month-on-month movement by reason is in `queries/03_discrepancy_mix.sql` (the `LAG` columns). The annual Pareto above is the decision view.

# Page 4 — Stock and expiry risk

On-hand stock at {uk_long(kpis['as_of'])} is {gbp(kpis['total_stock_value'])} across {comma(kpis['on_hand_batches'])} batches with a positive balance. The balance is the signed sum of goods-in, pick and write-off movements. {gbp(kpis['short_dated_value'])}, {pct(kpis['short_dated_share'], 2)}, expires within 90 days, including {gbp(kpis['expired_value'])} already expired. Expired stock is {pct(_reason_bucket(kpis, 'Expired'))} of on-hand value. The write-off movements have kept that bucket small. The operational exposure is the {gbp(kpis['expiry_buckets'][1]['stock_value'] + kpis['expiry_buckets'][2]['stock_value'])} that is still in date and inside 90 days.

{_md_table(["Bucket", "Units", "Stock value", "Share of stock value"], bucket_rows)}

Cold chain is {pct(kpis['cold_stock_share'])} of stock value and {pct(kpis['cold_short_share'])} of the short-dated value. The suppliers holding that balance:

{_md_table(["Supplier", "Units", "Short-dated value", "Share of short-dated"], holder_rows)}

Goods-in tells the same story from the other end. {comma(kpis['inbound_short_lines'])} receipt lines arrived with 90 days of remaining life or fewer, {gbp(kpis['inbound_short_value'])} at order value. Much of that has since moved, which is why the on-hand figure is smaller. The suppliers who delivered it:

{_md_table(["Supplier", "Lines arrived inside 90 days", "Order value"], inbound_rows)}

**Three actions, and only these three.**

1. Corrective action and an identity check with {first['supplier_name']}, {second['supplier_name']} and {third['supplier_name']}: {gbp(kpis['top3_value'])}, {pct(kpis['top3_share'])} of leakage.
2. A second checker on Night: {gbp(kpis['night']['variance_value'])}, {pct(kpis['night']['value_share'])} of leakage, from {pct(kpis['night']['line_share'])} of lines.
3. A 90-day remaining-life gate at putaway, and a clear-down of the {gbp(kpis['short_dated_value'])} already inside that window, starting with {holders[0]['supplier_name']}.

**Caveats.** The company, the suppliers and the catalogue are fictional. The goods-in layer is simulated. Each received purchase-order line has one receipt line, so a short delivery is one shortage rather than a chain of partials. Unit cost is the simulated order price, copied onto the receipt. Variance value prices the quantity gap; it does not net credits, redelivery or the cost of the checker. Undelivered orders are reported separately so they are not mixed into the leakage total.
"""
    (DOCS_REPORT / "four-page-report.md").write_text(text)


def _reason_bucket(kpis, name) -> Decimal:
    for row in kpis["expiry_buckets"]:
        if row["expiry_bucket"] == name:
            return row["value_share"]
    raise KeyError(name)


def write_cv(kpis: dict) -> None:
    first, second, third = (row["supplier_name"] for row in kpis["top3"])
    text = f"""# CV bullets

Portfolio bullets for Tyrese Mccando, in the usual shape: what was analysed, the tool, and the measured result. The counts are the counts in this extract.

- Analysed {comma(kpis['receipt_lines_n'])} goods-in receipt lines from {comma(kpis['suppliers_n'])} suppliers and {comma(kpis['skus_n'])} SKUs at a simulated pharmaceutical distribution centre, and measured receipt accuracy of {pct(kpis['receipt_accuracy'])} in PostgreSQL using CTEs, a rolling four-week variance rate, LAG and RANK.
- Priced annual inbound leakage at {gbp(kpis['annual_leakage'])}, the absolute quantity gap at unit cost, and showed that {first}, {second} and {third} accounted for {pct(kpis['top3_share'])} of it.
- Built a four-page goods-in pack (operations trend, supplier scorecard, discrepancy Pareto, short-dated stock) that identified {gbp(kpis['short_dated_value'])} of on-hand value, {pct(kpis['short_dated_share'])}, expiring within 90 days.
"""
    (ROOT / "cv-bullets.md").write_text(text)


def write_readme(kpis: dict) -> None:
    text = f"""# Riverside DC goods-in accuracy

What goods-in gaps cost a simulated pharmaceutical distribution centre, where they start, and which suppliers and shifts to act on first.

![Overview](./docs/preview.png)

![Suppliers](./docs/suppliers.png)

![Discrepancies](./docs/discrepancies.png)

![Expiry](./docs/expiry.png)

## Live

- [Open the dashboard](https://tyresemccando.github.io/riverside-goods-in-accuracy/)

**Business question.** What is inbound non-conformance costing a simulated pharmaceutical distribution centre, where does it originate, and which suppliers and shifts should we act on first?

**Answer, from the reconciled measures.** Receipt accuracy is {pct(kpis['receipt_accuracy'], 2)} on {comma(kpis['receipt_lines_n'])} lines. Annual leakage is **{gbp(kpis['annual_leakage'])}**, which is {pct(kpis['variance_rate'], 2)} of {gbp(kpis['ordered_value'])} receipted. {kpis['top3'][0]['supplier_name']}, {kpis['top3'][1]['supplier_name']} and {kpis['top3'][2]['supplier_name']} account for **{pct(kpis['top3_share'])}** of that variance value ({gbp(kpis['top3_value'])}). Night handles {pct(kpis['night']['line_share'])} of lines and {pct(kpis['night']['value_share'])} of the value. {pct(kpis['short_dated_share'], 2)} of on-hand stock value, {gbp(kpis['short_dated_value'])}, expires within 90 days.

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

As-of date, period and the 90-day horizon live in `report_parameters` (one row): {kpis['as_of'].isoformat()}, period {kpis['period_start'].isoformat()} to {kpis['period_end'].isoformat()}.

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

Open `power-bi/Riverside.pbip` in Power BI Desktop on Windows. In Power Query, set the `DataFolder` parameter to the folder that contains these CSVs (the default is `C:\\inbound-accuracy\\data\\`), then refresh. The cards should show 15,000 receipt lines, accuracy 93.59%, leakage £241,733.22, and short-dated exposure 10.02%. File, Save as, writes the `.pbix`.

## Verification

`analysis/run_measures.py` fails if any weekly accuracy, weekly variance value, reason total, supplier rank, expiry bucket or the short-dated share disagrees between Python and PostgreSQL. After a clean run, `outputs/sql_verification.json` has `"status": "pass"`.

Headline figures from this run:

- Receipt lines: {comma(kpis['receipt_lines_n'])}
- Receipt accuracy: {pct(kpis['receipt_accuracy'], 2)}
- Annual leakage: {gbp(kpis['annual_leakage'])}
- Top 3 share of variance value: {pct(kpis['top3_share'])} ({gbp(kpis['top3_value'])})
- Short-dated share of stock value: {pct(kpis['short_dated_share'], 2)} ({gbp(kpis['short_dated_value'])})
"""
    (ROOT / "README.md").write_text(text)


def write_dax(kpis: dict) -> None:
    text = f"""// Riverside DC inbound accuracy — DAX measures
// Paste into a Power BI model loaded from the CSVs in data/.
// These measures have not been executed. Power BI Desktop was not available,
// so the project ships this file and dashboard/dashboard.html instead of a .pbix.
//
// Reconciled totals from PostgreSQL (seed 42, as-of {kpis['as_of'].isoformat()}):
//   Receipt lines              {comma(kpis['receipt_lines_n'])}
//   Receipt accuracy           {kpis['receipt_accuracy']}
//   Annual leakage             {gbp(kpis['annual_leakage'])}
//   Top 3 share of variance    {kpis['top3_share']}
//   Short-dated share          {kpis['short_dated_share']}
//
// Model
//   ReportParameters          one row: as_of_date, period_start, period_end, short_dated_days
//   Suppliers[supplier_id]    1 — * PurchaseOrders[supplier_id]
//   Skus[sku_id]              1 — * PurchaseOrders[sku_id]
//   PurchaseOrders[po_line_id] 1 — * Receipts[po_line_id]
//   Skus[sku_id]              1 — * StockMovements[sku_id]
//   Suppliers[supplier_id]    1 — * StockMovements[supplier_id]
//   Dates[Date]               1 — * Receipts[received_date]     (active)
//   Dates[Date]               1 — * PurchaseOrders[order_date]  (inactive)
//   Dates[Date]               1 — * PurchaseOrders[expected_date] (inactive)
//   Dates[Date]               1 — * StockMovements[movement_date] (inactive)
// Mark Dates as a date table. Build it with CALENDAR from 2025-11-01 to 2027-03-31
// so the 90-day horizon past 29 November 2026 is inside the table.

Receipt Lines =
COUNTROWS ( Receipts )

Conforming Lines =
COUNTROWS (
    FILTER (
        Receipts,
        Receipts[qty_received] = RELATED ( PurchaseOrders[qty_ordered] )
            && ISBLANK ( Receipts[variance_reason] )
    )
)

Receipt Accuracy =
DIVIDE ( [Conforming Lines], [Receipt Lines] )

Ordered Value =
SUMX (
    Receipts,
    RELATED ( PurchaseOrders[qty_ordered] ) * Receipts[unit_cost_gbp]
)

Variance Value =
SUMX (
    Receipts,
    ABS ( RELATED ( PurchaseOrders[qty_ordered] ) - Receipts[qty_received] )
        * Receipts[unit_cost_gbp]
)

Variance Rate =
DIVIDE ( [Variance Value], [Ordered Value] )

// Value at risk on the supplier scorecard is the variance value in supplier context.
Value at Risk = [Variance Value]

// Four ISO weeks ending on the last visible date. Requires the active
// relationship Receipts[received_date] → Dates[Date].
Rolling 4 Week Variance Rate =
VAR WindowEnd = MAX ( Dates[Date] )
VAR WindowStart = WindowEnd - 27
RETURN
DIVIDE (
    CALCULATE (
        [Variance Value],
        DATESBETWEEN ( Dates[Date], WindowStart, WindowEnd )
    ),
    CALCULATE (
        [Ordered Value],
        DATESBETWEEN ( Dates[Date], WindowStart, WindowEnd )
    )
)

Variance Value WoW =
VAR CurrentValue = [Variance Value]
VAR PriorValue =
    CALCULATE (
        [Variance Value],
        DATEADD ( Dates[Date], -7, DAY )
    )
RETURN
CurrentValue - PriorValue

// RANKX skip matches PostgreSQL RANK: ties share a rank and the next rank is skipped.
Volume Rank =
RANKX (
    ALL ( Suppliers[supplier_id] ),
    [Receipt Lines],
    ,
    DESC,
    SKIP
)

Value Rank =
RANKX (
    ALL ( Suppliers[supplier_id] ),
    [Value at Risk],
    ,
    DESC,
    SKIP
)

Discrepancy Lines =
CALCULATE (
    COUNTROWS ( Receipts ),
    NOT ISBLANK ( Receipts[variance_reason] )
)

Reason Value Share =
DIVIDE (
    [Variance Value],
    CALCULATE (
        [Variance Value],
        ALL ( Receipts[variance_reason] ),
        NOT ISBLANK ( Receipts[variance_reason] )
    )
)

Never Arrived Lines =
VAR AsOf = MAX ( ReportParameters[as_of_date] )
VAR ReceivedIds = VALUES ( Receipts[po_line_id] )
RETURN
COUNTROWS (
    FILTER (
        PurchaseOrders,
        PurchaseOrders[expected_date] <= AsOf
            && NOT ( PurchaseOrders[po_line_id] IN ReceivedIds )
    )
)

Never Arrived Value =
VAR AsOf = MAX ( ReportParameters[as_of_date] )
VAR ReceivedIds = VALUES ( Receipts[po_line_id] )
RETURN
SUMX (
    FILTER (
        PurchaseOrders,
        PurchaseOrders[expected_date] <= AsOf
            && NOT ( PurchaseOrders[po_line_id] IN ReceivedIds )
    ),
    PurchaseOrders[qty_ordered] * PurchaseOrders[unit_cost_gbp]
)

On Hand Value =
SUMX (
    SUMMARIZE (
        StockMovements,
        StockMovements[sku_id],
        StockMovements[batch_number],
        StockMovements[expiry_date]
    ),
    VAR Qty = CALCULATE ( SUM ( StockMovements[qty] ) )
    VAR Cost = CALCULATE ( MAX ( StockMovements[unit_cost_gbp] ) )
    RETURN IF ( Qty > 0, Qty * Cost, 0 )
)

Short Dated Value =
SUMX (
    SUMMARIZE (
        StockMovements,
        StockMovements[sku_id],
        StockMovements[batch_number],
        StockMovements[expiry_date]
    ),
    VAR Qty = CALCULATE ( SUM ( StockMovements[qty] ) )
    VAR Cost = CALCULATE ( MAX ( StockMovements[unit_cost_gbp] ) )
    VAR Expiry = MAX ( StockMovements[expiry_date] )
    VAR Horizon = MAX ( ReportParameters[as_of_date] ) + MAX ( ReportParameters[short_dated_days] )
    RETURN IF ( Qty > 0 && Expiry <= Horizon, Qty * Cost, 0 )
)

Short Dated Exposure =
DIVIDE ( [Short Dated Value], [On Hand Value] )

// Expiry bucket as a calculated column on a batch summary table, if you build one.
// CASE equivalent:
//   Expired        expiry <= as_of
//   1-30 days      expiry <= as_of + 30
//   31-90 days     expiry <= as_of + short_dated_days
//   91-180 days    expiry <= as_of + 180
//   181-365 days   expiry <= as_of + 365
//   Over 365 days  otherwise
Expiry Bucket =
VAR AsOf = MAX ( ReportParameters[as_of_date] )
VAR Expiry = StockMovements[expiry_date]
RETURN
SWITCH (
    TRUE (),
    Expiry <= AsOf, "Expired",
    Expiry <= AsOf + 30, "1-30 days",
    Expiry <= AsOf + MAX ( ReportParameters[short_dated_days] ), "31-90 days",
    Expiry <= AsOf + 180, "91-180 days",
    Expiry <= AsOf + 365, "181-365 days",
    "Over 365 days"
)
"""
    (ROOT / "dashboard" / "measures.dax").write_text(text)


def write_all(kpis: dict) -> None:
    write_memo(kpis)
    write_report(kpis)
    write_cv(kpis)
    write_readme(kpis)
    write_dax(kpis)
