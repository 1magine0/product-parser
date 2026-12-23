"""Excel для імпорту на Prom.ua (Товари та послуги → Імпорт).

Колонки й значення — за довідкою Prom.ua «Імпорт через Excel — формат файлів XLS(X) та CSV»
(support.prom.ua): аркуші «Export Products Sheet» і «Export Groups Sheet», наявність «+»/«-»,
кілька фото через «, », характеристики — трійками колонок Назва / Одиниця / Значення.
"""
from __future__ import annotations

from collections import OrderedDict
from pathlib import Path

from openpyxl import Workbook
from openpyxl.styles import Font

from ..models import Product
from ..pricing import PriceRule, fmt
from ..text import DIMENSION_KEYS, WEIGHT_KEYS, find_attr, parse_dimensions_cm, parse_weight_kg
from . import image_refs, variant_image_ref

PRODUCT_COLUMNS = [
    "Код_товару", "Назва_позиції", "Назва_позиції_укр", "Пошукові_запити", "Пошукові_запити_укр",
    "Опис", "Опис_укр", "Тип_товару", "Ціна", "Ціна_від", "Валюта", "Одиниця_виміру",
    "Мінімальний_обсяг_замовлення", "Оптова_ціна", "Мінімальне_замовлення_опт", "Кількість",
    "Посилання_зображення", "Вага,кг", "Ширина,см", "Висота,см", "Довжина,см", "Наявність",
    "Знижка", "Термін_дії_знижки_від", "Термін_дії_знижки_до", "Ярлик", "Виробник",
    "Країна_виробник", "HTML_заголовок", "HTML_заголовок_укр", "HTML_опис", "HTML_опис_укр",
    "Подарунки", "Супутні", "ID_Подарунків", "ID_Супутніх", "Номер_групи", "Назва_групи",
    "Посилання_підрозділу", "Спосіб_пакування", "Особисті_нотатки", "Продукт_на_сайті",
    "Код_маркування_(GTIN)", "Номер_пристрою_(MPN)", "Ідентифікатор_товару",
    "Унікальний_ідентифікатор", "Ідентифікатор_підрозділу", "Ідентифікатор_групи",
    "ID_групи_різновидів", "Де_знаходиться_товар",
]
CHAR_COLUMNS = ["Назва_Характеристики", "Одиниця_виміру_Характеристики", "Значення_Характеристики"]
GROUP_COLUMNS = [
    "Номер_групи", "Назва_групи", "Назва_групи_укр", "Ідентифікатор_групи", "Номер_батьківської_групи",
    "Ідентифікатор_батьківської_групи", "Посилання_зображення_групи", "HTML_заголовок_групи",
    "HTML_заголовок_групи_укр", "HTML_опис_групи", "HTML_опис_групи_укр",
    "Опис_групи_до_списку_товарних_позицій", "Опис_групи_до_списку_товарних_позицій_укр",
    "Опис_групи_після_списку_товарних_позицій", "Опис_групи_після_списку_товарних_позицій_укр",
]
BRAND_KEYS = ("brand", "бренд", "виробник", "производитель", "manufacturer")
PROM_CURRENCIES = {"UAH", "USD", "EUR", "CHF", "GBP", "JPY", "PLZ", "BYN", "KZT", "MDL"}


NUMERIC = {"Ціна", "Кількість", "Вага,кг", "Ширина,см", "Висота,см", "Довжина,см", "Знижка", "Номер_групи"}


def _number(value: str):
    """Числа в Excel записуються числами, а не текстом."""
    if value in ("", None):
        return ""
    f = float(value)
    return int(f) if f.is_integer() else f


def _groups(products: list[Product]) -> "OrderedDict[tuple[str, ...], int]":
    """Кожен рівень шляху категорії -> номер групи (батьківські групи йдуть першими)."""
    groups: "OrderedDict[tuple[str, ...], int]" = OrderedDict()
    for p in products:
        path = tuple(p.category_path or p.categories[:1])
        for depth in range(1, len(path) + 1):
            key = path[:depth]
            if key not in groups:
                groups[key] = len(groups) + 1
    return groups


def build(products: list[Product], rule: PriceRule | None = None, image_base_url: str = ""):
    rule = rule or PriceRule()
    groups = _groups(products)
    max_chars = max((len(p.attributes) + len(p.variant_attribute_names) for p in products), default=0)
    header = PRODUCT_COLUMNS + CHAR_COLUMNS * max_chars
    rows: list[list] = []
    for p in products:
        currency = rule.currency_for(p.currency)
        weight = parse_weight_kg(find_attr(p.attributes, WEIGHT_KEYS))
        dims = parse_dimensions_cm(find_attr(p.attributes, DIMENSION_KEYS))
        path = tuple(p.category_path or p.categories[:1])
        images = image_refs(p, image_base_url)
        items = p.variants or [None]
        for v in items:
            price = rule.apply(v.price if v else p.price)
            old = rule.apply(v.old_price if v else p.old_price)
            in_stock = v.in_stock if v else p.in_stock
            qty = v.stock_qty if v else p.stock_qty
            discount = round(old - price, 2) if old and price and old > price else None
            name = f"{p.name} ({v.title})" if v else p.name
            imgs = images
            if v and v.image_url:
                vi = variant_image_ref(p, v.image_url, image_base_url)
                imgs = [vi] + [i for i in images if i != vi]
            d = dict.fromkeys(PRODUCT_COLUMNS, "")
            d.update({
                "Код_товару": (v.sku if v and v.sku else p.sku), "Назва_позиції": name,
                "Назва_позиції_укр": name, "Пошукові_запити": ", ".join(p.tags),
                "Пошукові_запити_укр": ", ".join(p.tags),
                "Опис": p.description_html or p.description, "Опис_укр": p.description_html or p.description,
                "Тип_товару": "r", "Ціна": fmt(old if discount else price),
                "Валюта": currency if currency in PROM_CURRENCIES else "інша",
                "Одиниця_виміру": "шт.", "Кількість": "" if qty is None else str(qty),
                "Посилання_зображення": ", ".join(imgs),
                "Вага,кг": fmt(weight), "Довжина,см": fmt(dims[0]) if dims else "",
                "Ширина,см": fmt(dims[1]) if dims else "", "Висота,см": fmt(dims[2]) if dims else "",
                "Наявність": "+" if in_stock else "-", "Знижка": fmt(discount),
                "Виробник": find_attr(p.attributes, BRAND_KEYS) or "",
                "Номер_групи": str(groups[path]) if path else "", "Назва_групи": path[-1] if path else "",
                "Ідентифікатор_товару": (v.source_id if v and v.source_id else (p.source_id or p.sku)),
            })
            chars = list(p.attributes.items())
            if v:  # у варіанта — його власне значення замість списку «S, M, L»
                chars = [(k, val) for k, val in chars if k not in v.attributes]
                chars += [(k, val) for k, val in v.attributes.items() if val != "Будь-який"]
            row = [_number(d[c]) if c in NUMERIC else d[c] for c in PRODUCT_COLUMNS]
            for name_, value in chars:
                row += [name_, "", value]
            row += [""] * (len(header) - len(row))
            rows.append(row)
    group_rows = []
    for path, num in groups.items():
        g = dict.fromkeys(GROUP_COLUMNS, "")
        g.update({"Номер_групи": num, "Назва_групи": path[-1], "Назва_групи_укр": path[-1],
                  "Номер_батьківської_групи": groups[path[:-1]] if len(path) > 1 else ""})
        group_rows.append([g[c] for c in GROUP_COLUMNS])
    return header, rows, group_rows


def write(products: list[Product], path: Path, rule: PriceRule | None = None,
          image_base_url: str = "") -> Path:
    header, rows, group_rows = build(products, rule, image_base_url)
    wb = Workbook()
    ws = wb.active
    ws.title = "Export Products Sheet"
    for sheet, head, data in ((ws, header, rows), (wb.create_sheet("Export Groups Sheet"), GROUP_COLUMNS, group_rows)):
        sheet.append(head)
        for c in sheet[1]:
            c.font = Font(bold=True)
        for r in data:
            sheet.append(r)
        for row in sheet.iter_rows(min_row=2):
            for cell in row:
                if isinstance(cell.value, str) and cell.value.startswith("="):
                    cell.data_type = "s"
        sheet.freeze_panes = "A2"
    wb.save(path)
    return path
