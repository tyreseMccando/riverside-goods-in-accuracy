"""Compute the five goods-in measures from the CSVs.

The definitions match queries/01–05. Money is Decimal pence-exact.
"""

from __future__ import annotations

import csv
import json
from collections import defaultdict
from datetime import date, timedelta
from decimal import Decimal

from common import (
    AS_OF,
    BUCKETS,
    DATA,
    OUT,
    PERIOD_END,
    PERIOD_START,
    REASONS,
    SHIFTS,
    SHORT_DATED_DAYS,
    D,
    comma,
    gbp,
    gbp_whole,
    month_spine,
    pct,
    q2,
    q4,
    uk_long,
    uk_short,
    week_spine,
)


def _rows(name: str) -> list[dict]:
    with (DATA / name).open(newline="") as handle:
        return list(csv.DictReader(handle))


def _date(value: str) -> date:
    return date.fromisoformat(value)


def _blank(value: str):
    return value if value != "" else None


def load():
    suppliers = {row["supplier_id"]: row for row in _rows("suppliers.csv")}
    skus = {row["sku_id"]: row for row in _rows("skus.csv")}
    for sku in skus.values():
        sku["list_unit_cost_gbp"] = D(sku["list_unit_cost_gbp"])
        sku["shelf_life_days"] = int(sku["shelf_life_days"])
    purchase_orders = []
    for row in _rows("purchase_orders.csv"):
        row["order_date"] = _date(row["order_date"])
        row["expected_date"] = _date(row["expected_date"])
        row["qty_ordered"] = int(row["qty_ordered"])
        row["unit_cost_gbp"] = D(row["unit_cost_gbp"])
        purchase_orders.append(row)
    po_by_id = {row["po_line_id"]: row for row in purchase_orders}
    receipts = []
    for row in _rows("receipts.csv"):
        po = po_by_id[row["po_line_id"]]
        row["received_date"] = _date(row["received_date"])
        row["expiry_date"] = _date(row["expiry_date"])
        row["qty_received"] = int(row["qty_received"])
        row["variance_reason"] = _blank(row["variance_reason"])
        row["unit_cost_gbp"] = D(row["unit_cost_gbp"])
        row["qty_ordered"] = po["qty_ordered"]
        row["supplier_id"] = po["supplier_id"]
        row["sku_id"] = po["sku_id"]
        row["order_date"] = po["order_date"]
        row["expected_date"] = po["expected_date"]
        row["variance_value"] = q2(abs(row["qty_ordered"] - row["qty_received"]) * row["unit_cost_gbp"])
        row["ordered_value"] = q2(row["qty_ordered"] * row["unit_cost_gbp"])
        row["conforming"] = row["qty_received"] == row["qty_ordered"] and row["variance_reason"] is None
        receipts.append(row)
    movements = []
    for row in _rows("stock_movements.csv"):
        row["movement_date"] = _date(row["movement_date"])
        row["expiry_date"] = _date(row["expiry_date"])
        row["qty"] = int(row["qty"])
        row["unit_cost_gbp"] = D(row["unit_cost_gbp"])
        movements.append(row)
    return suppliers, skus, purchase_orders, receipts, movements


def _rank(rows: list[dict], key: str, target: str) -> None:
    ordered = sorted(rows, key=lambda row: -row[key])
    current = 0
    previous = None
    for index, row in enumerate(ordered, start=1):
        if row[key] != previous:
            current = index
            previous = row[key]
        row[target] = current


def _bucket(expiry: date) -> str:
    if expiry <= AS_OF:
        return "Expired"
    if expiry <= AS_OF + timedelta(days=30):
        return "1-30 days"
    if expiry <= AS_OF + timedelta(days=90):
        return "31-90 days"
    if expiry <= AS_OF + timedelta(days=180):
        return "91-180 days"
    if expiry <= AS_OF + timedelta(days=365):
        return "181-365 days"
    return "Over 365 days"


def _window(rows: list[dict], end: int, field: str) -> Decimal:
    start = max(0, end - 3)
    return sum((rows[index][field] for index in range(start, end + 1)), Decimal("0"))


def compute() -> dict:
    suppliers, skus, purchase_orders, receipts, movements = load()
    received_ids = {row["po_line_id"] for row in receipts}
    weeks = week_spine()
    week_index = {day: index for index, day in enumerate(weeks)}
    weekly = [
        {
            "week_start": day,
            "receipt_lines": 0,
            "conforming_lines": 0,
            "never_arrived_lines": 0,
            "open_lines": 0,
            "variance_value": Decimal("0"),
            "ordered_value": Decimal("0"),
        }
        for day in weeks
    ]

    never_arrived = []
    open_lines = []
    for po in purchase_orders:
        if po["po_line_id"] in received_ids:
            continue
        if po["expected_date"] <= AS_OF:
            never_arrived.append(po)
            weekly[week_index[_week(po["expected_date"])]]["never_arrived_lines"] += 1
        else:
            open_lines.append(po)
            weekly[week_index[_week(po["order_date"])]]["open_lines"] += 1

    for receipt in receipts:
        bucket = weekly[week_index[_week(receipt["received_date"])]]
        bucket["receipt_lines"] += 1
        bucket["variance_value"] += receipt["variance_value"]
        bucket["ordered_value"] += receipt["ordered_value"]
        if receipt["conforming"]:
            bucket["conforming_lines"] += 1

    for index, row in enumerate(weekly):
        lines = row["receipt_lines"]
        row["receipt_accuracy"] = q4(Decimal(row["conforming_lines"]) / Decimal(lines)) if lines else None
        ordered = row["ordered_value"]
        row["weekly_variance_rate"] = q4(row["variance_value"] / ordered) if ordered else None
        conf_4 = sum(weekly[i]["conforming_lines"] for i in range(max(0, index - 3), index + 1))
        lines_4 = sum(weekly[i]["receipt_lines"] for i in range(max(0, index - 3), index + 1))
        var_4 = _window(weekly, index, "variance_value")
        ord_4 = _window(weekly, index, "ordered_value")
        row["rolling_4w_accuracy"] = q4(Decimal(conf_4) / Decimal(lines_4)) if lines_4 else None
        row["rolling_4w_variance_value"] = var_4
        row["rolling_4w_ordered_value"] = ord_4
        row["rolling_4w_variance_rate"] = q4(var_4 / ord_4) if ord_4 else None
        if index == 0 or weekly[index - 1]["receipt_accuracy"] is None or row["receipt_accuracy"] is None:
            row["accuracy_wow_change"] = None
        else:
            row["accuracy_wow_change"] = q4(row["receipt_accuracy"] - weekly[index - 1]["receipt_accuracy"])
        if index == 0:
            row["variance_value_wow"] = None
        else:
            row["variance_value_wow"] = q2(row["variance_value"] - weekly[index - 1]["variance_value"])

    conforming = sum(1 for row in receipts if row["conforming"])
    leakage = sum((row["variance_value"] for row in receipts), Decimal("0"))
    ordered_value = sum((row["ordered_value"] for row in receipts), Decimal("0"))
    never_value = sum((q2(row["qty_ordered"] * row["unit_cost_gbp"]) for row in never_arrived), Decimal("0"))

    month_rows = []
    month_map = {(month, reason): {"lines": 0, "variance_value": Decimal("0")} for month in month_spine() for reason in REASONS}
    for receipt in receipts:
        if not receipt["variance_reason"]:
            continue
        key = (date(receipt["received_date"].year, receipt["received_date"].month, 1), receipt["variance_reason"])
        month_map[key]["lines"] += 1
        month_map[key]["variance_value"] += receipt["variance_value"]
    annual = {reason: {"lines": 0, "variance_value": Decimal("0")} for reason in REASONS}
    for (month, reason), values in month_map.items():
        annual[reason]["lines"] += values["lines"]
        annual[reason]["variance_value"] += values["variance_value"]
    annual_total = sum((row["variance_value"] for row in annual.values()), Decimal("0"))
    annual_lines = sum(row["lines"] for row in annual.values())
    ranked_reasons = sorted(REASONS, key=lambda reason: (-annual[reason]["variance_value"], reason))
    running = Decimal("0")
    reason_stats = {}
    for rank, reason in enumerate(ranked_reasons, start=1):
        running += annual[reason]["variance_value"]
        reason_stats[reason] = {
            "variance_reason": reason,
            "lines": annual[reason]["lines"],
            "variance_value": annual[reason]["variance_value"],
            "line_share": q4(Decimal(annual[reason]["lines"]) / Decimal(annual_lines)) if annual_lines else None,
            "value_share": q4(annual[reason]["variance_value"] / annual_total) if annual_total else None,
            "cumulative_value_share": q4(running / annual_total) if annual_total else None,
            "value_rank": rank,
        }
    previous = {reason: None for reason in REASONS}
    for month in month_spine():
        for reason in REASONS:
            values = month_map[(month, reason)]
            prev = previous[reason]
            month_rows.append({
                "month_start": month,
                "variance_reason": reason,
                "lines": values["lines"],
                "variance_value": values["variance_value"],
                "prev_month_variance_value": prev,
                "variance_value_mom": None if prev is None else q2(values["variance_value"] - prev),
                "annual_lines": reason_stats[reason]["lines"],
                "annual_variance_value": reason_stats[reason]["variance_value"],
                "annual_value_share": reason_stats[reason]["value_share"],
                "annual_cumulative_value_share": reason_stats[reason]["cumulative_value_share"],
                "value_rank": reason_stats[reason]["value_rank"],
                "total_variance_value": annual_total,
            })
            previous[reason] = values["variance_value"]

    supplier_rows = []
    receipts_by_supplier = defaultdict(list)
    for receipt in receipts:
        receipts_by_supplier[receipt["supplier_id"]].append(receipt)
    missed_by_supplier = defaultdict(list)
    for po in never_arrived:
        missed_by_supplier[po["supplier_id"]].append(po)
    open_by_supplier = defaultdict(list)
    for po in open_lines:
        open_by_supplier[po["supplier_id"]].append(po)
    for supplier_id, supplier in suppliers.items():
        lines = receipts_by_supplier[supplier_id]
        missed = missed_by_supplier[supplier_id]
        opened = open_by_supplier[supplier_id]
        conforming_n = sum(1 for row in lines if row["conforming"])
        value = sum((row["variance_value"] for row in lines), Decimal("0"))
        ordered = sum((row["ordered_value"] for row in lines), Decimal("0"))
        supplier_rows.append({
            "supplier_id": supplier_id,
            "supplier_name": supplier["supplier_name"],
            "supplier_type": supplier["supplier_type"],
            "country": supplier["country"],
            "cold_chain_capable": supplier["cold_chain_capable"] == "true",
            "receipt_lines": len(lines),
            "conforming_lines": conforming_n,
            "receipt_accuracy": q4(Decimal(conforming_n) / Decimal(len(lines))) if lines else None,
            "value_at_risk": value,
            "ordered_value": ordered,
            "variance_rate": q4(value / ordered) if ordered else None,
            "units_ordered": sum(row["qty_ordered"] for row in lines),
            "units_received": sum(row["qty_received"] for row in lines),
            "never_arrived_lines": len(missed),
            "never_arrived_value": sum((q2(row["qty_ordered"] * row["unit_cost_gbp"]) for row in missed), Decimal("0")),
            "open_lines": len(opened),
        })
    _rank(supplier_rows, "receipt_lines", "volume_rank")
    _rank(supplier_rows, "value_at_risk", "value_rank")
    if sum((row["value_at_risk"] for row in supplier_rows), Decimal("0")) != leakage:
        raise RuntimeError("supplier value at risk does not sum to annual leakage")

    by_value = sorted(supplier_rows, key=lambda row: (-row["value_at_risk"], row["supplier_id"]))
    top3 = by_value[:3]
    top3_value = sum((row["value_at_risk"] for row in top3), Decimal("0"))
    top3_lines = sum(row["receipt_lines"] for row in top3)

    shift_rows = []
    for shift in SHIFTS:
        lines = [row for row in receipts if row["shift"] == shift]
        conforming_n = sum(1 for row in lines if row["conforming"])
        value = sum((row["variance_value"] for row in lines), Decimal("0"))
        shift_rows.append({
            "shift": shift,
            "receipt_lines": len(lines),
            "conforming_lines": conforming_n,
            "receipt_accuracy": q4(Decimal(conforming_n) / Decimal(len(lines))) if lines else None,
            "variance_value": value,
            "line_share": q4(Decimal(len(lines)) / Decimal(len(receipts))),
            "value_share": q4(value / leakage) if leakage else None,
        })
    shift_reason = []
    for shift in SHIFTS:
        for reason in REASONS:
            lines = [row for row in receipts if row["shift"] == shift and row["variance_reason"] == reason]
            shift_reason.append({
                "shift": shift,
                "variance_reason": reason,
                "lines": len(lines),
                "variance_value": sum((row["variance_value"] for row in lines), Decimal("0")),
            })

    batches = {}
    for movement in movements:
        key = (movement["sku_id"], movement["batch_number"], movement["expiry_date"])
        slot = batches.setdefault(key, {
            "sku_id": movement["sku_id"],
            "batch_number": movement["batch_number"],
            "expiry_date": movement["expiry_date"],
            "qty": 0,
            "unit_cost_gbp": movement["unit_cost_gbp"],
            "supplier_id": movement["supplier_id"],
        })
        if slot["unit_cost_gbp"] != movement["unit_cost_gbp"]:
            raise RuntimeError("batch unit cost changed between movements")
        slot["qty"] += movement["qty"]
    on_hand = [row for row in batches.values() if row["qty"] > 0]
    if any(row["qty"] < 0 for row in batches.values()):
        raise RuntimeError("negative on-hand batch")
    for row in on_hand:
        row["stock_value"] = q2(row["qty"] * row["unit_cost_gbp"])
        row["expiry_bucket"] = _bucket(row["expiry_date"])
        row["is_short_dated"] = row["expiry_date"] <= AS_OF + timedelta(days=SHORT_DATED_DAYS)

    bucket_map = {name: {"units": 0, "stock_value": Decimal("0")} for _, name in BUCKETS}
    for row in on_hand:
        bucket_map[row["expiry_bucket"]]["units"] += row["qty"]
        bucket_map[row["expiry_bucket"]]["stock_value"] += row["stock_value"]
    total_stock = sum((row["stock_value"] for row in bucket_map.values()), Decimal("0"))
    short_value = sum((row["stock_value"] for row in on_hand if row["is_short_dated"]), Decimal("0"))
    expired_value = bucket_map["Expired"]["stock_value"]
    bucket_rows = []
    for sort_key, name in BUCKETS:
        value = bucket_map[name]["stock_value"]
        bucket_rows.append({
            "sort_key": sort_key,
            "expiry_bucket": name,
            "units": bucket_map[name]["units"],
            "stock_value": value,
            "value_share": q4(value / total_stock) if total_stock else None,
            "total_stock_value": total_stock,
            "short_dated_value": short_value,
            "short_dated_share": q4(short_value / total_stock) if total_stock else None,
        })

    sku_short = defaultdict(lambda: {"units": 0, "stock_value": Decimal("0"), "nearest": None})
    supplier_short = defaultdict(lambda: {"units": 0, "stock_value": Decimal("0")})
    cold_stock = Decimal("0")
    cold_short = Decimal("0")
    for row in on_hand:
        if skus[row["sku_id"]]["storage_condition"] == "Cold chain":
            cold_stock += row["stock_value"]
            if row["is_short_dated"]:
                cold_short += row["stock_value"]
        if not row["is_short_dated"]:
            continue
        slot = sku_short[row["sku_id"]]
        slot["units"] += row["qty"]
        slot["stock_value"] += row["stock_value"]
        if slot["nearest"] is None or row["expiry_date"] < slot["nearest"]:
            slot["nearest"] = row["expiry_date"]
        supplier_slot = supplier_short[row["supplier_id"]]
        supplier_slot["units"] += row["qty"]
        supplier_slot["stock_value"] += row["stock_value"]

    top_skus = sorted(sku_short.items(), key=lambda item: -item[1]["stock_value"])[:8]
    top_short_suppliers = sorted(supplier_short.items(), key=lambda item: -item[1]["stock_value"])[:5]

    inbound_short_lines = 0
    inbound_short_value = Decimal("0")
    inbound_by_supplier = defaultdict(lambda: {"lines": 0, "ordered_value": Decimal("0")})
    for receipt in receipts:
        remaining = (receipt["expiry_date"] - receipt["received_date"]).days
        if remaining <= 90 and receipt["qty_received"] > 0:
            inbound_short_lines += 1
            inbound_short_value += receipt["ordered_value"]
            slot = inbound_by_supplier[receipt["supplier_id"]]
            slot["lines"] += 1
            slot["ordered_value"] += receipt["ordered_value"]

    area_value = defaultdict(lambda: Decimal("0"))
    for receipt in receipts:
        area_value[skus[receipt["sku_id"]]["therapeutic_area"]] += receipt["variance_value"]
    areas = sorted(
        ({"therapeutic_area": area, "variance_value": value, "value_share": q4(value / leakage) if leakage else None}
         for area, value in area_value.items()),
        key=lambda row: -row["variance_value"],
    )

    drill = sorted(receipts, key=lambda row: (-row["variance_value"], row["receipt_line_id"]))[:15]
    drill_by_reason = {}
    for reason in REASONS:
        pool = [row for row in receipts if row["variance_reason"] == reason]
        drill_by_reason[reason] = sorted(pool, key=lambda row: (-row["variance_value"], row["receipt_line_id"]))[:8]

    def pack_receipt(row):
        return {
            "receipt_line_id": row["receipt_line_id"],
            "receipt_number": row["receipt_number"],
            "received_date": row["received_date"],
            "shift": row["shift"],
            "supplier_name": suppliers[row["supplier_id"]]["supplier_name"],
            "sku_id": row["sku_id"],
            "sku_name": skus[row["sku_id"]]["sku_name"],
            "variance_reason": row["variance_reason"],
            "qty_ordered": row["qty_ordered"],
            "qty_received": row["qty_received"],
            "variance_value": row["variance_value"],
            "unit_cost_gbp": row["unit_cost_gbp"],
        }

    last13 = weekly[-13:]
    prior13 = weekly[-26:-13]

    def summarise(rows):
        lines = sum(row["receipt_lines"] for row in rows)
        conf = sum(row["conforming_lines"] for row in rows)
        var = sum((row["variance_value"] for row in rows), Decimal("0"))
        ordered = sum((row["ordered_value"] for row in rows), Decimal("0"))
        return {
            "week_start": rows[0]["week_start"],
            "week_end": rows[-1]["week_start"],
            "receipt_lines": lines,
            "conforming_lines": conf,
            "receipt_accuracy": q4(Decimal(conf) / Decimal(lines)) if lines else None,
            "variance_value": var,
            "ordered_value": ordered,
            "variance_rate": q4(var / ordered) if ordered else None,
        }

    night = next(row for row in shift_rows if row["shift"] == "Night")
    night_damage_paper = sum(
        (row["variance_value"] for row in shift_reason if row["shift"] == "Night" and row["variance_reason"] in ("damage", "paperwork error")),
        Decimal("0"),
    )
    dominant_value = reason_stats[ranked_reasons[0]]
    dominant_lines = max(reason_stats.values(), key=lambda row: (row["lines"], row["variance_reason"]))
    worst_week = max(last13, key=lambda row: row["variance_value"])
    by_lines = sorted(reason_stats.values(), key=lambda row: (-row["lines"], row["variance_reason"]))

    return {
        "as_of": AS_OF,
        "period_start": PERIOD_START,
        "period_end": PERIOD_END,
        "suppliers_n": len(suppliers),
        "skus_n": len(skus),
        "po_lines_n": len(purchase_orders),
        "receipt_lines_n": len(receipts),
        "conforming_lines": conforming,
        "variance_lines": len(receipts) - conforming,
        "never_arrived_lines": len(never_arrived),
        "never_arrived_value": never_value,
        "open_lines": len(open_lines),
        "stock_movements_n": len(movements),
        "on_hand_batches": len(on_hand),
        "receipt_accuracy": q4(Decimal(conforming) / Decimal(len(receipts))),
        "annual_leakage": leakage,
        "ordered_value": ordered_value,
        "variance_rate": q4(leakage / ordered_value) if ordered_value else None,
        "weeks": weekly,
        "week_count": len(weekly),
        "reasons": [reason_stats[reason] for reason in ranked_reasons],
        "reasons_by_lines": by_lines,
        "reason_months": month_rows,
        "suppliers": sorted(supplier_rows, key=lambda row: (row["volume_rank"], row["supplier_id"])),
        "suppliers_by_value": by_value,
        "top3": top3,
        "top3_value": top3_value,
        "top3_share": q4(top3_value / leakage) if leakage else None,
        "top3_line_share": q4(Decimal(top3_lines) / Decimal(len(receipts))),
        "top3_lines": top3_lines,
        "shifts": shift_rows,
        "shift_reasons": shift_reason,
        "night": night,
        "night_damage_paper_value": night_damage_paper,
        "expiry_buckets": bucket_rows,
        "total_stock_value": total_stock,
        "short_dated_value": short_value,
        "short_dated_share": q4(short_value / total_stock) if total_stock else None,
        "expired_value": expired_value,
        "cold_stock_value": cold_stock,
        "cold_short_value": cold_short,
        "cold_stock_share": q4(cold_stock / total_stock) if total_stock else None,
        "cold_short_share": q4(cold_short / short_value) if short_value else None,
        "top_short_skus": [
            {
                "sku_id": sku_id,
                "sku_name": skus[sku_id]["sku_name"],
                "therapeutic_area": skus[sku_id]["therapeutic_area"],
                "storage_condition": skus[sku_id]["storage_condition"],
                "units": values["units"],
                "stock_value": values["stock_value"],
                "nearest_expiry": values["nearest"],
            }
            for sku_id, values in top_skus
        ],
        "top_short_suppliers": [
            {
                "supplier_id": supplier_id,
                "supplier_name": suppliers[supplier_id]["supplier_name"],
                "units": values["units"],
                "stock_value": values["stock_value"],
            }
            for supplier_id, values in top_short_suppliers
        ],
        "inbound_short_lines": inbound_short_lines,
        "inbound_short_value": inbound_short_value,
        "inbound_short_suppliers": sorted(
            (
                {
                    "supplier_name": suppliers[supplier_id]["supplier_name"],
                    "lines": values["lines"],
                    "ordered_value": values["ordered_value"],
                }
                for supplier_id, values in inbound_by_supplier.items()
            ),
            key=lambda row: -row["ordered_value"],
        )[:5],
        "areas": areas,
        "drill": [pack_receipt(row) for row in drill],
        "drill_by_reason": {reason: [pack_receipt(row) for row in rows] for reason, rows in drill_by_reason.items()},
        "last13": summarise(last13),
        "prior13": summarise(prior13),
        "worst_week": worst_week,
        "dominant_reason": dominant_value,
        "dominant_reason_by_lines": dominant_lines,
        "final_week": weekly[-1],
        "suppliers_master": suppliers,
        "skus_master": skus,
    }


def _week(day: date) -> date:
    return day - timedelta(days=day.weekday())


def _plain(value):
    if isinstance(value, Decimal):
        return format(value, "f")
    if isinstance(value, date):
        return value.isoformat()
    if isinstance(value, dict):
        return {key: _plain(item) for key, item in value.items()}
    if isinstance(value, list):
        return [_plain(item) for item in value]
    return value


def write_outputs(kpis: dict) -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    payload = _plain({key: value for key, value in kpis.items() if key not in ("suppliers_master", "skus_master")})
    (OUT / "kpis.json").write_text(json.dumps(payload, indent=2) + "\n")
    _write_weekly(kpis)
    _write_simple(OUT / "supplier_scorecard.csv", kpis["suppliers"], [
        "volume_rank", "value_rank", "supplier_id", "supplier_name", "supplier_type", "country",
        "receipt_lines", "conforming_lines", "receipt_accuracy", "value_at_risk", "ordered_value",
        "variance_rate", "never_arrived_lines", "never_arrived_value", "open_lines",
    ])
    _write_simple(OUT / "discrepancy_pareto.csv", kpis["reasons"], [
        "value_rank", "variance_reason", "lines", "variance_value", "line_share", "value_share", "cumulative_value_share",
    ])
    _write_simple(OUT / "expiry_buckets.csv", kpis["expiry_buckets"], [
        "sort_key", "expiry_bucket", "units", "stock_value", "value_share", "total_stock_value", "short_dated_value", "short_dated_share",
    ])
    (OUT / "fact_sheet.txt").write_text(fact_sheet(kpis))


def _write_weekly(kpis: dict) -> None:
    fields = [
        "week_start", "receipt_lines", "conforming_lines", "receipt_accuracy", "never_arrived_lines",
        "open_lines", "rolling_4w_accuracy", "accuracy_wow_change", "variance_value", "ordered_value",
        "weekly_variance_rate", "rolling_4w_variance_value", "rolling_4w_ordered_value",
        "rolling_4w_variance_rate", "variance_value_wow",
    ]
    _write_simple(OUT / "weekly_measures.csv", kpis["weeks"], fields)


def _write_simple(path, rows, fields) -> None:
    with path.open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields, lineterminator="\n", extrasaction="ignore")
        writer.writeheader()
        for row in rows:
            out = {}
            for field in fields:
                value = row[field]
                if value is None:
                    out[field] = ""
                elif isinstance(value, Decimal):
                    out[field] = format(value, "f")
                elif isinstance(value, date):
                    out[field] = value.isoformat()
                else:
                    out[field] = value
            writer.writerow(out)


def fact_sheet(kpis: dict) -> str:
    lines = [
        f"Period {uk_long(kpis['period_start'])} to {uk_long(kpis['period_end'])}",
        f"Receipts {comma(kpis['receipt_lines_n'])}  conforming {comma(kpis['conforming_lines'])}  accuracy {pct(kpis['receipt_accuracy'])} ({kpis['receipt_accuracy']})",
        f"Leakage {gbp(kpis['annual_leakage'])}  whole {gbp_whole(kpis['annual_leakage'])}  on ordered {gbp(kpis['ordered_value'])}  rate {pct(kpis['variance_rate'])}",
        f"Never arrived {comma(kpis['never_arrived_lines'])} lines  {gbp(kpis['never_arrived_value'])}  open {kpis['open_lines']}",
        f"PO lines {comma(kpis['po_lines_n'])}  movements {comma(kpis['stock_movements_n'])}  weeks {kpis['week_count']}",
        f"Top 3 share {pct(kpis['top3_share'])} ({kpis['top3_share']})  value {gbp(kpis['top3_value'])}  lines {pct(kpis['top3_line_share'])}",
    ]
    for row in kpis["top3"]:
        lines.append(
            f"  {row['supplier_name']}: value {gbp(row['value_at_risk'])}  acc {pct(row['receipt_accuracy'])}  "
            f"volume rank {row['volume_rank']}  value rank {row['value_rank']}  lines {row['receipt_lines']}"
        )
    lines.append("Reasons by value:")
    for row in kpis["reasons"]:
        lines.append(
            f"  {row['variance_reason']}: lines {row['lines']} ({pct(row['line_share'])})  "
            f"value {gbp(row['variance_value'])} ({pct(row['value_share'])})  cumulative {pct(row['cumulative_value_share'])}"
        )
    lines.append("Shifts:")
    for row in kpis["shifts"]:
        lines.append(
            f"  {row['shift']}: lines {row['receipt_lines']} ({pct(row['line_share'])})  "
            f"acc {pct(row['receipt_accuracy'])}  value {gbp(row['variance_value'])} ({pct(row['value_share'])})"
        )
    lines.append(
        f"Night damage+paperwork {gbp(kpis['night_damage_paper_value'])}"
    )
    lines.append(
        f"Stock {gbp(kpis['total_stock_value'])}  short-dated {gbp(kpis['short_dated_value'])} "
        f"({pct(kpis['short_dated_share'])})  expired {gbp(kpis['expired_value'])}"
    )
    for row in kpis["expiry_buckets"]:
        lines.append(f"  {row['expiry_bucket']}: units {row['units']}  {gbp(row['stock_value'])} ({pct(row['value_share'])})")
    lines.append(
        f"Cold stock share {pct(kpis['cold_stock_share'])}  cold share of short-dated {pct(kpis['cold_short_share']) if kpis['cold_short_share'] is not None else 'n/a'}"
    )
    lines.append("Short-dated suppliers:")
    for row in kpis["top_short_suppliers"]:
        lines.append(f"  {row['supplier_name']}: {gbp(row['stock_value'])}  units {row['units']}")
    lines.append(
        f"Inbound remaining life <= 90 days: {comma(kpis['inbound_short_lines'])} lines  ordered value {gbp(kpis['inbound_short_value'])}"
    )
    for row in kpis["inbound_short_suppliers"]:
        lines.append(f"  {row['supplier_name']}: {row['lines']} lines  {gbp(row['ordered_value'])}")
    lines.append(
        f"Last 13 w/c {uk_short(kpis['last13']['week_start'])}: acc {pct(kpis['last13']['receipt_accuracy'])}  "
        f"leak {gbp(kpis['last13']['variance_value'])}  rate {pct(kpis['last13']['variance_rate'])}"
    )
    lines.append(
        f"Prior 13 w/c {uk_short(kpis['prior13']['week_start'])}: acc {pct(kpis['prior13']['receipt_accuracy'])}  "
        f"leak {gbp(kpis['prior13']['variance_value'])}  rate {pct(kpis['prior13']['variance_rate'])}"
    )
    worst = kpis["worst_week"]
    lines.append(
        f"Worst week in last 13: w/c {uk_short(worst['week_start'])}  {gbp(worst['variance_value'])}  acc {pct(worst['receipt_accuracy']) if worst['receipt_accuracy'] is not None else 'n/a'}"
    )
    final = kpis["final_week"]
    lines.append(
        f"Final week rolling 4w variance rate {pct(final['rolling_4w_variance_rate'])}  wow variance {gbp(final['variance_value_wow'])}"
    )
    lines.append("Areas:")
    for row in kpis["areas"][:4]:
        lines.append(f"  {row['therapeutic_area']}: {gbp(row['variance_value'])} ({pct(row['value_share'])})")
    lines.append("Volume rank 1 vs a small weak supplier:")
    volume_leader = min(kpis["suppliers"], key=lambda row: (row["volume_rank"], row["supplier_id"]))
    lines.append(
        f"  busiest {volume_leader['supplier_name']} acc {pct(volume_leader['receipt_accuracy'])} "
        f"value {gbp(volume_leader['value_at_risk'])} value-rank {volume_leader['value_rank']}"
    )
    small = sorted(kpis["suppliers"], key=lambda row: row["receipt_lines"])[:12]
    weakest = min(small, key=lambda row: row["receipt_accuracy"])
    lines.append(
        f"  small-weak {weakest['supplier_name']} lines {weakest['receipt_lines']} acc {pct(weakest['receipt_accuracy'])} "
        f"value {gbp(weakest['value_at_risk'])}"
    )
    return "\n".join(lines) + "\n"
