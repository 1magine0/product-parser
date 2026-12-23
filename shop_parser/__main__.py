"""Запуск: python -m shop_parser [параметри]. Довідка: python -m shop_parser --help"""
from __future__ import annotations

import argparse
import logging
import sys
import time
from pathlib import Path

from . import __version__
from .exporters import prom, shopify, universal, woocommerce
from .http import DEFAULT_UA, Fetcher
from .images import download_images
from .models import Product
from .pricing import PriceRule
from .scraper import resolve_category, scrape

DEMO_SHOP = "https://scrapeme.live/shop/"
ALL_FORMATS = ("xlsx", "csv", "json", "woocommerce", "shopify", "prom")


def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(
        prog="python -m shop_parser",
        description="Збирає товари інтернет-магазину на WooCommerce (ціни, фото, характеристики) "
                    "і готує файли імпорту для WooCommerce, Shopify і Prom.ua.")
    ap.add_argument("--url", default=DEMO_SHOP, help=f"сторінка каталогу (за замовчуванням {DEMO_SHOP})")
    ap.add_argument("--category", help="назва категорії замість усього каталогу")
    ap.add_argument("--max-pages", type=int, help="обмежити кількість сторінок каталогу")
    ap.add_argument("--max-products", type=int, help="обмежити кількість товарів")
    ap.add_argument("--workers", type=int, default=4, help="скільки сторінок качати паралельно (4)")
    ap.add_argument("--delay", type=float, default=0.5, help="пауза між запитами, секунд (0.5)")
    ap.add_argument("--retries", type=int, default=3, help="повтори при збоях і 429/5xx (3)")
    ap.add_argument("--user-agent", default=DEFAULT_UA)
    ap.add_argument("--no-images", action="store_true", help="не качати фото")
    ap.add_argument("--out-dir", default="output", help="папка для результатів (output)")
    ap.add_argument("--formats", default=",".join(ALL_FORMATS),
                    help="через кому: " + ", ".join(ALL_FORMATS))
    ap.add_argument("--rate", type=float, default=1.0, help="курс перерахунку цін для файлів імпорту")
    ap.add_argument("--markup", type=float, default=0.0, help="націнка, %% (для файлів імпорту)")
    ap.add_argument("--round", dest="round_to", type=float, default=0.0,
                    help="округлення цін: 1 — до цілих, 10 — до десятків")
    ap.add_argument("--currency", default="", help="валюта у файлах імпорту, напр. UAH")
    ap.add_argument("--image-base-url", default="",
                    help="адреса, куди ви викладете папку images/ (тоді в імпорті будуть ваші посилання)")
    ap.add_argument("--shopify-status", default="active", choices=("active", "draft", "archived"))
    ap.add_argument("--from-json", help="не парсити сайт, а взяти товари з products.json попереднього запуску")
    ap.add_argument("--ignore-robots", action="store_true",
                    help="не перевіряти robots.txt (лише для сайтів, де у вас є дозвіл)")
    ap.add_argument("--version", action="version", version=__version__)
    return ap


def setup_logging(out_dir: Path) -> None:
    fmt = logging.Formatter("%(asctime)s %(levelname)-7s %(message)s", "%H:%M:%S")
    root = logging.getLogger()
    root.setLevel(logging.INFO)
    for h in (logging.StreamHandler(sys.stdout), logging.FileHandler(out_dir / "run.log", encoding="utf-8")):
        h.setFormatter(fmt)
        root.addHandler(h)
    logging.getLogger("urllib3").setLevel(logging.WARNING)


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    formats = [f.strip() for f in args.formats.split(",") if f.strip()]
    unknown = set(formats) - set(ALL_FORMATS)
    if unknown:
        raise SystemExit(f"Невідомі формати: {', '.join(sorted(unknown))}")
    out = Path(args.out_dir)
    out.mkdir(parents=True, exist_ok=True)
    setup_logging(out)
    log = logging.getLogger("shop_parser")
    started = time.monotonic()

    fetcher = Fetcher(delay=args.delay, retries=args.retries, user_agent=args.user_agent,
                      respect_robots=not args.ignore_robots)
    errors: list[tuple[str, str]] = []
    if args.from_json:
        import json
        products = [Product.from_dict(d) for d in json.loads(Path(args.from_json).read_text(encoding="utf-8"))]
        log.info("Товари з %s: %d", args.from_json, len(products))
    else:
        start = resolve_category(fetcher, args.url, args.category) if args.category else args.url
        if not fetcher.allowed(start):
            log.error("robots.txt сайту забороняє збір з %s — зупиняюсь.", start)
            return 2
        crawl_delay = fetcher.crawl_delay(start)
        if crawl_delay and crawl_delay > fetcher.delay:
            log.info("robots.txt просить паузу %.1f с — виставляю її", crawl_delay)
            fetcher.delay = crawl_delay
        log.info("Старт: %s", start)
        res = scrape(fetcher, start, args.max_pages, args.max_products, args.workers)
        products, errors = res.products, res.errors
        log.info("Зібрано товарів: %d зі сторінок каталогу: %d", len(products), res.pages)
        if not args.no_images and products:
            download_images(fetcher, products, out, args.workers)

    if not products:
        log.error("Жодного товару не зібрано.")
        return 1

    rule = PriceRule(rate=args.rate, markup_pct=args.markup, round_to=args.round_to, currency=args.currency)
    written = []
    if "xlsx" in formats:
        written.append(universal.write_xlsx(products, out / "products.xlsx"))
    if "csv" in formats:
        written.append(universal.write_csv(products, out / "products.csv"))
    if "json" in formats:
        written.append(universal.write_json(products, out / "products.json"))
    if "woocommerce" in formats:
        written.append(woocommerce.write(products, out / "import_woocommerce.csv", rule, args.image_base_url))
    if "shopify" in formats:
        written.append(shopify.write(products, out / "import_shopify.csv", rule, args.image_base_url,
                                     args.shopify_status))
    if "prom" in formats:
        written.append(prom.write(products, out / "import_prom.xlsx", rule, args.image_base_url))
    if errors:
        (out / "errors.csv").write_text("url,error\n" + "\n".join(f'"{u}","{e}"' for u, e in errors),
                                        encoding="utf-8-sig")
        log.warning("Помилок: %d (деталі в errors.csv)", len(errors))
    for path in written:
        log.info("Файл: %s", path)
    log.info("Готово за %.0f с, запитів до сайту: %d", time.monotonic() - started, fetcher.requests_made)
    return 0


if __name__ == "__main__":
    sys.exit(main())
