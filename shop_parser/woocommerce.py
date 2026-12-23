"""Розбір сторінок магазину на WooCommerce: каталог (з пагінацією) і картка товару.

Дані беруться з HTML-розмітки шаблонів WooCommerce, а там, де її немає або тема її
змінила, з розмітки schema.org (JSON-LD), яку WooCommerce додає на кожну картку.
"""
from __future__ import annotations

import json
import re
from datetime import datetime, timezone
from urllib.parse import urldefrag, urljoin

from bs4 import BeautifulSoup, Tag

from .models import Product, Variant
from .text import clean, clean_multiline, parse_price

CURRENCY_SYMBOLS = {"£": "GBP", "$": "USD", "€": "EUR", "₴": "UAH", "грн": "UAH", "zł": "PLN"}


def _soup(html: str) -> BeautifulSoup:
    return BeautifulSoup(html, "html.parser")


def _abs(base: str, href: str | None) -> str:
    return urldefrag(urljoin(base, href.strip()))[0] if href else ""


# --- каталог ------------------------------------------------------------------------
def parse_listing(html: str, page_url: str) -> tuple[list[str], str | None]:
    """Повертає (посилання на товари на сторінці, адреса наступної сторінки або None)."""
    soup = _soup(html)
    links: list[str] = []
    items = soup.select("ul.products li.product") or soup.select("li.product, div.product.type-product")
    for li in items:
        a = li.select_one("a.woocommerce-LoopProduct-link, a.woocommerce-loop-product__link") \
            or li.select_one("a[href]")
        url = _abs(page_url, a.get("href") if a else None)
        if url and "add-to-cart=" not in url and url not in links:
            links.append(url)
    nxt = soup.select_one("a.next.page-numbers, .woocommerce-pagination a.next, link[rel=next], a[rel=next]")
    next_url = _abs(page_url, nxt.get("href")) if nxt else None
    return links, (next_url if next_url and next_url != page_url else None)


def category_links(html: str, page_url: str) -> dict[str, str]:
    """Назва категорії -> адреса (з віджета категорій або з посилань /product-category/)."""
    soup = _soup(html)
    out: dict[str, str] = {}
    for a in soup.select("a[href*='/product-category/']"):
        name = clean(a.get_text())
        name = re.sub(r"\s*\(\d+\)$", "", name)
        if name and name not in out:
            out[name] = _abs(page_url, a["href"])
    return out


# --- картка товару ------------------------------------------------------------------
def _jsonld_product(soup: BeautifulSoup) -> dict:
    def walk(node):
        if isinstance(node, list):
            for x in node:
                found = walk(x)
                if found:
                    return found
        elif isinstance(node, dict):
            t = node.get("@type")
            if t == "Product" or (isinstance(t, list) and "Product" in t):
                return node
            for key in ("@graph", "mainEntity", "itemListElement"):
                if key in node:
                    found = walk(node[key])
                    if found:
                        return found
        return None

    for s in soup.select("script[type='application/ld+json']"):
        try:
            data = json.loads(s.string or s.get_text() or "")
        except (json.JSONDecodeError, TypeError):
            continue
        found = walk(data)
        if found:
            return found
    return {}


def _amount(node: Tag | None) -> float | None:
    return parse_price(node.get_text()) if node else None


def _prices(summary: Tag | BeautifulSoup) -> tuple[float | None, float | None, str]:
    """Поточна і стара ціна з блоку p.price. Для діапазону «£10 – £20» береться мінімум."""
    block = summary.select_one("p.price") or summary.select_one(".price")
    if not block:
        return None, None, ""
    symbol = block.select_one(".woocommerce-Price-currencySymbol")
    symbol_text = clean(symbol.get_text()) if symbol else ""
    old = _amount(block.select_one("del .woocommerce-Price-amount, del .amount"))
    cur = _amount(block.select_one("ins .woocommerce-Price-amount, ins .amount"))
    if cur is None:
        amounts = [parse_price(a.get_text()) for a in block.select(".woocommerce-Price-amount")
                   if not a.find_parent("del")]
        amounts = [a for a in amounts if a is not None] or [parse_price(block.get_text())]
        cur = min((a for a in amounts if a is not None), default=None)
    if old is not None and cur is not None and old <= cur:
        old = None
    return cur, old, CURRENCY_SYMBOLS.get(symbol_text, "")


def _description(panel: Tag | None) -> tuple[str, str]:
    """(текст, html) опису; заголовок вкладки «Description»/«Опис» прибирається."""
    if not panel:
        return "", ""
    panel = BeautifulSoup(str(panel), "html.parser").find()
    first = panel.find(["h2", "h3"])
    if first and clean(first.get_text()).lower() in {"description", "опис", "описание"}:
        first.decompose()
    html = "".join(str(c) for c in panel.contents).strip()
    return clean_multiline(panel.get_text("\n")), html


def _attributes(soup: BeautifulSoup) -> dict[str, str]:
    attrs: dict[str, str] = {}
    for tr in soup.select("table.woocommerce-product-attributes tr, table.shop_attributes tr"):
        th, td = tr.find("th"), tr.find("td")
        if not th or not td:
            continue
        name = clean(th.get_text()).rstrip(":")
        parts = [clean(x.get_text()) for x in td.find_all(["a", "p"]) if not x.find(["a", "p"])]
        value = ", ".join(dict.fromkeys(p for p in parts if p)) or clean(td.get_text())
        if name:
            attrs[name] = value
    return attrs


def _images(soup: BeautifulSoup, page_url: str, ld: dict) -> list[str]:
    urls: list[str] = []
    for div in soup.select(".woocommerce-product-gallery__image"):
        a, img = div.find("a"), div.find("img")
        src = (a.get("href") if a and a.get("href", "#") != "#" else None) \
            or (img.get("data-large_image") or img.get("data-src") or img.get("src") if img else None)
        u = _abs(page_url, src)
        if u and u not in urls:
            urls.append(u)
    if not urls:
        img = ld.get("image")
        for src in (img if isinstance(img, list) else [img]):
            if isinstance(src, dict):
                src = src.get("url") or src.get("contentUrl")
            u = _abs(page_url, src) if isinstance(src, str) else ""
            if u and u not in urls:
                urls.append(u)
    if not urls:
        og = soup.select_one("meta[property='og:image']")
        if og and og.get("content"):
            urls.append(_abs(page_url, og["content"]))
    return urls


def _variants(soup: BeautifulSoup, page_url: str) -> list[Variant]:
    form = soup.select_one("form.variations_form[data-product_variations]")
    if not form:
        return []
    try:
        data = json.loads(form["data-product_variations"])
    except (json.JSONDecodeError, TypeError):
        return []
    if not isinstance(data, list):  # «false»: варіантів забагато, WooCommerce вантажить їх через AJAX
        return []
    labels: dict[str, str] = {}
    options: dict[str, dict[str, str]] = {}
    for sel in form.select("select[name^='attribute_']"):
        key = sel["name"]
        lab = form.select_one(f"label[for='{sel.get('id', '')}']")
        labels[key] = clean(lab.get_text()) if lab else key.replace("attribute_pa_", "").replace("attribute_", "")
        options[key] = {o.get("value", ""): clean(o.get_text()) for o in sel.find_all("option") if o.get("value")}
    out: list[Variant] = []
    for v in data:
        attrs = {}
        for key, val in (v.get("attributes") or {}).items():
            label = labels.get(key, key.replace("attribute_pa_", "").replace("attribute_", ""))
            attrs[label] = options.get(key, {}).get(val, val) if val else "Будь-який"
        price = v.get("display_price")
        regular = v.get("display_regular_price")
        img = v.get("image") or {}
        qty = v.get("max_qty")
        out.append(Variant(
            attributes=attrs,
            price=float(price) if price not in (None, "") else None,
            old_price=float(regular) if regular not in (None, "") and price not in (None, "")
            and float(regular) > float(price) else None,
            sku=str(v.get("sku") or ""),
            in_stock=bool(v.get("is_in_stock", True)),
            stock_qty=int(qty) if isinstance(qty, (int, float)) or (isinstance(qty, str) and qty.isdigit()) else None,
            image_url=_abs(page_url, img.get("full_src") or img.get("url")) if isinstance(img, dict) else "",
            source_id=str(v.get("variation_id") or ""),
        ))
    return out


def parse_product(html: str, url: str) -> Product:
    soup = _soup(html)
    ld = _jsonld_product(soup)
    root = soup.select_one("div.product[id^='product-'], div[id^='product-'].product") or soup
    summary = root.select_one(".summary") or root

    title = summary.select_one("h1.product_title, .product_title") or soup.find("h1")
    name = clean(title.get_text()) if title else clean(ld.get("name"))

    source_id = ""
    if isinstance(root, Tag) and root.get("id", "").startswith("product-"):
        source_id = root["id"].split("-", 1)[1]
    if not source_id:
        inp = soup.select_one("[name='add-to-cart'], [data-product_id]")
        if inp:
            source_id = str(inp.get("value") or inp.get("data-product_id") or "")

    price, old_price, currency = _prices(summary)
    offers = ld.get("offers") or {}
    offer = offers[0] if isinstance(offers, list) and offers else offers if isinstance(offers, dict) else {}
    if price is None and offer:
        price = parse_price(str(offer.get("price") or offer.get("lowPrice") or ""))
    currency = offer.get("priceCurrency") or currency

    sku_el = summary.select_one(".sku") or soup.select_one(".product_meta .sku")
    sku = clean(sku_el.get_text()) if sku_el else ""
    if not sku or sku.upper() == "N/A":
        sku = str(ld.get("sku") or "")

    stock_el = summary.select_one("p.stock") or root.select_one("p.stock")
    stock_text = clean(stock_el.get_text()) if stock_el else ""
    classes = " ".join(root.get("class", [])) if isinstance(root, Tag) else ""
    if stock_el:
        in_stock = "out-of-stock" not in stock_el.get("class", [])
    elif "outofstock" in classes.split():
        in_stock = False
    else:
        avail = str(offer.get("availability", "")) if offer else ""
        in_stock = "OutOfStock" not in avail
    m = re.search(r"(\d[\d\s]*)", stock_text)
    stock_qty = int(re.sub(r"\s", "", m.group(1))) if m and in_stock else (0 if not in_stock else None)

    crumbs = [clean(a.get_text()) for a in soup.select("nav.woocommerce-breadcrumb a, .woocommerce-breadcrumb a")]
    category_path = crumbs[1:] if len(crumbs) > 1 else []
    categories = [clean(a.get_text()) for a in soup.select(".product_meta .posted_in a, span.posted_in a")]
    tags = [clean(a.get_text()) for a in soup.select(".product_meta .tagged_as a, span.tagged_as a")]
    if not category_path and categories:
        category_path = [categories[0]]

    short = summary.select_one(".woocommerce-product-details__short-description")
    short_text, short_html = (clean_multiline(short.get_text("\n")), "".join(map(str, short.contents)).strip()) \
        if short else ("", "")
    desc_text, desc_html = _description(soup.select_one("#tab-description"))
    if not desc_text and ld.get("description"):
        desc_text = clean_multiline(str(ld["description"]))
        desc_html = f"<p>{desc_text}</p>"

    variants = _variants(soup, url)
    images = _images(soup, url, ld)
    for v in variants:
        if v.image_url and v.image_url not in images:
            images.append(v.image_url)
    if variants and price is None:
        prices = [v.price for v in variants if v.price is not None]
        price = min(prices) if prices else None
    if variants:
        in_stock = any(v.in_stock for v in variants)

    return Product(
        url=url, name=name, source_id=source_id, sku=sku, price=price, old_price=old_price,
        currency=currency, in_stock=in_stock, stock_qty=stock_qty, stock_text=stock_text,
        category_path=category_path, categories=categories or category_path[-1:], tags=tags,
        short_description=short_text, short_description_html=short_html,
        description=desc_text, description_html=desc_html,
        attributes=_attributes(soup), image_urls=images, variants=variants,
        scraped_at=datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC"),
    )
