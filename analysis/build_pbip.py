"""Write the Riverside Power BI project next to the CSVs.

Power BI Desktop has to open the .pbip and refresh it. This script only
writes the model: tables, relationships, and the DAX measures.
"""

from __future__ import annotations

import json
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "power-bi"
T = "\t"


def uid() -> str:
    return str(uuid.uuid4())


def write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8", newline="\n")


def col(
    name: str,
    data_type: str,
    *,
    key: bool = False,
    source: str | None = None,
    fmt: str | None = None,
    summarize: str = "none",
    date: bool = False,
) -> str:
    source = source or name
    quoted = f"'{name}'" if " " in name else name
    lines = [f"{T}column {quoted}", f"{T}{T}dataType: {data_type}"]
    if key:
        lines.append(f"{T}{T}isKey")
    if fmt:
        lines.append(f"{T}{T}formatString: {fmt}")
    lines.append(f"{T}{T}lineageTag: {uid()}")
    lines.append(f"{T}{T}summarizeBy: {summarize}")
    lines.append(f"{T}{T}sourceColumn: {source}")
    lines.append("")
    lines.append(f"{T}{T}annotation SummarizationSetBy = Automatic")
    if date:
        lines.append("")
        lines.append(f"{T}{T}annotation UnderlyingDateTimeDataType = Date")
    return "\n".join(lines)


def m_partition(table: str, filename: str, type_pairs: list[tuple[str, str]], blank_to_null: list[str] | None = None) -> str:
    pairs = ", ".join("{" + f'"{name}", {kind}' + "}" for name, kind in type_pairs)
    steps = [
        f'{T}{T}{T}Source = Csv.Document(File.Contents(DataFolder & "{filename}"), [Delimiter = ",", Encoding = 65001, QuoteStyle = QuoteStyle.Csv]),',
        f"{T}{T}{T}Promoted = Table.PromoteHeaders(Source, [PromoteAllScalars = true]),",
        f"{T}{T}{T}Typed = Table.TransformColumnTypes(Promoted, {{{pairs}}})",
    ]
    tail = "Typed"
    if blank_to_null:
        cols = ", ".join(f'"{name}"' for name in blank_to_null)
        steps[-1] = steps[-1] + ","
        steps.append(
            f"{T}{T}{T}Blanks = Table.ReplaceValue(Typed, \"\", null, Replacer.ReplaceValue, {{{cols}}})"
        )
        tail = "Blanks"
    body = "\n".join(steps)
    return (
        f"{T}partition {table} = m\n"
        f"{T}{T}mode: import\n"
        f"{T}{T}source =\n"
        f"{T}{T}{T}let\n"
        f"{body}\n"
        f"{T}{T}{T}in\n"
        f"{T}{T}{T}{T}{tail}\n"
    )


def measure(name: str, dax: str, fmt: str, folder: str) -> str:
    body = "\n".join(f"{T}{T}{T}{line}" if line else "" for line in dax.strip("\n").split("\n"))
    quoted = f"'{name}'" if " " in name else name
    return (
        f"{T}measure {quoted} = ```\n"
        f"{body}\n"
        f"{T}{T}```\n"
        f"{T}{T}formatString: {fmt}\n"
        f"{T}{T}displayFolder: {folder}\n"
        f"{T}{T}lineageTag: {uid()}\n"
    )


def table(name: str, body: str, *, time: bool = False) -> str:
    flag = f"\n{T}dataCategory: Time" if time else ""
    return (
        f"table {name}{flag}\n"
        f"{T}lineageTag: {uid()}\n\n"
        f"{body}\n"
        f"{T}annotation PBI_ResultType = Table\n"
    )


def platform(kind: str, display: str, logical: str) -> str:
    return json.dumps(
        {
            "$schema": "https://developer.microsoft.com/json-schemas/fabric/gitIntegration/platformProperties/2.0.0/schema.json",
            "metadata": {"type": kind, "displayName": display},
            "config": {"version": "2.0", "logicalId": logical},
        },
        indent=2,
    ) + "\n"


def card(name: str, measure_name: str, x: int, y: int) -> dict:
    return {
        "$schema": "https://developer.microsoft.com/json-schemas/fabric/item/report/definition/visualContainer/2.7.0/schema.json",
        "name": name,
        "position": {"x": x, "y": y, "z": 0, "height": 130, "width": 290, "tabOrder": x},
        "visual": {
            "visualType": "card",
            "query": {
                "queryState": {
                    "Values": {
                        "projections": [
                            {
                                "field": {
                                    "Measure": {
                                        "Expression": {"SourceRef": {"Entity": "Measures"}},
                                        "Property": measure_name,
                                    }
                                },
                                "queryRef": f"Measures.{measure_name}",
                                "nativeQueryRef": measure_name,
                            }
                        ]
                    }
                }
            },
        },
    }


def main() -> None:
    suppliers = "\n\n".join(
        [
            col("supplier_id", "string", key=True),
            col("supplier_name", "string"),
            col("country", "string"),
            col("supplier_type", "string"),
            col("cold_chain_capable", "boolean"),
            col("lead_time_days", "int64", fmt="0"),
            m_partition(
                "Suppliers",
                "suppliers.csv",
                [
                    ("supplier_id", "type text"),
                    ("supplier_name", "type text"),
                    ("country", "type text"),
                    ("supplier_type", "type text"),
                    ("cold_chain_capable", "type logical"),
                    ("lead_time_days", "Int64.Type"),
                ],
            ),
        ]
    )
    skus = "\n\n".join(
        [
            col("sku_id", "string", key=True),
            col("sku_name", "string"),
            col("therapeutic_area", "string"),
            col("dosage_form", "string"),
            col("storage_condition", "string"),
            col("shelf_life_days", "int64", fmt="0"),
            col("list_unit_cost_gbp", "double", fmt='"£"#,0.00'),
            m_partition(
                "Skus",
                "skus.csv",
                [
                    ("sku_id", "type text"),
                    ("sku_name", "type text"),
                    ("therapeutic_area", "type text"),
                    ("dosage_form", "type text"),
                    ("storage_condition", "type text"),
                    ("shelf_life_days", "Int64.Type"),
                    ("list_unit_cost_gbp", "type number"),
                ],
            ),
        ]
    )
    orders = "\n\n".join(
        [
            col("po_line_id", "string", key=True),
            col("po_number", "string"),
            col("supplier_id", "string"),
            col("sku_id", "string"),
            col("site_code", "string"),
            col("order_date", "dateTime", fmt="yyyy-mm-dd", date=True),
            col("expected_date", "dateTime", fmt="yyyy-mm-dd", date=True),
            col("qty_ordered", "int64", fmt="#,0", summarize="sum"),
            col("unit_cost_gbp", "double", fmt='"£"#,0.00'),
            m_partition(
                "PurchaseOrders",
                "purchase_orders.csv",
                [
                    ("po_line_id", "type text"),
                    ("po_number", "type text"),
                    ("supplier_id", "type text"),
                    ("sku_id", "type text"),
                    ("site_code", "type text"),
                    ("order_date", "type datetime"),
                    ("expected_date", "type datetime"),
                    ("qty_ordered", "Int64.Type"),
                    ("unit_cost_gbp", "type number"),
                ],
            ),
        ]
    )
    expiry = (
        f"{T}column 'Expiry Bucket' = ```\n"
        f"{T}{T}{T}VAR AsOf = MAX ( ReportParameters[as_of_date] )\n"
        f"{T}{T}{T}VAR Expiry = StockMovements[expiry_date]\n"
        f"{T}{T}{T}RETURN\n"
        f"{T}{T}{T}SWITCH (\n"
        f"{T}{T}{T}    TRUE (),\n"
        f'{T}{T}{T}    Expiry <= AsOf, "Expired",\n'
        f'{T}{T}{T}    Expiry <= AsOf + 30, "1-30 days",\n'
        f'{T}{T}{T}    Expiry <= AsOf + MAX ( ReportParameters[short_dated_days] ), "31-90 days",\n'
        f'{T}{T}{T}    Expiry <= AsOf + 180, "91-180 days",\n'
        f'{T}{T}{T}    Expiry <= AsOf + 365, "181-365 days",\n'
        f'{T}{T}{T}    "Over 365 days"\n'
        f"{T}{T}{T})\n"
        f"{T}{T}```\n"
        f"{T}{T}dataType: string\n"
        f"{T}{T}lineageTag: {uid()}\n"
        f"{T}{T}summarizeBy: none\n"
    )
    receipts = "\n\n".join(
        [
            col("receipt_line_id", "string"),
            col("receipt_number", "string"),
            col("po_line_id", "string"),
            col("received_date", "dateTime", fmt="yyyy-mm-dd", date=True),
            col("shift", "string"),
            col("qty_received", "int64", fmt="#,0", summarize="sum"),
            col("variance_reason", "string"),
            col("expiry_date", "dateTime", fmt="yyyy-mm-dd", date=True),
            col("batch_number", "string"),
            col("unit_cost_gbp", "double", fmt='"£"#,0.00'),
            m_partition(
                "Receipts",
                "receipts.csv",
                [
                    ("receipt_line_id", "type text"),
                    ("receipt_number", "type text"),
                    ("po_line_id", "type text"),
                    ("received_date", "type datetime"),
                    ("shift", "type text"),
                    ("qty_received", "Int64.Type"),
                    ("variance_reason", "type text"),
                    ("expiry_date", "type datetime"),
                    ("batch_number", "type text"),
                    ("unit_cost_gbp", "type number"),
                ],
                ["variance_reason"],
            ),
        ]
    )
    movements = "\n\n".join(
        [
            col("movement_id", "string"),
            col("movement_date", "dateTime", fmt="yyyy-mm-dd", date=True),
            col("sku_id", "string"),
            col("batch_number", "string"),
            col("expiry_date", "dateTime", fmt="yyyy-mm-dd", date=True),
            col("movement_type", "string"),
            col("qty", "int64", fmt="#,0", summarize="sum"),
            col("unit_cost_gbp", "double", fmt='"£"#,0.00'),
            col("location_code", "string"),
            col("supplier_id", "string"),
            col("reference_id", "string"),
            expiry,
            m_partition(
                "StockMovements",
                "stock_movements.csv",
                [
                    ("movement_id", "type text"),
                    ("movement_date", "type datetime"),
                    ("sku_id", "type text"),
                    ("batch_number", "type text"),
                    ("expiry_date", "type datetime"),
                    ("movement_type", "type text"),
                    ("qty", "Int64.Type"),
                    ("unit_cost_gbp", "type number"),
                    ("location_code", "type text"),
                    ("supplier_id", "type text"),
                    ("reference_id", "type text"),
                ],
            ),
        ]
    )
    params = "\n\n".join(
        [
            col("as_of_date", "dateTime", fmt="yyyy-mm-dd", date=True),
            col("period_start", "dateTime", fmt="yyyy-mm-dd", date=True),
            col("period_end", "dateTime", fmt="yyyy-mm-dd", date=True),
            col("short_dated_days", "int64", fmt="0"),
            col("site_code", "string"),
            m_partition(
                "ReportParameters",
                "report_parameters.csv",
                [
                    ("as_of_date", "type datetime"),
                    ("period_start", "type datetime"),
                    ("period_end", "type datetime"),
                    ("short_dated_days", "Int64.Type"),
                    ("site_code", "type text"),
                ],
            ),
        ]
    )
    dates = "\n\n".join(
        [
            col("Date", "dateTime", key=True, fmt="yyyy-mm-dd", date=True),
            (
                f"{T}partition Dates = calculated\n"
                f"{T}{T}mode: import\n"
                f"{T}{T}source = CALENDAR ( DATE ( 2025, 11, 1 ), DATE ( 2027, 3, 31 ) )\n"
            ),
        ]
    )
    money = '"£"#,0.00'
    pct = "0.00%"
    measures = "\n".join(
        [
            measure("Receipt Lines", "COUNTROWS ( Receipts )", "#,0", "Accuracy"),
            measure(
                "Conforming Lines",
                "COUNTROWS (\n"
                "    FILTER (\n"
                "        Receipts,\n"
                "        Receipts[qty_received] = RELATED ( PurchaseOrders[qty_ordered] )\n"
                "            && ISBLANK ( Receipts[variance_reason] )\n"
                "    )\n"
                ")",
                "#,0",
                "Accuracy",
            ),
            measure("Receipt Accuracy", "DIVIDE ( [Conforming Lines], [Receipt Lines] )", pct, "Accuracy"),
            measure(
                "Ordered Value",
                "SUMX (\n"
                "    Receipts,\n"
                "    RELATED ( PurchaseOrders[qty_ordered] ) * Receipts[unit_cost_gbp]\n"
                ")",
                money,
                "Value",
            ),
            measure(
                "Variance Value",
                "SUMX (\n"
                "    Receipts,\n"
                "    ABS ( RELATED ( PurchaseOrders[qty_ordered] ) - Receipts[qty_received] )\n"
                "        * Receipts[unit_cost_gbp]\n"
                ")",
                money,
                "Value",
            ),
            measure("Variance Rate", "DIVIDE ( [Variance Value], [Ordered Value] )", pct, "Value"),
            measure("Value at Risk", "[Variance Value]", money, "Value"),
            measure(
                "Rolling 4 Week Variance Rate",
                "VAR WindowEnd = MAX ( Dates[Date] )\n"
                "VAR WindowStart = WindowEnd - 27\n"
                "RETURN\n"
                "DIVIDE (\n"
                "    CALCULATE (\n"
                "        [Variance Value],\n"
                "        DATESBETWEEN ( Dates[Date], WindowStart, WindowEnd )\n"
                "    ),\n"
                "    CALCULATE (\n"
                "        [Ordered Value],\n"
                "        DATESBETWEEN ( Dates[Date], WindowStart, WindowEnd )\n"
                "    )\n"
                ")",
                pct,
                "Value",
            ),
            measure(
                "Variance Value WoW",
                "VAR CurrentValue = [Variance Value]\n"
                "VAR PriorValue =\n"
                "    CALCULATE (\n"
                "        [Variance Value],\n"
                "        DATEADD ( Dates[Date], -7, DAY )\n"
                "    )\n"
                "RETURN\n"
                "CurrentValue - PriorValue",
                money,
                "Value",
            ),
            measure(
                "Volume Rank",
                "RANKX (\n"
                "    ALL ( Suppliers[supplier_id] ),\n"
                "    [Receipt Lines],\n"
                "    ,\n"
                "    DESC,\n"
                "    SKIP\n"
                ")",
                "0",
                "Suppliers",
            ),
            measure(
                "Value Rank",
                "RANKX (\n"
                "    ALL ( Suppliers[supplier_id] ),\n"
                "    [Value at Risk],\n"
                "    ,\n"
                "    DESC,\n"
                "    SKIP\n"
                ")",
                "0",
                "Suppliers",
            ),
            measure(
                "Discrepancy Lines",
                "CALCULATE (\n"
                "    COUNTROWS ( Receipts ),\n"
                "    NOT ISBLANK ( Receipts[variance_reason] )\n"
                ")",
                "#,0",
                "Discrepancy",
            ),
            measure(
                "Reason Value Share",
                "DIVIDE (\n"
                "    [Variance Value],\n"
                "    CALCULATE (\n"
                "        [Variance Value],\n"
                "        ALL ( Receipts[variance_reason] ),\n"
                "        NOT ISBLANK ( Receipts[variance_reason] )\n"
                "    )\n"
                ")",
                pct,
                "Discrepancy",
            ),
            measure(
                "Never Arrived Lines",
                "VAR AsOf = MAX ( ReportParameters[as_of_date] )\n"
                "VAR ReceivedIds = VALUES ( Receipts[po_line_id] )\n"
                "RETURN\n"
                "COUNTROWS (\n"
                "    FILTER (\n"
                "        PurchaseOrders,\n"
                "        PurchaseOrders[expected_date] <= AsOf\n"
                "            && NOT ( PurchaseOrders[po_line_id] IN ReceivedIds )\n"
                "    )\n"
                ")",
                "#,0",
                "Discrepancy",
            ),
            measure(
                "Never Arrived Value",
                "VAR AsOf = MAX ( ReportParameters[as_of_date] )\n"
                "VAR ReceivedIds = VALUES ( Receipts[po_line_id] )\n"
                "RETURN\n"
                "SUMX (\n"
                "    FILTER (\n"
                "        PurchaseOrders,\n"
                "        PurchaseOrders[expected_date] <= AsOf\n"
                "            && NOT ( PurchaseOrders[po_line_id] IN ReceivedIds )\n"
                "    ),\n"
                "    PurchaseOrders[qty_ordered] * PurchaseOrders[unit_cost_gbp]\n"
                ")",
                money,
                "Discrepancy",
            ),
            measure(
                "On Hand Value",
                "SUMX (\n"
                "    SUMMARIZE (\n"
                "        StockMovements,\n"
                "        StockMovements[sku_id],\n"
                "        StockMovements[batch_number],\n"
                "        StockMovements[expiry_date]\n"
                "    ),\n"
                "    VAR Qty = CALCULATE ( SUM ( StockMovements[qty] ) )\n"
                "    VAR Cost = CALCULATE ( MAX ( StockMovements[unit_cost_gbp] ) )\n"
                "    RETURN IF ( Qty > 0, Qty * Cost, 0 )\n"
                ")",
                money,
                "Expiry",
            ),
            measure(
                "Short Dated Value",
                "SUMX (\n"
                "    SUMMARIZE (\n"
                "        StockMovements,\n"
                "        StockMovements[sku_id],\n"
                "        StockMovements[batch_number],\n"
                "        StockMovements[expiry_date]\n"
                "    ),\n"
                "    VAR Qty = CALCULATE ( SUM ( StockMovements[qty] ) )\n"
                "    VAR Cost = CALCULATE ( MAX ( StockMovements[unit_cost_gbp] ) )\n"
                "    VAR Expiry = MAX ( StockMovements[expiry_date] )\n"
                "    VAR Horizon = MAX ( ReportParameters[as_of_date] ) + MAX ( ReportParameters[short_dated_days] )\n"
                "    RETURN IF ( Qty > 0 && Expiry <= Horizon, Qty * Cost, 0 )\n"
                ")",
                money,
                "Expiry",
            ),
            measure(
                "Short Dated Exposure",
                "DIVIDE ( [Short Dated Value], [On Hand Value] )",
                pct,
                "Expiry",
            ),
            (
                f"{T}partition Measures = calculated\n"
                f"{T}{T}mode: import\n"
                f'{T}{T}source = ROW ( "Measure table", 1 )\n'
            ),
            (
                f"{T}column 'Measure table'\n"
                f"{T}{T}dataType: string\n"
                f"{T}{T}isHidden\n"
                f"{T}{T}lineageTag: {uid()}\n"
                f"{T}{T}summarizeBy: none\n"
                f"{T}{T}sourceColumn: 'Measure table'\n"
            ),
        ]
    )

    model = OUT / "Riverside.SemanticModel"
    write(model / "definition" / "tables" / "Suppliers.tmdl", table("Suppliers", suppliers))
    write(model / "definition" / "tables" / "Skus.tmdl", table("Skus", skus))
    write(model / "definition" / "tables" / "PurchaseOrders.tmdl", table("PurchaseOrders", orders))
    write(model / "definition" / "tables" / "Receipts.tmdl", table("Receipts", receipts))
    write(model / "definition" / "tables" / "StockMovements.tmdl", table("StockMovements", movements))
    write(model / "definition" / "tables" / "ReportParameters.tmdl", table("ReportParameters", params))
    write(model / "definition" / "tables" / "Dates.tmdl", table("Dates", dates, time=True))
    write(model / "definition" / "tables" / "Measures.tmdl", table("Measures", measures))

    write(
        model / "definition" / "database.tmdl",
        "database Riverside\n"
        f"{T}compatibilityLevel: 1604\n"
        f"{T}compatibilityMode: powerBI\n"
        f"{T}language: 1033\n",
    )
    write(
        model / "definition" / "model.tmdl",
        "model Model\n"
        f"{T}culture: en-GB\n"
        f"{T}defaultPowerBIDataSourceVersion: powerBI_V3\n"
        f"{T}sourceQueryCulture: en-GB\n"
        f"{T}dataAccessOptions\n"
        f"{T}{T}legacyRedirects\n"
        f"{T}{T}returnErrorValuesAsNull\n"
        "\n"
        'annotation PBI_QueryOrder = ["DataFolder","Suppliers","Skus","PurchaseOrders","Receipts","StockMovements","ReportParameters"]\n'
        "\n"
        "annotation __PBI_TimeIntelligenceEnabled = 1\n"
        "\n"
        "ref table Dates\n"
        "ref table Suppliers\n"
        "ref table Skus\n"
        "ref table PurchaseOrders\n"
        "ref table Receipts\n"
        "ref table StockMovements\n"
        "ref table ReportParameters\n"
        "ref table Measures\n",
    )
    write(
        model / "definition" / "expressions.tmdl",
        "expression DataFolder =\n"
        f'{T}{T}"C:\\\\inbound-accuracy\\\\data\\\\" meta [IsParameterQuery=true, Type="Text", IsParameterQueryRequired=true]\n'
        f"{T}lineageTag: {uid()}\n"
        "\n"
        f"{T}annotation PBI_ResultType = Text\n",
    )
    rels = [
        ("PurchaseOrders_supplier", "PurchaseOrders.supplier_id", "Suppliers.supplier_id", True),
        ("PurchaseOrders_sku", "PurchaseOrders.sku_id", "Skus.sku_id", True),
        ("Receipts_po_line", "Receipts.po_line_id", "PurchaseOrders.po_line_id", True),
        ("StockMovements_sku", "StockMovements.sku_id", "Skus.sku_id", True),
        ("StockMovements_supplier", "StockMovements.supplier_id", "Suppliers.supplier_id", True),
        ("Receipts_received_date", "Receipts.received_date", "Dates.Date", True),
        ("PurchaseOrders_order_date", "PurchaseOrders.order_date", "Dates.Date", False),
        ("PurchaseOrders_expected_date", "PurchaseOrders.expected_date", "Dates.Date", False),
        ("StockMovements_movement_date", "StockMovements.movement_date", "Dates.Date", False),
    ]
    rel_text = []
    for name, src, dst, active in rels:
        block = [f"relationship {name}", f"{T}fromColumn: {src}", f"{T}toColumn: {dst}"]
        if not active:
            block.append(f"{T}isActive: false")
        rel_text.append("\n".join(block))
    write(model / "definition" / "relationships.tmdl", "\n\n".join(rel_text) + "\n")
    write(
        model / "definition.pbism",
        json.dumps(
            {
                "$schema": "https://developer.microsoft.com/json-schemas/fabric/item/semanticModel/definitionProperties/1.0.0/schema.json",
                "version": "4.2",
                "settings": {},
            },
            indent=2,
        )
        + "\n",
    )
    write(model / ".platform", platform("SemanticModel", "Riverside", uid()))

    report = OUT / "Riverside.Report"
    write(
        report / "definition.pbir",
        json.dumps(
            {
                "$schema": "https://developer.microsoft.com/json-schemas/fabric/item/report/definitionProperties/2.0.0/schema.json",
                "version": "4.0",
                "datasetReference": {"byPath": {"path": "../Riverside.SemanticModel"}},
            },
            indent=2,
        )
        + "\n",
    )
    write(report / ".platform", platform("Report", "Riverside", uid()))
    write(
        report / "definition" / "version.json",
        json.dumps(
            {
                "$schema": "https://developer.microsoft.com/json-schemas/fabric/item/report/definition/versionMetadata/1.0.0/schema.json",
                "version": "2.0.0",
            },
            indent=2,
        )
        + "\n",
    )
    write(
        report / "definition" / "report.json",
        json.dumps(
            {
                "$schema": "https://developer.microsoft.com/json-schemas/fabric/item/report/definition/report/3.2.0/schema.json",
                "themeCollection": {
                    "baseTheme": {
                        "name": "CY26SU02",
                        "reportVersionAtImport": {"visual": "2.6.0", "report": "3.1.0", "page": "2.3.0"},
                        "type": "SharedResources",
                    }
                },
                "resourcePackages": [
                    {
                        "name": "SharedResources",
                        "type": "SharedResources",
                        "items": [{"name": "CY26SU02", "path": "BaseThemes/CY26SU02.json", "type": "BaseTheme"}],
                    }
                ],
                "settings": {
                    "useStylableVisualContainerHeader": True,
                    "exportDataMode": "AllowSummarized",
                    "defaultDrillFilterOtherVisuals": True,
                    "allowChangeFilterTypes": True,
                    "useEnhancedTooltips": True,
                },
            },
            indent=2,
        )
        + "\n",
    )
    pages = [
        ("a1b2c3d4e5f607182930", "Overview"),
        ("b2c3d4e5f607182930a1", "Suppliers"),
        ("c3d4e5f607182930a1b2", "Discrepancies"),
        ("d4e5f607182930a1b2c3", "Expiry"),
    ]
    write(
        report / "definition" / "pages" / "pages.json",
        json.dumps(
            {
                "$schema": "https://developer.microsoft.com/json-schemas/fabric/item/report/definition/pagesMetadata/1.0.0/schema.json",
                "pageOrder": [page_id for page_id, _ in pages],
                "activePageName": pages[0][0],
            },
            indent=2,
        )
        + "\n",
    )
    for page_id, title in pages:
        write(
            report / "definition" / "pages" / page_id / "page.json",
            json.dumps(
                {
                    "$schema": "https://developer.microsoft.com/json-schemas/fabric/item/report/definition/page/2.1.0/schema.json",
                    "name": page_id,
                    "displayName": title,
                    "displayOption": "FitToPage",
                    "height": 720,
                    "width": 1280,
                },
                indent=2,
            )
            + "\n",
        )
    overview = pages[0][0]
    cards = [
        ("e5f607182930a1b2c3d4", "Receipt Lines", 24, 24),
        ("f607182930a1b2c3d4e5", "Receipt Accuracy", 334, 24),
        ("07182930a1b2c3d4e5f6", "Variance Value", 644, 24),
        ("182930a1b2c3d4e5f607", "Short Dated Exposure", 954, 24),
    ]
    for visual_id, measure_name, x, y in cards:
        write(
            report / "definition" / "pages" / overview / "visuals" / visual_id / "visual.json",
            json.dumps(card(visual_id, measure_name, x, y), indent=2) + "\n",
        )
    write(
        OUT / "Riverside.pbip",
        json.dumps(
            {
                "$schema": "https://developer.microsoft.com/json-schemas/fabric/pbip/pbipProperties/1.0.0/schema.json",
                "version": "1.0",
                "artifacts": [{"report": {"path": "Riverside.Report"}}],
                "settings": {"enableAutoRecovery": True},
            },
            indent=2,
        )
        + "\n",
    )
    write(
        OUT / ".gitignore",
        "**/.pbi/localSettings.json\n**/.pbi/cache.abf\n**/.pbi/editorSettings.json\n**/.pbi/unappliedChanges.json\n",
    )
    print(OUT)


if __name__ == "__main__":
    main()
