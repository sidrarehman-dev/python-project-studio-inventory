"""InventoryApp: wires services together and runs the main menu."""
from __future__ import annotations
from menus.catalog_menus import CatalogMenusMixin
from menus.display import DisplayMixin
from menus.helpers import print_success, print_warning
from menus.report_menus import ReportMenusMixin
from menus.transaction_menus import TransactionMenusMixin
from services.category_service import CategoryService
from services.data_service import DataService
from services.export_service import ExportService
from services.product_service import ProductService
from services.purchase_service import PurchaseService
from services.report_service import ReportService
from services.sales_service import SalesService
from services.stock_service import StockService
from services.supplier_service import SupplierService


class InventoryApp(DisplayMixin, CatalogMenusMixin,
                   TransactionMenusMixin, ReportMenusMixin):
    """Menu-driven CLI; all business rules live in the service layer."""

    def __init__(self, data_dir: str | None = None) -> None:
        self.data_service = DataService(data_dir)
        self.store = self.data_service.load_all()
        for warning in self.data_service.warnings:
            print_warning(warning)
        self.categories = CategoryService(self.store, self.data_service)
        self.suppliers = SupplierService(self.store, self.data_service)
        self.products = ProductService(self.store, self.data_service)
        self.purchases = PurchaseService(self.store, self.data_service)
        self.sales = SalesService(self.store, self.data_service)
        self.stock = StockService(self.store, self.data_service)
        self.reports = ReportService(self.store, self.data_service)
        self.exports = ExportService(self.store, self.data_service)

    def _reload_services(self, store: dict[str, list[dict]]) -> None:
        """Rebind every service after a backup restore replaces the store."""
        self.store = store
        self.categories = CategoryService(store, self.data_service)
        self.suppliers = SupplierService(store, self.data_service)
        self.products = ProductService(store, self.data_service)
        self.purchases = PurchaseService(store, self.data_service)
        self.sales = SalesService(store, self.data_service)
        self.stock = StockService(store, self.data_service)
        self.reports = ReportService(store, self.data_service)
        self.exports = ExportService(store, self.data_service)

    def run(self) -> None:
        while True:
            self.show_dashboard()
            print("1. Category Management")
            print("2. Supplier Management")
            print("3. Product Management")
            print("4. Purchase Management")
            print("5. Sales Management")
            print("6. Stock Management")
            print("7. Product Relationship Reports")
            print("8. Filtering and Sorting")
            print("9. Inventory Reports and Analytics")
            print("10. Exit")
            choice = input("Enter your choice: ").strip()
            if choice == "1":
                self.category_menu()
            elif choice == "2":
                self.supplier_menu()
            elif choice == "3":
                self.product_menu()
            elif choice == "4":
                self.purchase_menu()
            elif choice == "5":
                self.sales_menu()
            elif choice == "6":
                self.stock_menu()
            elif choice == "7":
                self.relationship_menu()
            elif choice == "8":
                self.filtering_sorting_menu()
            elif choice == "9":
                self.reports_menu()
            elif choice == "10":
                print_success("Thank you for using the Inventory Management System. Goodbye!")
                return
            else:
                print_warning("Invalid choice. Please select 1-10.")
