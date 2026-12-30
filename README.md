# Inventory Management System

![Python](https://img.shields.io/badge/Python-3.10%2B-blue)
![Dependencies](https://img.shields.io/badge/dependencies-stdlib%20only-green)
![Storage](https://img.shields.io/badge/storage-JSON-orange)
![Tests](https://img.shields.io/badge/tests-48%20passing-brightgreen)

## 1. Project Title

**Inventory Management System** — a menu-driven Python application for a retail store, built for the Project Studio assessment (Database Design, Relationships, Filtering, Sorting & Reporting).

## 2. Project Overview

This application manages a retail store's complete inventory cycle: categories, suppliers and products are maintained as related records; purchases bring stock in; sales take stock out after checking availability; and every stock change is recorded in a movement history. On top of that data the system provides a live dashboard with stock alerts, global search, join-like combined reports, filtering, sorting, inventory/supplier/sales/purchase analytics, CSV report export, and JSON backup/restore.

No database server is used. Relational database concepts — entities, primary keys, foreign keys, one-to-many and many-to-many relationships, referential integrity and join-like operations — are implemented in Python using lists of dictionaries, with JSON files for storage.

The project ships with a realistic sample dataset (6 categories, 6 suppliers, 20 products, 9 purchases with 25 items, 10 sales with 41 items and 67 stock movements) so every menu, report and screenshot can be explored immediately. The sample data is internally consistent and was verified programmatically: every foreign key resolves, each product's current quantity equals the net of its stock movements, and all purchase/sale totals equal the sum of their item subtotals. It deliberately includes two low-stock products (Sugar 1kg, Wireless Headphones) and two out-of-stock products (Bluetooth Speaker, Hand Sanitizer 250ml) so the alert features are visible on first run.

## 3. System Features

On startup — and every time the main menu is shown — a dashboard header displays the store name, today's date, product/category/supplier counts, total stock units, stock value, sales revenue, and a low/out-of-stock alert line when attention is needed:

```text
========================================================================
  INVENTORY MANAGEMENT SYSTEM  |  Smart Retail Store
  Date: 2026-12-30   Products: 20   Categories: 6   Suppliers: 6
  Stock Units: 471   Stock Value: Rs. 303,980.00   Sales Revenue: Rs. 249,320.00
========================================================================
[ALERT] 2 low-stock and 2 out-of-stock product(s) need attention (Stock Management > Stock Alerts).
1. Category Management
2. Supplier Management
3. Product Management
4. Purchase Management
5. Sales Management
6. Stock Management
7. Product Relationship Reports
8. Filtering and Sorting
9. Inventory Reports and Analytics
10. Exit
```

Listings and reports use aligned boxed tables with right-aligned numbers and money (`Rs.` with thousands separators), and every operation reports back with a clear marker: `[OK]`, `[INFO]`, `[ALERT]` or `[ERROR]`. Colour is used only on an interactive terminal; piped or redirected output stays plain text with no ANSI codes.

- **Category Management** — add, view, search (by ID or name), update, and delete. A category that still has products cannot be deleted.
- **Supplier Management** — add, view, search by ID or name, update, and delete. A supplier referenced by products or purchases cannot be deleted. Email format is validated.
- **Product Management** — add, view, search by ID or name, view full details with category and supplier names (including stock value, potential sale value and margin per unit), update, delete, and **global search** across products, categories and suppliers with one keyword (products also match on category/supplier name). Each product must reference an existing category and supplier; IDs must be unique; prices and quantities cannot be negative. Products with purchase, sale or stock-movement history cannot be deleted. Opening stock is recorded as an IN stock movement. Product listings include a per-product **Stock Value** column (quantity × purchase price).
- **Purchase Management** — select an existing supplier, add multiple products with quantities and unit costs, review a confirmation summary showing subtotals, total and the stock level each product will reach, then confirm. Only on confirmation is stock increased and an IN movement recorded for each item. Full purchase history is available.
- **Sales Management** — enter the customer name, add multiple products and quantities, review a confirmation summary (including remaining stock after the sale), and confirm. Available stock is checked first (repeated products are combined before the check), so a sale with insufficient stock is rejected without changing anything. On confirmation, stock is deducted, OUT movements are recorded and a receipt is displayed. Sales history and re-printing a receipt by sale ID are also available.
- **Stock Management** — view current stock with status, manually adjust a quantity with a mandatory reason (recorded as an ADJUSTMENT movement showing the signed difference), view the full movement history or the history of one product, list low-stock products (quantity above zero but at or below the reorder level), out-of-stock products, and a combined **Stock Alerts** list.
- **Product Relationship Reports** — the four required join-like reports plus relationship queries (products by category, products by supplier, purchases by supplier, items in a sale, all transactions for a product). See Section 5.
- **Filtering and Sorting** — product and transaction filters and `sorted()`-based sorting. See Section 6.
- **Inventory Reports and Analytics** — inventory report (with category-wise stock summary), supplier, sales and purchase reports, **category-wise stock summary**, **top selling products** (with revenue) and highest stock-value products, **CSV export** of products / low-stock alerts / sales / purchases into `exports/`, and **backup/restore** of all JSON data into timestamped folders under `backups/` (restore validates every backup file before replacing anything).
- **Validation and exception handling** — duplicate IDs, missing foreign keys, negative prices/quantities, empty names, invalid emails and insufficient stock all produce clear error messages instead of crashes. Numeric menu input is re-prompted when invalid.
- **JSON persistence** — data loads at startup and is saved after every successful change. Missing files are created automatically; a corrupted file is backed up with a `.corrupted.bak` suffix, a warning is shown, and that list starts empty instead of crashing the program.

### How the features map to the marking criteria

| Assessment area | Marks | Where it is demonstrated |
| --- | ---: | --- |
| Database hierarchy, entities, and ER diagram | 15 | 8 entities (Section 4), `database_design/inventory_erd.png` |
| Relationships, primary keys, foreign keys, and integrity | 15 | Unique-ID checks, FK checks, delete guards in `services/` |
| Category, supplier, and product management | 10 | Menus 1–3, global search |
| Purchase, sales, and stock management | 15 | Menus 4–6, confirmation summaries, stock alerts |
| Join-like operations and related data retrieval | 15 | Menu 7 (Section 5) |
| Filtering and sorting | 10 | Menu 8 (Section 6) |
| Reports, calculations, and analytics | 5 | Menu 9, dashboard, category summary, top products, CSV export |
| Python code structure, validation, and exception handling | 5 | `models/` + `services/` layers, type hints, docstrings |
| JSON persistence and data handling | 3 | `data/` JSON files, atomic saves, backup/restore |
| README.md, screenshots, testing, and GitHub submission | 7 | This README, `screenshots/`, 48 automated tests |

## 4. Database Design

The system has eight entities. Each record is a dictionary in a list, stored in its own JSON file in `data/`.

| Entity | Fields | Primary Key | Foreign Keys |
| --- | --- | --- | --- |
| Categories | category_id, category_name, description | category_id | — |
| Suppliers | supplier_id, supplier_name, contact_person, phone, email, address | supplier_id | — |
| Products | product_id, product_name, category_id, supplier_id, purchase_price, selling_price, quantity, reorder_level, created_at | product_id | category_id → Categories, supplier_id → Suppliers |
| Purchases | purchase_id, supplier_id, purchase_date, total_amount, status | purchase_id | supplier_id → Suppliers |
| Purchase Items | purchase_item_id, purchase_id, product_id, quantity, unit_cost, subtotal | purchase_item_id | purchase_id → Purchases, product_id → Products |
| Sales | sale_id, customer_name, sale_date, total_amount | sale_id | — |
| Sale Items | sale_item_id, sale_id, product_id, quantity, unit_price, subtotal | sale_item_id | sale_id → Sales, product_id → Products |
| Stock Movements | movement_id, product_id, movement_type (IN / OUT / ADJUSTMENT), quantity, reference_id, movement_date, remarks | movement_id | product_id → Products |

Relationships:

| Relationship | Type | Explanation |
| --- | --- | --- |
| Category → Products | One-to-Many | One category can contain multiple products. |
| Supplier → Products | One-to-Many | One supplier can supply multiple products. |
| Supplier → Purchases | One-to-Many | One supplier can have multiple purchase records. |
| Purchase → Purchase Items | One-to-Many | One purchase can contain multiple items. |
| Product → Purchase Items | One-to-Many | A product can appear in multiple purchases. |
| Sale → Sale Items | One-to-Many | One sale can contain multiple items. |
| Product → Sale Items | One-to-Many | A product can appear in multiple sales. |
| Product → Stock Movements | One-to-Many | A product can have multiple stock movement records. |

**Many-to-many relationships** are resolved through junction entities: **Sales ↔ Products** through **Sale Items**, and **Purchases ↔ Products** through **Purchase Items**. Each junction row also stores the quantity, price/cost and subtotal for that line, which belong to the relationship rather than to either side alone. In Stock Movements, `reference_id` holds the related purchase or sale ID (0 for opening stock and manual adjustments) and `remarks` explains the change.

Integrity rules enforced in code:

- Primary keys are unique — adding a duplicate ID is rejected.
- A product can only be created/updated with an existing `category_id` and `supplier_id`; purchases require an existing supplier and existing products.
- A category with products, a supplier referenced by products/purchases, and a product with transaction history cannot be deleted.
- Item subtotals are always derived as `quantity × unit_cost/unit_price`, and transaction totals are the sum of subtotals, so they cannot disagree.
- Stock can never go negative: sales are checked against available stock before confirmation.

Only foreign-key IDs are stored in related records (for example a product stores `category_id`, not the category name), so names are never duplicated and can be updated in one place.

### ER Diagram

The diagram below is an original, simple light-theme design for this project: clean entity tables on a white background with a cool colour palette (blues, teals, mint greens, and a soft violet for Products), small PK/FK tags, and logical schema data types (`INT`, `VARCHAR`, `DECIMAL(10,2)`, `DATE`, `TEXT` — JSON storage keeps numbers as numbers and text values as strings). Products sits in the centre, with Categories and Suppliers feeding into it from the left, Sales and Sale Items at the top right, Stock Movements beside Products, and Purchases and Purchase Items at the bottom right, so the flow reads clearly at a glance. Each connector is labelled "1" at the parent end and "N" at the child end, and a compact "How to read" legend explains the notation, the two many-to-many relationships, and exact cardinality (each child belongs to exactly one parent, while a parent may have zero or many children).

![ER Diagram](database_design/inventory_erd.png)

## 5. Join Operations

Joins are implemented by matching foreign-key IDs across lists of dictionaries — the same idea as a SQL JOIN, done in Python. For example, the Product + Category + Supplier report looks up each product's category and supplier by ID:

```python
def _category_name(self, category_id):
    category = find_by_id(self.store["categories"], "category_id", category_id)
    return category["category_name"] if category else "Unknown"
```

Implemented combined reports (menu **7. Product Relationship Reports**):

1. **Product + Category + Supplier** — product ID/name, category name, supplier name, purchase price, selling price, quantity, stock value and stock status.
2. **Purchase + Supplier + Purchase Items + Products** — purchase ID, supplier name, date, status, each item's product name, quantity, unit cost, subtotal, and the purchase total.
3. **Sale + Sale Items + Products** — sale ID, customer, date, each item's product name, quantity, unit price, subtotal, and the sale total.
4. **Product + Stock Movements** — product name, movement type, signed quantity change, reference, date and remarks.

Relationship queries in the same menu:

- All products in a selected category.
- All products supplied by a selected supplier.
- All purchase records for a supplier (with items).
- All items in a specific sale.
- All transactions for a selected product: its purchases, its sales and its stock movements together.

Example: product 1 stores only `category_id: 1` and `supplier_id: 1`, yet the join report displays it as *Wireless Mouse | Electronics | TechSource Traders*, because the names are matched from the Categories and Suppliers lists at report time. Global search uses the same joined view, so searching `Electronics` returns the category plus its five products.

## 6. Filtering and Sorting

Filtering (menu **8. Filtering and Sorting**):

- Products by category.
- Products by supplier.
- Products by minimum and maximum selling price.
- Products by stock status: available (quantity > 0), low stock (0 < quantity ≤ reorder level), out of stock (quantity = 0).
- Transactions by date (purchase date or sale date, `YYYY-MM-DD`).
- Transactions by supplier (purchases from that supplier).
- Transactions by product (purchases and sales containing that product).
- Transactions by type (purchases only or sales only).

Sorting uses Python's `sorted()` with explicit keys:

- Product name A–Z and Z–A.
- Selling price low-to-high and high-to-low.
- Available quantity ascending and descending.
- Purchase price low-to-high and high-to-low.
- Purchase date oldest-first and newest-first.
- Sale date oldest-first and newest-first.
- Total sale amount lowest-first and highest-first.

Example from the sample data: filtering Electronics products priced between Rs. 1,000 and Rs. 10,000 gives Wireless Mouse (Rs. 1,800), USB Keyboard (Rs. 3,500), Bluetooth Speaker (Rs. 5,800) and Wireless Headphones (Rs. 4,200); sorting all products by selling price high-to-low starts with Bluetooth Speaker, Electric Kettle, Wireless Headphones, USB Keyboard and Dumbbell Pair 5kg.

## 7. Python Concepts Used

- **Variables and data types** — ints, floats, strings, booleans and `None` for "keep current value" during updates.
- **Lists and dictionaries** — every entity is a list of dictionaries; nested structures hold transaction items inside join reports.
- **Conditions and loops** — menu loops, validation checks, stock-status decisions.
- **Functions and classes** — one service class per module, dataclass models with validation in `__post_init__`, type hints and docstrings on public functions.
- **String handling** — `strip()`, `lower()` for case-insensitive search, f-strings, currency formatting and aligned boxed tables.
- **Exception handling** — `ValueError` for business-rule violations, caught in the menu layer and shown as clear `[ERROR]` messages; `json.JSONDecodeError` handling for corrupted files; `EOFError`/`KeyboardInterrupt` for clean exit.
- **Filtering, sorting, searching, aggregation and grouping** — list comprehensions, `sorted()` with key functions, `Counter` and `defaultdict` in reports.
- **File handling** — JSON reading/writing with `json.load`/`json.dump`, atomic save via a temporary file plus `os.replace`, automatic file creation, corrupted-file backup, timestamped data backup/restore, and CSV export with the `csv` module.
- **Dates** — `datetime.date.today().isoformat()` for transaction and movement dates, timestamps in export/backup file names.
- **Terminal awareness** — ANSI colour only when `sys.stdout.isatty()` and `NO_COLOR` is not set, so piped output and screenshots stay clean.

Only the Python standard library is used; there are no external dependencies.

## 8. Project Structure

```text
python-project-studio-inventory/
├── main.py                     # Menu-driven CLI (dashboard, menus, input, display)
├── models/                     # Entity definitions + field validation
│   ├── category.py
│   ├── supplier.py
│   ├── product.py
│   ├── purchase.py             # Purchase and PurchaseItem
│   ├── sale.py                 # Sale and SaleItem
│   └── stock_movement.py
├── services/                   # Business logic, one service per module
│   ├── data_service.py         # JSON load/save, corruption handling, backup/restore
│   ├── category_service.py
│   ├── supplier_service.py
│   ├── product_service.py
│   ├── purchase_service.py
│   ├── sales_service.py
│   ├── stock_service.py
│   ├── report_service.py       # Joins, filtering, sorting, analytics, global search
│   └── export_service.py       # CSV report export
├── data/                       # JSON storage (sample data included)
│   ├── categories.json
│   ├── suppliers.json
│   ├── products.json
│   ├── purchases.json
│   ├── purchase_items.json
│   ├── sales.json
│   ├── sale_items.json
│   └── stock_movements.json
├── database_design/
│   └── inventory_erd.png       # ER diagram (all 8 entities)
├── screenshots/                # 22 screenshots of the running application
├── tests/
│   ├── test_inventory.py       # 33 core automated tests (unittest)
│   └── test_new_features.py    # 15 tests: dashboard, search, export, backup
├── exports/                    # Created automatically by CSV export (git-ignored)
├── backups/                    # Created automatically by backup (git-ignored)
├── README.md
└── .gitignore
```

Architecture: `main.py` only handles the dashboard, menus, input and display. All rules (validation, stock updates, joins, reports, export, backup) live in `services/`, and field-level validation lives in `models/`, so each part can be explained and tested separately. Services share one in-memory store (a dict of lists of dicts) loaded by `DataService` at startup and saved back to JSON after every successful change.

## 9. Installation and Execution

Requirements: **Python 3.10 or newer** (developed and tested on Python 3.12). No external packages are required.

```bash
git clone https://github.com/sidrarehman-dev/python-project-studio-inventory.git
cd python-project-studio-inventory
python main.py
```

On some systems the command is `python3 main.py`. The application loads the sample data from `data/`, shows the dashboard and main menu; choose **10** to exit. Any changes you make are saved back to the JSON files automatically. CSV exports appear in `exports/` and backups in `backups/` when those menu options are used.

Run the automated tests with:

```bash
python -m unittest discover -s tests -v
```

## 10. Sample Input and Output

### Dashboard on startup (sample data)

```text
========================================================================
  INVENTORY MANAGEMENT SYSTEM  |  Smart Retail Store
  Date: 2026-12-30   Products: 20   Categories: 6   Suppliers: 6
  Stock Units: 471   Stock Value: Rs. 303,980.00   Sales Revenue: Rs. 249,320.00
========================================================================
[ALERT] 2 low-stock and 2 out-of-stock product(s) need attention (Stock Management > Stock Alerts).
```

### Creating a sale (menu 5 → 1)

Input: customer `Ahmed Khan`, product `1` (Wireless Mouse) quantity `2`, add another item `y`, product `5` (Notebook A4) quantity `3`, add another `n`, confirm `y`.

Output (actual run):

```text
  SALE SUMMARY - Ahmed Khan
+---------------+-----+-------------+-------------+-------------+
|    Product    | Qty |  Unit Price |   Subtotal  | Stock After |
+---------------+-----+-------------+-------------+-------------+
| Wireless Mouse |   2 | Rs. 1,800.00 |  Rs. 3,600.00 |           20 |
| Notebook A4    |   3 |   Rs. 250.00 |    Rs. 750.00 |          122 |
+---------------+-----+-------------+-------------+-------------+
(2 records)
Total Amount: Rs. 4,350.00
Confirm this sale? (y/n): y
[OK] Sale completed. Stock deducted and OUT movements recorded.

----------------------------------------------------
SALE RECEIPT  |  Smart Retail Store
----------------------------------------------------
Sale ID : 11
Customer: Ahmed Khan
Date    : 2026-12-30
----------------------------------------------------
Wireless Mouse           x2     Rs. 1,800.00 Rs. 3,600.00
Notebook A4              x3       Rs. 250.00   Rs. 750.00
----------------------------------------------------
TOTAL                                        Rs. 4,350.00
----------------------------------------------------
Thank you for shopping with us. Please visit again!
```

### Inventory report summary (menu 9 → 1, sample data)

```text
INVENTORY REPORT
Total Products              : 20
Total Categories            : 6
Total Stock Quantity        : 471
Inventory Purchase Value    : Rs. 303,980.00
Potential Selling Value     : Rs. 423,170.00
Highest-Priced Product      : Bluetooth Speaker (Rs. 5,800.00)
Lowest-Priced Product       : Sugar 1kg (Rs. 210.00)
```

The same screen then lists the low-stock products (Sugar 1kg, Wireless Headphones), the out-of-stock products (Bluetooth Speaker, Hand Sanitizer 250ml) and the category-wise stock summary.

### Sales report summary (menu 9 → 3, sample data)

```text
Total Sales Transactions: 10
Total Sales Revenue     : Rs. 249,320.00
Total Products Sold     : 306
Best-Selling Product    : Sugar 1kg (62 sold)
Highest-Value Sale      : Sale #3 to Ali Raza (Rs. 46,800.00)
```

### Invalid input handling

Trying to sell more than the available stock is rejected and stock is left unchanged:

```text
[ERROR] Insufficient stock for 'USB Keyboard': requested 99, available 11.
```

## 11. Screenshots

All screenshots below are genuine captures of the running application using the included sample data.

**Dashboard and main application menu** — store header, date, quick stats and stock alert.

![Dashboard and main menu](screenshots/01_dashboard_and_main_menu.png)

**Category creation and listing** — a new "Clothing" category is added and then listed with the existing categories.

![Category creation and listing](screenshots/02_category_creation_and_listing.png)

**Supplier creation and listing** — a new supplier "City Traders" is added and listed.

![Supplier creation and listing](screenshots/03_supplier_creation_and_listing.png)

**Product creation and listing** — "Smart Watch" is created with category/supplier IDs and appears in the product list with joined names and stock value.

![Product creation and listing](screenshots/04_product_creation_and_listing.png)

**Product details showing category and supplier names** — Wireless Headphones resolved through its foreign keys, with stock value and margin.

![Product details](screenshots/05_product_details.png)

**Purchase creation** — two items, subtotals, total, stock-after preview and confirmation before stock is increased.

![Purchase creation](screenshots/06_purchase_creation.png)

**Purchase history** — every purchase with supplier name and item details.

![Purchase history](screenshots/07_purchase_history.png)

**Sales creation and generated receipt** — sale summary with stock-after preview, confirmation and printed receipt.

![Sale creation and receipt](screenshots/08_sale_creation_and_receipt.png)

**Stock quantity change and movement history** — manual adjustment with a reason, then the product's movement history including the ADJUSTMENT record.

![Stock adjustment and movement history](screenshots/09_stock_adjustment_and_movement_history.png)

**Product / category / supplier join results**

![Product category supplier join](screenshots/10_product_category_supplier_join.png)

**Purchase join results** — Purchase + Supplier + Purchase Items + Products.

![Purchase join report](screenshots/11_purchase_join_report.png)

**Sales join results** — Sale + Sale Items + Products.

![Sales join report](screenshots/12_sales_join_report.png)

**Filtering results** — products with selling price between Rs. 1,000 and Rs. 5,000.

![Filtering by price range](screenshots/13_filtering_by_price_range.png)

**Sorting results** — products sorted by selling price, high to low.

![Sorting by selling price](screenshots/14_sorting_by_selling_price.png)

**Inventory report** — totals, stock value, highest/lowest priced, low-stock and out-of-stock products, category-wise summary.

![Inventory report](screenshots/15_inventory_report.png)

**Sales report** — revenue, best-selling product, highest-value sale and sales grouped by date.

![Sales report](screenshots/16_sales_report.png)

**Supplier and purchase reports** — products/purchases per supplier, highest purchase-value supplier, expenditure and most frequently purchased product.

![Supplier and purchase reports](screenshots/17_supplier_and_purchase_reports.png)

**Global search** — one keyword ("Electronics") finds the category and all its products together.

![Global search](screenshots/18_global_search.png)

**Stock alerts** — combined low-stock and out-of-stock list needing attention.

![Stock alerts](screenshots/19_stock_alerts.png)

**Category-wise summary and top products** — stock value per category, top sellers by quantity and revenue, highest stock-value products.

![Category summary and top products](screenshots/20_category_summary_and_top_products.png)

**CSV export and data backup** — all four reports exported to `exports/` and a timestamped JSON backup created in `backups/`.

![CSV export and backup](screenshots/21_csv_export_and_backup.png)

**JSON data files containing saved records** — the eight files in `data/` with their contents.

![JSON data files](screenshots/22_json_data_files.png)

## 12. Testing and Test Results

Automated tests live in `tests/test_inventory.py` (33 core tests) and `tests/test_new_features.py` (15 tests for the dashboard, global search, extra analytics, CSV export, backup/restore and presentation helpers) and use only the standard-library `unittest` framework. Each test runs against a fresh temporary data folder, so the sample data is never modified.

Run them with:

```bash
python -m unittest discover -s tests -v
```

**Result: 48 tests ran, all passed (`OK`).**

| # | Test Case | Expected Result | Actual Result | Status |
| --- | --- | --- | --- | --- |
| 1 | Add and search category by name/ID | Category found | Found | Pass |
| 2 | Add category with duplicate ID | Rejected with error | Rejected | Pass |
| 3 | Delete category that has products | Blocked | Blocked | Pass |
| 4 | Delete empty category | Deleted | Deleted | Pass |
| 5 | Update category name | Name changed | Changed | Pass |
| 6 | Search/update supplier; delete referenced supplier | Update works; delete blocked | As expected | Pass |
| 7 | Add supplier with invalid email | Rejected | Rejected | Pass |
| 8 | Add product with non-existent category/supplier | Rejected | Rejected | Pass |
| 9 | Add product with negative price | Rejected | Rejected | Pass |
| 10 | Product details join category/supplier names | Names resolved | Resolved | Pass |
| 11 | Delete product without history | Deleted | Deleted | Pass |
| 12 | Purchase with 2 items | Stock increased, total correct, IN movement recorded | As expected | Pass |
| 13 | Purchase with unknown supplier/product | Rejected, stock unchanged | Rejected | Pass |
| 14 | Sale with 2 items | Stock deducted, total correct, OUT movement, receipt data | As expected | Pass |
| 15 | Sale quantity greater than stock | Rejected, stock and sales unchanged | Rejected | Pass |
| 16 | Same product repeated in one sale | Quantities combined for stock check | Rejected when combined quantity exceeds stock | Pass |
| 17 | Delete product with transaction history | Blocked | Blocked | Pass |
| 18 | Manual stock adjustment with reason | Quantity set, ADJUSTMENT movement with signed difference | As expected | Pass |
| 19 | Adjustment without reason / no change / negative | Rejected | Rejected | Pass |
| 20 | Low-stock and out-of-stock detection | Correct products listed | Correct | Pass |
| 21 | Product+Category+Supplier join | Names joined by ID | Correct | Pass |
| 22 | Purchase and sale joins | Supplier/customer and item names joined | Correct | Pass |
| 23 | Relationship queries (by category/supplier/sale/product) | Correct related records | Correct | Pass |
| 24 | Filter products (category, price range, stock status) | Only matching products | Correct | Pass |
| 25 | Filter transactions (type, supplier, product) | Only matching transactions | Correct | Pass |
| 26 | Sort products (name, selling price, quantity, purchase price) | Correct order both directions | Correct | Pass |
| 27 | Sort sales/purchases (date, total amount) | Correct order | Correct | Pass |
| 28 | Inventory report calculations | Totals and values match hand calculation | Match | Pass |
| 29 | Supplier report | Counts and highest-value supplier correct | Correct | Pass |
| 30 | Sales report | Revenue, best seller, highest sale, grouping correct | Correct | Pass |
| 31 | Purchase report | Expenditure, most purchased, grouping correct | Correct | Pass |
| 32 | Missing JSON files | Created automatically; data reloads after save | Created and reloaded | Pass |
| 33 | Corrupted JSON file | Backed up as `.corrupted.bak`, warning shown, list starts empty | As expected | Pass |
| 34 | Dashboard statistics | Counts, stock value and alert counts correct | Correct | Pass |
| 35 | Per-product stock value in joined rows | Quantity × purchase price | Correct | Pass |
| 36 | Global search across entities | Matches by name, category and supplier | Correct | Pass |
| 37 | Global search with empty keyword | Rejected | Rejected | Pass |
| 38 | Category-wise stock summary | Counts, quantities and values per category | Correct | Pass |
| 39 | Top selling products | Ordered by quantity with revenue | Correct | Pass |
| 40 | Top products by stock value | Ordered by stock value | Correct | Pass |
| 41 | Export products to CSV | Header + one row per product, joined names | Correct | Pass |
| 42 | Export low-stock alerts and sales to CSV | Correct rows and totals | Correct | Pass |
| 43 | Export all reports | Four CSV files created | Created | Pass |
| 44 | Backup then restore round trip | All 8 files copied; later change undone | As expected | Pass |
| 45 | Restore damaged backup | Rejected; current data untouched | Rejected | Pass |
| 46 | Restore latest with no backup | Clear error | Raised | Pass |
| 47 | Table rendering when piped | No ANSI codes; money formatted | Correct | Pass |
| 48 | Money formatting | `Rs. 12,500.00` style output | Correct | Pass |

The CLI was also smoke-tested by piping menu choices through the application (dashboard, product listing, global search, relationship reports, filtering, inventory/sales/category/top-product reports, CSV export, backup, then Exit) and confirming it runs without errors and the JSON sample data remains unchanged afterwards.

## 13. Limitations and Future Improvements

Limitations:

- Command-line interface only; there is no graphical or web interface.
- Single-user application: JSON files are not safe for simultaneous use by multiple processes.
- No login/authentication or user roles.
- Sale unit price always comes from the product's current selling price (no discounts or taxes).
- Purchase status is recorded as "Completed"; there is no pending/cancelled purchase workflow in the menu.
- Dates use the system date; back-dated transactions cannot be entered from the menu.
- Search is substring-based; there is no fuzzy search or pagination for very large lists.
- Restore always uses the latest backup; choosing an older backup is not offered in the menu.

Future improvements:

- Add a GUI (Tkinter) or web interface (Flask) on top of the same service layer.
- Move storage to SQLite/PostgreSQL while keeping the same entity design.
- Add user accounts with roles (admin, cashier, storekeeper).
- Discounts, tax calculation and printable/PDF receipts and reports.
- Barcode support and CSV/Excel import.
- Automatic reorder suggestions based on sales speed.
- Charts for sales and inventory analytics.

## 14. Author Details

- **Full Name:** Sidra Rehman
- **GitHub Username:** sidrarehman-dev
- **GitHub Repository URL:** https://github.com/sidrarehman-dev/python-project-studio-inventory
- **Email:** sidrarehman.dev@gmail.com
#   - p y t h o n - p r o j e c t - s t u d i o - i n v e n t o r y  
 #   - p y t h o n - p r o j e c t - s t u d i o - i n v e n t o r y  
 #   - p y t h o n - p r o j e c t - s t u d i o - i n v e n t o r y  
 