"""Універсальна таблиця: Excel з фільтрами і зведенням, CSV (UTF-8 з BOM) і JSON."""
from __future__ import annotations

import csv
import json
from collections import OrderedDict
from pathlib import Path
from statistics import mean

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

from ..models import Product
from . import safe_cell

# (ключ для CSV/JSON, заголовок в Excel, ширина)
BASE_COLUMNS = [
    ("source_id", "ID на сайті", 10),
    ("sku", "Артикул", 14),
    ("name", "Назва", 34),
    ("price", "Ціна", 10),
    ("old_price", "Стара ціна", 11),
    ("discount_pct", "Знижка, %", 10),
    ("currency", "Валюта", 8),
    ("in_stock", "Наявність", 11),
    ("stock_qty", "Залишок, шт", 11),
    ("category", "Категорія", 22),
    ("categories", "Усі категорії", 24),
    ("tags", "Мітки", 22),
    ("short_description", "Короткий опис", 40),
    ("description", "Опис", 50),
    ("variants", "Варіанти", 36),
    ("images_count", "Фото, шт", 9),
    ("main_image", "Головне фото", 30),
    ("image_urls", "Усі фото (посилання)", 40),
    ("local_images", "Фото у папці images/", 36),
    ("url", "Посилання на товар", 40),
    ("scraped_at", "Дата збору", 20),
]


def attribute_names(products: list[Product]) -> list[str]:
    names: "OrderedDict[str, None]" = OrderedDict()
    for p in products:
        for k in p.attributes:
            names.setdefault(k, None)
    return list(names)


def _variants_text(p: Product) -> str:
    parts = []
    for v in p.variants:
        price = f"{v.price:g}" if v.price is not None else "—"
        stock = "" if v.in_stock else " (немає)"
        parts.append(f"{v.title}: {price}{stock}")
    return "; ".join(parts)


def row(p: Product, attrs: list[str]) -> dict:
    d = {
        "source_id": p.source_id, "sku": p.sku, "name": p.name, "price": p.price,
        "old_price": p.old_price, "discount_pct": p.discount_pct, "currency": p.currency,
        "in_stock": "так" if p.in_stock else "ні", "stock_qty": p.stock_qty,
        "category": " > ".join(p.category_path), "categories": ", ".join(p.categories),
        "tags": ", ".join(p.tags), "short_description": p.short_description,
        "description": p.description, "variants": _variants_text(p),
        "images_count": len(p.image_urls), "main_image": p.image_urls[0] if p.image_urls else "",
        "image_urls": " | ".join(p.image_urls), "local_images": " | ".join(x for x in p.local_images if x),
        "url": p.url, "scraped_at": p.scraped_at,
    }
    for a in attrs:
        d[f"attr:{a}"] = p.attributes.get(a, "")
    return d


def write_csv(products: list[Product], path: Path) -> Path:
    attrs = attribute_names(products)
    keys = [k for k, _, _ in BASE_COLUMNS] + [f"attr:{a}" for a in attrs]
    with open(path, "w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=keys)
        w.writeheader()
        for p in products:
            w.writerow({k: safe_cell(v) for k, v in row(p, attrs).items()})
    return path


def write_json(products: list[Product], path: Path) -> Path:
    path.write_text(json.dumps([p.to_dict() for p in products], ensure_ascii=False, indent=2), encoding="utf-8")
    return path


HEAD_FILL = PatternFill("solid", fgColor="1F3A5F")
HEAD_FONT = Font(bold=True, color="FFFFFF")


def _set(cell, value):
    cell.value = value
    if isinstance(value, str) and value.startswith("="):
        cell.data_type = "s"  # текст, а не формула


def _header(ws, titles: list[str], widths: list[int]) -> None:
    for i, (t, w) in enumerate(zip(titles, widths), 1):
        c = ws.cell(row=1, column=i, value=t)
        c.fill, c.font = HEAD_FILL, HEAD_FONT
        c.alignment = Alignment(vertical="center", wrap_text=True)
        ws.column_dimensions[get_column_letter(i)].width = w
    ws.freeze_panes = "A2"
    ws.row_dimensions[1].height = 32


def write_xlsx(products: list[Product], path: Path) -> Path:
    attrs = attribute_names(products)
    wb = Workbook()
    ws = wb.active
    ws.title = "Товари"
    keys = [k for k, _, _ in BASE_COLUMNS] + [f"attr:{a}" for a in attrs]
    _header(ws, [t for _, t, _ in BASE_COLUMNS] + attrs, [w for _, _, w in BASE_COLUMNS] + [16] * len(attrs))
    money = {"price", "old_price"}
    for r, p in enumerate(products, 2):
        d = row(p, attrs)
        for c, k in enumerate(keys, 1):
            cell = ws.cell(row=r, column=c)
            _set(cell, d[k] if d[k] != "" else None)
            if k in money and d[k] is not None:
                cell.number_format = "#,##0.00"
            if k in ("url", "main_image") and d[k]:
                cell.hyperlink = d[k]
                cell.font = Font(color="1155CC", underline="single")
    ws.auto_filter.ref = ws.dimensions

    # Варіанти — окремим аркушем, по рядку на варіант
    if any(p.variants for p in products):
        vs = wb.create_sheet("Варіанти")
        _header(vs, ["Артикул товару", "Назва", "Варіант", "Артикул варіанта", "Ціна", "Стара ціна",
                     "Наявність", "Залишок", "Фото варіанта"], [14, 30, 24, 16, 10, 11, 10, 10, 40])
        r = 2
        for p in products:
            for v in p.variants:
                for c, val in enumerate([p.sku, p.name, v.title, v.sku, v.price, v.old_price,
                                         "так" if v.in_stock else "ні", v.stock_qty, v.image_url], 1):
                    _set(vs.cell(row=r, column=c), val)
                r += 1
        vs.auto_filter.ref = vs.dimensions

    # Зведення по категоріях
    sm = wb.create_sheet("Зведення")
    _header(sm, ["Категорія", "Товарів", "У наявності", "Зі знижкою", "Середня ціна", "Мін. ціна",
                 "Макс. ціна", "Фото, шт"], [28, 10, 12, 12, 13, 11, 11, 10])
    groups: "OrderedDict[str, list[Product]]" = OrderedDict()
    for p in products:
        groups.setdefault(" > ".join(p.category_path) or "(без категорії)", []).append(p)
    r = 2
    for cat, items in sorted(groups.items(), key=lambda kv: -len(kv[1])):
        prices = [p.price for p in items if p.price is not None]
        vals = [cat, len(items), sum(p.in_stock for p in items), sum(1 for p in items if p.old_price),
                round(mean(prices), 2) if prices else None, min(prices, default=None),
                max(prices, default=None), sum(len(p.image_urls) for p in items)]
        for c, v in enumerate(vals, 1):
            cell = sm.cell(row=r, column=c, value=v)
            if c in (5, 6, 7) and v is not None:
                cell.number_format = "#,##0.00"
        r += 1
    total = sm.cell(row=r, column=1, value="Разом")
    total.font = Font(bold=True)
    sm.cell(row=r, column=2, value=len(products)).font = Font(bold=True)
    sm.cell(row=r, column=8, value=sum(len(p.image_urls) for p in products)).font = Font(bold=True)
    wb.save(path)
    return path
