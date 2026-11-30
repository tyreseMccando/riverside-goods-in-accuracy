"""Write the self-contained four-page HTML dashboard from the reconciled measures."""

from __future__ import annotations

from common import DASH, comma, gbp, pct, uk_short

CSS = """
:root {
  --paper: #efeae1;
  --card: #fbf8f3;
  --ink: #1d1915;
  --muted: #5e574d;
  --line: #ddd4c6;
  --pine: #173430;
  --pine-2: #0f5c56;
  --rust: #8e3424;
  --gold: #8a5d12;
  --good: #1d6b45;
  --wash: #f3e6dc;
}
* { box-sizing: border-box; }
html { scroll-behavior: smooth; }
body {
  margin: 0;
  background: var(--paper);
  color: var(--ink);
  font: 15px/1.45 "Avenir Next", "Segoe UI", "Helvetica Neue", Helvetica, Arial, sans-serif;
}
a { color: inherit; }
header.top {
  background: var(--pine);
  color: #f6f1e7;
  padding: 22px 28px 18px;
}
.brand {
  display: flex;
  justify-content: space-between;
  gap: 16px;
  align-items: end;
  max-width: 1120px;
  margin: 0 auto;
}
.mark {
  width: 36px; height: 36px;
  border: 1px solid #d7c7a4;
  display: grid; place-items: center;
  font-family: Palatino, "Iowan Old Style", Georgia, serif;
  letter-spacing: 0.04em;
  margin-bottom: 8px;
}
h1 {
  font-family: Palatino, "Iowan Old Style", "Palatino Linotype", Georgia, serif;
  font-weight: 500;
  font-size: 34px;
  line-height: 1;
  margin: 0;
}
.eyebrow { letter-spacing: 0.12em; text-transform: uppercase; font-size: 11px; color: #d7c7a4; margin: 0 0 6px; }
.sub { margin: 8px 0 0; color: #e4dccf; max-width: 640px; }
nav { display: flex; gap: 8px; flex-wrap: wrap; margin-top: 16px; max-width: 1120px; margin-left: auto; margin-right: auto; }
nav a {
  text-decoration: none;
  border: 1px solid #3e615c;
  padding: 6px 10px;
  border-radius: 999px;
  font-size: 13px;
}
nav a:hover, nav a:focus { background: #24564f; }
.banner {
  background: #f3e2c4;
  color: #6a4b12;
  padding: 8px 28px;
  font-size: 13px;
}
main { max-width: 1120px; margin: 0 auto; padding: 22px 28px 48px; }
.page h2 {
  font-family: Palatino, "Iowan Old Style", Georgia, serif;
  font-weight: 500;
  font-size: 28px;
  margin: 8px 0 4px;
}
.lede { color: var(--muted); margin-top: 0; max-width: 760px; }
.kpis { display: grid; grid-template-columns: repeat(4, 1fr); gap: 12px; margin: 16px 0; }
.kpi, .card {
  background: var(--card);
  border: 1px solid var(--line);
  border-radius: 8px;
  padding: 12px 14px;
}
.kpi span, .muted { color: var(--muted); font-size: 12px; letter-spacing: 0.04em; text-transform: uppercase; }
.kpi strong {
  display: block;
  margin-top: 4px;
  font-family: Palatino, Georgia, serif;
  font-size: 28px;
  font-weight: 500;
  font-variant-numeric: tabular-nums;
}
.kpi em { font-style: normal; color: var(--muted); font-size: 12px; }
.grid-2 { display: grid; grid-template-columns: 1.4fr 0.8fr; gap: 12px; }
.card h3 { margin: 0 0 8px; font-size: 16px; }
table { width: 100%; border-collapse: collapse; font-variant-numeric: tabular-nums; font-size: 13px; }
th, td { padding: 6px 8px; border-bottom: 1px solid var(--line); text-align: left; vertical-align: baseline; }
th { color: var(--muted); font-weight: 600; font-size: 11px; letter-spacing: 0.04em; text-transform: uppercase; }
td.num, th.num { text-align: right; }
tr.hot td { background: var(--wash); }
.scroll { overflow-x: auto; }
footer.note { color: var(--muted); font-size: 12px; margin-top: 14px; }
.page { display: none; }
#overview { display: block; }
body:has(#suppliers:target) .page,
body:has(#discrepancies:target) .page,
body:has(#expiry:target) .page,
body:has(#overview:target) .page { display: none; }
body:has(#overview:target) #overview,
body:has(#suppliers:target) #suppliers,
body:has(#discrepancies:target) #discrepancies,
body:has(#expiry:target) #expiry { display: block; }
svg { width: 100%; height: auto; display: block; }
.legend { display: flex; gap: 14px; font-size: 12px; color: var(--muted); margin: 4px 0 8px; }
.swatch { display: inline-block; width: 10px; height: 10px; margin-right: 4px; vertical-align: -1px; }
details { margin-top: 8px; }
summary { cursor: pointer; }
@media (max-width: 860px) {
  .kpis, .grid-2 { grid-template-columns: 1fr; }
  header.top, .banner, main { padding-left: 16px; padding-right: 16px; }
}
@media print {
  .page { display: block !important; break-after: page; }
  nav, .banner { display: none; }
  header.top { break-after: avoid; }
  body { background: white; }
}
"""


def esc(value) -> str:
    return (
        str(value)
        .replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
        .replace('"', "&quot;")
    )


def _trend(weeks: list[dict]) -> str:
    width, height = 760, 280
    left, right, top, bottom = 52, 44, 16, 42
    plot_w = width - left - right
    plot_h = height - top - bottom
    values = [float(row["variance_value"]) for row in weeks]
    accs = [float(row["receipt_accuracy"]) for row in weeks]
    vmax = max(values) * 1.18
    amin, amax = 0.90, 0.965
    count = len(weeks)

    def x_pos(index: int) -> float:
        return left + (index + 0.5) * plot_w / count

    def y_val(value: float) -> float:
        return top + plot_h - (value / vmax) * plot_h

    def y_acc(value: float) -> float:
        clamped = min(amax, max(amin, value))
        return top + plot_h - ((clamped - amin) / (amax - amin)) * plot_h

    parts = [
        f'<svg viewBox="0 0 {width} {height}" role="img" aria-label="13-week variance value and receipt accuracy">',
        f'<rect x="0" y="0" width="{width}" height="{height}" fill="#fbf8f3"/>',
    ]
    for step in range(4):
        value = vmax * step / 3
        y_pos = y_val(value)
        parts.append(f'<line x1="{left}" y1="{y_pos:.1f}" x2="{width - right}" y2="{y_pos:.1f}" stroke="#eee6da"/>')
        parts.append(f'<text x="{left - 8}" y="{y_pos + 4:.1f}" text-anchor="end" font-size="10" fill="#5e574d">£{value/1000:.1f}k</text>')
    bar_w = plot_w / count * 0.58
    for index, row in enumerate(weeks):
        y_pos = y_val(values[index])
        label = esc(f"Week of {uk_short(row['week_start'])}: variance {gbp(row['variance_value'])}, accuracy {pct(row['receipt_accuracy'], 2)}")
        parts.append(
            f'<rect x="{x_pos(index) - bar_w / 2:.1f}" y="{y_pos:.1f}" width="{bar_w:.1f}" '
            f'height="{top + plot_h - y_pos:.1f}" fill="#8e3424" opacity="0.88"><title>{label}</title></rect>'
        )
        if index % 2 == 0:
            parts.append(
                f'<text x="{x_pos(index):.1f}" y="{height - 16}" text-anchor="middle" font-size="10" fill="#5e574d">'
                f'{esc(uk_short(row["week_start"])[:-5])}</text>'
            )
    points = " ".join(f"{x_pos(index):.1f},{y_acc(accs[index]):.1f}" for index in range(count))
    parts.append(f'<polyline fill="none" stroke="#0f5c56" stroke-width="2.2" points="{points}"/>')
    for index, acc in enumerate(accs):
        parts.append(f'<circle cx="{x_pos(index):.1f}" cy="{y_acc(acc):.1f}" r="3" fill="#0f5c56"/>')
    parts.append(f'<text x="{width - right}" y="14" text-anchor="end" font-size="10" fill="#0f5c56">Accuracy, scale 90–96.5%</text>')
    parts.append("</svg>")
    return "\n".join(parts)


def _pareto(reasons: list[dict]) -> str:
    width, height = 760, 280
    left, right, top, bottom = 56, 42, 16, 48
    plot_w = width - left - right
    plot_h = height - top - bottom
    vmax = float(max(row["variance_value"] for row in reasons)) * 1.15
    count = len(reasons)

    def x_pos(index: int) -> float:
        return left + (index + 0.5) * plot_w / count

    def y_val(value: float) -> float:
        return top + plot_h - (value / vmax) * plot_h

    def y_share(share: float) -> float:
        return top + plot_h - share * plot_h

    parts = [
        f'<svg viewBox="0 0 {width} {height}" role="img" aria-label="Pareto of variance value by discrepancy reason">',
        f'<rect width="{width}" height="{height}" fill="#fbf8f3"/>',
    ]
    bar_w = plot_w / count * 0.56
    for index, row in enumerate(reasons):
        value = float(row["variance_value"])
        y_pos = y_val(value)
        parts.append(
            f'<rect x="{x_pos(index) - bar_w / 2:.1f}" y="{y_pos:.1f}" width="{bar_w:.1f}" '
            f'height="{top + plot_h - y_pos:.1f}" fill="#8e3424"><title>{esc(row["variance_reason"])}: {esc(gbp(row["variance_value"]))}</title></rect>'
        )
        parts.append(
            f'<text x="{x_pos(index):.1f}" y="{height - 18}" text-anchor="middle" font-size="11" fill="#1d1915">{esc(row["variance_reason"])}</text>'
        )
    points = " ".join(
        f"{x_pos(index):.1f},{y_share(float(row['cumulative_value_share'])):.1f}"
        for index, row in enumerate(reasons)
    )
    parts.append(f'<polyline fill="none" stroke="#0f5c56" stroke-width="2.2" points="{points}"/>')
    for index, row in enumerate(reasons):
        parts.append(
            f'<circle cx="{x_pos(index):.1f}" cy="{y_share(float(row["cumulative_value_share"])):.1f}" r="3.5" fill="#0f5c56"/>'
        )
    parts.append('<text x="70" y="28" font-size="10" fill="#0f5c56">Cumulative share of variance value</text>')
    parts.append("</svg>")
    return "\n".join(parts)


def _expiry(buckets: list[dict]) -> str:
    width, height = 760, 260
    left, right, top = 110, 120, 12
    row_h = 36
    vmax = float(max(row["stock_value"] for row in buckets) or 1)
    parts = [
        f'<svg viewBox="0 0 {width} {height}" role="img" aria-label="On-hand stock value by expiry bucket">',
        f'<rect width="{width}" height="{height}" fill="#fbf8f3"/>',
    ]
    for index, row in enumerate(buckets):
        y_pos = top + index * row_h
        length = (float(row["stock_value"]) / vmax) * (width - left - right)
        colour = "#8e3424" if row["sort_key"] <= 3 else "#0f5c56"
        parts.append(f'<text x="{left - 8}" y="{y_pos + 16}" text-anchor="end" font-size="12" fill="#1d1915">{esc(row["expiry_bucket"])}</text>')
        parts.append(f'<rect x="{left}" y="{y_pos + 4}" width="{length:.1f}" height="16" fill="{colour}" opacity="0.9"/>')
        parts.append(
            f'<text x="{left + length + 8:.1f}" y="{y_pos + 16}" font-size="12" fill="#5e574d">{esc(gbp(row["stock_value"]))}</text>'
        )
    parts.append("</svg>")
    return "\n".join(parts)


def _scatter(suppliers: list[dict]) -> str:
    width, height = 760, 340
    left, right, top, bottom = 52, 20, 16, 40
    plot_w = width - left - right
    plot_h = height - top - bottom
    max_lines = max(row["receipt_lines"] for row in suppliers)
    min_acc, max_acc = 0.64, 1.0
    max_value = max(float(row["value_at_risk"]) for row in suppliers) or 1

    def x_pos(lines: int) -> float:
        return left + (lines / max_lines) * plot_w

    def y_pos(acc: float) -> float:
        return top + plot_h - ((acc - min_acc) / (max_acc - min_acc)) * plot_h

    parts = [
        f'<svg viewBox="0 0 {width} {height}" role="img" aria-label="Supplier volume against receipt accuracy">',
        f'<rect width="{width}" height="{height}" fill="#fbf8f3"/>',
    ]
    for acc in (0.70, 0.80, 0.90, 0.95):
        y_line = y_pos(acc)
        parts.append(f'<line x1="{left}" y1="{y_line:.1f}" x2="{width - right}" y2="{y_line:.1f}" stroke="#eee6da"/>')
        parts.append(f'<text x="{left - 6}" y="{y_line + 3:.1f}" text-anchor="end" font-size="10" fill="#5e574d">{int(acc * 100)}%</text>')
    labelled = set()
    for row in suppliers:
        if row["value_rank"] <= 3 or row["volume_rank"] == 2:
            labelled.add(row["supplier_id"])
    weakest = min(suppliers, key=lambda row: (row["receipt_accuracy"], row["receipt_lines"]))
    labelled.add(weakest["supplier_id"])
    for row in suppliers:
        radius = 5 + 14 * (float(row["value_at_risk"]) / max_value) ** 0.5
        colour = "#8e3424" if row["value_rank"] <= 3 else "#0f5c56"
        cx, cy = x_pos(row["receipt_lines"]), y_pos(float(row["receipt_accuracy"]))
        title = esc(f"{row['supplier_name']}: {row['receipt_lines']} lines, accuracy {pct(row['receipt_accuracy'], 2)}, {gbp(row['value_at_risk'])}")
        parts.append(f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="{radius:.1f}" fill="{colour}" opacity="0.8"><title>{title}</title></circle>')
        if row["supplier_id"] in labelled:
            if cx > left + plot_w * 0.68:
                parts.append(
                    f'<text x="{cx - radius - 4:.1f}" y="{cy - 6:.1f}" text-anchor="end" font-size="11" fill="#1d1915">{esc(row["supplier_name"])}</text>'
                )
            else:
                parts.append(
                    f'<text x="{cx + radius + 4:.1f}" y="{cy - 6:.1f}" font-size="11" fill="#1d1915">{esc(row["supplier_name"])}</text>'
                )
    parts.append(f'<text x="{width / 2:.0f}" y="{height - 8}" text-anchor="middle" font-size="11" fill="#5e574d">Receipt lines</text>')
    parts.append("</svg>")
    return "\n".join(parts)


def _rows(headers: list[tuple[str, str, str]], records: list[dict], hot=None) -> str:
    head = "".join(f'<th class="{kind}">{esc(label)}</th>' for _key, label, kind in headers)
    body = []
    for record in records:
        cells = []
        for key, _label, kind in headers:
            cells.append(f'<td class="{kind}">{record[key]}</td>')
        klass = ' class="hot"' if hot and hot(record) else ""
        body.append(f"<tr{klass}>{''.join(cells)}</tr>")
    return f"<table><thead><tr>{head}</tr></thead><tbody>{''.join(body)}</tbody></table>"


def write(kpis: dict) -> None:
    DASH.mkdir(parents=True, exist_ok=True)
    weeks = kpis["weeks"][-13:]
    week_records = []
    for row in weeks:
        week_records.append({
            "week": esc(uk_short(row["week_start"])),
            "lines": comma(row["receipt_lines"]),
            "accuracy": pct(row["receipt_accuracy"], 2),
            "variance": gbp(row["variance_value"]),
            "rolling": pct(row["rolling_4w_variance_rate"], 2),
            "wow": gbp(row["variance_value_wow"]) if row["variance_value_wow"] is not None else "",
        })
    shift_records = []
    for row in kpis["shifts"]:
        shift_records.append({
            "shift": esc(row["shift"]),
            "lines": comma(row["receipt_lines"]),
            "line_share": pct(row["line_share"]),
            "accuracy": pct(row["receipt_accuracy"], 2),
            "variance": gbp(row["variance_value"]),
            "value_share": pct(row["value_share"]),
        })
    supplier_records = []
    for row in kpis["suppliers"]:
        supplier_records.append({
            "volume_rank": str(row["volume_rank"]),
            "value_rank": str(row["value_rank"]),
            "name": esc(row["supplier_name"]),
            "type": esc(row["supplier_type"]),
            "lines": comma(row["receipt_lines"]),
            "accuracy": pct(row["receipt_accuracy"], 2),
            "risk": gbp(row["value_at_risk"]),
            "rate": pct(row["variance_rate"], 2),
            "miss": gbp(row["never_arrived_value"]),
            "_hot": row["value_rank"] <= 3,
        })
    reason_records = []
    for row in kpis["reasons"]:
        reason_records.append({
            "reason": esc(row["variance_reason"]),
            "lines": comma(row["lines"]),
            "line_share": pct(row["line_share"]),
            "variance": gbp(row["variance_value"]),
            "value_share": pct(row["value_share"]),
            "cumulative": pct(row["cumulative_value_share"]),
        })
    drill_records = []
    for row in kpis["drill"]:
        drill_records.append({
            "date": esc(uk_short(row["received_date"])),
            "shift": esc(row["shift"]),
            "supplier": esc(row["supplier_name"]),
            "sku": esc(row["sku_name"]),
            "reason": esc(row["variance_reason"] or ""),
            "ordered": comma(row["qty_ordered"]),
            "received": comma(row["qty_received"]),
            "variance": gbp(row["variance_value"]),
        })
    bucket_records = []
    for row in kpis["expiry_buckets"]:
        bucket_records.append({
            "bucket": esc(row["expiry_bucket"]),
            "units": comma(row["units"]),
            "value": gbp(row["stock_value"]),
            "share": pct(row["value_share"]),
            "_hot": row["sort_key"] <= 3,
        })
    short_supplier_records = []
    for row in kpis["top_short_suppliers"]:
        short_supplier_records.append({
            "name": esc(row["supplier_name"]),
            "units": comma(row["units"]),
            "value": gbp(row["stock_value"]),
            "share": pct(row["stock_value"] / kpis["short_dated_value"]),
        })
    short_sku_records = []
    for row in kpis["top_short_skus"]:
        short_sku_records.append({
            "sku": esc(row["sku_name"]),
            "storage": esc(row["storage_condition"]),
            "units": comma(row["units"]),
            "value": gbp(row["stock_value"]),
            "expiry": esc(uk_short(row["nearest_expiry"])),
        })
    detail_blocks = []
    for reason in kpis["reasons"]:
        lines = []
        for row in kpis["drill_by_reason"][reason["variance_reason"]]:
            lines.append(
                "<tr>"
                f"<td>{esc(uk_short(row['received_date']))}</td>"
                f"<td>{esc(row['shift'])}</td>"
                f"<td>{esc(row['supplier_name'])}</td>"
                f"<td>{esc(row['sku_name'])}</td>"
                f"<td class='num'>{comma(row['qty_ordered'])}</td>"
                f"<td class='num'>{comma(row['qty_received'])}</td>"
                f"<td class='num'>{gbp(row['variance_value'])}</td>"
                "</tr>"
            )
        detail_blocks.append(
            f"<details><summary>{esc(reason['variance_reason'].title())} — largest lines</summary>"
            "<table><thead><tr><th>Date</th><th>Shift</th><th>Supplier</th><th>SKU</th>"
            "<th class='num'>Ordered</th><th class='num'>Received</th><th class='num'>Variance</th></tr></thead>"
            f"<tbody>{''.join(lines)}</tbody></table></details>"
        )

    def hot_rank(record):
        return record.get("_hot")

    body = f"""
<header class="top">
  <div class="brand">
    <div>
      <div class="mark">HG</div>
      <p class="eyebrow">Helix Gate Logistics · Riverside DC</p>
      <h1>Inbound accuracy</h1>
      <p class="sub">What non-conformance cost, where it started, and which suppliers and shifts to act on first. {esc(uk_short(kpis['period_start']))} – {esc(uk_short(kpis['period_end']))}.</p>
    </div>
  </div>
  <nav>
    <a href="#overview">1 Overview</a>
    <a href="#suppliers">2 Suppliers</a>
    <a href="#discrepancies">3 Discrepancies</a>
    <a href="#expiry">4 Expiry</a>
  </nav>
</header>
<div class="banner">Simulated goods-in layer. Fictional distribution centre. These figures are the reconciled PostgreSQL results, rendered here because Power BI Desktop is not on this machine. This file is not a .pbix.</div>
<main>
<section class="page" id="overview">
  <p class="eyebrow">Page 1 of 4</p>
  <h2>Operations overview</h2>
  <p class="lede">{comma(kpis['receipt_lines_n'])} receipt lines, {comma(kpis['suppliers_n'])} suppliers, {comma(kpis['skus_n'])} SKUs. Receipt accuracy is the share of lines with no quantity gap and no discrepancy code. Annual leakage is the absolute quantity gap priced at unit cost.</p>
  <div class="kpis">
    <div class="kpi"><span>Receipt accuracy</span><strong>{pct(kpis['receipt_accuracy'])}</strong><em>{comma(kpis['conforming_lines'])} of {comma(kpis['receipt_lines_n'])} lines</em></div>
    <div class="kpi"><span>Annual leakage</span><strong>{gbp(kpis['annual_leakage'])}</strong><em>{pct(kpis['variance_rate'])} of {gbp(kpis['ordered_value'])} ordered</em></div>
    <div class="kpi"><span>Top 3 suppliers</span><strong>{pct(kpis['top3_share'])}</strong><em>{gbp(kpis['top3_value'])} of variance value</em></div>
    <div class="kpi"><span>Inside 90 days</span><strong>{pct(kpis['short_dated_share'])}</strong><em>{gbp(kpis['short_dated_value'])} of on-hand value</em></div>
  </div>
  <div class="grid-2">
    <div class="card">
      <h3>Last 13 weeks</h3>
      <div class="legend"><span><i class="swatch" style="background:#8e3424"></i>Variance value</span><span><i class="swatch" style="background:#0f5c56"></i>Receipt accuracy</span></div>
      {_trend(weeks)}
    </div>
    <div class="card">
      <h3>Shift</h3>
      {_rows([
        ("shift", "Shift", "text"),
        ("lines", "Lines", "num"),
        ("line_share", "Share of lines", "num"),
        ("accuracy", "Accuracy", "num"),
        ("variance", "Variance value", "num"),
        ("value_share", "Share of value", "num"),
      ], shift_records)}
      <p class="lede">Night is {pct(kpis['night']['line_share'])} of lines and {pct(kpis['night']['value_share'])} of variance value. {comma(kpis['never_arrived_lines'])} due lines never arrived, worth {gbp(kpis['never_arrived_value'])}. {comma(kpis['open_lines'])} lines were still open on the as-of date.</p>
    </div>
  </div>
  <div class="card" style="margin-top:12px">
    {_rows([
      ("week", "Week of", "text"),
      ("lines", "Lines", "num"),
      ("accuracy", "Accuracy", "num"),
      ("variance", "Variance value", "num"),
      ("rolling", "Rolling 4-week rate", "num"),
      ("wow", "Week on week", "num"),
    ], week_records)}
  </div>
  <footer class="note">Rolling column is the four-week variance rate: variance value over the week and the three before it, divided by ordered value over the same weeks. Week-on-week is the change in that week’s variance value.</footer>
</section>
<section class="page" id="suppliers">
  <p class="eyebrow">Page 2 of 4</p>
  <h2>Supplier scorecard</h2>
  <p class="lede">The league table is ranked by receipt volume, matching the SQL <code>RANK</code>. Rust marks value-rank 1 to 3: the suppliers that hold the variance value. Bubble size is variance value.</p>
  <div class="card">{_scatter(kpis['suppliers'])}</div>
  <div class="card scroll" style="margin-top:12px">
    {_rows(
        [
            ("volume_rank", "Volume rank", "num"),
            ("value_rank", "Value rank", "num"),
            ("name", "Supplier", "text"),
            ("type", "Type", "text"),
            ("lines", "Lines", "num"),
            ("accuracy", "Accuracy", "num"),
            ("risk", "Value at risk", "num"),
            ("rate", "Rate", "num"),
            ("miss", "Undelivered", "num"),
        ],
        supplier_records,
        hot=hot_rank,
    )}
  </div>
  <footer class="note">Value at risk is the supplier’s variance value. “Undelivered” is the ordered value of due lines with no receipt. Accuracy uses receipt lines only.</footer>
</section>
<section class="page" id="discrepancies">
  <p class="eyebrow">Page 3 of 4</p>
  <h2>Discrepancy Pareto</h2>
  <p class="lede">{comma(kpis['variance_lines'])} lines carried a discrepancy code. The bars are variance value. The line is the cumulative share. Open a reason to see the largest receipt lines behind it.</p>
  <div class="card">
    <div class="legend"><span><i class="swatch" style="background:#8e3424"></i>Variance value</span><span><i class="swatch" style="background:#0f5c56"></i>Cumulative share</span></div>
    {_pareto(kpis['reasons'])}
  </div>
  <div class="card" style="margin-top:12px">
    {_rows([
      ("reason", "Reason", "text"),
      ("lines", "Lines", "num"),
      ("line_share", "Share of lines", "num"),
      ("variance", "Variance value", "num"),
      ("value_share", "Share of value", "num"),
      ("cumulative", "Cumulative value", "num"),
    ], reason_records)}
  </div>
  <div class="card scroll" style="margin-top:12px">
    <h3>Largest receipt lines</h3>
    {_rows([
      ("date", "Date", "text"),
      ("shift", "Shift", "text"),
      ("supplier", "Supplier", "text"),
      ("sku", "SKU", "text"),
      ("reason", "Reason", "text"),
      ("ordered", "Ordered", "num"),
      ("received", "Received", "num"),
      ("variance", "Variance value", "num"),
    ], drill_records)}
    {''.join(detail_blocks)}
  </div>
</section>
<section class="page" id="expiry">
  <p class="eyebrow">Page 4 of 4</p>
  <h2>Stock and expiry</h2>
  <p class="lede">On-hand value is the signed stock ledger at {esc(uk_short(kpis['as_of']))}. Short-dated means expiry on or before that date plus 90 days, so expired stock is included. Rust bars are inside the 90-day line.</p>
  <div class="kpis">
    <div class="kpi"><span>On-hand value</span><strong>{gbp(kpis['total_stock_value'])}</strong><em>{comma(kpis['on_hand_batches'])} batches</em></div>
    <div class="kpi"><span>Inside 90 days</span><strong>{gbp(kpis['short_dated_value'])}</strong><em>{pct(kpis['short_dated_share'])} of stock value</em></div>
    <div class="kpi"><span>Already expired</span><strong>{gbp(kpis['expired_value'])}</strong><em>inside the 90-day figure</em></div>
    <div class="kpi"><span>Cold chain, short-dated</span><strong>{pct(kpis['cold_short_share'])}</strong><em>cold chain is {pct(kpis['cold_stock_share'])} of all stock</em></div>
  </div>
  <div class="card">{_expiry(kpis['expiry_buckets'])}</div>
  <div class="grid-2" style="margin-top:12px">
    <div class="card">
      <h3>Buckets</h3>
      {_rows([
        ("bucket", "Bucket", "text"),
        ("units", "Units", "num"),
        ("value", "Stock value", "num"),
        ("share", "Share", "num"),
      ], bucket_records, hot=hot_rank)}
    </div>
    <div class="card">
      <h3>Suppliers holding the short-dated balance</h3>
      {_rows([
        ("name", "Supplier", "text"),
        ("units", "Units", "num"),
        ("value", "Short-dated value", "num"),
        ("share", "Share", "num"),
      ], short_supplier_records)}
    </div>
  </div>
  <div class="card scroll" style="margin-top:12px">
    <h3>Largest short-dated SKUs</h3>
    {_rows([
      ("sku", "SKU", "text"),
      ("storage", "Storage", "text"),
      ("units", "Units", "num"),
      ("value", "Stock value", "num"),
      ("expiry", "Nearest expiry", "text"),
    ], short_sku_records)}
  </div>
  <footer class="note">Goods-in fields on the receipt — variance reason, shift, expiry and unit cost — are simulated. The HTML does not call a database; the numbers were written in from the PostgreSQL reconciliation.</footer>
</section>
</main>
"""
    # Drop helper keys so they are not rendered as columns. They were not in headers.
    document = (
        "<!DOCTYPE html>\n<html lang=\"en-GB\">\n<head>\n"
        "<meta charset=\"utf-8\">\n"
        "<meta name=\"viewport\" content=\"width=device-width, initial-scale=1\">\n"
        "<title>Riverside DC inbound accuracy</title>\n<style>\n"
        + CSS
        + "\n</style>\n</head>\n<body>\n"
        + body
        + "\n</body>\n</html>\n"
    )
    (DASH / "dashboard.html").write_text(document)
