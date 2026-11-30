# Inbound non-conformance at Riverside DC

Helix Gate Logistics, simulated pharmaceutical distribution centre. Prepared by Tyrese Mccando, 29 November 2026.

This note is four pages: operations, suppliers, discrepancies, expiry. The goods-in layer is simulated. Counts and money are the outputs of the PostgreSQL measures.

# Page 1 — Operations overview

**Question.** What is inbound non-conformance costing Riverside, where does it originate, and which suppliers and shifts should we act on first?

**Window.** 30 November 2025 to 29 November 2026. As-of date 29 November 2026. 15,000 receipt lines, 15,470 purchase-order lines, 40 suppliers, 6,000 SKUs, one site (`RIV-DC`).

**Definitions used below.**

- Receipt accuracy: receipt lines where quantity received equals quantity ordered and the discrepancy code is blank, divided by receipt lines.
- Annual leakage: sum of absolute quantity gap times unit cost on receipt lines. This is measure 2. It is the priced gap, not a closed ledger entry.
- A due purchase-order line with no receipt is never-arrived. It is outside the leakage total and is shown beside it.
- Short-dated stock: on-hand value with expiry on or before the as-of date plus 90 days. Expired stock is inside that share.

| Measure | Result |
| --- | --- |
| Receipt accuracy | 93.59% (14,038 of 15,000) |
| Annual leakage | £241,733.22 |
| Ordered value of receipts | £11,527,925.87 |
| Variance rate | 2.10% |
| Discrepancy lines | 962 |
| Never arrived | 350 lines, £194,791.49 |
| Open at the as-of date | 120 lines |
| On-hand value | £3,851,959.15 |
| Expiring within 90 days | £385,930.08 (10.02%) |

Accuracy of 93.6% on its own would look acceptable. The money is concentrated. 39.3% of the leakage is wrong item, from 13.1% of the discrepancy lines. The latest 13 weeks cost more than the 13 before them, and the rate moved as well as the volume: 4,117 lines and £77,713.42 (2.5%) against 3,322 lines and £53,610.55 (2.1%).

The rolling four-week variance rate, which is the measure in `queries/02_variance_value.sql`, was 2.0% in the week of 31 Aug 2026 and 2.4% in the week of 23 Nov 2026. It peaked at 2.9% in the week of 19 Oct 2026. The weakest accuracy in the run was 91.2% in the week of 21 Sep 2026. The single most expensive week was 28 Sep 2026, at £9,478.68.

| Week of | Lines | Accuracy | Variance value | Rolling 4-week rate |
| --- | --- | --- | --- | --- |
| 31 Aug 2026 | 272 | 93.38% | £4,735.62 | 2.02% |
| 7 Sep 2026 | 284 | 92.96% | £2,946.91 | 1.93% |
| 14 Sep 2026 | 304 | 91.78% | £4,555.14 | 1.81% |
| 21 Sep 2026 | 296 | 91.22% | £5,816.09 | 2.01% |
| 28 Sep 2026 | 320 | 91.88% | £9,478.68 | 2.46% |
| 5 Oct 2026 | 295 | 93.56% | £4,347.85 | 2.56% |
| 12 Oct 2026 | 317 | 94.95% | £6,449.31 | 2.79% |
| 19 Oct 2026 | 342 | 92.40% | £7,066.92 | 2.85% |
| 26 Oct 2026 | 315 | 91.43% | £7,284.51 | 2.62% |
| 2 Nov 2026 | 295 | 92.20% | £5,758.75 | 2.78% |
| 9 Nov 2026 | 347 | 92.22% | £5,985.65 | 2.65% |
| 16 Nov 2026 | 347 | 92.22% | £8,654.50 | 2.79% |
| 23 Nov 2026 | 383 | 93.21% | £4,633.49 | 2.41% |

Night is the shift to act on. It handled 16.3% of lines and 36.4% of variance value. Early ran at 96.44% accuracy.

| Shift | Lines | Share of lines | Accuracy | Variance value | Share of value |
| --- | --- | --- | --- | --- | --- |
| Early | 7,557 | 50.4% | 96.44% | £80,338.49 | 33.2% |
| Late | 5,003 | 33.4% | 94.24% | £73,513.83 | 30.4% |
| Night | 2,440 | 16.3% | 83.40% | £87,880.90 | 36.4% |

# Page 2 — Supplier scorecard

The SQL league table ranks suppliers by receipt lines (`RANK` in `queries/04_supplier_scorecard.sql`). Value at risk on that table is the same variance value, summed for the supplier. The table below is re-sorted by value at risk so the action list is on top. Volume rank stays on the row.

Sable Peak Biologics is volume rank 1 and value rank 1: 1,636 lines, accuracy 87.53%, £54,033.62, variance rate 4.23%. Calder Labs is volume rank 3 with the weakest accuracy of the three, 80.89%, and £41,774.83. Harrowfield Pharma would be easy to miss on a volume-only list: volume rank 8, value rank 3, £17,178.31.

Together they are £112,986.76, 46.7% of annual leakage, from 20.1% of receipt lines. They also account for £60,514.99 of the £194,791.49 undelivered.

Northwind Generics, volume rank 2, runs at 98.03% accuracy and £3,258.00. That is the control case: high volume, low value at risk. Brindle & Co. Wholesale runs at 68.63% on 51 lines and £6,207.60. The accuracy is poor and the money is small. The first calls are the three suppliers at the top of the value list.

| Value rank | Volume rank | Supplier | Lines | Accuracy | Value at risk | Rate | Undelivered |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | 1 | Sable Peak Biologics | 1,636 | 87.53% | £54,033.62 | 4.23% | £25,993.89 |
| 2 | 3 | Calder Labs | 738 | 80.89% | £41,774.83 | 7.22% | £15,418.06 |
| 3 | 8 | Harrowfield Pharma | 643 | 87.56% | £17,178.31 | 3.55% | £19,103.04 |
| 4 | 16 | Quayline Distribution | 551 | 87.30% | £15,396.72 | 3.65% | £19,416.86 |
| 5 | 9 | Otterwell Contract Manufacturing | 635 | 88.66% | £15,333.14 | 3.23% | £15,023.93 |
| 6 | 14 | Lowmere Cold Chain | 610 | 95.74% | £8,676.65 | 1.82% | £6,462.90 |
| 7 | 13 | Hart & Woolley | 624 | 96.31% | £8,200.80 | 1.74% | £5,970.41 |
| 8 | 5 | Lumen Vial Systems | 705 | 96.03% | £6,707.45 | 1.16% | £6,889.08 |

The full forty-row league, in volume order, is on page 2 of the HTML dashboard and in `outputs/supplier_scorecard.csv`.

# Page 3 — Discrepancy Pareto, with the receipt drill

962 lines have a discrepancy code. Ranked by variance value, wrong item and shortage reach a cumulative 67.7%. Paperwork error is 16.7% of discrepancy lines and 3.5% of the value: many of those lines match the ordered quantity, so the priced gap is small even though the code is real. Damage is £46,308.37. Overage is £23,536.51.

| Reason | Lines | Share of lines | Variance value | Share of value | Cumulative value |
| --- | --- | --- | --- | --- | --- |
| wrong item | 126 | 13.1% | £94,996.81 | 39.3% | 39.3% |
| shortage | 338 | 35.1% | £68,555.63 | 28.4% | 67.7% |
| damage | 225 | 23.4% | £46,308.37 | 19.2% | 86.8% |
| overage | 112 | 11.6% | £23,536.51 | 9.7% | 96.6% |
| paperwork error | 161 | 16.7% | £8,335.90 | 3.5% | 100.0% |

The eight largest lines are wrong-item rejections: received quantity of the ordered SKU is zero, so the whole order value sits in the gap. A second checker who only counts cases will spend their time on shortages. A checker who stops a wrong item before putaway takes out the larger sum. On the Night shift the same pattern holds: wrong item £31,228.81, damage £29,552.19.

| Receipt line | Date | Shift | Supplier | Reason | Ordered | Received | Variance value |
| --- | --- | --- | --- | --- | --- | --- | --- |
| RL010377 | 25 Oct 2026 | Night | Lowmere Cold Chain | wrong item | 695 | 0 | £2,015.50 |
| RL007236 | 14 Oct 2026 | Early | Calder Labs | wrong item | 352 | 0 | £1,943.04 |
| RL013578 | 26 Feb 2026 | Night | Sable Peak Biologics | wrong item | 66 | 0 | £1,935.12 |
| RL000485 | 1 Oct 2026 | Late | Calder Labs | wrong item | 573 | 0 | £1,879.44 |
| RL008844 | 19 Apr 2026 | Late | Kindling API Supply | wrong item | 609 | 0 | £1,808.73 |
| RL009700 | 23 May 2026 | Late | Sable Peak Biologics | wrong item | 27 | 0 | £1,737.99 |
| RL010194 | 19 Jan 2026 | Early | Sable Peak Biologics | wrong item | 98 | 0 | £1,708.14 |
| RL014841 | 2 Mar 2026 | Late | Calder Labs | wrong item | 245 | 0 | £1,690.50 |

Month-on-month movement by reason is in `queries/03_discrepancy_mix.sql` (the `LAG` columns). The annual Pareto above is the decision view.

# Page 4 — Stock and expiry risk

On-hand stock at 29 November 2026 is £3,851,959.15 across 9,367 batches with a positive balance. The balance is the signed sum of goods-in, pick and write-off movements. £385,930.08, 10.02%, expires within 90 days, including £7,199.02 already expired. Expired stock is 0.2% of on-hand value. The write-off movements have kept that bucket small. The operational exposure is the £378,731.06 that is still in date and inside 90 days.

| Bucket | Units | Stock value | Share of stock value |
| --- | --- | --- | --- |
| Expired | 1,085 | £7,199.02 | 0.2% |
| 1-30 days | 16,013 | £103,606.70 | 2.7% |
| 31-90 days | 49,766 | £275,124.36 | 7.1% |
| 91-180 days | 64,652 | £333,990.41 | 8.7% |
| 181-365 days | 252,712 | £1,063,233.29 | 27.6% |
| Over 365 days | 564,343 | £2,068,805.37 | 53.7% |

Cold chain is 12.8% of stock value and 40.9% of the short-dated value. The suppliers holding that balance:

| Supplier | Units | Short-dated value | Share of short-dated |
| --- | --- | --- | --- |
| Sable Peak Biologics | 15,148 | £119,906.50 | 31.1% |
| Lowmere Cold Chain | 7,084 | £40,246.14 | 10.4% |
| Lumen Vial Systems | 4,543 | £30,598.88 | 7.9% |
| Newlyn Cold Store | 2,117 | £21,940.48 | 5.7% |
| Moorland Injectables | 1,878 | £21,658.92 | 5.6% |

Goods-in tells the same story from the other end. 968 receipt lines arrived with 90 days of remaining life or fewer, £757,268.20 at order value. Much of that has since moved, which is why the on-hand figure is smaller. The suppliers who delivered it:

| Supplier | Lines arrived inside 90 days | Order value |
| --- | --- | --- |
| Sable Peak Biologics | 376 | £298,301.10 |
| Lowmere Cold Chain | 116 | £91,393.95 |
| Lumen Vial Systems | 61 | £51,727.23 |
| Newlyn Cold Store | 63 | £46,623.13 |
| Marlowe Steriles | 54 | £37,616.55 |

**Three actions, and only these three.**

1. Corrective action and an identity check with Sable Peak Biologics, Calder Labs and Harrowfield Pharma: £112,986.76, 46.7% of leakage.
2. A second checker on Night: £87,880.90, 36.4% of leakage, from 16.3% of lines.
3. A 90-day remaining-life gate at putaway, and a clear-down of the £385,930.08 already inside that window, starting with Sable Peak Biologics.

**Caveats.** The company, the suppliers and the catalogue are fictional. The goods-in layer is simulated. Each received purchase-order line has one receipt line, so a short delivery is one shortage rather than a chain of partials. Unit cost is the simulated order price, copied onto the receipt. Variance value prices the quantity gap; it does not net credits, redelivery or the cost of the checker. Undelivered orders are reported separately so they are not mixed into the leakage total.
