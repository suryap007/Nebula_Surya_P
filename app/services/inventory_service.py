from decimal import Decimal
from typing import List, Optional, Dict, Any
from sqlalchemy.orm import Session
from sqlalchemy import or_, func

from app.db.models import Product, StockTransaction
from app.domain.exceptions import (
    ProductNotFoundError, AmbiguousProductError, InsufficientStockError, InvalidQuantityError
)

class InventoryService:
    def __init__(self, db: Session):
        self.db = db

    def add_product(
        self,
        name: str,
        unit: str,
        sell_price: Decimal,
        mrp: Decimal,
        sku: Optional[str] = None,
        brand: Optional[str] = None,
        description: Optional[str] = None,
        packaged_or_loose: str = "packaged",
        cost_price: Decimal = Decimal("0.00"),
        quantity: Decimal = Decimal("0.000"),
        reorder_level: Decimal = Decimal("5.000"),
        gst_rate: Decimal = Decimal("0.00"),
        hsn_code: Optional[str] = None
    ) -> Product:
        """Creates a new product in the database."""
        if not sku:
            import random
            # Auto-generate SKU based on name
            clean_name = "".join(e for e in name if e.isalnum()).upper()
            sku = f"SKU-{clean_name[:8]}-{random.randint(1000, 9999)}"

        # Check existing SKU
        existing = self.db.query(Product).filter(Product.sku == sku).first()
        if existing:
            sku = f"{sku}-{self.db.query(Product).count() + 1}"

        product = Product(
            sku=sku,
            name=name.strip(),
            brand=brand.strip() if brand else None,
            description=description,
            unit=unit.lower(),
            packaged_or_loose=packaged_or_loose.lower(),
            cost_price=Decimal(str(cost_price)),
            sell_price=Decimal(str(sell_price)),
            mrp=Decimal(str(mrp)),
            quantity=Decimal(str(quantity)),
            reorder_level=Decimal(str(reorder_level)),
            gst_rate=Decimal(str(gst_rate)),
            hsn_code=hsn_code,
            active=True
        )

        self.db.add(product)
        self.db.commit()
        self.db.refresh(product)

        if quantity > 0:
            stock_tx = StockTransaction(
                product_id=product.id,
                transaction_type="IN",
                quantity=quantity,
                unit_cost=cost_price,
                reference_id="INITIAL_STOCK"
            )
            self.db.add(stock_tx)
            self.db.commit()

        return product

    def receive_stock(
        self,
        product_query: str,
        quantity: Decimal,
        cost_price: Optional[Decimal] = None,
        mrp: Optional[Decimal] = None,
        reference_id: Optional[str] = None
    ) -> Product:
        """Receives incoming stock for a product transactionally."""
        if quantity <= 0:
            raise InvalidQuantityError("Received stock quantity must be greater than zero")

        product = self.resolve_product(product_query)

        qty = Decimal(str(quantity))
        product.quantity = Product.quantity + qty

        if cost_price is not None:
            product.cost_price = Decimal(str(cost_price))
        if mrp is not None:
            product.mrp = Decimal(str(mrp))

        stock_tx = StockTransaction(
            product_id=product.id,
            transaction_type="IN",
            quantity=qty,
            unit_cost=product.cost_price,
            reference_id=reference_id or "STOCK_RECEIPT"
        )

        self.db.add(stock_tx)
        self.db.commit()
        self.db.refresh(product)
        return product

    def get_product_by_id(self, product_id: str) -> Product:
        product = self.db.query(Product).filter(Product.id == product_id, Product.active == True).first()
        if not product:
            raise ProductNotFoundError(f"Product with ID '{product_id}' not found.")
        return product

    def search_products(self, query: str) -> List[Product]:
        """Searches products by name, SKU, or brand."""
        clean_q = f"%{query.strip()}%"
        results = self.db.query(Product).filter(
            Product.active == True,
            or_(
                Product.name.ilike(clean_q),
                Product.sku.ilike(clean_q),
                Product.brand.ilike(clean_q)
            )
        ).all()
        return results

    def resolve_product(self, query: str) -> Product:
        """
        Resolves a single product from user search query.
        Handles exact matches and ambiguity detection.
        """
        query_str = query.strip()
        # Try exact SKU or exact ID match
        exact_sku = self.db.query(Product).filter(Product.sku.ilike(query_str), Product.active == True).first()
        if exact_sku:
            return exact_sku

        exact_id = self.db.query(Product).filter(Product.id == query_str, Product.active == True).first()
        if exact_id:
            return exact_id

        # Search matches
        matches = self.search_products(query_str)
        if not matches:
            raise ProductNotFoundError(f"No product found matching '{query}'")

        if len(matches) == 1:
            return matches[0]

        # Check if one match is exact name match
        exact_name_matches = [m for m in matches if m.name.lower() == query_str.lower()]
        if len(exact_name_matches) == 1:
            return exact_name_matches[0]

        # Ambiguous matches found
        match_details = [{"id": m.id, "name": m.name, "unit": m.unit, "mrp": float(m.mrp)} for m in matches]
        raise AmbiguousProductError(
            f"Multiple products match '{query}'. Please specify which one you mean.",
            matches=match_details
        )

    def get_stock(self, query: str) -> Dict[str, Any]:
        """Gets current stock quantity and details for a product."""
        product = self.resolve_product(query)
        return {
            "product_id": product.id,
            "name": product.name,
            "sku": product.sku,
            "quantity": float(product.quantity),
            "unit": product.unit,
            "reorder_level": float(product.reorder_level),
            "is_low_stock": bool(product.quantity <= product.reorder_level)
        }

    def get_low_stock(self) -> List[Dict[str, Any]]:
        """Retrieves all active products where current stock <= reorder level."""
        low_stock_products = self.db.query(Product).filter(
            Product.active == True,
            Product.quantity <= Product.reorder_level
        ).all()

        return [
            {
                "product_id": p.id,
                "name": p.name,
                "quantity": float(p.quantity),
                "unit": p.unit,
                "reorder_level": float(p.reorder_level)
            }
            for p in low_stock_products
        ]

    def adjust_stock(self, product_query: str, new_quantity: Decimal, reason: str = "AUDIT") -> Product:
        """Adjusts product stock to a specified quantity."""
        if new_quantity < 0:
            raise InvalidQuantityError("Quantity cannot be negative")

        product = self.resolve_product(product_query)
        diff = Decimal(str(new_quantity)) - product.quantity

        product.quantity = Decimal(str(new_quantity))

        stock_tx = StockTransaction(
            product_id=product.id,
            transaction_type="ADJUST",
            quantity=diff,
            unit_cost=product.cost_price,
            reference_id=f"ADJUSTMENT: {reason}"
        )

        self.db.add(stock_tx)
        self.db.commit()
        self.db.refresh(product)
        return product
