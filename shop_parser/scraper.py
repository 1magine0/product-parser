"""Обхід каталогу: сторінки зі списком товарів -> картки товарів."""
from __future__ import annotations

import logging
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass, field

import requests

from .http import Fetcher, RobotsDisallowed
from .models import Product
from .woocommerce import category_links, parse_listing, parse_product

log = logging.getLogger(__name__)


@dataclass
class ScrapeResult:
    products: list[Product] = field(default_factory=list)
    errors: list[tuple[str, str]] = field(default_factory=list)   # (адреса, причина)
    pages: int = 0


def resolve_category(fetcher: Fetcher, shop_url: str, name: str) -> str:
    links = category_links(fetcher.get_text(shop_url), shop_url)
    for title, url in links.items():
        if title.lower() == name.lower():
            return url
    raise SystemExit(f"Категорію «{name}» не знайдено. Є: {', '.join(sorted(links)) or 'нічого'}")


def collect_product_urls(fetcher: Fetcher, start_url: str, max_pages: int | None = None,
                         result: ScrapeResult | None = None) -> list[str]:
    urls: list[str] = []
    page_url: str | None = start_url
    seen_pages: set[str] = set()
    while page_url and page_url not in seen_pages:
        if max_pages and len(seen_pages) >= max_pages:
            break
        seen_pages.add(page_url)
        try:
            links, page_url_next = parse_listing(fetcher.get_text(page_url), page_url)
        except (requests.RequestException, RobotsDisallowed) as e:
            log.error("Сторінка каталогу недоступна: %s (%s)", page_url, e)
            if result is not None:
                result.errors.append((page_url, str(e)))
            break
        new = [u for u in links if u not in urls]
        urls.extend(new)
        log.info("Сторінка %d: %d товарів (усього %d)", len(seen_pages), len(new), len(urls))
        page_url = page_url_next
    if result is not None:
        result.pages = len(seen_pages)
    return urls


def scrape(fetcher: Fetcher, start_url: str, max_pages: int | None = None,
           max_products: int | None = None, workers: int = 4) -> ScrapeResult:
    result = ScrapeResult()
    urls = collect_product_urls(fetcher, start_url, max_pages, result)
    if max_products:
        urls = urls[:max_products]
    by_url: dict[str, Product] = {}

    def work(url: str) -> Product:
        return parse_product(fetcher.get_text(url), url)

    with ThreadPoolExecutor(max_workers=max(1, workers)) as pool:
        futures = {pool.submit(work, u): u for u in urls}
        for i, fut in enumerate(as_completed(futures), 1):
            url = futures[fut]
            try:
                by_url[url] = fut.result()
            except RobotsDisallowed:
                log.info("Пропущено, robots.txt забороняє: %s", url)
                result.errors.append((url, "заборонено robots.txt"))
            except Exception as e:  # одна зламана картка не зупиняє весь збір
                log.warning("Картка не зібрана: %s (%s)", url, e)
                result.errors.append((url, f"{type(e).__name__}: {e}"))
            if i % 25 == 0 or i == len(urls):
                log.info("Картки: %d/%d", i, len(urls))

    seen_keys: set[str] = set()
    for url in urls:  # порядок як на сайті, без дублів за артикулом/ID
        p = by_url.get(url)
        if not p:
            continue
        key = p.sku or p.source_id or p.url
        if key in seen_keys:
            continue
        seen_keys.add(key)
        result.products.append(p)
    return result
