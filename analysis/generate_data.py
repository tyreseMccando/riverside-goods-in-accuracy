"""Build the synthetic Riverside DC extract.

Seed 42. Every commercial row and every goods-in field is generated here.
Nothing is read from a wholesaler extract.

Run via analysis/run_measures.py. Running this module directly rewrites data/.
"""

from __future__ import annotations

import csv
import math
import random
from collections import defaultdict
from dataclasses import dataclass
from datetime import date, timedelta
from decimal import Decimal, ROUND_HALF_UP

from common import (
    AS_OF,
    DATA,
    PERIOD_END,
    PERIOD_START,
    SHORT_DATED_DAYS,
    SITE_CODE,
    q2,
)

SEED = 42
RECEIPT_TARGET = 15_000
OPEN_PO_LINES = 120
PO_CHUNK = 8

SHIFT_WEIGHTS = (("Early", Decimal("0.50")), ("Late", Decimal("0.34")), ("Night", Decimal("0.16")))
SHIFT_MULT = {"Early": Decimal("0.62"), "Late": Decimal("1.05"), "Night": Decimal("2.55")}
NIGHT_AUTUMN_MULT = Decimal("1.40")
AUTUMN_START = date(2026, 9, 1)
ERROR_CAP = Decimal("0.62")
PAPERWORK_EXACT_P = Decimal("0.38")

FEFO_SHARE = Decimal("0.40")
SELL_THROUGH = {"fast": Decimal("0.84"), "mid": Decimal("0.58"), "slow": Decimal("0.32")}
WRITE_OFF_RATE = Decimal("0.90")
HOLDBACK_DAYS = 21
HOLDBACK_PICKABLE = Decimal("0.12")
VEL_WEIGHT = {"fast": 16.0, "mid": 3.2, "slow": 0.45}
N_FAST, N_MID, N_SLOW = 700, 1800, 3500

MONTH_WEIGHT = {
    1: 1.15, 2: 1.10, 3: 1.00, 4: 0.95, 5: 0.90, 6: 0.88,
    7: 0.88, 8: 0.92, 9: 1.00, 10: 1.05, 11: 1.12, 12: 1.18,
}

REASON_WEIGHTS = {
    "Early": [("shortage", 50), ("overage", 18), ("damage", 12), ("wrong item", 12), ("paperwork error", 8)],
    "Late": [("shortage", 40), ("overage", 16), ("damage", 18), ("wrong item", 14), ("paperwork error", 12)],
    "Night": [("shortage", 22), ("overage", 8), ("damage", 34), ("wrong item", 12), ("paperwork error", 24)],
}
NIGHT_AUTUMN_REASONS = [
    ("shortage", 16), ("overage", 6), ("damage", 44), ("wrong item", 10), ("paperwork error", 24),
]

AREAS = [
    ("Cardiovascular", "pril", ["tablets", "capsules"], False),
    ("Central nervous system", "zolam", ["tablets", "capsules", "oral solution"], False),
    ("Anti-infective", "cillin", ["capsules", "tablets", "oral solution", "vials"], False),
    ("Respiratory", "terol", ["inhaler", "tablets", "oral solution"], False),
    ("Endocrine", "formin", ["tablets", "vials", "pre-filled syringe"], False),
    ("Gastrointestinal", "prazole", ["capsules", "tablets", "sachets"], False),
    ("Analgesia", "caine", ["tablets", "capsules", "cream"], False),
    ("Dermatology", "sone", ["cream", "ointment"], False),
    ("Biologics", "mab", ["vials", "pre-filled syringe"], True),
    ("Ophthalmology", "olol", ["eye drops"], False),
]
STRENGTHS = [
    "2.5 mg", "5 mg", "10 mg", "20 mg", "25 mg", "40 mg",
    "50 mg", "75 mg", "100 mg", "150 mg", "250 mg", "500 mg",
]


@dataclass
class SupplierSpec:
    name: str
    country: str
    supplier_type: str
    cold: bool
    volume_weight: float
    base_error: float
    miss_rate: float
    short_date_rate: float
    lead_time_days: int
    autumn_multiplier: float = 1.0


# Volume, error and short-date knobs are generator inputs. They are not
# columns on the extract. Measured performance is computed from the rows.
SUPPLIER_SPECS = [
    SupplierSpec("Northwind Generics", "United Kingdom", "Generic manufacturer", False, 5.4, 0.022, 0.010, 0.04, 6),
    SupplierSpec("Fenn & Birch Healthcare", "Ireland", "Wholesaler", False, 5.0, 0.020, 0.012, 0.03, 5),
    SupplierSpec("Greystone Hospital Supply", "United Kingdom", "Hospital supply", False, 4.8, 0.024, 0.014, 0.05, 4),
    SupplierSpec("Yarrow Medical", "Germany", "Generic manufacturer", False, 4.6, 0.021, 0.011, 0.03, 8),
    SupplierSpec("Kite & Lantern Wholesale", "United Kingdom", "Wholesaler", False, 5.2, 0.026, 0.013, 0.04, 5),
    SupplierSpec("Elmsworth Generics", "Netherlands", "Generic manufacturer", False, 4.4, 0.019, 0.010, 0.03, 7),
    SupplierSpec("Beacon Hill Medical", "United Kingdom", "Wholesaler", False, 5.1, 0.023, 0.012, 0.04, 4),
    SupplierSpec("Hart & Woolley", "France", "Wholesaler", False, 4.2, 0.028, 0.015, 0.05, 9),
    SupplierSpec("Calder Labs", "United Kingdom", "Contract manufacturer", False, 4.6, 0.130, 0.040, 0.16, 7, 1.55),
    SupplierSpec("Harrowfield Pharma", "India", "Generic manufacturer", False, 4.4, 0.118, 0.050, 0.10, 14, 1.20),
    SupplierSpec("Sable Peak Biologics", "Switzerland", "Biologics", True, 3.9, 0.112, 0.030, 0.62, 6),
    SupplierSpec("Otterwell Contract Manufacturing", "United Kingdom", "Contract manufacturer", False, 4.2, 0.105, 0.038, 0.08, 8),
    SupplierSpec("Quayline Distribution", "Netherlands", "Wholesaler", False, 3.7, 0.098, 0.055, 0.07, 10),
    SupplierSpec("Marlowe Steriles", "United Kingdom", "Sterile manufacturer", True, 1.8, 0.030, 0.016, 0.28, 6),
    SupplierSpec("Redwillow Packaging", "United Kingdom", "Packaging", False, 1.2, 0.045, 0.020, 0.02, 5),
    SupplierSpec("Kindling API Supply", "India", "API supplier", False, 1.5, 0.040, 0.030, 0.06, 16),
    SupplierSpec("Lowmere Cold Chain", "United Kingdom", "Cold-chain logistics", True, 1.7, 0.034, 0.018, 0.48, 4),
    SupplierSpec("Ashbourne Parallel Trade", "Ireland", "Parallel trade", False, 1.4, 0.055, 0.028, 0.34, 9),
    SupplierSpec("Tideswell Nutrition", "United Kingdom", "Nutrition", False, 1.3, 0.028, 0.015, 0.08, 6),
    SupplierSpec("Pembroke Specials", "United Kingdom", "Specials manufacturer", False, 1.1, 0.048, 0.022, 0.09, 11),
    SupplierSpec("Lumen Vial Systems", "Germany", "Sterile manufacturer", True, 1.6, 0.032, 0.014, 0.22, 8),
    SupplierSpec("Coppergate Formulations", "United Kingdom", "Generic manufacturer", False, 1.9, 0.027, 0.012, 0.04, 6),
    SupplierSpec("Blackthorn Generics", "Spain", "Generic manufacturer", False, 1.5, 0.036, 0.018, 0.05, 9),
    SupplierSpec("Severnside Logistics", "United Kingdom", "Wholesaler", False, 1.8, 0.030, 0.016, 0.04, 5),
    SupplierSpec("Orchid Glass", "France", "Primary packaging", False, 1.0, 0.042, 0.020, 0.02, 12),
    SupplierSpec("Dunwich Remedies", "United Kingdom", "Generic manufacturer", False, 0.70, 0.024, 0.012, 0.04, 7),
    SupplierSpec("Moorland Injectables", "United Kingdom", "Sterile manufacturer", True, 0.80, 0.030, 0.015, 0.36, 6),
    SupplierSpec("Plover Bay Pharma", "Ireland", "Wholesaler", False, 0.65, 0.022, 0.012, 0.03, 5),
    SupplierSpec("Wrenfield Dermatology", "France", "Dermatology", False, 0.60, 0.026, 0.014, 0.05, 8),
    SupplierSpec("Saltmarsh APIs", "India", "API supplier", False, 0.55, 0.034, 0.025, 0.06, 18),
    SupplierSpec("Thistle & Thorn", "United Kingdom", "Herbal", False, 0.50, 0.028, 0.016, 0.07, 7),
    SupplierSpec("Amberford Nutrition", "United Kingdom", "Nutrition", False, 0.70, 0.020, 0.010, 0.05, 6),
    SupplierSpec("Rooksbridge Healthcare", "United Kingdom", "Wholesaler", False, 0.75, 0.025, 0.013, 0.04, 5),
    SupplierSpec("Newlyn Cold Store", "United Kingdom", "Cold-chain logistics", True, 0.80, 0.032, 0.018, 0.52, 4),
    SupplierSpec("Fairisle Dispensing", "United Kingdom", "Specials manufacturer", False, 0.55, 0.030, 0.016, 0.06, 9),
    SupplierSpec("Goldfinch Laboratories", "United Kingdom", "Contract manufacturer", False, 0.50, 0.200, 0.080, 0.12, 8),
    SupplierSpec("Westmere Surgical Supply", "Germany", "Hospital supply", False, 0.45, 0.180, 0.070, 0.08, 10),
    SupplierSpec("Coracle Pharma", "India", "Generic manufacturer", False, 0.48, 0.220, 0.090, 0.15, 15),
    SupplierSpec("Ivybridge Medical", "United Kingdom", "Wholesaler", False, 0.42, 0.170, 0.060, 0.10, 6),
    SupplierSpec("Brindle & Co. Wholesale", "United Kingdom", "Wholesaler", False, 0.50, 0.190, 0.070, 0.09, 7),
]


def _stems(limit: int = 400) -> list[str]:
    stems = []
    for a in "bcdfghjklmnprstv":
        for b in "aeiou":
            for c in "bcdfghjklmnprstv":
                stems.append(f"{a}{b}{c}a")
                if len(stems) >= limit:
                    return stems
    return stems


def _weighted(rng: random.Random, items, weights):
    total = sum(weights)
    pick = rng.random() * total
    upto = 0.0
    for item, weight in zip(items, weights):
        upto += weight
        if upto >= pick:
            return item
    return items[-1]


def _day_weights(start: date, end: date) -> tuple[list[date], list[float]]:
    days = []
    weights = []
    day = start
    while day <= end:
        days.append(day)
        weights.append(MONTH_WEIGHT[day.month])
        day += timedelta(days=1)
    return days, weights


def _pick_day(rng: random.Random, start: date, end: date, cache: dict) -> date:
    key = (start, end)
    if key not in cache:
        cache[key] = _day_weights(start, end)
    days, weights = cache[key]
    if not days:
        raise RuntimeError(f"no days between {start} and {end}")
    return _weighted(rng, days, weights)


def _is_cold(area: str, form: str, cold_all: bool) -> bool:
    if cold_all:
        return True
    return area == "Endocrine" and form in ("vials", "pre-filled syringe")


def _shelf_life(rng: random.Random, cold: bool, form: str) -> int:
    if cold:
        return rng.randint(420, 700)
    if form == "eye drops":
        return rng.randint(480, 760)
    return rng.randint(680, 1100)


def _list_pence(rng: random.Random, cold: bool) -> int:
    if cold:
        pence = int(round(math.exp(rng.gauss(3.55, 0.48)) * 100))
        return min(max(pence, 1200), 45000)
    pence = int(round(math.exp(rng.gauss(1.55, 0.72)) * 100))
    return min(max(pence, 40), 8000)


def _shift(rng: random.Random) -> str:
    pick = Decimal(str(rng.random()))
    upto = Decimal("0")
    for name, weight in SHIFT_WEIGHTS:
        upto += weight
        if pick <= upto:
            return name
    return "Night"


def _reason(rng: random.Random, shift: str, received: date) -> str:
    weights = NIGHT_AUTUMN_REASONS if shift == "Night" and received >= AUTUMN_START else REASON_WEIGHTS[shift]
    return _weighted(rng, [name for name, _ in weights], [weight for _, weight in weights])


def _apply_qty(rng: random.Random, reason: str, qty: int) -> int:
    if reason == "shortage":
        if qty == 1:
            return 0
        received = int(round(qty * rng.uniform(0.55, 0.90)))
        return max(0, min(received, qty - 1))
    if reason == "overage":
        extra = max(1, int(round(qty * rng.uniform(0.10, 0.40))))
        return qty + extra
    if reason == "damage":
        if qty == 1:
            return 0
        keep = int(round(qty * rng.uniform(0.55, 0.88)))
        return max(0, min(keep, qty - 1))
    if reason == "wrong item":
        return 0
    if rng.random() < float(PAPERWORK_EXACT_P):
        return qty
    if rng.random() < 0.5:
        if qty == 1:
            return 0
        received = int(round(qty * rng.uniform(0.80, 0.95)))
        return max(0, min(received, qty - 1))
    extra = max(1, int(round(qty * rng.uniform(0.05, 0.20))))
    return qty + extra


def _expiry(rng: random.Random, supplier: SupplierSpec, received: date, shelf_life: int) -> date:
    if rng.random() < supplier.short_date_rate:
        remaining = rng.randint(45, 170)
    else:
        remaining = int(shelf_life * rng.uniform(0.42, 0.90))
        remaining = max(remaining, 150)
    return received + timedelta(days=remaining)


def _line_qty(rng: random.Random, unit_pence: int, velocity: str) -> int:
    target = rng.randint(22000, 98000)
    if velocity == "fast":
        target = int(target * rng.uniform(1.45, 2.30))
    elif velocity == "slow":
        target = int(target * rng.uniform(0.55, 0.90))
    qty = int((Decimal(target) / Decimal(unit_pence)).quantize(Decimal("1"), rounding=ROUND_HALF_UP))
    return max(1, min(2400, qty))


def _write_csv(path, rows: list[dict], fields: list[str]) -> None:
    with path.open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields, lineterminator="\n")
        writer.writeheader()
        for row in rows:
            out = {}
            for field in fields:
                value = row[field]
                if value is None:
                    out[field] = ""
                elif isinstance(value, date):
                    out[field] = value.isoformat()
                elif isinstance(value, Decimal):
                    out[field] = f"{q2(value):.2f}"
                elif isinstance(value, bool):
                    out[field] = "true" if value else "false"
                else:
                    out[field] = value
            writer.writerow(out)


def _consume(batches: list[dict], qty: int, newest_first: bool, month_end: date) -> list[tuple[dict, int]]:
    if qty <= 0:
        return []
    ordered = sorted(
        (batch for batch in batches if batch["qty"] > 0),
        key=lambda batch: (batch["expiry"], batch["batch"]),
        reverse=newest_first,
    )
    taken = []
    left = qty
    hold_cut = month_end - timedelta(days=HOLDBACK_DAYS)
    for batch in ordered:
        if left <= 0:
            break
        if batch["received"] <= hold_cut:
            cap = batch["original"]
        else:
            cap = int((Decimal(batch["original"]) * HOLDBACK_PICKABLE).quantize(Decimal("1"), rounding=ROUND_HALF_UP))
        room = min(batch["qty"], max(0, cap - batch["picked"]))
        if room <= 0:
            continue
        take = min(room, left)
        batch["qty"] -= take
        batch["picked"] += take
        left -= take
        taken.append((batch, take))
    return taken


def _build_stock(receipts: list[dict], skus: dict[str, dict]) -> list[dict]:
    pending = []
    for receipt in receipts:
        usable = min(receipt["qty_received"], receipt["qty_ordered"])
        if usable <= 0:
            continue
        pending.append({
            "sku_id": receipt["sku_id"],
            "batch": receipt["batch_number"],
            "expiry": receipt["expiry_date"],
            "usable": usable,
            "cost": receipt["unit_cost_gbp"],
            "supplier_id": receipt["supplier_id"],
            "received": receipt["received_date"],
            "reference": receipt["receipt_line_id"],
        })

    usable_by_sku = defaultdict(int)
    first_month = {}
    for row in pending:
        usable_by_sku[row["sku_id"]] += row["usable"]
        key = (row["received"].year, row["received"].month)
        if row["sku_id"] not in first_month or key < first_month[row["sku_id"]]:
            first_month[row["sku_id"]] = key

    months = []
    year, month = 2025, 11
    while (year, month) <= (2026, 11):
        start = date(year, month, 1)
        if month == 12:
            nxt = date(year + 1, 1, 1)
            year, month = year + 1, 1
        else:
            nxt = date(year, month + 1, 1)
            month += 1
        end = min(AS_OF, nxt - timedelta(days=1))
        if end >= PERIOD_START:
            months.append((start, end))

    monthly_demand = defaultdict(dict)
    for sku_id, usable in usable_by_sku.items():
        target = int((Decimal(usable) * SELL_THROUGH[skus[sku_id]["velocity"]]).quantize(Decimal("1"), rounding=ROUND_HALF_UP))
        active = [pair for pair in months if (pair[1].year, pair[1].month) >= first_month[sku_id]]
        if target <= 0 or not active:
            continue
        base, rem = divmod(target, len(active))
        for index, pair in enumerate(active):
            monthly_demand[pair[1]][sku_id] = base + (1 if index < rem else 0)

    pending_by_month = defaultdict(list)
    for row in pending:
        pending_by_month[(row["received"].year, row["received"].month)].append(row)

    on_hand = defaultdict(list)
    movements = []
    seq = 1

    def add(day, sku_id, batch, expiry, movement_type, qty, cost, supplier_id, reference):
        nonlocal seq
        movements.append({
            "movement_id": f"MV{seq:07d}",
            "movement_date": day,
            "sku_id": sku_id,
            "batch_number": batch,
            "expiry_date": expiry,
            "movement_type": movement_type,
            "qty": qty,
            "unit_cost_gbp": cost,
            "location_code": "BULK",
            "supplier_id": supplier_id,
            "reference_id": reference,
        })
        seq += 1

    for _start, month_end in months:
        for row in pending_by_month[(month_end.year, month_end.month)]:
            batch = {
                "sku_id": row["sku_id"],
                "batch": row["batch"],
                "expiry": row["expiry"],
                "qty": row["usable"],
                "original": row["usable"],
                "picked": 0,
                "cost": row["cost"],
                "supplier_id": row["supplier_id"],
                "received": row["received"],
                "reference": row["reference"],
            }
            on_hand[row["sku_id"]].append(batch)
            add(row["received"], row["sku_id"], row["batch"], row["expiry"], "GOODS_IN", row["usable"], row["cost"], row["supplier_id"], row["reference"])

        for sku_id, demand in monthly_demand[month_end].items():
            fefo_qty = int((Decimal(demand) * FEFO_SHARE).quantize(Decimal("1"), rounding=ROUND_HALF_UP))
            fefo_qty = min(demand, max(0, fefo_qty))
            for batch, take in _consume(on_hand[sku_id], fefo_qty, False, month_end):
                add(month_end, sku_id, batch["batch"], batch["expiry"], "PICK", -take, batch["cost"], batch["supplier_id"], batch["reference"])
            for batch, take in _consume(on_hand[sku_id], demand - fefo_qty, True, month_end):
                add(month_end, sku_id, batch["batch"], batch["expiry"], "PICK", -take, batch["cost"], batch["supplier_id"], batch["reference"])

        for batches in on_hand.values():
            for batch in batches:
                if batch["qty"] <= 0 or batch["expiry"] > month_end:
                    continue
                if batch["qty"] == 1:
                    write_off = 1
                else:
                    write_off = int((Decimal(batch["qty"]) * WRITE_OFF_RATE).quantize(Decimal("1"), rounding=ROUND_HALF_UP))
                    write_off = min(batch["qty"], max(0, write_off))
                if write_off <= 0:
                    continue
                batch["qty"] -= write_off
                add(month_end, batch["sku_id"], batch["batch"], batch["expiry"], "WRITE_OFF", -write_off, batch["cost"], batch["supplier_id"], batch["reference"])

    balance = defaultdict(int)
    for movement in movements:
        balance[(movement["sku_id"], movement["batch_number"])] += movement["qty"]
    if any(qty < 0 for qty in balance.values()):
        raise RuntimeError("stock movement balance went negative")
    for batches in on_hand.values():
        for batch in batches:
            if balance[(batch["sku_id"], batch["batch"])] != batch["qty"]:
                raise RuntimeError("movement ledger does not match batch qty")
    return movements


def build() -> dict:
    if len(SUPPLIER_SPECS) != 40:
        raise RuntimeError("expected 40 supplier specs")
    rng = random.Random(SEED)
    day_cache = {}

    suppliers = []
    for index, spec in enumerate(SUPPLIER_SPECS, start=1):
        suppliers.append({
            "supplier_id": f"S{index:02d}",
            "supplier_name": spec.name,
            "country": spec.country,
            "supplier_type": spec.supplier_type,
            "cold_chain_capable": spec.cold,
            "lead_time_days": spec.lead_time_days,
            "spec": spec,
        })
    by_id = {row["supplier_id"]: row for row in suppliers}

    stems = _stems(400)
    skus_list = []
    stem_i = 0
    for area, suffix, forms, cold_all in AREAS:
        made = 0
        while made < 600:
            if stem_i >= len(stems):
                raise RuntimeError("ran out of synthetic stems")
            stem = stems[stem_i]
            stem_i += 1
            for form in forms:
                for strength in STRENGTHS:
                    if made >= 600:
                        break
                    cold = _is_cold(area, form, cold_all)
                    skus_list.append({
                        "sku_id": "",
                        "sku_name": f"{stem.capitalize()}{suffix} {strength} {form}",
                        "therapeutic_area": area,
                        "dosage_form": form,
                        "storage_condition": "Cold chain" if cold else "Ambient",
                        "cold": cold,
                        "shelf_life_days": _shelf_life(rng, cold, form),
                        "list_pence": _list_pence(rng, cold),
                        "area": area,
                        "form": form,
                    })
                    made += 1
    if len(skus_list) != 6000:
        raise RuntimeError(f"expected 6000 SKUs, got {len(skus_list)}")
    if len({row['sku_name'] for row in skus_list}) != 6000:
        raise RuntimeError("SKU names are not unique")
    labels = (["fast"] * N_FAST) + (["mid"] * N_MID) + (["slow"] * N_SLOW)
    rng.shuffle(labels)
    for index, sku in enumerate(skus_list):
        sku["sku_id"] = f"SKU{index + 1:04d}"
        sku["velocity"] = labels[index]
        sku["list_unit_cost_gbp"] = q2(Decimal(sku["list_pence"]) / Decimal(100))
    skus = {row["sku_id"]: row for row in skus_list}

    def pool_for(sku):
        if sku["cold"]:
            pool = [row for row in suppliers if row["cold_chain_capable"]]
        else:
            pool = suppliers
        return pool

    catalog = defaultdict(list)
    for sku in skus_list:
        pool = pool_for(sku)
        primary = _weighted(rng, pool, [row["spec"].volume_weight for row in pool])
        others = [row for row in pool if row["supplier_id"] != primary["supplier_id"]] or [primary]
        secondary = _weighted(rng, others, [row["spec"].volume_weight for row in others])
        sku["primary_id"] = primary["supplier_id"]
        sku["secondary_id"] = secondary["supplier_id"]
        catalog[primary["supplier_id"]].append(sku)

    for supplier in suppliers:
        if not catalog[supplier["supplier_id"]]:
            raise RuntimeError(f"{supplier['supplier_name']} has an empty catalogue")

    po_lines = []
    receipts = []
    seq_po = 1
    seq_rc = 1

    def unit_cost(sku, supplier) -> Decimal:
        factor = Decimal(rng.randint(94, 106)) / Decimal(100)
        return q2(sku["list_unit_cost_gbp"] * factor)

    def add_po(supplier, sku, order_date, expected, qty, cost) -> dict:
        nonlocal seq_po
        row = {
            "po_line_id": f"PL{seq_po:06d}",
            "po_number": "",
            "supplier_id": supplier["supplier_id"],
            "sku_id": sku["sku_id"],
            "site_code": SITE_CODE,
            "order_date": order_date,
            "expected_date": expected,
            "qty_ordered": qty,
            "unit_cost_gbp": cost,
        }
        seq_po += 1
        po_lines.append(row)
        return row

    def add_receipt(po, received, shift, qty_received, reason, expiry) -> None:
        nonlocal seq_rc
        receipts.append({
            "receipt_line_id": f"RL{seq_rc:06d}",
            "receipt_number": "",
            "po_line_id": po["po_line_id"],
            "received_date": received,
            "shift": shift,
            "qty_received": qty_received,
            "variance_reason": reason,
            "expiry_date": expiry,
            "batch_number": f"B-{po['po_line_id']}",
            "unit_cost_gbp": po["unit_cost_gbp"],
            "qty_ordered": po["qty_ordered"],
            "supplier_id": po["supplier_id"],
            "sku_id": po["sku_id"],
        })
        seq_rc += 1

    def book_receipt(supplier, sku) -> None:
        latest_order = AS_OF - timedelta(days=supplier["spec"].lead_time_days)
        order_date = _pick_day(rng, PERIOD_START, latest_order, day_cache)
        expected = order_date + timedelta(days=supplier["spec"].lead_time_days)
        received = expected + timedelta(days=rng.randint(-1, 3))
        if received < order_date:
            received = order_date
        if received > AS_OF:
            received = AS_OF
        cost = unit_cost(sku, supplier)
        qty = _line_qty(rng, int(cost * 100), sku["velocity"])
        po = add_po(supplier, sku, order_date, expected, qty, cost)
        shift = _shift(rng)
        mult = SHIFT_MULT[shift]
        if received >= AUTUMN_START and shift == "Night":
            mult *= NIGHT_AUTUMN_MULT
        if received >= AUTUMN_START:
            mult *= Decimal(str(supplier["spec"].autumn_multiplier))
        probability = min(ERROR_CAP, Decimal(str(supplier["spec"].base_error)) * mult)
        if Decimal(str(rng.random())) < probability:
            reason = _reason(rng, shift, received)
            qty_received = _apply_qty(rng, reason, qty)
        else:
            reason = None
            qty_received = qty
        expiry = _expiry(rng, supplier["spec"], received, sku["shelf_life_days"])
        add_receipt(po, received, shift, qty_received, reason, expiry)

    for sku in skus_list:
        book_receipt(by_id[sku["primary_id"]], sku)

    sku_weights = [VEL_WEIGHT[sku["velocity"]] for sku in skus_list]
    while len(receipts) < RECEIPT_TARGET:
        sku = _weighted(rng, skus_list, sku_weights)
        supplier_id = sku["primary_id"] if rng.random() < 0.85 else sku["secondary_id"]
        book_receipt(by_id[supplier_id], sku)

    receipts_by_supplier = defaultdict(int)
    for receipt in receipts:
        receipts_by_supplier[receipt["supplier_id"]] += 1

    for supplier in suppliers:
        spec = supplier["spec"]
        n_receipts = receipts_by_supplier[supplier["supplier_id"]]
        misses = int(round(n_receipts * spec.miss_rate / (1 - spec.miss_rate)))
        owned = catalog[supplier["supplier_id"]]
        for _ in range(misses):
            sku = owned[rng.randrange(len(owned))]
            latest_order = AS_OF - timedelta(days=spec.lead_time_days + 1)
            order_date = _pick_day(rng, PERIOD_START, latest_order, day_cache)
            expected = order_date + timedelta(days=spec.lead_time_days)
            if expected > AS_OF:
                expected = AS_OF
            cost = unit_cost(sku, supplier)
            qty = _line_qty(rng, int(cost * 100), sku["velocity"])
            add_po(supplier, sku, order_date, expected, qty, cost)

    for _ in range(OPEN_PO_LINES):
        supplier = _weighted(rng, suppliers, [row["spec"].volume_weight for row in suppliers])
        owned = catalog[supplier["supplier_id"]]
        sku = owned[rng.randrange(len(owned))]
        order_date = AS_OF - timedelta(days=rng.randint(0, 10))
        expected = AS_OF + timedelta(days=rng.randint(2, 12))
        cost = unit_cost(sku, supplier)
        qty = _line_qty(rng, int(cost * 100), sku["velocity"])
        add_po(supplier, sku, order_date, expected, qty, cost)

    po_lines.sort(key=lambda row: (row["supplier_id"], row["order_date"], row["po_line_id"]))
    po_seq = 1
    index = 0
    while index < len(po_lines):
        supplier_id = po_lines[index]["supplier_id"]
        order_date = po_lines[index]["order_date"]
        group_end = index
        while (
            group_end < len(po_lines)
            and po_lines[group_end]["supplier_id"] == supplier_id
            and po_lines[group_end]["order_date"] == order_date
        ):
            group_end += 1
        cursor = index
        while cursor < group_end:
            remaining = group_end - cursor
            size = remaining if remaining <= PO_CHUNK else PO_CHUNK
            po_number = f"PO{po_seq:06d}"
            po_seq += 1
            for row in po_lines[cursor:cursor + size]:
                row["po_number"] = po_number
            cursor += size
        index = group_end

    receipt_groups = defaultdict(list)
    for receipt in receipts:
        receipt_groups[(receipt["supplier_id"], receipt["received_date"], receipt["shift"])].append(receipt)
    for seq, key in enumerate(sorted(receipt_groups, key=lambda item: (item[1], item[0], item[2])), start=1):
        number = f"GR{seq:06d}"
        for receipt in receipt_groups[key]:
            receipt["receipt_number"] = number

    movements = _build_stock(receipts, skus)
    _assert_extract(suppliers, skus_list, po_lines, receipts, movements)

    DATA.mkdir(parents=True, exist_ok=True)
    _write_csv(
        DATA / "suppliers.csv",
        suppliers,
        ["supplier_id", "supplier_name", "country", "supplier_type", "cold_chain_capable", "lead_time_days"],
    )
    _write_csv(
        DATA / "skus.csv",
        skus_list,
        ["sku_id", "sku_name", "therapeutic_area", "dosage_form", "storage_condition", "shelf_life_days", "list_unit_cost_gbp"],
    )
    _write_csv(
        DATA / "purchase_orders.csv",
        sorted(po_lines, key=lambda row: row["po_line_id"]),
        ["po_line_id", "po_number", "supplier_id", "sku_id", "site_code", "order_date", "expected_date", "qty_ordered", "unit_cost_gbp"],
    )
    _write_csv(
        DATA / "receipts.csv",
        sorted(receipts, key=lambda row: row["receipt_line_id"]),
        ["receipt_line_id", "receipt_number", "po_line_id", "received_date", "shift", "qty_received", "variance_reason", "expiry_date", "batch_number", "unit_cost_gbp"],
    )
    _write_csv(
        DATA / "stock_movements.csv",
        movements,
        ["movement_id", "movement_date", "sku_id", "batch_number", "expiry_date", "movement_type", "qty", "unit_cost_gbp", "location_code", "supplier_id", "reference_id"],
    )
    _write_csv(
        DATA / "report_parameters.csv",
        [{
            "as_of_date": AS_OF,
            "period_start": PERIOD_START,
            "period_end": PERIOD_END,
            "short_dated_days": SHORT_DATED_DAYS,
            "site_code": SITE_CODE,
        }],
        ["as_of_date", "period_start", "period_end", "short_dated_days", "site_code"],
    )
    notes = _simulation_notes()
    (DATA / "SIMULATION_NOTES.md").write_text(notes)
    return {
        "suppliers": len(suppliers),
        "skus": len(skus_list),
        "po_lines": len(po_lines),
        "receipt_lines": len(receipts),
        "stock_movements": len(movements),
    }


def _assert_extract(suppliers, skus, po_lines, receipts, movements) -> None:
    if len(receipts) != RECEIPT_TARGET:
        raise RuntimeError(f"receipt lines {len(receipts)}")
    po_ids = {row["po_line_id"] for row in po_lines}
    receipt_pos = [row["po_line_id"] for row in receipts]
    if len(receipt_pos) != len(set(receipt_pos)):
        raise RuntimeError("a purchase-order line was receipted twice")
    if not set(receipt_pos) <= po_ids:
        raise RuntimeError("receipt without a purchase order")
    sku_ids = {row["sku_id"] for row in receipts}
    if sku_ids != {row["sku_id"] for row in skus}:
        raise RuntimeError("not every SKU has a receipt")
    supplier_ids = {row["supplier_id"] for row in receipts}
    if supplier_ids != {row["supplier_id"] for row in suppliers}:
        raise RuntimeError("not every supplier has a receipt")
    reasons = {row["variance_reason"] for row in receipts if row["variance_reason"]}
    if reasons != {"shortage", "overage", "damage", "wrong item", "paperwork error"}:
        raise RuntimeError(f"reason set {reasons}")
    shifts = {row["shift"] for row in receipts}
    if shifts != {"Early", "Late", "Night"}:
        raise RuntimeError(f"shift set {shifts}")
    for receipt in receipts:
        gap = receipt["qty_received"] != receipt["qty_ordered"]
        if receipt["variance_reason"] is None and gap:
            raise RuntimeError("quantity gap without a reason")
        if receipt["variance_reason"] is None and not gap:
            continue
        if receipt["variance_reason"] not in {"shortage", "overage", "damage", "wrong item", "paperwork error"}:
            raise RuntimeError("bad reason")
        if receipt["received_date"] < PERIOD_START or receipt["received_date"] > PERIOD_END:
            raise RuntimeError("receipt outside the period")
        if receipt["qty_received"] < 0:
            raise RuntimeError("negative receipt qty")
    for po in po_lines:
        if po["order_date"] < PERIOD_START or po["order_date"] > PERIOD_END:
            raise RuntimeError("order outside the period")
        if not po["po_number"]:
            raise RuntimeError("missing PO number")
    for receipt in receipts:
        if not receipt["receipt_number"]:
            raise RuntimeError("missing receipt number")


def _simulation_notes() -> str:
    return f"""# Simulation notes

This extract is entirely synthetic. It was generated by `analysis/generate_data.py` with random seed {SEED}. No wholesaler extract was used, and no Alliance Healthcare data was used.

The goods-in layer is simulated. On each receipt line the simulated fields are:

- `variance_reason` — blank when the line conforms, otherwise one of shortage, overage, damage, wrong item, paperwork error
- `shift` — Early, Late or Night
- `expiry_date` — batch expiry used for the stock measure
- `unit_cost_gbp` — copied from the purchase-order line, which is itself a simulated price

The commercial backbone (suppliers, SKUs, purchase orders, the fact of a receipt, and stock movements) is synthetic as well. A public purchase-order and stock-movement extract at this grain was not used.

## Population

- Site: Riverside DC (`RIV-DC`), a fictional pharmaceutical distribution centre operated by the fictional company Helix Gate Logistics
- Period: {PERIOD_START.isoformat()} to {PERIOD_END.isoformat()} inclusive (365 days)
- As-of date for open orders and expiry: {AS_OF.isoformat()}
- Receipt lines: {RECEIPT_TARGET:,}
- Suppliers: 40 fictional companies
- SKUs: 6,000 synthetic catalogue labels (not real products)
- One receipt line per received purchase-order line. Partial quantity is a shortage, damage, wrong item or paperwork mismatch on that line, not a second delivery
- Purchase-order lines with `expected_date` on or before the as-of date and no receipt are never-arrived
- Purchase-order lines with `expected_date` after the as-of date and no receipt are open, not failures
- About {OPEN_PO_LINES} open lines are added on top of the receipt target

## How a receipt is decided

Shift mix: Early 50%, Late 34%, Night 16%.

A line fails with probability `min(0.62, base_error × shift multiplier × autumn multiplier)`. Shift multipliers: Early 0.62, Late 1.05, Night 2.55. From 1 September 2026 the Night multiplier is also multiplied by 1.40. Calder Labs carries an extra autumn multiplier of 1.55 and Harrowfield Pharma 1.20. These rates are generator inputs. They are not in the CSVs. Quote the measured accuracy, not these inputs.

When a line fails, the reason is drawn from a shift-specific mix. Night puts more weight on damage and paperwork error. From 1 September 2026 the Night mix shifts further toward damage.

Quantity rules:

- shortage — usable quantity below the order
- overage — usable quantity above the order
- damage — usable quantity below the order (the damaged units are rejected at the door)
- wrong item — usable quantity of the ordered SKU is zero
- paperwork error — about 38% of these lines match the order quantity (the document is wrong and the quantity is not); the rest have a quantity mismatch

Variance value is `abs(qty_ordered − qty_received) × unit_cost_gbp`. A paperwork line that matches quantity has a variance value of zero and still counts as non-conforming.

## Stock

Usable stock booked in is `min(qty_received, qty_ordered)`. Excess on an overage is not put away. Wrong-item lines put nothing of the ordered SKU away.

Monthly demand aims at a sell-through of 84% (fast), 58% (mid) and 32% (slow) of usable units. 40% of each pick follows FEFO (shortest expiry first). The other 60% is taken from the longest-dated batch, so short-dated stock can remain. Receipts in the last 21 days of a month can have only 12% of their original units picked that month. At each month end, 90% of units already past expiry are written off.

Stock value in measure 5 is the sum of the signed movement ledger at the as-of date. It is not a second, hand-typed balance.

## What to quote

Quote counts, rates and money from `outputs/kpis.json` or from the PostgreSQL queries. Do not quote `base_error`, the shift multipliers, or the sell-through targets as if they had been measured.
"""


def main() -> None:
    summary = build()
    print(
        "generated "
        f"{summary['receipt_lines']} receipts, "
        f"{summary['po_lines']} PO lines, "
        f"{summary['skus']} SKUs, "
        f"{summary['suppliers']} suppliers, "
        f"{summary['stock_movements']} movements"
    )


if __name__ == "__main__":
    main()
