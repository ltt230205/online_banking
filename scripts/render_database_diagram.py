"""Render a metadata-only preview from the exported ChartDB schema (not a ChartDB screenshot).

Optional local documentation tool: pip install playwright; python -m playwright install chromium.
Run python -m scripts.export_database_diagram first, then python -m scripts.render_database_diagram.
No banking rows, browser credentials or application state are read.
"""

from html import escape
import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


def render() -> None:
    from playwright.sync_api import sync_playwright

    directory = ROOT / "docs" / "diagrams"
    schema = json.loads((directory / "online_banking.chartdb.json").read_text(encoding="utf-8"))
    width, height = 2490, 1930
    boxes, anchors = {}, {}
    for table in schema["tables"]:
        x = 70 + round((table["x"] - 100) / 500) * 475
        y = 135 + round((table["y"] - 90) / 600) * 570
        boxes[table["id"]] = (x, y)
        for index, field in enumerate(table["fields"]):
            anchors[field["id"]] = (x, y + 58 + index * 22)
    pieces = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}">',
              '<rect width="100%" height="100%" fill="#f4f7fa"/>',
              '<text x="70" y="55" font-family="Arial" font-size="28" font-weight="700" fill="#193e4a">Online Banking · PostgreSQL schema</text>',
              '<text x="70" y="87" font-family="Arial" font-size="16" fill="#5d727e">13 tables · 129 columns · 21 foreign keys · Alembic 20261127_0005 · metadata only</text>']
    for edge in schema["relationships"]:
        sx, sy = anchors[edge["sourceFieldId"]]
        tx, ty = anchors[edge["targetFieldId"]]
        if sx < tx:
            sx += 430
        else:
            tx += 430
        midpoint = (sx + tx) / 2
        pieces.append(f'<path d="M{sx},{sy} C{midpoint},{sy} {midpoint},{ty} {tx},{ty}" stroke="#98b0c0" stroke-width="1.4" fill="none" opacity=".8"/>')
    for table in schema["tables"]:
        x, y = boxes[table["id"]]
        card_height = 68 + 22 * len(table["fields"])
        pieces.extend([
            f'<rect x="{x}" y="{y}" width="430" height="{card_height}" rx="10" fill="white" stroke="#d6e0e8"/>',
            f'<rect x="{x}" y="{y}" width="430" height="38" rx="9" fill="{table["color"]}"/>',
            f'<text x="{x+15}" y="{y+25}" font-family="Arial" font-size="18" font-weight="700" fill="#183542">{escape(table["name"])}</text>',
        ])
        for index, field in enumerate(table["fields"]):
            baseline = y + 62 + index * 22
            kind = field["type"]["name"]
            if field.get("characterMaximumLength"):
                kind += "(" + field["characterMaximumLength"] + ")"
            key = "PK" if field["primaryKey"] else "UK" if field["unique"] else ""
            if any(edge["sourceFieldId"] == field["id"] for edge in schema["relationships"]):
                key += " FK"
            pieces.append(f'<text x="{x+15}" y="{baseline}" font-family="Consolas,monospace" font-size="13" fill="#243c4c">{escape(field["name"])}</text>')
            pieces.append(f'<text x="{x+275}" y="{baseline}" font-family="Arial" font-size="11" fill="#5b7282">{escape(kind)} {escape(key)}</text>')
    pieces.append('<text x="70" y="1870" font-family="Arial" font-size="15" fill="#5d727e">Customer identity/phone: Fernet ciphertext + UNIQUE HMAC blind indexes. Full constraints: DBML / ChartDB JSON.</text></svg>')
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch()
        page = browser.new_page(viewport={"width": width, "height": height}, device_scale_factor=1)
        page.set_content('<html><body style="margin:0">' + "".join(pieces) + '</body></html>')
        page.locator("svg").screenshot(path=str(directory / "online_banking_compact_layout.png"))
        browser.close()
    print("Rendered metadata-only schema preview: 13 tables / 129 fields / 21 relationships")


if __name__ == "__main__":
    render()
