"""Скачування фото товарів у папку з зрозумілими іменами: <назва>-<артикул>-01.jpg."""
from __future__ import annotations

import logging
import os
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.parse import unquote, urlsplit

import requests

from .http import Fetcher, RobotsDisallowed
from .models import Product
from .text import slugify

log = logging.getLogger(__name__)
IMAGE_EXT = {".jpg", ".jpeg", ".png", ".webp", ".gif", ".avif"}


def image_filename(product: Product, index: int, url: str) -> str:
    ext = os.path.splitext(unquote(urlsplit(url).path))[1].lower()
    if ext not in IMAGE_EXT:
        ext = ".jpg"
    stem = product.slug[:60]
    sku = slugify(product.sku) if product.sku else (product.source_id or "")
    if sku:
        stem = f"{stem}-{sku}"
    return f"{stem}-{index:02d}{ext}"


def _download(fetcher: Fetcher, url: str, path: Path) -> bool:
    if path.exists() and path.stat().st_size > 0:
        return True  # уже скачано минулого запуску
    tmp = path.with_suffix(path.suffix + ".part")
    try:
        r = fetcher.get(url, stream=True)
        ctype = r.headers.get("Content-Type", "")
        if ctype and not ctype.startswith("image/"):
            log.warning("Не картинка (%s): %s", ctype, url)
            return False
        with open(tmp, "wb") as f:
            for chunk in r.iter_content(64 * 1024):
                f.write(chunk)
        tmp.replace(path)
        return True
    except (requests.RequestException, RobotsDisallowed, OSError) as e:
        log.warning("Фото не скачано: %s (%s)", url, e)
        tmp.unlink(missing_ok=True)
        return False


def download_images(fetcher: Fetcher, products: list[Product], out_dir: Path, workers: int = 4) -> int:
    """Качає всі фото, записує відносні шляхи в product.local_images. Повертає кількість файлів."""
    img_dir = out_dir / "images"
    img_dir.mkdir(parents=True, exist_ok=True)
    jobs: list[tuple[Product, int, str, Path]] = []
    for p in products:
        p.local_images = []
        for i, url in enumerate(p.image_urls, 1):
            jobs.append((p, i, url, img_dir / image_filename(p, i, url)))
    with ThreadPoolExecutor(max_workers=max(1, workers)) as pool:
        results = list(pool.map(lambda j: _download(fetcher, j[2], j[3]), jobs))
    for (p, _i, _url, path), ok in zip(jobs, results):
        p.local_images.append(f"images/{path.name}" if ok else "")
    done = sum(results)
    log.info("Фото: скачано %d з %d", done, len(jobs))
    return done
