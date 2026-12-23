import unittest

from tests.helpers import _SHOP, product
from shop_parser.woocommerce import category_links, parse_listing


class Listing(unittest.TestCase):
    def test_links_and_next_page(self):
        links, nxt = parse_listing(_SHOP.html("/shop/"), "https://demo.example/shop/")
        self.assertEqual(links, ["https://demo.example/shop/bulbasaur/", "https://demo.example/shop/hoodie-teplo/",
                                 "https://demo.example/shop/tshirt/"])
        self.assertEqual(nxt, "https://demo.example/shop/page/2/")

    def test_last_page_has_no_next(self):
        _, nxt = parse_listing(_SHOP.html("/shop/page/2/"), "https://demo.example/shop/page/2/")
        self.assertIsNone(nxt)

    def test_categories(self):
        cats = category_links(_SHOP.html("/shop/"), "https://demo.example/shop/")
        self.assertEqual(cats["Одяг"], "https://demo.example/product-category/odyah/")


class SimpleProduct(unittest.TestCase):
    def setUp(self):
        self.p = product("/shop/bulbasaur/")

    def test_fields(self):
        p = self.p
        self.assertEqual((p.name, p.sku, p.source_id), ("Bulbasaur", "4391", "759"))
        self.assertEqual((p.price, p.old_price, p.currency), (63.0, None, "GBP"))
        self.assertEqual((p.in_stock, p.stock_qty), (True, 45))
        self.assertEqual(p.category_path, ["Pokemon"])
        self.assertEqual(p.categories, ["Pokemon", "Seed"])
        self.assertEqual(p.tags, ["bulbasaur", "Overgrow"])
        self.assertEqual(p.attributes, {"Weight": "15.2 kg", "Dimensions": "2 × 2 × 2 cm"})
        self.assertEqual(p.image_urls, ["https://demo.example/img/001.png"])

    def test_description_without_tab_heading(self):
        self.assertEqual(self.p.description, "Bulbasaur can be seen napping in bright sunlight.\nThere is a seed on its back.")
        self.assertNotIn("<h2>", self.p.description_html)
        self.assertTrue(self.p.description_html.startswith("<p>"))

    def test_related_products_are_ignored(self):
        self.assertNotEqual(self.p.price, 999)


class SaleProduct(unittest.TestCase):
    def setUp(self):
        self.p = product("/shop/hoodie-teplo/")

    def test_old_and_new_price(self):
        self.assertEqual((self.p.price, self.p.old_price, self.p.currency), (1199.0, 1500.0, "UAH"))
        self.assertEqual(self.p.discount_pct, 20.1)

    def test_gallery_all_images(self):
        self.assertEqual([u.rsplit("/", 1)[1] for u in self.p.image_urls],
                         ["hoodie-1.jpg", "hoodie-2.jpg", "hoodie-3.webp"])

    def test_breadcrumb_and_attributes(self):
        self.assertEqual(self.p.category_path, ["Одяг", "Худі"])
        self.assertEqual(self.p.attributes["Матеріал"], "Бавовна, поліестер")
        self.assertEqual(self.p.attributes["Колір"], "Сірий")
        self.assertIsNone(self.p.stock_qty)       # «В наявності» без кількості


class VariableProduct(unittest.TestCase):
    def setUp(self):
        self.p = product("/shop/tshirt/")

    def test_variants(self):
        vs = self.p.variants
        self.assertEqual(len(vs), 3)
        self.assertEqual(vs[0].attributes, {"Розмір": "S", "Колір": "Синій"})   # підписи з <label>, значення з <option>
        self.assertEqual((vs[0].price, vs[0].old_price, vs[0].stock_qty), (900.0, 1200.0, 5))
        self.assertFalse(vs[1].in_stock)
        self.assertEqual(self.p.variant_attribute_names, ["Розмір", "Колір"])

    def test_price_is_minimum_of_range(self):
        self.assertEqual(self.p.price, 900.0)

    def test_variant_images_added(self):
        self.assertIn("https://demo.example/img/tshirt-black.png", self.p.image_urls)


class FallbackToJsonLd(unittest.TestCase):
    def test_sku_image_description_from_schema(self):
        p = product("/shop/old-cap/")
        self.assertEqual(p.sku, "CAP-1")                 # у HTML «N/A»
        self.assertEqual(p.image_urls, ["https://demo.example/img/cap.jpg"])
        self.assertEqual(p.description, "Опис зі schema.org.")
        self.assertFalse(p.in_stock)
        self.assertEqual(p.stock_qty, 0)
        self.assertEqual(p.currency, "EUR")


if __name__ == "__main__":
    unittest.main()
