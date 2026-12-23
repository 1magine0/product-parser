"""Робота з текстом: пробіли, транслітерація, «людські» імена файлів, ціни, вага і розміри."""
from __future__ import annotations

import re
import unicodedata

_UA = {
    "а": "a", "б": "b", "в": "v", "г": "h", "ґ": "g", "д": "d", "е": "e", "є": "ie", "ж": "zh",
    "з": "z", "и": "y", "і": "i", "ї": "i", "й": "i", "к": "k", "л": "l", "м": "m", "н": "n",
    "о": "o", "п": "p", "р": "r", "с": "s", "т": "t", "у": "u", "ф": "f", "х": "kh", "ц": "ts",
    "ч": "ch", "ш": "sh", "щ": "shch", "ь": "", "ю": "iu", "я": "ia", "'": "", "’": "", "ʼ": "",
    # російські літери, які трапляються в назвах
    "ё": "e", "ы": "y", "э": "e", "ъ": "",
}


def clean(text: str | None) -> str:
    """Схлопує пробіли й переноси, прибирає нерозривні пробіли."""
    if not text:
        return ""
    text = text.replace("\xa0", " ").replace("\u200b", "")
    return re.sub(r"\s+", " ", text).strip()


def clean_multiline(text: str | None) -> str:
    """Як clean(), але зберігає абзаци."""
    if not text:
        return ""
    lines = [clean(line) for line in text.replace("\xa0", " ").splitlines()]
    out: list[str] = []
    for line in lines:
        if line or (out and out[-1]):
            out.append(line)
    return "\n".join(out).strip()


def transliterate(text: str) -> str:
    out = []
    for ch in text:
        low = ch.lower()
        if low in _UA:
            t = _UA[low]
            out.append(t.capitalize() if ch != low and t else t)
        else:
            out.append(ch)
    return "".join(out)


def slugify(text: str, max_len: int = 80) -> str:
    """«Худі Abominable, синє» -> 'khudi-abominable-synie' (для URL handle і імен файлів)."""
    text = transliterate(text or "")
    text = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode()
    text = re.sub(r"[^a-zA-Z0-9]+", "-", text).strip("-").lower()
    return text[:max_len].rstrip("-")


def parse_price(text: str | None) -> float | None:
    """'£63.00', '1 299,50 ₴', '$1,299.99', '1.299,99 €' -> число."""
    if text is None:
        return None
    s = str(text).replace("\xa0", "").replace(" ", "").replace("\u202f", "")
    s = re.sub(r"[^\d.,]", "", s)
    if not s or not re.search(r"\d", s):
        return None
    if "," in s and "." in s:
        if s.rfind(",") > s.rfind("."):
            s = s.replace(".", "").replace(",", ".")
        else:
            s = s.replace(",", "")
    elif "," in s:
        parts = s.split(",")
        s = s.replace(",", "") if len(parts) > 2 or len(parts[-1]) == 3 else s.replace(",", ".")
    elif s.count(".") > 1 or (s.count(".") == 1 and len(s.split(".")[-1]) == 3):
        s = s.replace(".", "")
    try:
        return round(float(s), 2)
    except ValueError:
        return None


_NUM = r"(\d+(?:[.,]\d+)?)"
_WEIGHT_UNITS = {"kg": 1.0, "кг": 1.0, "g": 0.001, "г": 0.001, "гр": 0.001, "lbs": 0.453592,
                 "lb": 0.453592, "oz": 0.0283495}
_LEN_UNITS = {"cm": 1.0, "см": 1.0, "mm": 0.1, "мм": 0.1, "m": 100.0, "м": 100.0, "in": 2.54}


def _num(s: str) -> float:
    return float(s.replace(",", "."))


def parse_weight_kg(text: str | None) -> float | None:
    """'15.2 kg' -> 15.2; '500 г' -> 0.5."""
    m = re.search(_NUM + r"\s*([a-zа-яії]+)", (text or "").lower())
    if not m or m.group(2) not in _WEIGHT_UNITS:
        return None
    return round(_num(m.group(1)) * _WEIGHT_UNITS[m.group(2)], 4)


def parse_dimensions_cm(text: str | None) -> tuple[float, float, float] | None:
    """'2 × 2 × 2 cm' -> (2.0, 2.0, 2.0) у порядку Д × Ш × В, як їх показує WooCommerce."""
    t = (text or "").lower().replace("х", "x").replace("×", "x").replace("*", "x")
    m = re.search(_NUM + r"\s*x\s*" + _NUM + r"\s*x\s*" + _NUM + r"\s*([a-zа-я]+)?", t)
    if not m:
        return None
    factor = _LEN_UNITS.get(m.group(4) or "cm")
    if factor is None:
        return None
    return tuple(round(_num(m.group(i)) * factor, 2) for i in (1, 2, 3))  # type: ignore[return-value]


WEIGHT_KEYS = ("weight", "вага", "вес")
DIMENSION_KEYS = ("dimensions", "розміри", "габарити", "размеры", "габариты")


def find_attr(attributes: dict[str, str], keys: tuple[str, ...]) -> str | None:
    for name, value in attributes.items():
        if name.strip().lower() in keys:
            return value
    return None
