"""Експорт у таблиці та файли імпорту CMS."""
from __future__ import annotations

from ..models import Product


def image_refs(p: Product, image_base_url: str = "") -> list[str]:
    """Посилання на фото для файлу імпорту.

    За замовчуванням — оригінальні адреси з сайту-донора. З --image-base-url — адреси на
    вашому хостингу, куди ви завантажили папку images/ (CMS скачає фото звідти).
    """
    if not image_base_url:
        return list(p.image_urls)
    base = image_base_url.rstrip("/") + "/"
    return [base + path.split("/", 1)[-1] if path else url
            for url, path in zip(p.image_urls, p.local_images or [""] * len(p.image_urls))]


def variant_image_ref(p: Product, url: str, image_base_url: str = "") -> str:
    if not url:
        return ""
    refs = image_refs(p, image_base_url)
    return refs[p.image_urls.index(url)] if url in p.image_urls else url


def safe_cell(value):
    """Захист від «формул» у CSV/Excel: рядок, що починається з =, +, -, @, не стане формулою."""
    if isinstance(value, str) and value[:1] in ("=", "+", "-", "@") and not value[1:2].isdigit():
        return "'" + value
    return value
