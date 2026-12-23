"""CSV для вбудованого імпортера WooCommerce (Товари → Імпорт).

Назви колонок — за схемою WooCommerce «Product CSV Import Schema»
(github.com/woocommerce/woocommerce/wiki/Product-CSV-Import-Schema). Колонки з такими
назвами імпортер зіставляє автоматично.
"""
from __future__ import annotations

import csv
from pathlib import Path

from ..models import Product
from ..pricing import PriceRule, fmt
from ..text import DIMENSION_KEYS, WEIGHT_KEYS, find_attr, parse_dimensions_cm, parse_weight_kg
from . import image_refs, safe_cell, variant_image_ref

BASE = ["ID", "Type", "SKU", "Name", "Published", "Is featured?", "Visibility in catalog",
        "Short description", "Description", "Tax status", "In stock?", "Stock", "Backorders allowed?",
        "Weight (kg)", "Length (cm)", "Width (cm)", "Height (cm)", "Allow customer reviews?",
        "Sale price", "Regular price", "Categories", "Tags", "Images", "Parent", "Position"]


def esc(value: str) -> str:
    """Кома всередині значення списку екранується як «\\,» (так її розуміє імпортер)."""
    return value.replace(",", "\\,")


def _join(values) -> str:
    return ", ".join(esc(v) for v in values if v)


def _categories(p: Product) -> str:
    cats: list[str] = []
    if len(p.category_path) > 1:
        cats.append(" > ".join(esc(c) for c in p.category_path))
    for c in p.categories:
        if c not in p.category_path or len(p.category_path) <= 1:
            cats.append(esc(c))
    return ", ".join(dict.fromkeys(cats))


def _unique(sku: str, used: set[str]) -> str:
    base, n = sku, 2
    while sku in used:
        sku = f"{base}-{n}"
        n += 1
    used.add(sku)
    return sku


def _prices(price, old, rule: PriceRule) -> tuple[str, str]:
    """(Sale price, Regular price): при знижці стара ціна — звичайна, поточна — акційна."""
    price, old = rule.apply(price), rule.apply(old)
    if old and price and old > price:
        return fmt(price), fmt(old)
    return "", fmt(price)


def build_rows(products: list[Product], rule: PriceRule | None = None,
               image_base_url: str = "") -> tuple[list[str], list[dict]]:
    rule = rule or PriceRule()
    max_attrs = max((len(p.attributes) + len([a for a in p.variant_attribute_names if a not in p.attributes])
                     for p in products), default=0)
    header = list(BASE)
    for i in range(1, max_attrs + 1):
        header += [f"Attribute {i} name", f"Attribute {i} value(s)", f"Attribute {i} visible",
                   f"Attribute {i} global", f"Attribute {i} default"]
    rows: list[dict] = []
    used: set[str] = set()
    for p in products:
        parent_sku = _unique(p.sku or f"SRC-{p.source_id or p.slug}", used)
        weight = parse_weight_kg(find_attr(p.attributes, WEIGHT_KEYS))
        dims = parse_dimensions_cm(find_attr(p.attributes, DIMENSION_KEYS)) or ("", "", "")
        sale, regular = _prices(p.price, p.old_price, rule)
        r = {k: "" for k in header}
        r.update({
            "Type": "variable" if p.variants else "simple", "SKU": parent_sku, "Name": p.name,
            "Published": "1", "Is featured?": "0", "Visibility in catalog": "visible",
            "Short description": p.short_description_html or p.short_description,
            "Description": p.description_html or p.description, "Tax status": "taxable",
            "In stock?": "1" if p.in_stock else "0",
            "Stock": "" if p.variants or p.stock_qty is None else str(p.stock_qty),
            "Backorders allowed?": "0", "Weight (kg)": fmt(weight),
            "Length (cm)": fmt(dims[0] or None), "Width (cm)": fmt(dims[1] or None),
            "Height (cm)": fmt(dims[2] or None), "Allow customer reviews?": "1",
            "Sale price": "" if p.variants else sale, "Regular price": "" if p.variants else regular,
            "Categories": _categories(p), "Tags": _join(p.tags),
            "Images": _join(image_refs(p, image_base_url)), "Position": "0",
        })
        # Характеристики (видимі на вкладці «Додаткова інформація») + атрибути варіантів
        n = 0
        var_names = p.variant_attribute_names
        for name, value in p.attributes.items():
            if name in var_names:
                continue
            n += 1
            r.update({f"Attribute {n} name": name, f"Attribute {n} value(s)": esc(value),
                      f"Attribute {n} visible": "1", f"Attribute {n} global": "0"})
        var_slot: dict[str, int] = {}
        for name in var_names:
            n += 1
            var_slot[name] = n
            values = list(dict.fromkeys(v.attributes.get(name, "") for v in p.variants
                                        if v.attributes.get(name) and v.attributes.get(name) != "Будь-який"))
            r.update({f"Attribute {n} name": name, f"Attribute {n} value(s)": _join(values),
                      f"Attribute {n} visible": "1", f"Attribute {n} global": "0",
                      f"Attribute {n} default": values[0] if values else ""})
        rows.append(r)
        for pos, v in enumerate(p.variants, 1):
            vr = {k: "" for k in header}
            vsale, vregular = _prices(v.price, v.old_price, rule)
            vr.update({
                "Type": "variation", "SKU": _unique(v.sku or f"{parent_sku}-{pos}", used),
                "Name": f"{p.name} - {v.title}", "Published": "1", "Tax status": "taxable",
                "In stock?": "1" if v.in_stock else "0",
                "Stock": "" if v.stock_qty is None else str(v.stock_qty),
                "Backorders allowed?": "0", "Sale price": vsale, "Regular price": vregular,
                "Images": variant_image_ref(p, v.image_url, image_base_url),
                "Parent": parent_sku, "Position": str(pos),
            })
            for name, slot in var_slot.items():
                val = v.attributes.get(name, "")
                vr.update({f"Attribute {slot} name": name,
                           f"Attribute {slot} value(s)": "" if val == "Будь-який" else esc(val),
                           f"Attribute {slot} visible": "", f"Attribute {slot} global": "0"})
            rows.append(vr)
    return header, rows


def write(products: list[Product], path: Path, rule: PriceRule | None = None,
          image_base_url: str = "") -> Path:
    header, rows = build_rows(products, rule, image_base_url)
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=header)
        w.writeheader()
        for r in rows:
            w.writerow({k: safe_cell(v) for k, v in r.items()})
    return path
