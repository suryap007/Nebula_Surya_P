from decimal import Decimal
from typing import Dict, Any, Optional
from sqlalchemy.orm import Session
from app.services.inventory_service import InventoryService
from app.domain.exceptions import DomainError, AmbiguousProductError

def add_product_tool(
    db: Session,
    name: str,
    unit: str,
    sell_price: float,
    mrp: float,
    sku: Optional[str] = None,
    brand: Optional[str] = None,
    description: Optional[str] = None,
    packaged_or_loose: str = "packaged",
    cost_price: float = 0.0,
    quantity: float = 0.0,
    reorder_level: float = 5.0,
    gst_rate: float = 0.0,
    hsn_code: Optional[str] = None
) -> Dict[str, Any]:
    """Adds a new product to inventory."""
    try:
        service = InventoryService(db)
        product = service.add_product(
            name=name,
            unit=unit,
            sell_price=Decimal(str(sell_price)),
            mrp=Decimal(str(mrp)),
            sku=sku,
            brand=brand,
            description=description,
            packaged_or_loose=packaged_or_loose,
            cost_price=Decimal(str(cost_price)),
            quantity=Decimal(str(quantity)),
            reorder_level=Decimal(str(reorder_level)),
            gst_rate=Decimal(str(gst_rate)),
            hsn_code=hsn_code
        )
        return {
            "success": True,
            "product_id": product.id,
            "sku": product.sku,
            "name": product.name,
            "quantity": float(product.quantity),
            "sell_price": float(product.sell_price),
            "mrp": float(product.mrp),
            "gst_rate": float(product.gst_rate)
        }
    except DomainError as e:
        return {"success": False, "error_code": e.code, "message": e.message}
    except Exception as e:
        return {"success": False, "error_code": "INTERNAL_ERROR", "message": str(e)}

def receive_stock_tool(
    db: Session,
    product_query: str,
    quantity: float,
    cost_price: Optional[float] = None,
    mrp: Optional[float] = None
) -> Dict[str, Any]:
    """Receives stock intake for a product."""
    try:
        service = InventoryService(db)
        product = service.receive_stock(
            product_query=product_query,
            quantity=Decimal(str(quantity)),
            cost_price=Decimal(str(cost_price)) if cost_price is not None else None,
            mrp=Decimal(str(mrp)) if mrp is not None else None
        )
        return {
            "success": True,
            "product_id": product.id,
            "name": product.name,
            "new_quantity": float(product.quantity),
            "unit": product.unit,
            "cost_price": float(product.cost_price),
            "mrp": float(product.mrp)
        }
    except AmbiguousProductError as e:
        return {"success": False, "error_code": e.code, "message": e.message, "matches": e.matches}
    except DomainError as e:
        return {"success": False, "error_code": e.code, "message": e.message}
    except Exception as e:
        return {"success": False, "error_code": "INTERNAL_ERROR", "message": str(e)}

def get_product_tool(db: Session, query: str) -> Dict[str, Any]:
    """Gets single product details by ID, SKU, or name."""
    try:
        service = InventoryService(db)
        product = service.resolve_product(query)
        return {
            "success": True,
            "product_id": product.id,
            "name": product.name,
            "sku": product.sku,
            "brand": product.brand,
            "unit": product.unit,
            "sell_price": float(product.sell_price),
            "mrp": float(product.mrp),
            "quantity": float(product.quantity),
            "reorder_level": float(product.reorder_level),
            "gst_rate": float(product.gst_rate)
        }
    except AmbiguousProductError as e:
        return {"success": False, "error_code": e.code, "message": e.message, "matches": e.matches}
    except DomainError as e:
        return {"success": False, "error_code": e.code, "message": e.message}
    except Exception as e:
        return {"success": False, "error_code": "INTERNAL_ERROR", "message": str(e)}

def search_products_tool(db: Session, query: str) -> Dict[str, Any]:
    """Searches products by keyword."""
    try:
        service = InventoryService(db)
        products = service.search_products(query)
        return {
            "success": True,
            "count": len(products),
            "products": [
                {
                    "product_id": p.id,
                    "name": p.name,
                    "unit": p.unit,
                    "sell_price": float(p.sell_price),
                    "mrp": float(p.mrp),
                    "quantity": float(p.quantity)
                }
                for p in products
            ]
        }
    except Exception as e:
        return {"success": False, "error_code": "INTERNAL_ERROR", "message": str(e)}

def get_stock_tool(db: Session, query: str) -> Dict[str, Any]:
    """Gets stock level for a product."""
    try:
        service = InventoryService(db)
        res = service.get_stock(query)
        res["success"] = True
        return res
    except AmbiguousProductError as e:
        return {"success": False, "error_code": e.code, "message": e.message, "matches": e.matches}
    except DomainError as e:
        return {"success": False, "error_code": e.code, "message": e.message}
    except Exception as e:
        return {"success": False, "error_code": "INTERNAL_ERROR", "message": str(e)}

def get_low_stock_tool(db: Session) -> Dict[str, Any]:
    """Gets low stock products."""
    try:
        service = InventoryService(db)
        items = service.get_low_stock()
        return {
            "success": True,
            "count": len(items),
            "low_stock_items": items
        }
    except Exception as e:
        return {"success": False, "error_code": "INTERNAL_ERROR", "message": str(e)}

def adjust_stock_tool(db: Session, product_query: str, new_quantity: float, reason: str = "AUDIT") -> Dict[str, Any]:
    """Adjusts product stock to a specified quantity."""
    try:
        service = InventoryService(db)
        product = service.adjust_stock(product_query, Decimal(str(new_quantity)), reason)
        return {
            "success": True,
            "product_id": product.id,
            "name": product.name,
            "new_quantity": float(product.quantity),
            "unit": product.unit
        }
    except AmbiguousProductError as e:
        return {"success": False, "error_code": e.code, "message": e.message, "matches": e.matches}
    except DomainError as e:
        return {"success": False, "error_code": e.code, "message": e.message}
    except Exception as e:
        return {"success": False, "error_code": "INTERNAL_ERROR", "message": str(e)}
