"""Load the CSVs into PostgreSQL and reconcile each measure query."""

from __future__ import annotations

import csv
import subprocess
from decimal import Decimal
from pathlib import Path

from common import DATA, OUT, QUERIES, SQL, q2, q4

DB = "inbound_accuracy"


def _psql(database: str, script: str) -> str:
    result = subprocess.run(
        ["sudo", "-u", "postgres", "psql", "-d", database, "-v", "ON_ERROR_STOP=1", "-q", "-X", "-t", "-A"],
        input=script.encode(),
        capture_output=True,
    )
    if result.returncode != 0:
        raise RuntimeError(result.stderr.decode() or result.stdout.decode())
    return result.stdout.decode()


def _psql_csv(path: Path) -> list[dict]:
    result = subprocess.run(
        ["sudo", "-u", "postgres", "psql", "-d", DB, "-v", "ON_ERROR_STOP=1", "-q", "-X", "--csv", "-f", str(path)],
        capture_output=True,
    )
    if result.returncode != 0:
        raise RuntimeError(result.stderr.decode() or result.stdout.decode())
    return list(csv.DictReader(result.stdout.decode().splitlines()))


def _copy(table: str, filename: str, columns: list[str]) -> None:
    payload = (DATA / filename).read_text()
    column_list = ", ".join(columns)
    script = (
        f"COPY {table} ({column_list}) FROM STDIN WITH (FORMAT csv, HEADER true, NULL '');\n"
        f"{payload}\\.\n"
    )
    _psql(DB, script)


def _dec(value: str):
    if value is None or value == "":
        return None
    return Decimal(value)


def _int(value: str) -> int:
    return int(value)


def _near(actual, expected, places: str = "0.01") -> bool:
    if actual is None or expected is None:
        return actual is None and expected is None
    return q2(actual) == q2(expected) if places == "0.01" else q4(actual) == q4(expected)


def prepare() -> None:
    _psql(
        "postgres",
        "SELECT pg_terminate_backend(pid) FROM pg_stat_activity "
        "WHERE datname = 'inbound_accuracy' AND pid <> pg_backend_pid();\n"
        "DROP DATABASE IF EXISTS inbound_accuracy;\n"
        "CREATE DATABASE inbound_accuracy;\n",
    )
    schema = (SQL / "schema.sql").read_text()
    _psql(DB, schema)
    _copy(
        "report_parameters",
        "report_parameters.csv",
        ["as_of_date", "period_start", "period_end", "short_dated_days", "site_code"],
    )
    _copy(
        "suppliers",
        "suppliers.csv",
        ["supplier_id", "supplier_name", "country", "supplier_type", "cold_chain_capable", "lead_time_days"],
    )
    _copy(
        "skus",
        "skus.csv",
        ["sku_id", "sku_name", "therapeutic_area", "dosage_form", "storage_condition", "shelf_life_days", "list_unit_cost_gbp"],
    )
    _copy(
        "purchase_orders",
        "purchase_orders.csv",
        ["po_line_id", "po_number", "supplier_id", "sku_id", "site_code", "order_date", "expected_date", "qty_ordered", "unit_cost_gbp"],
    )
    _copy(
        "receipts",
        "receipts.csv",
        ["receipt_line_id", "receipt_number", "po_line_id", "received_date", "shift", "qty_received", "variance_reason", "expiry_date", "batch_number", "unit_cost_gbp"],
    )
    _copy(
        "stock_movements",
        "stock_movements.csv",
        ["movement_id", "movement_date", "sku_id", "batch_number", "expiry_date", "movement_type", "qty", "unit_cost_gbp", "location_code", "supplier_id", "reference_id"],
    )


def _require_tokens() -> None:
    expected = {
        "01_receipt_accuracy.sql": ["WITH", "LEFT JOIN", "LAG(", "ROWS BETWEEN 3 PRECEDING"],
        "02_variance_value.sql": ["WITH", "ROWS BETWEEN 3 PRECEDING", "LAG("],
        "03_discrepancy_mix.sql": ["WITH", "LAG(", "OVER ("],
        "04_supplier_scorecard.sql": ["WITH", "RANK(", "LEFT JOIN"],
        "05_short_dated_exposure.sql": ["WITH", "CASE"],
    }
    for name, tokens in expected.items():
        text = (QUERIES / name).read_text().upper()
        for token in tokens:
            if token.upper() not in text:
                raise RuntimeError(f"{name} is missing {token}")


def check(kpis: dict) -> dict:
    _require_tokens()
    prepare()
    out_dir = OUT / "sql"
    out_dir.mkdir(parents=True, exist_ok=True)
    results = {}
    results["01"] = _check_accuracy(kpis, _store("01_receipt_accuracy.sql", out_dir))
    results["02"] = _check_variance(kpis, _store("02_variance_value.sql", out_dir))
    results["03"] = _check_mix(kpis, _store("03_discrepancy_mix.sql", out_dir))
    results["04"] = _check_suppliers(kpis, _store("04_supplier_scorecard.sql", out_dir))
    results["05"] = _check_expiry(kpis, _store("05_short_dated_exposure.sql", out_dir))
    return {"status": "pass", "queries": results}


def _store(name: str, out_dir: Path) -> list[dict]:
    rows = _psql_csv(QUERIES / name)
    with (out_dir / name.replace(".sql", ".csv")).open("w", newline="") as handle:
        if not rows:
            raise RuntimeError(f"{name} returned no rows")
        writer = csv.DictWriter(handle, fieldnames=list(rows[0].keys()), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    return rows


def _check_accuracy(kpis: dict, rows: list[dict]) -> str:
    if len(rows) != kpis["week_count"]:
        raise RuntimeError(f"accuracy weeks {len(rows)} != {kpis['week_count']}")
    sql_by_week = {row["week_start"]: row for row in rows}
    for week in kpis["weeks"]:
        sql = sql_by_week[week["week_start"].isoformat()]
        if _int(sql["receipt_lines"]) != week["receipt_lines"]:
            raise RuntimeError(f"receipt lines differ on {week['week_start']}")
        if _int(sql["conforming_lines"]) != week["conforming_lines"]:
            raise RuntimeError(f"conforming lines differ on {week['week_start']}")
        if _int(sql["never_arrived_lines"]) != week["never_arrived_lines"]:
            raise RuntimeError(f"never-arrived differ on {week['week_start']}")
        if _int(sql["open_lines"]) != week["open_lines"]:
            raise RuntimeError(f"open lines differ on {week['week_start']}")
        if not _near(_dec(sql["receipt_accuracy"]), week["receipt_accuracy"], "0.0001"):
            raise RuntimeError(f"accuracy differs on {week['week_start']}: {sql['receipt_accuracy']} vs {week['receipt_accuracy']}")
        if not _near(_dec(sql["rolling_4w_accuracy"]), week["rolling_4w_accuracy"], "0.0001"):
            raise RuntimeError(f"rolling accuracy differs on {week['week_start']}")
        if not _near(_dec(sql["accuracy_wow_change"]), week["accuracy_wow_change"], "0.0001"):
            raise RuntimeError(f"accuracy wow differs on {week['week_start']}")
    if _int(rows[0]["receipt_lines_total"]) != kpis["receipt_lines_n"]:
        raise RuntimeError("receipt total mismatch")
    if _int(rows[0]["conforming_lines_total"]) != kpis["conforming_lines"]:
        raise RuntimeError("conforming total mismatch")
    return f"{len(rows)} weeks, accuracy {kpis['receipt_accuracy']}"


def _check_variance(kpis: dict, rows: list[dict]) -> str:
    if len(rows) != kpis["week_count"]:
        raise RuntimeError(f"variance weeks {len(rows)} != {kpis['week_count']}")
    sql_by_week = {row["week_start"]: row for row in rows}
    for week in kpis["weeks"]:
        sql = sql_by_week[week["week_start"].isoformat()]
        if not _near(_dec(sql["variance_value_gbp"]), week["variance_value"]):
            raise RuntimeError(f"variance value differs on {week['week_start']}: {sql['variance_value_gbp']} vs {week['variance_value']}")
        if not _near(_dec(sql["ordered_value_gbp"]), week["ordered_value"]):
            raise RuntimeError(f"ordered value differs on {week['week_start']}")
        if not _near(_dec(sql["rolling_4w_variance_rate"]), week["rolling_4w_variance_rate"], "0.0001"):
            raise RuntimeError(f"rolling variance rate differs on {week['week_start']}")
        if not _near(_dec(sql["variance_value_wow_gbp"]), week["variance_value_wow"]):
            raise RuntimeError(f"variance wow differs on {week['week_start']}")
        if not _near(_dec(sql["annual_variance_value_gbp"]), kpis["annual_leakage"]):
            raise RuntimeError("annual leakage mismatch")
    return f"annual leakage {kpis['annual_leakage']}"


def _check_mix(kpis: dict, rows: list[dict]) -> str:
    seen = {}
    for row in rows:
        reason = row["variance_reason"]
        seen[reason] = row
        if not _near(_dec(row["total_variance_value_gbp"]), kpis["annual_leakage"]):
            raise RuntimeError("mix total does not equal leakage")
    for reason in kpis["reasons"]:
        sql = seen[reason["variance_reason"]]
        if _int(sql["annual_lines"]) != reason["lines"]:
            raise RuntimeError(f"lines differ for {reason['variance_reason']}")
        if not _near(_dec(sql["annual_variance_value_gbp"]), reason["variance_value"]):
            raise RuntimeError(f"value differs for {reason['variance_reason']}")
        if not _near(_dec(sql["annual_value_share"]), reason["value_share"], "0.0001"):
            raise RuntimeError(f"share differs for {reason['variance_reason']}")
        if not _near(_dec(sql["annual_cumulative_value_share"]), reason["cumulative_value_share"], "0.0001"):
            raise RuntimeError(f"cumulative share differs for {reason['variance_reason']}")
        if _int(sql["value_rank"]) != reason["value_rank"]:
            raise RuntimeError(f"reason rank differs for {reason['variance_reason']}")
    return f"{len(kpis['reasons'])} reasons"


def _check_suppliers(kpis: dict, rows: list[dict]) -> str:
    sql_by_id = {row["supplier_id"]: row for row in rows}
    if len(sql_by_id) != 40:
        raise RuntimeError(f"supplier rows {len(sql_by_id)}")
    for supplier in kpis["suppliers"]:
        sql = sql_by_id[supplier["supplier_id"]]
        if _int(sql["receipt_lines"]) != supplier["receipt_lines"]:
            raise RuntimeError(f"lines differ for {supplier['supplier_name']}")
        if not _near(_dec(sql["receipt_accuracy"]), supplier["receipt_accuracy"], "0.0001"):
            raise RuntimeError(f"accuracy differs for {supplier['supplier_name']}")
        if not _near(_dec(sql["value_at_risk_gbp"]), supplier["value_at_risk"]):
            raise RuntimeError(f"value differs for {supplier['supplier_name']}: {sql['value_at_risk_gbp']} vs {supplier['value_at_risk']}")
        if _int(sql["volume_rank"]) != supplier["volume_rank"]:
            raise RuntimeError(f"volume rank differs for {supplier['supplier_name']}")
        if _int(sql["value_rank"]) != supplier["value_rank"]:
            raise RuntimeError(f"value rank differs for {supplier['supplier_name']}")
        if _int(sql["never_arrived_lines"]) != supplier["never_arrived_lines"]:
            raise RuntimeError(f"never-arrived lines differ for {supplier['supplier_name']}")
        if not _near(_dec(sql["never_arrived_value_gbp"]), supplier["never_arrived_value"]):
            raise RuntimeError(f"never-arrived value differs for {supplier['supplier_name']}")
    return "40 suppliers"


def _check_expiry(kpis: dict, rows: list[dict]) -> str:
    sql_by_bucket = {row["expiry_bucket"]: row for row in rows}
    if len(sql_by_bucket) != 6:
        raise RuntimeError("expected 6 expiry buckets")
    for bucket in kpis["expiry_buckets"]:
        sql = sql_by_bucket[bucket["expiry_bucket"]]
        if _int(sql["units"]) != bucket["units"]:
            raise RuntimeError(f"units differ for {bucket['expiry_bucket']}")
        if not _near(_dec(sql["stock_value_gbp"]), bucket["stock_value"]):
            raise RuntimeError(f"stock value differs for {bucket['expiry_bucket']}: {sql['stock_value_gbp']} vs {bucket['stock_value']}")
        if not _near(_dec(sql["short_dated_value_gbp"]), kpis["short_dated_value"]):
            raise RuntimeError("short-dated value mismatch")
        if not _near(_dec(sql["short_dated_share"]), kpis["short_dated_share"], "0.0001"):
            raise RuntimeError("short-dated share mismatch")
        if not _near(_dec(sql["total_stock_value_gbp"]), kpis["total_stock_value"]):
            raise RuntimeError("total stock mismatch")
    return f"short-dated share {kpis['short_dated_share']}"
