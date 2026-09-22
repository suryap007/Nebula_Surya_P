import sys
import os
from decimal import Decimal

# Add root directory to sys.path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from app.db.session import init_db, SessionLocal
from app.db.models import Product, StockTransaction, Customer, Preference
from app.services.inventory_service import InventoryService
from app.services.khata_service import KhataService
from app.services.memory_service import MemoryService

def seed_data():
    print("Initializing database tables...")
    init_db()

    db = SessionLocal()
    inventory_service = InventoryService(db)
    khata_service = KhataService(db)
    memory_service = MemoryService(db)

    # Check if products already seeded
    if db.query(Product).count() > 0:
        print("Database already contains data. Skipping seed.")
        db.close()
        return

    print("Seeding demo products...")

    products = [
        # Packaged Items
        {
            "name": "Aashirvaad Atta 5kg", "sku": "SKU-ATTA-5KG", "brand": "Aashirvaad",
            "unit": "packet", "packaged_or_loose": "packaged", "cost_price": 220.00,
            "sell_price": 250.00, "mrp": 270.00, "quantity": 30.000, "reorder_level": 5.000,
            "gst_rate": 5.00, "hsn_code": "1101"
        },
        {
            "name": "Tata Salt 1kg", "sku": "SKU-SALT-1KG", "brand": "Tata",
            "unit": "packet", "packaged_or_loose": "packaged", "cost_price": 20.00,
            "sell_price": 25.00, "mrp": 28.00, "quantity": 50.000, "reorder_level": 10.000,
            "gst_rate": 0.00, "hsn_code": "2501"
        },
        {
            "name": "Amul Butter 100g", "sku": "SKU-BUTTER-100G", "brand": "Amul",
            "unit": "packet", "packaged_or_loose": "packaged", "cost_price": 50.00,
            "sell_price": 58.00, "mrp": 62.00, "quantity": 25.000, "reorder_level": 5.000,
            "gst_rate": 12.00, "hsn_code": "0405"
        },
        {
            "name": "Fortune Sunflower Oil 1L", "sku": "SKU-OIL-1L", "brand": "Fortune",
            "unit": "litre", "packaged_or_loose": "packaged", "cost_price": 130.00,
            "sell_price": 145.00, "mrp": 160.00, "quantity": 20.000, "reorder_level": 5.000,
            "gst_rate": 5.00, "hsn_code": "1512"
        },
        {
            "name": "Maggi 70g", "sku": "SKU-MAGGI-70G", "brand": "Nestle",
            "unit": "packet", "packaged_or_loose": "packaged", "cost_price": 10.00,
            "sell_price": 12.00, "mrp": 14.00, "quantity": 40.000, "reorder_level": 10.000,
            "gst_rate": 12.00, "hsn_code": "1902"
        },
        {
            "name": "Parle-G 100g", "sku": "SKU-PARLEG-100G", "brand": "Parle",
            "unit": "packet", "packaged_or_loose": "packaged", "cost_price": 8.50,
            "sell_price": 10.00, "mrp": 10.00, "quantity": 60.000, "reorder_level": 15.000,
            "gst_rate": 18.00, "hsn_code": "1905"
        },
        {
            "name": "Surf Excel 1kg", "sku": "SKU-SURF-1KG", "brand": "Surf Excel",
            "unit": "packet", "packaged_or_loose": "packaged", "cost_price": 110.00,
            "sell_price": 130.00, "mrp": 140.00, "quantity": 15.000, "reorder_level": 5.000,
            "gst_rate": 18.00, "hsn_code": "3402"
        },
        # Loose Items
        {
            "name": "Sugar", "sku": "SKU-SUGAR-LOOSE", "brand": "Loose",
            "unit": "kg", "packaged_or_loose": "loose", "cost_price": 36.00,
            "sell_price": 42.00, "mrp": 45.00, "quantity": 100.000, "reorder_level": 20.000,
            "gst_rate": 5.00, "hsn_code": "1701"
        },
        {
            "name": "Rice", "sku": "SKU-RICE-LOOSE", "brand": "Loose",
            "unit": "kg", "packaged_or_loose": "loose", "cost_price": 48.00,
            "sell_price": 55.00, "mrp": 60.00, "quantity": 150.000, "reorder_level": 30.000,
            "gst_rate": 5.00, "hsn_code": "1006"
        },
        {
            "name": "Toor Dal", "sku": "SKU-DAL-LOOSE", "brand": "Loose",
            "unit": "kg", "packaged_or_loose": "loose", "cost_price": 95.00,
            "sell_price": 110.00, "mrp": 120.00, "quantity": 80.000, "reorder_level": 15.000,
            "gst_rate": 5.00, "hsn_code": "0713"
        }
    ]

    for p in products:
        inventory_service.add_product(
            name=p["name"],
            unit=p["unit"],
            sell_price=Decimal(str(p["sell_price"])),
            mrp=Decimal(str(p["mrp"])),
            sku=p["sku"],
            brand=p["brand"],
            packaged_or_loose=p["packaged_or_loose"],
            cost_price=Decimal(str(p["cost_price"])),
            quantity=Decimal(str(p["quantity"])),
            reorder_level=Decimal(str(p["reorder_level"])),
            gst_rate=Decimal(str(p["gst_rate"])),
            hsn_code=p["hsn_code"]
        )

    print("Seeding demo customers & Khata...")
    ramesh = khata_service.create_customer("Ramesh", "9876543210")
    suresh = khata_service.create_customer("Suresh", "9876543211")

    # Add initial sample credit for Ramesh
    khata_service.add_credit("Ramesh", Decimal("200.00"), reference="Initial balance")

    print("Seeding store owner preferences...")
    owner_id = "123456789"
    memory_service.save_preference(owner_id, "default_payment_mode", "UPI")
    memory_service.save_preference(owner_id, "default_atta", "Aashirvaad Atta 5kg")
    memory_service.save_preference(owner_id, "shop_name", "Sri Lakshmi Stores")

    db.close()
    print("Demo data seeded successfully!")

if __name__ == "__main__":
    seed_data()
