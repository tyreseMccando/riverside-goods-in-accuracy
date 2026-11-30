"""Local reader for the Riverside DC pack. Stdlib only.

    python3 analysis/serve.py

Serves the project root. Markdown and SQL open as pages. The dashboard is the
HTML file already in dashboard/.
"""

from __future__ import annotations

import html
import re
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import unquote, urlparse

ROOT = Path(__file__).resolve().parents[1]
HOST = "127.0.0.1"
PORT = 8080

PAGES = [
    ("Dashboard", "/dashboard/dashboard.html", "Four pages: overview, suppliers, discrepancies, expiry."),
    ("Findings memo", "/memo/findings-memo.md", "Three recommendations, each with a figure."),
    ("Four-page report", "/report/four-page-report.md", "Operations, suppliers, Pareto, expiry."),
    ("README", "/README.md", "Definitions, how to reproduce, the Power BI gap."),
    ("CV bullets", "/cv-bullets.md", "Three bullets using the counts in this extract."),
    ("Simulation notes", "/data/SIMULATION_NOTES.md", "How the synthetic goods-in layer was built."),
]

QUERIES = [
    ("01 Receipt accuracy", "/queries/01_receipt_accuracy.sql"),
    ("02 Variance value", "/queries/02_variance_value.sql"),
    ("03 Discrepancy mix", "/queries/03_discrepancy_mix.sql"),
    ("04 Supplier scorecard", "/queries/04_supplier_scorecard.sql"),
    ("05 Short-dated exposure", "/queries/05_short_dated_exposure.sql"),
    ("Schema", "/sql/schema.sql"),
]


def esc(value: str) -> str:
    return html.escape(value, quote=True)


def inline(text: str) -> str:
    text = esc(text)
    text = re.sub(r"`([^`]+)`", r"<code>\1</code>", text)
    text = re.sub(r"\*\*([^*]+)\*\*", r"<strong>\1</strong>", text)
    text = re.sub(r"\[([^\]]+)\]\(([^)]+)\)", r'<a href="\2">\1</a>', text)
    return text


def render_markdown(text: str) -> str:
    lines = text.replace("\r\n", "\n").split("\n")
    out: list[str] = []
    i = 0
    while i < len(lines):
        line = lines[i]
        if line.startswith("```"):
            fence: list[str] = []
            i += 1
            while i < len(lines) and not lines[i].startswith("```"):
                fence.append(lines[i])
                i += 1
            out.append("<pre><code>" + esc("\n".join(fence)) + "</code></pre>")
            i += 1
            continue
        if "|" in line and i + 1 < len(lines) and re.match(r"^\s*\|?\s*-+", lines[i + 1]):
            rows = []
            while i < len(lines) and "|" in lines[i]:
                cells = [cell.strip() for cell in lines[i].strip().strip("|").split("|")]
                rows.append(cells)
                i += 1
            head, body = rows[0], rows[2:]
            thead = "".join(f"<th>{inline(cell)}</th>" for cell in head)
            tbody = "".join(
                "<tr>" + "".join(f"<td>{inline(cell)}</td>" for cell in row) + "</tr>"
                for row in body
            )
            out.append(f"<table><thead><tr>{thead}</tr></thead><tbody>{tbody}</tbody></table>")
            continue
        if line.startswith("#"):
            level = len(line) - len(line.lstrip("#"))
            level = min(level, 4)
            out.append(f"<h{level}>{inline(line[level:].strip())}</h{level}>")
            i += 1
            continue
        if re.match(r"^\s*[-*] ", line):
            items = []
            while i < len(lines) and re.match(r"^\s*[-*] ", lines[i]):
                items.append("<li>" + inline(re.sub(r"^\s*[-*] ", "", lines[i])) + "</li>")
                i += 1
            out.append("<ul>" + "".join(items) + "</ul>")
            continue
        if re.match(r"^\s*\d+\. ", line):
            items = []
            while i < len(lines) and re.match(r"^\s*\d+\. ", lines[i]):
                items.append("<li>" + inline(re.sub(r"^\s*\d+\. ", "", lines[i])) + "</li>")
                i += 1
            out.append("<ol>" + "".join(items) + "</ol>")
            continue
        if not line.strip():
            i += 1
            continue
        para = [line.strip()]
        i += 1
        while i < len(lines) and lines[i].strip() and not lines[i].startswith(("#", "```", "|", "- ", "* ")) and not re.match(r"^\s*\d+\. ", lines[i]):
            para.append(lines[i].strip())
            i += 1
        out.append("<p>" + inline(" ".join(para)) + "</p>")
    return "\n".join(out)


STYLE = """
:root { --paper:#efeae1; --card:#fbf8f3; --ink:#1d1915; --muted:#5e574d; --line:#ddd4c6; --pine:#173430; --pine-2:#0f5c56; }
* { box-sizing: border-box; }
body { margin:0; background:var(--paper); color:var(--ink); font:16px/1.5 "Avenir Next","Segoe UI",Helvetica,Arial,sans-serif; }
header { background:var(--pine); color:#f6f1e7; padding:22px 28px 16px; }
header a { color:#f6f1e7; text-decoration:none; }
.eyebrow { letter-spacing:.12em; text-transform:uppercase; font-size:11px; color:#d7c7a4; margin:0 0 6px; }
h1, h2, h3, h4 { font-family:Palatino,"Iowan Old Style",Georgia,serif; font-weight:500; line-height:1.2; }
header h1 { margin:0; font-size:32px; }
header p { margin:8px 0 0; color:#e4dccf; }
main { max-width:920px; margin:0 auto; padding:28px 22px 64px; }
.grid { display:grid; gap:12px; }
a.card { display:block; background:var(--card); border:1px solid var(--line); border-radius:8px; padding:14px 16px; color:inherit; text-decoration:none; }
a.card strong { display:block; font-size:18px; }
a.card span { color:var(--muted); }
h2.section { margin:28px 0 10px; font-size:22px; }
ul.plain { list-style:none; padding:0; margin:0; }
ul.plain li { margin:6px 0; }
ul.plain a { color:var(--pine-2); }
article h1 { font-size:34px; margin-top:0; }
article h2 { font-size:26px; margin-top:1.4em; }
article table { width:100%; border-collapse:collapse; font-size:14px; font-variant-numeric:tabular-nums; margin:12px 0 18px; background:var(--card); }
article th, article td { border-bottom:1px solid var(--line); padding:6px 8px; text-align:left; vertical-align:top; }
article th { color:var(--muted); font-size:11px; letter-spacing:.04em; text-transform:uppercase; }
article code { font-family:ui-monospace,SFMono-Regular,Menlo,Consolas,monospace; font-size:.92em; }
article pre { background:#173430; color:#f6f1e7; padding:14px 16px; overflow:auto; border-radius:8px; }
article pre code { color:inherit; }
.banner { background:#f3e2c4; color:#6a4b12; padding:8px 28px; font-size:13px; }
"""


def shell(title: str, body: str) -> bytes:
    page = f"""<!DOCTYPE html>
<html lang="en-GB">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{esc(title)}</title>
<style>{STYLE}</style>
</head>
<body>
<header>
  <p class="eyebrow"><a href="/">Riverside DC</a> · Helix Gate Logistics</p>
  <h1>{esc(title)}</h1>
</header>
<div class="banner">Simulated goods-in layer. Fictional distribution centre. Figures match the PostgreSQL measures.</div>
<main>{body}</main>
</body>
</html>
"""
    return page.encode()


def index_body() -> str:
    cards = "".join(
        f'<a class="card" href="{esc(href)}"><strong>{esc(title)}</strong><span>{esc(blurb)}</span></a>'
        for title, href, blurb in PAGES
    )
    queries = "".join(f'<li><a href="{esc(href)}">{esc(title)}</a></li>' for title, href in QUERIES)
    return (
        "<p>Everything in the pack. The dashboard is the four-page view. The memo, report and notes open here as pages.</p>"
        f'<div class="grid">{cards}</div>'
        '<h2 class="section">SQL</h2>'
        f'<ul class="plain">{queries}</ul>'
        '<h2 class="section">Files</h2>'
        '<ul class="plain">'
        '<li><a href="/data/">Data CSVs</a></li>'
        '<li><a href="/outputs/">Measure outputs</a></li>'
        '<li><a href="/analysis/">Python</a></li>'
        "</ul>"
    )


class Handler(BaseHTTPRequestHandler):
    def do_GET(self) -> None:  # noqa: N802
        path = unquote(urlparse(self.path).path)
        if path == "/":
            self._send(200, "text/html; charset=utf-8", shell("Inbound accuracy", index_body()))
            return
        target = (ROOT / path.lstrip("/")).resolve()
        if ROOT not in target.parents and target != ROOT:
            self.send_error(403)
            return
        if target.is_dir():
            self._send(200, "text/html; charset=utf-8", self._listing(target, path))
            return
        if not target.is_file():
            self.send_error(404)
            return
        if target.suffix == ".md":
            title = target.stem.replace("-", " ")
            body = "<article>" + render_markdown(target.read_text()) + "</article>"
            self._send(200, "text/html; charset=utf-8", shell(title, body))
            return
        if target.suffix == ".sql":
            body = "<article><pre><code>" + esc(target.read_text()) + "</code></pre></article>"
            self._send(200, "text/html; charset=utf-8", shell(target.name, body))
            return
        kind = {
            ".html": "text/html; charset=utf-8",
            ".css": "text/css; charset=utf-8",
            ".js": "text/javascript; charset=utf-8",
            ".csv": "text/csv; charset=utf-8",
            ".json": "application/json; charset=utf-8",
            ".txt": "text/plain; charset=utf-8",
            ".py": "text/plain; charset=utf-8",
        }.get(target.suffix, "application/octet-stream")
        self._send(200, kind, target.read_bytes())

    def _listing(self, folder: Path, path: str) -> bytes:
        rows = []
        parent = str(Path(path).parent)
        if parent == ".":
            parent = "/"
        rows.append(f'<li><a href="{esc(parent if parent.endswith("/") else parent + "/")}">..</a></li>')
        for child in sorted(folder.iterdir(), key=lambda item: (not item.is_dir(), item.name.lower())):
            name = child.name + ("/" if child.is_dir() else "")
            href = path.rstrip("/") + "/" + child.name + ("/" if child.is_dir() else "")
            rows.append(f'<li><a href="{esc(href)}">{esc(name)}</a></li>')
        title = path.strip("/") or "files"
        return shell(title, "<ul class='plain'>" + "".join(rows) + "</ul>")

    def _send(self, status: int, content_type: str, payload: bytes) -> None:
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)

    def log_message(self, fmt: str, *args) -> None:
        print(f"{self.address_string()} {fmt % args}")


def main() -> None:
    server = ThreadingHTTPServer((HOST, PORT), Handler)
    print(f"serving {ROOT} at http://{HOST}:{PORT}/", flush=True)
    server.serve_forever()


if __name__ == "__main__":
    main()
