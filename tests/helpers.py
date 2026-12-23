import csv
import io
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from shop_parser.woocommerce import parse_product  # noqa: E402
from tests.demo_site import DemoShop  # noqa: E402

_SHOP = DemoShop()


def product(path: str):
    """Товар з локального магазину (без мережі)."""
    return parse_product(_SHOP.html(path), "https://demo.example" + path)


def all_products():
    return [product(p) for p in ("/shop/bulbasaur/", "/shop/hoodie-teplo/", "/shop/tshirt/", "/shop/old-cap/")]


def read_csv(path) -> tuple[list[str], list[dict]]:
    text = Path(path).read_text(encoding="utf-8-sig")
    reader = csv.DictReader(io.StringIO(text))
    return reader.fieldnames, list(reader)
