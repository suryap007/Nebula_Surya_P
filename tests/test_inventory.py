from decimal import Decimal
import pytest
from app.services.inventory_service import InventoryService
from app.domain.exceptions import ProductNotFoundError, AmbiguousProductError, InvalidQuantityError
from app.tools.inventory_tools import add_product_tool, receive_stock_tool, get_stock_tool, get_low_stock_tool

def test_1_add_product(db_session):
    res = add_product_tool(
        db_session,
        name="Amul Butter 100g",
        unit="packet",
        sell_price=58.00,
        mrp=62.00,
        gst_rate=12.0
    )
    assert res["success"] is True
    assert res["name"] == "Amul Butter 100g"
    assert res["sell_price"] == 58.00
    assert res["gst_rate"] == 12.0

def test_2_receive_stock(db_session):
    inventory_service = InventoryService(db_session)
    p = inventory_service.add_product(
        name="Maggi 70g", unit="packet", sell_price=Decimal("12"), mrp=Decimal("14")
    )
    res = receive_stock_tool(db_session, product_query="Maggi 70g", quantity=50, cost_price=12.0, mrp=14.0)
    assert res["success"] is True
    assert res["new_quantity"] == 50.0

def test_3_query_stock(db_session):
    inventory_service = InventoryService(db_session)
    inventory_service.add_product(
        name="Sugar", unit="kg", sell_price=Decimal("42"), mrp=Decimal("45"), quantity=Decimal("18")
    )
    res = get_stock_tool(db_session, query="Sugar")
    assert res["success"] is True
    assert res["quantity"] == 18.0
    assert res["unit"] == "kg"

def test_4_low_stock_detection(db_session):
    inventory_service = InventoryService(db_session)
    inventory_service.add_product(
        name="Tata Salt 1kg", unit="packet", sell_price=Decimal("25"), mrp=Decimal("28"),
        quantity=Decimal("3"), reorder_level=Decimal("5")
    )
    res = get_low_stock_tool(db_session)
    assert res["success"] is True
    assert res["count"] == 1
    assert res["low_stock_items"][0]["name"] == "Tata Salt 1kg"

def test_23_ambiguous_product_clarification(db_session):
    inventory_service = InventoryService(db_session)
    inventory_service.add_product(name="Aashirvaad Atta 5kg", unit="packet", sell_price=Decimal("250"), mrp=Decimal("270"))
    inventory_service.add_product(name="Loose Atta", unit="kg", sell_price=Decimal("40"), mrp=Decimal("45"))

    with pytest.raises(AmbiguousProductError) as exc_info:
        inventory_service.resolve_product("Atta")
    assert "Multiple products match" in str(exc_info.value)
    assert len(exc_info.value.matches) == 2

def test_24_unknown_product_handling(db_session):
    inventory_service = InventoryService(db_session)
    with pytest.raises(ProductNotFoundError):
        inventory_service.resolve_product("Nonexistent Item 123")
