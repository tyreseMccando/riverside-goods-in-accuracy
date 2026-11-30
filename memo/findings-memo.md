# Findings memo

**To:** Operations lead, Riverside DC
**From:** Tyrese Mccando
**Date:** 29 November 2026
**Subject:** Inbound non-conformance — cost, origin, and the first three actions
**Site:** Riverside pharmaceutical distribution centre, Helix Gate Logistics (simulated)
**Period:** 30 November 2025 to 29 November 2026

Riverside booked in 15,000 receipt lines from 40 suppliers and 6,000 SKUs. Receipt accuracy was 93.6%: 14,038 lines matched the purchase order with no discrepancy code. Annual leakage, the absolute quantity gap priced at unit cost, was £241,733.22 on £11,527,925.87 of receipted order value (2.1%). Wrong item is the expensive failure. It is 126 lines, 13.1% of discrepancy lines, and £94,996.81, which is 39.3% of the leakage, because a wrong item books in none of the ordered SKU. Shortage is the common failure (338 lines) and the second cost (£68,555.63).

350 purchase-order lines that were due, worth £194,791.49, never arrived. That pool is outside the leakage figure. 120 further lines were still open on 29 November 2026.

## 1. Open corrective action with Sable Peak Biologics, Calder Labs and Harrowfield Pharma

These three account for £112,986.76 of variance value, 46.7% of the annual leakage, from 3,017 lines (20.1% of receipts). Sable Peak Biologics is volume rank 1 and value rank 1: accuracy 87.5%, £54,033.62 at risk. Calder Labs is volume rank 3, accuracy 80.9%, £41,774.83 at risk, a variance rate of 7.2% against 2.1% for the site. Harrowfield Pharma is volume rank 8 and value rank 3: accuracy 87.6%, £17,178.31. The same three left £60,514.99 of orders undelivered.

Northwind Generics shows what a busy supplier looks like when the process holds: volume rank 2, accuracy 98.0%, £3,258.00 at risk. Brindle & Co. Wholesale shows the small-supplier trap: accuracy 68.6% on 51 lines and £6,207.60. Put an identity check on every line from the three named suppliers before putaway.

## 2. Put a second checker on the Night shift

Night handled 2,440 lines, 16.3% of receipts, and £87,880.90 of variance value, 36.4% of the annual leakage. Night accuracy was 83.4%. Early, on 7,557 lines, was 96.4%. On Night, wrong item was £31,228.81 and damage was £29,552.19. The latest 13 weeks, from the week of 31 Aug 2026, cost £77,713.42 at a 2.5% variance rate, against £53,610.55 and 2.1% in the previous 13. The week of 28 Sep 2026 was the worst of that run, at £9,478.68.

The second checker covers Night identity and damage.

## 3. Gate putaway at 90 days of remaining life, and clear the short-dated balance

£385,930.08 of on-hand stock, 10.0% of £3,851,959.15, expires within 90 days of 29 November 2026. £7,199.02 of that is already expired, so the write-off movements are keeping the expired pile small. The exposure is stock that will go short. Cold chain is 12.8% of stock value and 40.9% of the short-dated value. Sable Peak Biologics holds £119,906.50 of the short-dated balance. Across the year, 968 receipt lines arrived with 90 days of life or fewer, at £757,268.20 of order value.

Refuse putaway under 90 days of remaining life, starting with Sable Peak Biologics, Lowmere Cold Chain and Lumen Vial Systems. Work the £385,930.08 already inside the window by earliest expiry this month.

This extract is synthetic. The goods-in layer (variance reason, shift, expiry date and unit cost) is simulated. Variance value is the priced quantity gap, not a closed purchase-ledger entry. The figures match the PostgreSQL queries.
