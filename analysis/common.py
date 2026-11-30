"""Shared paths, dates, and rounding for the Riverside DC case."""

from __future__ import annotations

from datetime import date, timedelta
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
OUT = ROOT / "outputs"
QUERIES = ROOT / "queries"
SQL = ROOT / "sql"
DASH = ROOT / "dashboard"
DOCS_MEMO = ROOT / "memo"
DOCS_REPORT = ROOT / "report"

AS_OF = date(2026, 11, 29)
PERIOD_START = date(2025, 11, 30)
PERIOD_END = date(2026, 11, 29)
SHORT_DATED_DAYS = 90
SITE_CODE = "RIV-DC"

MONTHS = [
    "January", "February", "March", "April", "May", "June",
    "July", "August", "September", "October", "November", "December",
]
MONS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]

REASONS = ["shortage", "overage", "damage", "wrong item", "paperwork error"]
SHIFTS = ["Early", "Late", "Night"]
BUCKETS = [
    (1, "Expired"),
    (2, "1-30 days"),
    (3, "31-90 days"),
    (4, "91-180 days"),
    (5, "181-365 days"),
    (6, "Over 365 days"),
]


def D(value) -> Decimal:
    if isinstance(value, Decimal):
        return value
    if value is None or value == "":
        raise ValueError("empty decimal")
    return Decimal(str(value))


def q2(value) -> Decimal:
    return D(value).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def q4(value) -> Decimal:
    return D(value).quantize(Decimal("0.0001"), rounding=ROUND_HALF_UP)


def q1(value) -> Decimal:
    return D(value).quantize(Decimal("1"), rounding=ROUND_HALF_UP)


def week_start(day: date) -> date:
    """Monday of the ISO week. Matches PostgreSQL date_trunc('week', ts)."""
    return day - timedelta(days=day.weekday())


def week_spine() -> list[date]:
    day = week_start(PERIOD_START)
    last = week_start(PERIOD_END)
    weeks = []
    while day <= last:
        weeks.append(day)
        day += timedelta(days=7)
    return weeks


def month_spine() -> list[date]:
    months = []
    year, month = 2025, 11
    while (year, month) <= (2026, 11):
        months.append(date(year, month, 1))
        if month == 12:
            year, month = year + 1, 1
        else:
            month += 1
    return months


def month_end(month_start: date) -> date:
    if month_start.month == 12:
        nxt = date(month_start.year + 1, 1, 1)
    else:
        nxt = date(month_start.year, month_start.month + 1, 1)
    return min(PERIOD_END, nxt - timedelta(days=1))


def uk_long(day: date) -> str:
    return f"{day.day} {MONTHS[day.month - 1]} {day.year}"


def uk_short(day: date) -> str:
    return f"{day.day} {MONS[day.month - 1]} {day.year}"


def gbp(value) -> str:
    amount = q2(value)
    sign = "-" if amount < 0 else ""
    return f"{sign}£{abs(amount):,.2f}"


def gbp_whole(value) -> str:
    amount = q1(value)
    sign = "-" if amount < 0 else ""
    return f"{sign}£{abs(int(amount)):,}"


def pct(value, places: int = 1) -> str:
    quant = Decimal("1") if places == 0 else Decimal("0.1") ** places
    number = (D(value) * Decimal(100)).quantize(quant, rounding=ROUND_HALF_UP)
    return f"{number}%"


def comma(value: int) -> str:
    return f"{value:,}"
