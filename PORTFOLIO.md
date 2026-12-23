# Текст для портфоліо Freelancehunt

**Спеціалізація:** Парсинг даних

**Назва роботи:**
Парсер товарів інтернет-магазину з файлами імпорту для WooCommerce, Shopify і Prom.ua

**Опис:**

Задача. Зібрати товари з інтернет-магазину разом з цінами, фото й характеристиками і одразу
підготувати файли, які можна завантажити в інший магазин без ручного редагування. Демо-проєкт
на навчальному магазині scrapeme.live (WooCommerce), створеному для практики парсингу.

Що зроблено:
• обхід усіх сторінок каталогу або однієї категорії, без дублів;
• з кожної картки: назва, артикул, ціна і стара ціна при знижці, наявність і залишок, категорії
  з повним шляхом, мітки, опис з форматуванням, усі характеристики, посилання;
• товари з розмірами й кольорами — як варіанти з власними цінами, артикулами, залишками й фото;
• скачування всіх фото в папку з іменами за назвою й артикулом товару;
• файли імпорту в офіційних форматах: CSV для WooCommerce, CSV для Shopify (з варіантами і
  кількома фото), Excel для Prom.ua (групи, характеристики, знижки);
• перерахунок цін для імпорту: курс валюти, націнка, округлення;
• Excel для перевірки: фільтри, характеристики окремими колонками, аркуш варіантів і зведення
  по категоріях;
• коректна робота з сайтом: robots.txt, паузи між запитами, повтори при збоях, лог помилок;
• 52 автотести на локальній копії магазину, інструкція із запуску.

Результат. Одна команда, і замовник отримує готовий до імпорту файл під свою CMS, папку з фото
і таблицю для перевірки. Парсер працює з будь-яким магазином на WooCommerce; під інший рушій
змінюється лише модуль розбору сторінки.

**Стек:** Python 3.13, requests, BeautifulSoup, openpyxl, unittest

**Посилання:** (сюди — посилання на репозиторій GitHub, якщо викладете код)

**Картинки (в такому порядку):**
1. images/cover.png — обкладинка
2. output/screenshot_table.png — таблиця товарів
3. output/screenshot_shopify.png — файл імпорту Shopify
4. output/screenshot_prom.png — файл імпорту Prom.ua
5. output/screenshot_woocommerce.png — файл імпорту WooCommerce
6. output/screenshot_terminal.png — запуск у терміналі
7. скріншот папки output/images з фото (зробіть у Finder)

---

# Short description for Fiverr (English)

**Title idea (for a new gig or the gallery of the scraping gig):**
I will scrape products from an online store into a WooCommerce, Shopify or Prom import file

**Portfolio item / gig description:**

Need to move products from one store to another, or fill your shop from a supplier's site?
I scrape every product with its price, sale price, stock, categories, description, specs,
size and color variants, and all photos. You get a file that imports straight into your store:

- WooCommerce product CSV (built-in importer, variations included)
- Shopify product CSV (variants and multiple images)
- Prom.ua Excel (groups and characteristics)
- plus an Excel sheet for review and a folder with all photos named by product

Prices can be converted for your store: exchange rate, markup and rounding.
The scraper is polite to the site: pauses between requests, retries, robots.txt respected.

Demo project built on scrapeme.live, a WooCommerce store made for scraping practice.

**Gallery image:** images/cover-fiverr-en-1280x769.png (1280×769, Fiverr's gallery size)
