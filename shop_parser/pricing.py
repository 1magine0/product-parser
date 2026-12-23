"""Перерахунок цін для файлів імпорту: курс, націнка, округлення, валюта."""
from __future__ import annotations

from dataclasses import dataclass


@dataclass
class PriceRule:
    rate: float = 1.0           # курс: 1 одиниця валюти сайту = rate одиниць цільової валюти
    markup_pct: float = 0.0     # націнка у відсотках
    round_to: float = 0.0       # 0 — до копійок; 1 — до гривні; 10 — до десятків
    currency: str = ""          # валюта файлу імпорту; порожньо — як на сайті

    def apply(self, price: float | None) -> float | None:
        if price is None:
            return None
        value = price * self.rate * (1 + self.markup_pct / 100)
        if self.round_to:
            value = round(value / self.round_to) * self.round_to
        return round(value, 2)

    def currency_for(self, source_currency: str) -> str:
        return self.currency or source_currency

    @property
    def is_identity(self) -> bool:
        return self.rate == 1.0 and not self.markup_pct and not self.round_to


def fmt(value: float | None) -> str:
    """Число для CSV: 63 -> '63', 63.5 -> '63.50'."""
    if value is None:
        return ""
    return str(int(value)) if float(value).is_integer() else f"{value:.2f}"
