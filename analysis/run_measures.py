"""Generate the Riverside extract, run the measures, reconcile PostgreSQL, write the pack."""

from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import dashboard
import generate_data
import measures
import sql_check
import write_docs
from common import OUT, ROOT, comma, gbp, pct


def verify_published(kpis: dict) -> None:
    memo = (ROOT / "memo" / "findings-memo.md").read_text()
    report = (ROOT / "report" / "four-page-report.md").read_text()
    readme = (ROOT / "README.md").read_text()
    cv = (ROOT / "cv-bullets.md").read_text()
    html = (ROOT / "dashboard" / "dashboard.html").read_text()
    leakage = gbp(kpis["annual_leakage"])
    share = pct(kpis["top3_share"])
    for label, text in (("memo", memo), ("report", report), ("readme", readme), ("dashboard", html)):
        if leakage not in text:
            raise RuntimeError(f"{label} is missing {leakage}")
        if share not in text:
            raise RuntimeError(f"{label} is missing {share}")
    if leakage not in cv or share not in cv:
        raise RuntimeError("CV bullets are missing the headline figures")
    if memo.count("\n## 1. ") != 1 or memo.count("\n## 2. ") != 1 or memo.count("\n## 3. ") != 1:
        raise RuntimeError("memo does not contain exactly three recommendations")
    if "\n## 4. " in memo:
        raise RuntimeError("memo has a fourth recommendation")
    for name in (row["supplier_name"] for row in kpis["top3"]):
        if name not in memo:
            raise RuntimeError(f"memo is missing {name}")
    if "The goods-in layer is simulated." not in readme:
        raise RuntimeError("README does not say the goods-in layer is simulated")
    if "No Alliance Healthcare data was used" not in readme:
        raise RuntimeError("README is missing the data-source statement")
    if ".pbix" not in readme:
        raise RuntimeError("README does not state the Power BI gap")
    if comma(kpis["receipt_lines_n"]) not in cv or comma(kpis["skus_n"]) not in cv:
        raise RuntimeError("CV bullets are missing the row counts")
    if "LEFT JOIN" not in (ROOT / "queries" / "01_receipt_accuracy.sql").read_text().upper():
        raise RuntimeError("accuracy query lost its left join")


def main() -> None:
    generate_data.main()
    kpis = measures.compute()
    measures.write_outputs(kpis)
    result = sql_check.check(kpis)
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "sql_verification.json").write_text(json.dumps(result, indent=2) + "\n")
    dashboard.write(kpis)
    write_docs.write_all(kpis)
    verify_published(kpis)
    print(measures.fact_sheet(kpis))
    print("sql", result["status"])
    print("wrote", ROOT)


if __name__ == "__main__":
    main()
