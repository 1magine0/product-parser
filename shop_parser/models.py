"""Структури даних: товар і його варіант (розмір, колір тощо)."""
from __future__ import annotations

from dataclasses import asdict, dataclass, field

from .text import slugify


@dataclass
class Variant:
    attributes: dict[str, str]            # {"Розмір": "M", "Колір": "Синій"}
    price: float | None = None
    old_price: float | None = None
    sku: str = ""
    in_stock: bool = True
    stock_qty: int | None = None
    image_url: str = ""
    source_id: str = ""

    @property
    def title(self) -> str:
        return " / ".join(v for v in self.attributes.values() if v)


@dataclass
class Product:
    url: str
    name: str
    source_id: str = ""
    sku: str = ""
    price: float | None = None
    old_price: float | None = None
    currency: str = ""
    in_stock: bool = True
    stock_qty: int | None = None
    stock_text: str = ""
    category_path: list[str] = field(default_factory=list)   # з «хлібних крихт»: ["Одяг", "Худі"]
    categories: list[str] = field(default_factory=list)      # усі категорії товару
    tags: list[str] = field(default_factory=list)
    short_description: str = ""
    short_description_html: str = ""
    description: str = ""
    description_html: str = ""
    attributes: dict[str, str] = field(default_factory=dict)  # характеристики
    image_urls: list[str] = field(default_factory=list)
    variants: list[Variant] = field(default_factory=list)
    local_images: list[str] = field(default_factory=list)     # шляхи до скачаних фото
    scraped_at: str = ""

    @property
    def slug(self) -> str:
        return slugify(self.name) or (self.source_id or "product")

    @property
    def is_variable(self) -> bool:
        return bool(self.variants)

    @property
    def main_category(self) -> str:
        if self.category_path:
            return self.category_path[-1]
        return self.categories[0] if self.categories else ""

    @property
    def discount_pct(self) -> float | None:
        if self.price and self.old_price and self.old_price > self.price:
            return round((1 - self.price / self.old_price) * 100, 1)
        return None

    @property
    def variant_attribute_names(self) -> list[str]:
        names: list[str] = []
        for v in self.variants:
            for k in v.attributes:
                if k not in names:
                    names.append(k)
        return names

    def to_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def from_dict(cls, d: dict) -> "Product":
        d = dict(d)
        d["variants"] = [Variant(**v) for v in d.get("variants", [])]
        return cls(**d)
