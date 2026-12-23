"""Повний запуск парсера проти локального магазину: каталог -> картки -> фото -> файли."""
import io
import logging
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

from openpyxl import load_workbook

from tests.helpers import read_csv
from tests.demo_site import DemoShop
from shop_parser.__main__ import main


class FullRun(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls._tmp = tempfile.TemporaryDirectory()
        cls.out = Path(cls._tmp.name) / "output"
        cls.shop = DemoShop().__enter__()
        with redirect_stdout(io.StringIO()):
            cls.code = main(["--url", cls.shop.url("/shop/"), "--out-dir", str(cls.out), "--delay", "0",
                             "--retries", "0", "--workers", "3", "--rate", "50", "--markup", "10",
                             "--round", "1", "--currency", "UAH"])
        for h in list(logging.getLogger().handlers):
            logging.getLogger().removeHandler(h)
            h.close()

    @classmethod
    def tearDownClass(cls):
        cls.shop.__exit__(None, None, None)
        cls._tmp.cleanup()

    def test_all_files_written(self):
        self.assertEqual(self.code, 0)
        for name in ("products.xlsx", "products.csv", "products.json", "import_woocommerce.csv",
                     "import_shopify.csv", "import_prom.xlsx", "run.log", "errors.csv"):
            self.assertTrue((self.out / name).exists(), name)

    def test_pagination_dedup_and_order(self):
        _, rows = read_csv(self.out / "products.csv")
        self.assertEqual([r["sku"] for r in rows], ["4391", "HD-77", "TS-01", "CAP-1"])

    def test_robots_txt_respected(self):
        self.assertNotIn("/private/secret/", self.shop.hits)

    def test_broken_page_logged_not_fatal(self):
        text = (self.out / "errors.csv").read_text(encoding="utf-8-sig")
        self.assertIn("/shop/broken/", text)
        self.assertIn("/private/secret/", text)

    def test_images_downloaded_with_readable_names(self):
        files = sorted(p.name for p in (self.out / "images").iterdir())
        self.assertIn("bulbasaur-4391-01.png", files)
        self.assertIn("khudi-teplo-sire-hd-77-03.webp", files)
        self.assertIn("futbolka-bazova-ts-01-03.png", files)
        self.assertFalse([f for f in files if f.endswith(".part")])
        _, rows = read_csv(self.out / "products.csv")
        self.assertEqual(rows[1]["local_images"].split(" | ")[0], "images/khudi-teplo-sire-hd-77-01.jpg")

    def test_prices_converted_only_in_import_files(self):
        _, uni = read_csv(self.out / "products.csv")
        self.assertEqual(uni[0]["price"], "63.0")
        _, woo = read_csv(self.out / "import_woocommerce.csv")
        self.assertEqual(woo[0]["Regular price"], "3465")          # 63 × 50 × 1.10
        ws = load_workbook(self.out / "import_prom.xlsx")["Export Products Sheet"]
        head = [c.value for c in ws[1]]
        row = [c.value for c in ws[2]]
        self.assertEqual((row[head.index("Ціна")], row[head.index("Валюта")]), (3465, "UAH"))

    def test_rerun_from_json_with_image_base_url(self):
        out2 = self.out.parent / "second"
        with redirect_stdout(io.StringIO()):
            code = main(["--from-json", str(self.out / "products.json"), "--out-dir", str(out2),
                         "--formats", "shopify", "--image-base-url", "https://cdn.example.com/photos/"])
        for h in list(logging.getLogger().handlers):
            logging.getLogger().removeHandler(h)
            h.close()
        self.assertEqual(code, 0)
        _, rows = read_csv(out2 / "import_shopify.csv")
        self.assertEqual(rows[0]["Product image URL"], "https://cdn.example.com/photos/bulbasaur-4391-01.png")
        self.assertEqual(self.shop.hits.count("/shop/"), 1)    # повторний запуск не ходив на сайт


if __name__ == "__main__":
    unittest.main()
