"""Локальний «магазин» з розміткою як у WooCommerce (тема Storefront) для тестів без інтернету.

Розмітка повторює шаблони WooCommerce: ul.products > li.product, a.next.page-numbers,
h1.product_title, p.price з del/ins, .woocommerce-product-gallery__image,
table.woocommerce-product-attributes, form.variations_form[data-product_variations], JSON-LD.
"""
from __future__ import annotations

import base64
import html
import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

PNG = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8BQDwAEhQGAhKmMIQAAAABJRU5ErkJggg==")


def money(v: float, sym: str = "£") -> str:
    return (f'<span class="woocommerce-Price-amount amount"><bdi><span class="woocommerce-Price-currencySymbol">'
            f'{sym}</span>{v:,.2f}</bdi></span>')


def page(body: str, ld: dict | None = None) -> str:
    script = f'<script type="application/ld+json">{json.dumps(ld)}</script>' if ld else ""
    return f"<!DOCTYPE html><html><head><meta charset='utf-8'><title>Demo</title>{script}</head><body>{body}</body></html>"


def loop_item(slug: str, name: str, price_html: str) -> str:
    return (f'<li class="product type-product"><a href="/shop/{slug}/" class="woocommerce-LoopProduct-link '
            f'woocommerce-loop-product__link"><img src="/img/{slug}-350x350.png">'
            f'<h2 class="woocommerce-loop-product__title">{html.escape(name)}</h2>'
            f'<span class="price">{price_html}</span></a>'
            f'<a href="/shop/?add-to-cart=1" class="button add_to_cart_button">Add</a></li>')


SIDEBAR = ('<ul class="product-categories"><li><a href="/product-category/odyah/">Одяг</a> (2)</li>'
           '<li><a href="/product-category/aksesuary/">Аксесуари</a> (3)</li></ul>')


def listing(items: list[str], next_href: str | None) -> str:
    nxt = f'<li><a class="next page-numbers" href="{next_href}">&rarr;</a></li>' if next_href else ""
    return page(f'{SIDEBAR}<ul class="products columns-4">{"".join(items)}</ul>'
                f'<nav class="woocommerce-pagination"><ul class="page-numbers">'
                f'<li><span class="page-numbers current">1</span></li>{nxt}</ul></nav>')


def product_page(pid: int, name: str, price_block: str, *, sku: str = "", stock: str = "",
                 stock_cls: str = "in-stock", crumbs=("Shop",), cats=(), tags=(), short: str = "",
                 desc: str = "", attrs=(), images=(), variations=None, var_selects="", ld=None,
                 product_cls: str = "instock") -> str:
    gallery = "".join(f'<div class="woocommerce-product-gallery__image"><a href="{src}"><img src="{src}" '
                      f'data-large_image="{src}"></a></div>' for src in images)
    crumb_html = '<a href="/">Home</a> / ' + " / ".join(f'<a href="/c/{i}/">{html.escape(c)}</a>'
                                                     for i, c in enumerate(crumbs)) + f" / {html.escape(name)}"
    stock_html = f'<p class="stock {stock_cls}">{stock}</p>' if stock else ""
    sku_html = f'<span class="sku_wrapper">SKU: <span class="sku">{sku or "N/A"}</span></span>'
    cats_html = ('<span class="posted_in">Categories: ' + ", ".join(f'<a href="/c/{c}/" rel="tag">{c}</a>' for c in cats)
                 + "</span>") if cats else ""
    tags_html = ('<span class="tagged_as">Tags: ' + ", ".join(f'<a href="/t/{t}/" rel="tag">{t}</a>' for t in tags)
                 + "</span>") if tags else ""
    rows = "".join(f'<tr class="woocommerce-product-attributes-item"><th class="woocommerce-product-attributes-item__label">'
                   f'{html.escape(k)}</th><td class="woocommerce-product-attributes-item__value">{v}</td></tr>'
                   for k, v in attrs)
    form = ""
    if variations is not None:
        form = (f'<form class="variations_form cart" data-product_id="{pid}" '
                f'data-product_variations="{html.escape(json.dumps(variations))}">'
                f'<table class="variations">{var_selects}</table></form>')
    short_html = f'<div class="woocommerce-product-details__short-description"><p>{short}</p></div>' if short else ""
    desc_html = (f'<div class="woocommerce-Tabs-panel" id="tab-description"><h2>Description</h2>{desc}</div>'
                 if desc else "")
    body = (f'<nav class="woocommerce-breadcrumb">{crumb_html}</nav>'
            f'<div id="product-{pid}" class="product type-product {product_cls}">'
            f'<div class="woocommerce-product-gallery">{gallery}</div>'
            f'<div class="summary entry-summary"><h1 class="product_title entry-title">{html.escape(name)}</h1>'
            f'<p class="price">{price_block}</p>{short_html}{stock_html}{form}'
            f'<div class="product_meta">{sku_html}{cats_html}{tags_html}</div></div>'
            f'<div class="woocommerce-tabs">{desc_html}<div id="tab-additional_information">'
            f'<table class="woocommerce-product-attributes shop_attributes">{rows}</table></div></div>'
            f'<section class="related products"><ul class="products">{loop_item("other", "Other", money(999))}</ul></section>'
            f'</div>')
    return page(body, ld)


VARIATIONS = [
    {"attributes": {"attribute_pa_rozmir": "s", "attribute_kolir": "Синій"}, "display_price": 900,
     "display_regular_price": 1200, "sku": "TS-01-S-BL", "is_in_stock": True, "max_qty": 5,
     "variation_id": 301, "image": {"full_src": "/img/tshirt-blue.png"}},
    {"attributes": {"attribute_pa_rozmir": "m", "attribute_kolir": "Синій"}, "display_price": 1200,
     "display_regular_price": 1200, "sku": "TS-01-M-BL", "is_in_stock": False, "max_qty": "",
     "variation_id": 302, "image": {"full_src": "/img/tshirt-blue.png"}},
    {"attributes": {"attribute_pa_rozmir": "l", "attribute_kolir": "Чорний"}, "display_price": 1250,
     "display_regular_price": 1250, "sku": "", "is_in_stock": True, "max_qty": 2,
     "variation_id": 303, "image": {"full_src": "/img/tshirt-black.png"}},
]
VAR_SELECTS = ('<tr><th class="label"><label for="pa_rozmir">Розмір</label></th><td>'
               '<select id="pa_rozmir" name="attribute_pa_rozmir"><option value="">Оберіть</option>'
               '<option value="s">S</option><option value="m">M</option><option value="l">L</option></select></td></tr>'
               '<tr><th class="label"><label for="kolir">Колір</label></th><td>'
               '<select id="kolir" name="attribute_kolir"><option value="">Оберіть</option>'
               '<option value="Синій">Синій</option><option value="Чорний">Чорний</option></select></td></tr>')


def build_site() -> dict[str, tuple[int, str, bytes]]:
    """Адреса -> (код відповіді, Content-Type, тіло)."""
    h = "text/html; charset=utf-8"
    pages = {
        "/robots.txt": (200, "text/plain", b"User-agent: *\nDisallow: /private/\n"),
        "/shop/": (200, h, listing([
            loop_item("bulbasaur", "Bulbasaur", money(63)),
            loop_item("hoodie-teplo", "Худі «Тепло», сіре", f"<del>{money(1500, '₴')}</del> <ins>{money(1199, '₴')}</ins>"),
            loop_item("tshirt", "Футболка базова", f"{money(900, '₴')} – {money(1250, '₴')}"),
        ], "/shop/page/2/").encode()),
        "/shop/page/2/": (200, h, listing([
            loop_item("old-cap", "=Кепка (архів)", money(10)),
            loop_item("broken", "Зламаний товар", money(1)),
            loop_item("bulbasaur", "Bulbasaur", money(63)),       # дубль
            loop_item("secret", "Прихований", money(5)).replace("/shop/secret/", "/private/secret/"),
        ], None).encode()),
        "/product-category/odyah/": (200, h, listing([
            loop_item("hoodie-teplo", "Худі «Тепло», сіре", money(1199, "₴")),
            loop_item("tshirt", "Футболка базова", money(900, "₴")),
        ], None).encode()),
        "/shop/bulbasaur/": (200, h, product_page(
            759, "Bulbasaur", money(63), sku="4391", stock="45 in stock", crumbs=("Pokemon",),
            cats=("Pokemon", "Seed"), tags=("bulbasaur", "Overgrow"),
            short="Bulbasaur can be seen napping in bright sunlight.",
            desc="<p>Bulbasaur can be seen napping in bright sunlight.</p><p>There is a seed on its back.</p>",
            attrs=(("Weight", "15.2 kg"), ("Dimensions", "2 × 2 × 2 cm")), images=("/img/001.png",),
            ld={"@context": "https://schema.org/", "@graph": [{"@type": "Product", "name": "Bulbasaur", "sku": "4391",
                "offers": [{"@type": "Offer", "price": "63.00", "priceCurrency": "GBP",
                            "availability": "https://schema.org/InStock"}]}]}).encode()),
        "/shop/hoodie-teplo/": (200, h, product_page(
            812, "Худі «Тепло», сіре", f"<del>{money(1500, '₴')}</del> <ins>{money(1199, '₴')}</ins>",
            sku="HD-77", stock="В наявності", crumbs=("Одяг", "Худі"), cats=("Худі", "Новинки"),
            tags=("худі", "флис"), short="Тепле худі з начосом.",
            desc="<p>Тепле худі з начосом.</p><ul><li>Капюшон</li><li>Кишеня-кенгуру</li></ul>",
            attrs=(("Матеріал", "<p>Бавовна, поліестер</p>"), ("Колір", '<p><a href="/c/gray/">Сірий</a></p>'),
                   ("Вага", "650 г"), ("Розміри", "70 x 55 x 5 см"), ("Бренд", "Тепло")),
            images=("/img/hoodie-1.jpg", "/img/hoodie-2.jpg", "/img/hoodie-3.webp"),
            ld={"@type": "Product", "name": "Худі", "offers": {"price": "1199", "priceCurrency": "UAH"}}).encode()),
        "/shop/tshirt/": (200, h, product_page(
            900, "Футболка базова", f"{money(900, '₴')} – {money(1250, '₴')}", sku="TS-01",
            crumbs=("Одяг", "Футболки"), cats=("Футболки",), short="Базова футболка.",
            desc="<p>Базова футболка з бавовни.</p>",
            attrs=(("Розмір", "S, M, L"), ("Колір", "Синій, Чорний"), ("Склад", "100% бавовна")),
            images=("/img/tshirt-main.png",), variations=VARIATIONS, var_selects=VAR_SELECTS,
            ld={"@type": "Product", "offers": [{"@type": "AggregateOffer", "lowPrice": "900",
                                                "priceCurrency": "UAH"}]}).encode()),
        "/shop/old-cap/": (200, h, product_page(
            44, "=Кепка (архів)", money(10), stock="Немає в наявності", stock_cls="out-of-stock",
            crumbs=("Аксесуари",), cats=("Аксесуари",), images=(),
            ld={"@type": "Product", "name": "Кепка", "description": "Опис зі schema.org.",
                "image": ["/img/cap.jpg"], "sku": "CAP-1",
                "offers": {"price": "10", "priceCurrency": "EUR",
                           "availability": "https://schema.org/OutOfStock"}}, product_cls="outofstock").encode()),
        "/shop/broken/": (500, h, b"Internal Server Error"),
        "/private/secret/": (200, h, product_page(1, "Secret", money(5)).encode()),
    }
    for name in ("001.png", "hoodie-1.jpg", "hoodie-2.jpg", "hoodie-3.webp", "tshirt-main.png",
                 "tshirt-blue.png", "tshirt-black.png", "cap.jpg"):
        pages[f"/img/{name}"] = (200, "image/png", PNG)
    return pages


class DemoShop:
    """Запускає магазин на випадковому порту: with DemoShop() as shop: shop.url('/shop/')."""

    def __init__(self):
        self.pages = build_site()
        self.hits: list[str] = []
        site = self

        class Handler(BaseHTTPRequestHandler):
            def do_GET(self):  # noqa: N802
                path = self.path.split("?")[0]
                site.hits.append(path)
                code, ctype, body = site.pages.get(path, (404, "text/plain", b"not found"))
                self.send_response(code)
                self.send_header("Content-Type", ctype)
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def log_message(self, *a):
                pass

        self.server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)

    def url(self, path: str) -> str:
        return f"http://127.0.0.1:{self.server.server_address[1]}{path}"

    def html(self, path: str) -> str:
        return self.pages[path][2].decode()

    def __enter__(self):
        self.thread.start()
        return self

    def __exit__(self, *exc):
        self.server.shutdown()
        self.server.server_close()
