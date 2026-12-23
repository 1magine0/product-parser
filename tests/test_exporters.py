import tempfile
import unittest
from pathlib import Path

from openpyxl import load_workbook

from tests.helpers import all_products, product, read_csv
from shop_parser.exporters import prom, shopify, universal, woocommerce
from shop_parser.pricing import PriceRule

# Офіційні назви колонок (довідка Shopify, грудень 2026) — у такому порядку
SHOPIFY_DOC = [
    "Title", "URL handle", "Description", "Vendor", "Product category", "Type", "Tags",
    "Collection (import only)", "Published on online store", "Status", "SKU", "Barcodes",
    "Option1 name", "Option1 value", "Option1 LinkedTo", "Price", "Price / International",
    "Compare-at price", "Compare-at price / International", "Cost per item", "Charge tax",
    "Inventory tracker", "Inventory quantity", "Continue selling when out of stock",
    "Weight value (grams)", "Weight unit for display", "Packed product length", "Packed product width",
    "Packed product height", "Packed product dimension unit", "Requires shipping", "Fulfillment service",
    "Included / [Primary]", "Included / International", "Product image URL", "Image position",
    "Image alt text", "Variant image URL", "Gift card", "SEO title", "SEO description",
    "Google Shopping / Google Product Category", "Google Shopping (Unstructured metafield)", "Metafields",
]
# Колонки зі схеми імпорту WooCommerce (Product CSV Import Schema)
WOO_SCHEMA = {
    "ID", "Type", "SKU", "Name", "Published", "Is featured?", "Visibility in catalog", "Short description",
    "Description", "Date sale price starts", "Date sale price ends", "Tax status", "Tax class", "In stock?",
    "Stock", "Low stock amount", "Backorders allowed?", "Sold individually?", "Weight (kg)", "Length (cm)",
    "Width (cm)", "Height (cm)", "Allow customer reviews?", "Purchase note", "Sale price", "Regular price",
    "Categories", "Tags", "Shipping class", "Images", "Download limit", "Download expiry days", "Parent",
    "Grouped products", "Upsells", "Cross-sells", "External URL", "Button text", "Position",
}


class Tmp(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self._tmp.name)

    def tearDown(self):
        self._tmp.cleanup()


class WooCommerceCsv(Tmp):
    def setUp(self):
        super().setUp()
        self.header, rows = read_csv(woocommerce.write(all_products(), self.dir / "w.csv"))
        self.by_sku = {r["SKU"]: r for r in rows}
        self.rows = rows

    def test_columns_follow_schema(self):
        for col in self.header:
            with self.subTest(col=col):
                self.assertTrue(col in WOO_SCHEMA or col.startswith("Attribute "), col)

    def test_sale_price_mapping(self):
        r = self.by_sku["HD-77"]
        self.assertEqual((r["Regular price"], r["Sale price"]), ("1500", "1199"))
        self.assertEqual(r["Type"], "simple")

    def test_categories_hierarchy_and_escaped_commas(self):
        r = self.by_sku["HD-77"]
        self.assertEqual(r["Categories"], "Одяг > Худі, Новинки")
        attrs = {r[f"Attribute {i} name"]: r[f"Attribute {i} value(s)"] for i in range(1, 6)}
        self.assertEqual(attrs["Матеріал"], "Бавовна\\, поліестер")   # кома всередині значення

    def test_images_first_is_featured(self):
        imgs = self.by_sku["HD-77"]["Images"].split(", ")
        self.assertTrue(imgs[0].endswith("hoodie-1.jpg"))
        self.assertEqual(len(imgs), 3)

    def test_weight_and_dimensions(self):
        r = self.by_sku["4391"]
        self.assertEqual((r["Weight (kg)"], r["Length (cm)"], r["Width (cm)"], r["Height (cm)"]),
                         ("15.20", "2", "2", "2"))
        self.assertEqual(r["Stock"], "45")

    def test_variable_product_and_variations(self):
        parent = self.by_sku["TS-01"]
        self.assertEqual(parent["Type"], "variable")
        self.assertEqual(parent["Regular price"], "")
        var_attrs = {parent[f"Attribute {i} name"]: (parent[f"Attribute {i} value(s)"], parent[f"Attribute {i} default"])
                     for i in range(1, 5) if parent[f"Attribute {i} name"]}
        self.assertEqual(var_attrs["Розмір"], ("S, M, L", "S"))
        self.assertEqual(var_attrs["Склад"], ("100% бавовна", ""))
        variations = [r for r in self.rows if r["Type"] == "variation"]
        self.assertEqual([v["SKU"] for v in variations], ["TS-01-S-BL", "TS-01-M-BL", "TS-01-3"])
        self.assertTrue(all(v["Parent"] == "TS-01" for v in variations))
        self.assertEqual((variations[0]["Regular price"], variations[0]["Sale price"]), ("1200", "900"))
        self.assertEqual(variations[1]["In stock?"], "0")
        # варіація йде одразу після свого батьківського товару
        idx = [r["SKU"] for r in self.rows]
        self.assertEqual(idx.index("TS-01-S-BL"), idx.index("TS-01") + 1)

    def test_formula_like_text_is_escaped(self):
        self.assertEqual(self.by_sku["CAP-1"]["Name"], "'=Кепка (архів)")  # імпортер WooCommerce знімає «'»

    def test_price_rule_applied(self):
        _, rows = woocommerce.build_rows([product("/shop/bulbasaur/")], PriceRule(rate=50, markup_pct=10, round_to=1))
        self.assertEqual(rows[0]["Regular price"], "3465")


class ShopifyCsv(Tmp):
    def setUp(self):
        super().setUp()
        self.path = shopify.write(all_products(), self.dir / "s.csv")
        self.header, self.rows = read_csv(self.path)

    def test_header_matches_documentation_for_simple_products(self):
        header, _ = shopify.build_rows([product("/shop/bulbasaur/")])
        self.assertEqual(header, SHOPIFY_DOC)

    def test_option2_added_only_when_needed(self):
        self.assertIn("Option2 name", self.header)
        self.assertEqual(self.header.index("Option2 name"), self.header.index("Option1 LinkedTo") + 1)

    def test_lf_line_endings_utf8(self):
        raw = self.path.read_bytes()
        self.assertNotIn(b"\r\n", raw)
        raw.decode("utf-8")

    def test_one_row_per_extra_image(self):
        rows = [r for r in self.rows if r["URL handle"] == "khudi-teplo-sire"]
        self.assertEqual([r["Image position"] for r in rows], ["1", "2", "3"])
        self.assertEqual(rows[0]["Title"], "Худі «Тепло», сіре")
        self.assertEqual(rows[1]["Title"], "")
        self.assertEqual((rows[0]["Price"], rows[0]["Compare-at price"]), ("1199", "1500"))
        self.assertEqual(rows[0]["Weight value (grams)"], "650")
        self.assertEqual(rows[0]["Vendor"], "Тепло")

    def test_variants(self):
        rows = [r for r in self.rows if r["URL handle"] == "futbolka-bazova" and r["Option1 value"]]
        self.assertEqual([(r["Option1 value"], r["Option2 value"]) for r in rows],
                         [("S", "Синій"), ("M", "Синій"), ("L", "Чорний")])
        self.assertEqual((rows[0]["Option1 name"], rows[0]["Option2 name"]), ("Розмір", "Колір"))
        self.assertEqual(rows[1]["Option1 name"], "")
        self.assertEqual(rows[1]["Inventory quantity"], "0")
        self.assertTrue(rows[2]["Variant image URL"].endswith("tshirt-black.png"))

    def test_status_and_defaults(self):
        first = next(r for r in self.rows if r["Title"] == "Bulbasaur")
        self.assertEqual((first["Status"], first["Published on online store"], first["Inventory tracker"],
                          first["Inventory quantity"], first["Continue selling when out of stock"]),
                         ("active", "true", "shopify", "45", "deny"))
        _, rows = shopify.build_rows([product("/shop/bulbasaur/")], status="draft")
        self.assertEqual(rows[0]["Status"], "draft")


class PromXlsx(Tmp):
    def setUp(self):
        super().setUp()
        rule = PriceRule(rate=1, currency="UAH")
        self.wb = load_workbook(prom.write(all_products(), self.dir / "p.xlsx", rule))
        ws = self.wb["Export Products Sheet"]
        self.header = [c.value for c in ws[1]]
        self.rows = [dict(zip(self.header, (c.value for c in r))) for r in ws.iter_rows(min_row=2)]
        self.raw = [[c.value for c in r] for r in ws.iter_rows(min_row=2)]

    def test_sheet_names(self):
        self.assertEqual(self.wb.sheetnames, ["Export Products Sheet", "Export Groups Sheet"])

    def test_columns(self):
        self.assertEqual(self.header[:len(prom.PRODUCT_COLUMNS)], prom.PRODUCT_COLUMNS)
        tail = self.header[len(prom.PRODUCT_COLUMNS):]
        self.assertEqual(tail[:3], ["Назва_Характеристики", "Одиниця_виміру_Характеристики", "Значення_Характеристики"])
        self.assertEqual(len(tail) % 3, 0)

    def test_sale_product(self):
        r = next(x for x in self.rows if x["Код_товару"] == "HD-77")
        self.assertEqual((r["Ціна"], r["Знижка"], r["Валюта"], r["Наявність"]), (1500, 301, "UAH", "+"))
        self.assertEqual(r["Посилання_зображення"].count(", "), 2)
        self.assertEqual((r["Вага,кг"], r["Довжина,см"], r["Ширина,см"], r["Висота,см"]), (0.65, 70, 55, 5))
        self.assertEqual(r["Виробник"], "Тепло")

    def test_out_of_stock_and_required_id(self):
        r = next(x for x in self.rows if x["Код_товару"] == "CAP-1")
        self.assertEqual(r["Наявність"], "-")
        self.assertTrue(all(x["Ідентифікатор_товару"] for x in self.rows))

    def test_characteristic_triplets(self):
        i = self.header.index("Назва_Характеристики")
        row = next(x for x in self.raw if x[0] == "4391")
        self.assertEqual(row[i:i + 6], ["Weight", None, "15.2 kg", "Dimensions", None, "2 × 2 × 2 cm"])

    def test_variants_become_positions_with_own_values(self):
        names = [x["Назва_позиції"] for x in self.rows if str(x["Код_товару"] or "").startswith("TS-01")
                 or "Футболка" in x["Назва_позиції"]]
        self.assertEqual(names, ["Футболка базова (S / Синій)", "Футболка базова (M / Синій)",
                                 "Футболка базова (L / Чорний)"])
        i = self.header.index("Назва_Характеристики")
        row = next(x for x in self.raw if x[0] == "TS-01-S-BL")
        chars = dict(zip(row[i::3], row[i + 2::3]))
        self.assertEqual((chars["Розмір"], chars["Колір"], chars["Склад"]), ("S", "Синій", "100% бавовна"))

    def test_groups_hierarchy(self):
        ws = self.wb["Export Groups Sheet"]
        groups = {r[1].value: (r[0].value, r[4].value) for r in ws.iter_rows(min_row=2)}
        self.assertEqual(groups["Худі"][1], groups["Одяг"][0])     # «Худі» всередині «Одяг»
        r = next(x for x in self.rows if x["Код_товару"] == "HD-77")
        self.assertEqual((r["Номер_групи"], r["Назва_групи"]), (groups["Худі"][0], "Худі"))

    def test_formula_like_name_stays_text(self):
        ws = self.wb["Export Products Sheet"]
        cell = next(c for c in ws["B"] if isinstance(c.value, str) and c.value.startswith("=Кепка"))
        self.assertEqual(cell.data_type, "s")


class UniversalFiles(Tmp):
    def test_xlsx_sheets_and_characteristic_columns(self):
        wb = load_workbook(universal.write_xlsx(all_products(), self.dir / "u.xlsx"))
        self.assertEqual(wb.sheetnames, ["Товари", "Варіанти", "Зведення"])
        head = [c.value for c in wb["Товари"][1]]
        self.assertIn("Weight", head)
        self.assertIn("Матеріал", head)
        self.assertEqual(wb["Варіанти"].max_row, 4)
        summary = {r[0].value: r[1].value for r in wb["Зведення"].iter_rows(min_row=2)}
        self.assertEqual(summary["Разом"], 4)
        self.assertEqual(wb["Товари"].freeze_panes, "A2")

    def test_csv_has_bom_and_attr_columns(self):
        path = universal.write_csv(all_products(), self.dir / "u.csv")
        self.assertTrue(path.read_bytes().startswith(b"\xef\xbb\xbf"))
        header, rows = read_csv(path)
        self.assertIn("attr:Матеріал", header)
        self.assertEqual(rows[1]["old_price"], "1500.0")

    def test_json_roundtrip(self):
        import json
        from shop_parser.models import Product
        path = universal.write_json(all_products(), self.dir / "u.json")
        back = [Product.from_dict(d) for d in json.loads(path.read_text(encoding="utf-8"))]
        self.assertEqual(back[2].variants[0].sku, "TS-01-S-BL")


if __name__ == "__main__":
    unittest.main()
