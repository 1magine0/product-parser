"""CSV для імпорту товарів у Shopify (Products → Import).

Колонки — за довідкою Shopify «Using CSV files to import and export products»
(help.shopify.com/en/manual/products/import-export/using-csv): один рядок на варіант і по
рядку на кожне додаткове фото з тим самим URL handle; UTF-8, переноси рядків LF.
"""
from __future__ import annotations

import csv
from pathlib import Path

from ..models import Product
from ..pricing import PriceRule, fmt
from ..text import WEIGHT_KEYS, find_attr, parse_weight_kg, slugify
from . import image_refs, variant_image_ref

COLUMNS = [
    "Title", "URL handle", "Description", "Vendor", "Product category", "Type", "Tags",
    "Collection (import only)", "Published on online store", "Status", "SKU", "Barcodes",
    "Option1 name", "Option1 value", "Option1 LinkedTo", "Price", "Price / International",
    "Compare-at price", "Compare-at price / International", "Cost per item", "Charge tax",
    "Inventory tracker", "Inventory quantity", "Continue selling when out of stock",
    "Weight value (grams)", "Weight unit for display", "Packed product length",
    "Packed product width", "Packed product height", "Packed product dimension unit",
    "Requires shipping", "Fulfillment service", "Included / [Primary]", "Included / International",
    "Product image URL", "Image position", "Image alt text", "Variant image URL", "Gift card",
    "SEO title", "SEO description", "Google Shopping / Google Product Category",
    "Google Shopping (Unstructured metafield)", "Metafields",
]
BRAND_KEYS = ("brand", "бренд", "виробник", "производитель", "manufacturer")


def header_for(products: list[Product]) -> list[str]:
    """Option2/Option3 додаються лише якщо в товарів більше однієї опції варіантів."""
    n_opts = min(3, max((len(p.variant_attribute_names) for p in products), default=0))
    cols = list(COLUMNS)
    at = cols.index("Option1 LinkedTo") + 1
    extra = []
    for i in range(2, n_opts + 1):
        extra += [f"Option{i} name", f"Option{i} value", f"Option{i} LinkedTo"]
    return cols[:at] + extra + cols[at:]


def _handle(p: Product, used: set[str]) -> str:
    base = slugify(p.name) or slugify(p.sku) or f"product-{p.source_id}"
    handle, n = base, 2
    while handle in used:
        handle = f"{base}-{n}"
        n += 1
    used.add(handle)
    return handle


def _seo(text: str, limit: int = 320) -> str:
    return text if len(text) <= limit else text[: limit - 1].rsplit(" ", 1)[0] + "…"


def build_rows(products: list[Product], rule: PriceRule | None = None, image_base_url: str = "",
               status: str = "active") -> tuple[list[str], list[dict]]:
    rule = rule or PriceRule()
    header = header_for(products)
    rows: list[dict] = []
    used: set[str] = set()
    for p in products:
        handle = _handle(p, used)
        images = image_refs(p, image_base_url)
        weight = parse_weight_kg(find_attr(p.attributes, WEIGHT_KEYS))
        tags = list(dict.fromkeys(p.tags + [c for c in p.categories if c != p.main_category]))
        options = p.variant_attribute_names[:3]
        variants = p.variants or [None]

        def variant_fields(v, first: bool) -> dict:
            price = rule.apply(v.price if v else p.price)
            old = rule.apply(v.old_price if v else p.old_price)
            qty = v.stock_qty if v else p.stock_qty
            in_stock = v.in_stock if v else p.in_stock
            if qty is None and not in_stock:
                qty = 0
            d = {
                "URL handle": handle, "SKU": (v.sku if v else p.sku) or "",
                "Price": fmt(price), "Compare-at price": fmt(old) if old and price and old > price else "",
                "Charge tax": "true", "Inventory tracker": "shopify" if qty is not None else "",
                "Inventory quantity": "" if qty is None else str(qty),
                "Continue selling when out of stock": "deny",
                "Weight value (grams)": fmt(round(weight * 1000, 1)) if weight else "",
                "Weight unit for display": "kg" if weight else "",
                "Requires shipping": "true", "Fulfillment service": "manual",
                "Variant image URL": variant_image_ref(p, v.image_url, image_base_url) if v else "",
            }
            for i, name in enumerate(options, 1):
                val = v.attributes.get(name, "") if v else ""
                d[f"Option{i} value"] = "" if val == "Будь-який" else val
                if first:
                    d[f"Option{i} name"] = name
            return d

        for idx, v in enumerate(variants):
            r = {k: "" for k in header}
            r.update(variant_fields(v, idx == 0))
            if idx == 0:
                r.update({
                    "Title": p.name, "Description": p.description_html or p.description,
                    "Vendor": find_attr(p.attributes, BRAND_KEYS) or "", "Type": p.main_category,
                    "Tags": ", ".join(tags), "Collection (import only)": p.main_category,
                    "Published on online store": "true", "Status": status, "Gift card": "false",
                    "SEO title": _seo(p.name, 70),
                    "SEO description": _seo(p.short_description or p.description),
                })
                if images:
                    r.update({"Product image URL": images[0], "Image position": "1", "Image alt text": p.name})
            rows.append(r)
        for pos, img in enumerate(images[1:], 2):
            r = {k: "" for k in header}
            r.update({"URL handle": handle, "Product image URL": img, "Image position": str(pos),
                      "Image alt text": p.name})
            rows.append(r)
    return header, rows


def write(products: list[Product], path: Path, rule: PriceRule | None = None,
          image_base_url: str = "", status: str = "active") -> Path:
    header, rows = build_rows(products, rule, image_base_url, status)
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=header, lineterminator="\n")
        w.writeheader()
        w.writerows(rows)
    return path
