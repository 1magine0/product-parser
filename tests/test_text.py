import unittest

from tests.helpers import ROOT  # noqa: F401  (додає корінь проєкту в sys.path)
from shop_parser.pricing import PriceRule, fmt
from shop_parser.text import parse_dimensions_cm, parse_price, parse_weight_kg, slugify


class PriceParsing(unittest.TestCase):
    def test_formats(self):
        cases = {"£63.00": 63.0, "1 299,50 ₴": 1299.5, "$1,299.99": 1299.99, "1.299,99 €": 1299.99,
                 "12,50 грн": 12.5, "1,299": 1299.0, "1.299": 1299.0, "2 450 грн": 2450.0,
                 "1\xa0199,00\xa0₴": 1199.0, "Ціна не вказана": None, "": None, None: None}
        for text, expected in cases.items():
            with self.subTest(text=text):
                self.assertEqual(parse_price(text), expected)


class Slugs(unittest.TestCase):
    def test_cyrillic_is_transliterated(self):
        self.assertEqual(slugify("Худі «Тепло», сіре"), "khudi-teplo-sire")
        self.assertEqual(slugify("Футболка Ґудзик №5"), "futbolka-gudzyk-no5")
        self.assertEqual(slugify("Bulbasaur"), "bulbasaur")

    def test_empty(self):
        self.assertEqual(slugify("«»"), "")


class Units(unittest.TestCase):
    def test_weight(self):
        self.assertEqual(parse_weight_kg("15.2 kg"), 15.2)
        self.assertEqual(parse_weight_kg("650 г"), 0.65)
        self.assertEqual(parse_weight_kg("1,5 кг"), 1.5)
        self.assertIsNone(parse_weight_kg("легка"))

    def test_dimensions(self):
        self.assertEqual(parse_dimensions_cm("2 × 2 × 2 cm"), (2.0, 2.0, 2.0))
        self.assertEqual(parse_dimensions_cm("70 x 55 x 5 см"), (70.0, 55.0, 5.0))
        self.assertEqual(parse_dimensions_cm("300×200×10 мм"), (30.0, 20.0, 1.0))
        self.assertIsNone(parse_dimensions_cm("N/A"))


class Pricing(unittest.TestCase):
    def test_rate_markup_round(self):
        rule = PriceRule(rate=52.3, markup_pct=15, round_to=1, currency="UAH")
        self.assertEqual(rule.apply(63), 3789.0)       # 63 * 52.3 * 1.15 = 3789.1
        self.assertEqual(rule.currency_for("GBP"), "UAH")
        self.assertIsNone(rule.apply(None))

    def test_identity(self):
        self.assertTrue(PriceRule().is_identity)
        self.assertEqual(PriceRule().apply(9.999), 10.0)
        self.assertEqual(fmt(63.0), "63")
        self.assertEqual(fmt(63.5), "63.50")
        self.assertEqual(fmt(None), "")


if __name__ == "__main__":
    unittest.main()
