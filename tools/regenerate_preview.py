#!/usr/bin/env python3
"""Regenerate the static data in index.html from data/*.json.

Usage (from the project root):
    python3 tools/regenerate_preview.py

Standard library only. The design, layout and JavaScript in index.html are
preserved; only the embedded data (``const D = ...``), the pre-rendered
sections between ``<!--DATA:name-->`` markers, the category donut and the
embedded ER diagram image are refreshed. Running it twice in a row makes
no further change.
"""

from __future__ import annotations

import base64
import collections
import html
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA_FILES = [
    "products", "categories", "suppliers", "purchases",
    "sales", "stock_movements", "purchase_items", "sale_items",
]
COLORS = ["#7c8cf8", "#7fd1ae", "#f4b183", "#7cc7e8", "#c4a7e7", "#f2d38a"]


def esc(value: object) -> str:
    """Escape a value for safe insertion into HTML text/attributes."""
    return html.escape(str(value), quote=True)


def money(value: float) -> str:
    return "Rs. " + f"{value:,.0f}"


def status(product: dict) -> tuple[str, str]:
    """Return (label, badge class) for a product's stock status."""
    qty = product["quantity"]
    if qty == 0:
        return "Out of Stock", "low"
    if qty <= product["reorder_level"]:
        return "Low Stock", "low"
    return "In Stock", "ok"


def badge(product: dict) -> str:
    label, cls = status(product)
    return f'<span class="badge {cls}">{esc(label)}</span>'


def table(heads: list[str], rows: list[list[object]]) -> str:
    """Build a table; cells are escaped unless marked with ('raw', html)."""
    def cell(value: object) -> str:
        if isinstance(value, tuple) and value and value[0] == "raw":
            return str(value[1])
        return esc(value)

    head = "".join(f"<th>{esc(h)}</th>" for h in heads)
    body = "".join(
        "<tr>" + "".join(f"<td>{cell(c)}</td>" for c in row) + "</tr>"
        for row in rows
    )
    return f"<table><tr>{head}</tr>{body}</table>"


def load_data(root: Path) -> dict[str, list[dict]]:
    return {
        name: json.loads((root / "data" / f"{name}.json").read_text(encoding="utf-8"))
        for name in DATA_FILES
    }


def sections(data: dict[str, list[dict]]) -> dict[str, str]:
    products = data["products"]
    cat_name = {c["category_id"]: c["category_name"] for c in data["categories"]}
    sup_name = {s["supplier_id"]: s["supplier_name"] for s in data["suppliers"]}
    prod_name = {p["product_id"]: p["product_name"] for p in products}
    prod = {p["product_id"]: p for p in products}

    stock = sum(p["quantity"] for p in products)
    value = sum(p["quantity"] * p["selling_price"] for p in products)
    low = [p for p in products if 0 < p["quantity"] <= p["reorder_level"]]
    out = [p for p in products if p["quantity"] == 0]
    completed = [
        p for p in data["purchases"] if p.get("status", "Completed") == "Completed"
    ]
    purchase_total = sum(p["total_amount"] for p in completed)
    sales_total = sum(s["total_amount"] for s in data["sales"])

    by_cat = [
        (c["category_name"],
         sum(p["quantity"] for p in products if p["category_id"] == c["category_id"]))
        for c in data["categories"]
    ]
    max_cat = max((q for _, q in by_cat), default=1) or 1

    sold: collections.Counter = collections.Counter()
    for item in data["sale_items"]:
        sold[item["product_id"]] += item["quantity"]
    top_sold = sorted(sold.items(), key=lambda kv: (-kv[1], kv[0]))
    max_sold = top_sold[0][1] if top_sold else 1

    result: dict[str, str] = {}

    cards = [
        (len(products), "Total Products", f"{len(products)} sample items"),
        (stock, "Total Stock", "units available"),
        (len(low), "Low Stock Items", "need reorder"),
        (len(out), "Out of Stock Items", "quantity 0"),
        (money(value), "Inventory Value", "at selling price"),
    ]
    result["stats"] = "".join(
        f'<div class="card"><span class="tag">{esc(tag)}</span>'
        f'<div class="num">{esc(num)}</div>'
        f'<div class="label">{esc(label)}</div></div>'
        for num, label, tag in cards
    )

    result["barchart"] = "".join(
        '<div style="flex:1;text-align:center">'
        f'<div style="background:linear-gradient(180deg,#6d8dff,#4f6df5);'
        f'border-radius:8px 8px 0 0;height:{q / max_cat * 150:.0f}px;'
        f'margin:auto;width:70%"></div>'
        f"<small>{esc(name.split()[0])}<br>{q}</small></div>"
        for name, q in by_cat
    )

    result["spchart"] = (
        f'<div class="row"><span>● Sales ({len(data["sales"])} orders)</span>'
        f"<b>{esc(money(sales_total))}</b></div>"
        f'<div class="bar"><i style="width:'
        f'{(sales_total / purchase_total * 100 if purchase_total else 0):.0f}%"></i></div>'
        f'<div class="row"><span>● Purchases (Completed, {len(completed)} orders)</span>'
        f"<b>{esc(money(purchase_total))}</b></div>"
        '<div class="bar"><i style="width:100%;'
        'background:linear-gradient(90deg,#38bdf8,#22d3ee)"></i></div>'
        f'<div class="row"><span>Inventory Value</span><b>{esc(money(value))}</b></div>'
        f'<div class="row"><span>Low Stock</span><b>{len(low)} products</b></div>'
        f'<div class="row"><span>Out of Stock</span><b>{len(out)} products</b></div>'
    )

    result["mostsold"] = "".join(
        f'<div class="row"><span>{esc(prod_name.get(pid, "-"))}</span>'
        f"<b>{round(q / max_sold * 100)}%</b></div>"
        f'<div class="bar"><i style="width:{q / max_sold * 100:.0f}%"></i></div>'
        for pid, q in top_sold[:5]
    )

    result["topselling"] = table(
        ["Product Name", "Product ID", "Item Sold", "Unit Price",
         "In-Stock", "Total Value", "Status"],
        [
            [prod_name.get(pid, "-"), pid, q, money(prod[pid]["selling_price"]),
             prod[pid]["quantity"],
             money(prod[pid]["quantity"] * prod[pid]["selling_price"]),
             ("raw", badge(prod[pid]))]
            for pid, q in top_sold[:6] if pid in prod
        ],
    )

    result["catbars"] = "".join(
        f'<div class="row"><span>{esc(name)}</span><b>{q} units</b></div>'
        f'<div class="bar"><i style="width:{q / max_cat * 100:.0f}%"></i></div>'
        for name, q in by_cat
    )

    result["legend"] = "".join(
        f'<span><i class="dot" style="background:{COLORS[i % len(COLORS)]}"></i>'
        f"{esc(name)} — {q}</span>"
        for i, (name, q) in enumerate(by_cat)
    )

    def alert_rows(items: list[dict]) -> str:
        return "".join(
            f'<div class="row"><span>{esc(p["product_name"])}</span>'
            f'<span class="badge low">{esc(status(p)[0])}: '
            f'{p["quantity"]} left / reorder {p["reorder_level"]}</span></div>'
            for p in items
        )

    result["alerts"] = (
        f'<div class="row"><b>Low Stock ({len(low)})</b></div>'
        + (alert_rows(low) or '<div class="row"><span>None</span></div>')
        + f'<div class="row"><b>Out of Stock ({len(out)})</b></div>'
        + (alert_rows(out) or '<div class="row"><span>None</span></div>')
    )

    result["activity"] = "".join(
        f'<div class="row"><span>Stock {esc(m["movement_type"])} — '
        f'{esc(prod_name.get(m["product_id"], "-"))}</span>'
        f"<b>{esc(m['quantity'])}</b></div>"
        for m in data["stock_movements"][-6:][::-1]
    )

    result["products"] = table(
        ["Product", "Category", "Supplier", "Selling Price", "Stock", "Status"],
        [
            [p["product_name"], cat_name.get(p["category_id"], "-"),
             sup_name.get(p["supplier_id"], "-"), money(p["selling_price"]),
             p["quantity"], ("raw", badge(p))]
            for p in products
        ],
    )

    result["categories"] = table(
        ["ID", "Category", "Description", "Products"],
        [
            [c["category_id"], c["category_name"], c["description"],
             sum(1 for p in products if p["category_id"] == c["category_id"])]
            for c in data["categories"]
        ],
    )

    result["suppliers"] = table(
        ["Supplier", "Contact", "Phone", "Address"],
        [[s["supplier_name"], s["contact_person"], s["phone"], s["address"]]
         for s in data["suppliers"]],
    )

    result["purchases"] = table(
        ["ID", "Supplier", "Date", "Total", "Status"],
        [[p["purchase_id"], sup_name.get(p["supplier_id"], "-"),
          p["purchase_date"], money(p["total_amount"]),
          p.get("status", "Completed")] for p in data["purchases"]],
    )

    result["sales"] = table(
        ["ID", "Customer", "Date", "Total"],
        [[s["sale_id"], s["customer_name"], s["sale_date"],
          money(s["total_amount"])] for s in data["sales"]],
    )

    result["reports"] = (
        f'<div class="row"><span>Total Completed Purchases</span>'
        f"<b>{esc(money(purchase_total))}</b></div>"
        f'<div class="row"><span>Total Sales</span>'
        f"<b>{esc(money(sales_total))}</b></div>"
        f'<div class="row"><span>Stock Movements</span>'
        f"<b>{len(data['stock_movements'])}</b></div>"
        '<div class="row"><span>Entities</span><b>Categories, Suppliers, '
        "Products, Purchases, Purchase Items, Sales, Sale Items, "
        "Stock Movements</b></div>"
    )

    # Donut gradient is applied to the donut element's style attribute.
    start = 0.0
    parts = []
    for i, (_, q) in enumerate(by_cat):
        begin = start
        start += (q / stock * 360) if stock else 0
        parts.append(f"{COLORS[i % len(COLORS)]} {begin:.0f}deg {start:.0f}deg")
    result["_donut"] = "conic-gradient(" + ",".join(parts) + ")"

    return result


def script_safe_json(data: dict) -> str:
    """JSON that cannot break out of a <script> block."""
    text = json.dumps(data, ensure_ascii=False)
    return (
        text.replace("&", "\\u0026")
        .replace("<", "\\u003c")
        .replace(">", "\\u003e")
        .replace("\u2028", "\\u2028")
        .replace("\u2029", "\\u2029")
    )


def regenerate(root: Path = ROOT) -> Path:
    index = root / "index.html"
    page = index.read_text(encoding="utf-8")
    data = load_data(root)
    rendered = sections(data)

    replacement = "const D=" + script_safe_json(data) + ";\n"
    page, count = re.subn(
        r"const D=.*?;\n",
        lambda _m: replacement,
        page, count=1, flags=re.S,
    )
    if count != 1:
        raise SystemExit("index.html: embedded data block (const D=...) not found")

    for name, content in rendered.items():
        if name.startswith("_"):
            continue
        pattern = re.compile(
            r"(<!--DATA:" + re.escape(name) + r"-->).*?(<!--/DATA-->)", re.S
        )
        page, count = pattern.subn(
            lambda m: m.group(1) + content + m.group(2), page, count=1
        )
        if count != 1:
            raise SystemExit(f"index.html: marker for section {name!r} not found")

    page = re.sub(
        r'(<div class="donut" id="donut")(?: style="[^"]*")?(>)',
        lambda m: f'{m.group(1)} style="background:{rendered["_donut"]}"{m.group(2)}',
        page, count=1,
    )

    erd = root / "database_design" / "inventory_erd.png"
    if erd.exists():
        encoded = base64.b64encode(erd.read_bytes()).decode("ascii")
        page = re.sub(
            r'src="data:image/png;base64,[A-Za-z0-9+/=]+"',
            f'src="data:image/png;base64,{encoded}"',
            page, count=1,
        )

    index.write_text(page, encoding="utf-8")
    return index


if __name__ == "__main__":
    print(f"Regenerated {regenerate()}")
