#!/usr/bin/env python3
"""
Малює картинки для портфоліо з результатів справжнього запуску парсера:

  output/screenshot_terminal.png   — лог запуску (з output/run.log)
  output/screenshot_table.png      — перші рядки таблиці товарів (output/products.xlsx)
  output/screenshot_woocommerce.png, screenshot_shopify.png, screenshot_prom.png
                                   — початок файлів імпорту для кожної CMS

Запуск (після python -m shop_parser):
  pip install pillow
  python render_preview.py            # або: python render_preview.py --out-dir output --rows 12
"""

from __future__ import annotations

import argparse
import csv
from pathlib import Path

from openpyxl import load_workbook
from PIL import Image, ImageDraw, ImageFont

FONT_CANDIDATES = {
    "mono": [
        "/System/Library/Fonts/Menlo.ttc",
        "/System/Library/Fonts/SFNSMono.ttf",
        "C:/Windows/Fonts/consola.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Mono.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf",
    ],
    "sans": [
        "/System/Library/Fonts/Supplemental/Arial Unicode.ttf",
        "/Library/Fonts/Arial Unicode.ttf",
        "C:/Windows/Fonts/arial.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    ],
    "sans_bold": [
        "/System/Library/Fonts/Supplemental/Arial Bold.ttf",
        "C:/Windows/Fonts/arialbd.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    ],
}

BG = (236, 239, 244)
WINDOW = (255, 255, 255)
TITLEBAR = (246, 246, 246)
TERMINAL_BG = (30, 32, 40)
HEADER_BG = (31, 78, 120)
STRIPE = (243, 247, 252)
GRID = (218, 222, 230)
TEXT = (33, 37, 41)
MUTED = (110, 117, 125)


def font(kind: str, size: int) -> ImageFont.FreeTypeFont:
    for path in FONT_CANDIDATES[kind]:
        if Path(path).exists():
            return ImageFont.truetype(path, size)
    return ImageFont.load_default(size)


def window(width: int, height: int, title: str, dark: bool = False) -> tuple[Image.Image, ImageDraw.ImageDraw, int, int]:
    """Полотно з «вікном» у стилі macOS. Повертає (img, draw, x0, y0) — початок області вмісту."""
    margin, bar = 40, 38
    img = Image.new("RGB", (width + margin * 2, height + bar + margin * 2), BG)
    draw = ImageDraw.Draw(img)
    box = (margin, margin, margin + width, margin + bar + height)
    draw.rounded_rectangle(box, radius=12, fill=TERMINAL_BG if dark else WINDOW, outline=(200, 204, 210))
    draw.rounded_rectangle((box[0], box[1], box[2], box[1] + bar), radius=12,
                           fill=(52, 54, 62) if dark else TITLEBAR)
    draw.rectangle((box[0], box[1] + bar - 12, box[2], box[1] + bar), fill=(52, 54, 62) if dark else TITLEBAR)
    for i, color in enumerate([(255, 95, 86), (255, 189, 46), (39, 201, 63)]):
        cx = box[0] + 22 + i * 22
        draw.ellipse((cx - 7, box[1] + 12, cx + 7, box[1] + 26), fill=color)
    title_font = font("sans", 15)
    tw = draw.textlength(title, font=title_font)
    draw.text(((box[0] + box[2] - tw) / 2, box[1] + 10), title,
              fill=(200, 200, 205) if dark else MUTED, font=title_font)
    return img, draw, margin, margin + bar


def fit(draw: ImageDraw.ImageDraw, text: str, fnt, width: int) -> str:
    if draw.textlength(text, font=fnt) <= width:
        return text
    while text and draw.textlength(text + "…", font=fnt) > width:
        text = text[:-1]
    return text.rstrip() + "…"


def render_terminal(log_path: Path, out: Path, command: str) -> None:
    lines = log_path.read_text(encoding="utf-8").splitlines()
    # Довгий лог (50 сторінок) скорочуємо: початок + кінець.
    if len(lines) > 26:
        lines = lines[:10] + ["   ⋮"] + lines[-14:]
    mono = font("mono", 16)
    width, line_h = 1180, 25
    height = (len(lines) + 3) * line_h + 30
    img, draw, x0, y0 = window(width, height, "Terminal — shop_parser", dark=True)
    y = y0 + 18
    draw.text((x0 + 20, y), "$ " + command, fill=(126, 231, 135), font=mono)
    y += line_h * 1.4
    for line in lines:
        color = (220, 223, 228)
        if "WARNING" in line or "ERROR" in line:
            color = (255, 184, 108)
        elif "Готово" in line or "Файл:" in line:
            color = (126, 231, 135)
        draw.text((x0 + 20, y), fit(draw, line, mono, width - 40), fill=color, font=mono)
        y += line_h
    img.save(out)


def render_sheet(rows: list[list], headers: list[str], widths: list[int], title: str, out: Path,
                 caption: str, aligns: list[str]) -> None:
    sans, bold, small = font("sans", 15), font("sans_bold", 15), font("sans", 14)
    row_h, pad = 34, 10
    width = sum(widths) + 2
    height = row_h * (len(rows) + 1) + 60
    img, draw, x0, y0 = window(width, height, title)
    y = y0
    draw.rectangle((x0 + 1, y, x0 + width - 1, y + row_h), fill=HEADER_BG)
    x = x0 + 1
    for head, w in zip(headers, widths):
        draw.text((x + pad, y + 8), fit(draw, head, bold, w - 2 * pad), fill=(255, 255, 255), font=bold)
        x += w
    y += row_h
    for idx, row in enumerate(rows):
        if idx % 2:
            draw.rectangle((x0 + 1, y, x0 + width - 1, y + row_h), fill=STRIPE)
        x = x0 + 1
        for value, w, align in zip(row, widths, aligns):
            text = fit(draw, str(value), sans, w - 2 * pad)
            tx = x + w - pad - draw.textlength(text, font=sans) if align == "r" else x + pad
            color = TEXT
            draw.text((tx, y + 8), text, fill=color, font=sans)
            x += w
        draw.line((x0 + 1, y + row_h, x0 + width - 1, y + row_h), fill=GRID)
        y += row_h
    x = x0 + 1
    for w in widths[:-1]:
        x += w
        draw.line((x, y0, x, y), fill=GRID)
    draw.text((x0 + 14, y + 18), caption, fill=MUTED, font=small)
    img.save(out)


def money(value, currency: str = "") -> str:
    if not isinstance(value, (int, float)):
        return ""
    sym = {"GBP": "£", "USD": "$", "EUR": "€", "UAH": "₴"}.get(currency, "")
    return f"{sym}{value:,.2f}"


def csv_rows(path: Path) -> tuple[list[str], list[dict]]:
    with open(path, encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        return reader.fieldnames or [], list(reader)


def short_url(value: str) -> str:
    return value.split("/")[-1] if value.startswith("http") else value


def main() -> None:
    parser = argparse.ArgumentParser(description="Картинки для портфоліо з результатів парсера")
    parser.add_argument("--out-dir", type=Path, default=Path("output"))
    parser.add_argument("--rows", type=int, default=12)
    parser.add_argument("--command", default="python -m shop_parser", help="команда, показана в терміналі")
    args = parser.parse_args()
    out, n = args.out_dir, args.rows

    if (out / "run.log").exists():
        render_terminal(out / "run.log", out / "screenshot_terminal.png", args.command)

    wb = load_workbook(out / "products.xlsx", read_only=True)
    data = list(wb["Товари"].iter_rows(values_only=True))
    header, body = list(data[0]), data[1:]
    col = {name: header.index(name) for name in header}
    extra = [h for h in header[header.index("Дата збору") + 1:]][:2]   # перші дві характеристики
    rows = [[r[col["Назва"]], r[col["Артикул"]], money(r[col["Ціна"]], r[col["Валюта"]]),
             r[col["Наявність"]], r[col["Залишок, шт"]] if r[col["Залишок, шт"]] is not None else "",
             r[col["Категорія"]], r[col["Фото, шт"]]] + [r[col[e]] or "" for e in extra]
            for r in body[:n]]
    render_sheet(rows, ["Назва", "Артикул", "Ціна", "Наявн.", "Залишок", "Категорія", "Фото"] + extra,
                 [210, 100, 100, 80, 105, 150, 70] + [140] * len(extra),
                 "products.xlsx — аркуш «Товари»", out / "screenshot_table.png",
                 f"Показано {len(rows)} з {len(body)} товарів · фільтри, закріплений заголовок, "
                 f"характеристики окремими колонками", ["l", "l", "r", "l", "r", "l", "r"] + ["l"] * len(extra))

    if (out / "import_woocommerce.csv").exists():
        _, w = csv_rows(out / "import_woocommerce.csv")
        cols = ["Type", "SKU", "Name", "Regular price", "Sale price", "Stock", "Categories", "Images"]
        render_sheet([[short_url(r[c]) for c in cols] for r in w[:n]], cols, [80, 90, 180, 120, 100, 70, 150, 200],
                     "import_woocommerce.csv — WooCommerce → Товари → Імпорт", out / "screenshot_woocommerce.png",
                     "Назви колонок за схемою імпорту WooCommerce — зіставляються автоматично",
                     ["l", "l", "l", "r", "r", "r", "l", "l"])
    if (out / "import_shopify.csv").exists():
        _, s = csv_rows(out / "import_shopify.csv")
        cols = ["URL handle", "Title", "Price", "Compare-at price", "Inventory quantity", "Product image URL",
                "Image position"]
        render_sheet([[short_url(r[c]) for c in cols] for r in s[:n]], cols, [150, 170, 80, 160, 175, 190, 145],
                     "import_shopify.csv — Shopify → Products → Import", out / "screenshot_shopify.png",
                     "Формат з довідки Shopify: рядок на варіант і на кожне додаткове фото",
                     ["l", "l", "r", "r", "r", "l", "r"])
    if (out / "import_prom.xlsx").exists():
        ws = load_workbook(out / "import_prom.xlsx", read_only=True)["Export Products Sheet"]
        pdata = list(ws.iter_rows(values_only=True))
        ph = list(pdata[0])
        cols = ["Код_товару", "Назва_позиції", "Ціна", "Валюта", "Наявність", "Назва_групи",
                "Назва_Характеристики", "Значення_Характеристики"]
        idx = [ph.index(c) for c in cols]
        render_sheet([["" if r[i] is None else short_url(str(r[i])) for i in idx] for r in pdata[1:n + 1]], cols,
                     [110, 170, 90, 80, 100, 120, 190, 190],
                     "import_prom.xlsx — Prom.ua → Імпорт", out / "screenshot_prom.png",
                     "Аркуші «Export Products Sheet» і «Export Groups Sheet», характеристики трійками колонок",
                     ["l", "l", "r", "l", "l", "l", "l", "l"])
    print("Готово:", ", ".join(p.name for p in sorted(out.glob("screenshot_*.png"))))


if __name__ == "__main__":
    main()
