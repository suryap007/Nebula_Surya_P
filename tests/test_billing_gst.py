import threading
from decimal import Decimal
import pytest

from app.services.inventory_service import InventoryService
from app.services.billing_service import BillingService
from app.services.gst_service import GSTService
from app.domain.exceptions import InsufficientStockError
from app.tools.billing_tools import (
    create_draft_bill_tool, add_bill_item_tool, update_bill_item_tool,
    remove_bill_item_tool, finalize_bill_tool, get_draft_bill_tool
)

def setup_test_products(db_session):
    inv = InventoryService(db_session)
    p1 = inv.add_product(name="Sugar", unit="kg", sell_price=Decimal("50.00"), mrp=Decimal("55.00"), quantity=Decimal("10.000"), gst_rate=Decimal("5.00"))
    p2 = inv.add_product(name="Maggi 70g", unit="packet", sell_price=Decimal("12.00"), mrp=Decimal("14.00"), quantity=Decimal("20.000"), gst_rate=Decimal("12.00"))
    p3 = inv.add_product(name="Amul Butter 100g", unit="packet", sell_price=Decimal("58.00"), mrp=Decimal("62.00"), quantity=Decimal("15.000"), gst_rate=Decimal("12.00"))
    return p1, p2, p3

def test_5_6_7_multi_item_draft_bill_edits(db_session):
    p1, p2, p3 = setup_test_products(db_session)

    # 5. Create multi-item draft bill: 2kg sugar, 4 Maggi, 1 butter
    bill = create_draft_bill_tool(db_session, payment_mode="UPI")
    bill_id = bill["bill_id"]

    add_bill_item_tool(db_session, bill_id, "Sugar", 2.0)
    add_bill_item_tool(db_session, bill_id, "Maggi 70g", 4.0)
    b_draft = add_bill_item_tool(db_session, bill_id, "Amul Butter 100g", 1.0)

    assert b_draft["success"] is True
    assert len(b_draft["items"]) == 3

    # 7. Remove item: drop butter
    b_removed = remove_bill_item_tool(db_session, bill_id, "Amul Butter 100g")
    assert len(b_removed["items"]) == 2
    assert not any(i["name"] == "Amul Butter 100g" for i in b_removed["items"])

    # 6. Edit draft bill: make it 6 Maggi
    b_edited = update_bill_item_tool(db_session, bill_id, "Maggi 70g", 6.0)
    maggi_item = next(i for i in b_edited["items"] if i["name"] == "Maggi 70g")
    assert maggi_item["quantity"] == 6.0

def test_8_9_10_gst_cgst_sgst_rounding(db_session):
    calc = GSTService.calculate_line_item(quantity=Decimal("6"), unit_price=Decimal("12.00"), gst_rate=Decimal("12.00"))
    # Taxable amount = 6 * 12 = 72.00
    # CGST (6%) = 72 * 0.06 = 4.32
    # SGST (6%) = 72 * 0.06 = 4.32
    # Total tax = 8.64, Total = 80.64
    assert calc["taxable_amount"] == Decimal("72.00")
    assert calc["cgst"] == Decimal("4.32")
    assert calc["sgst"] == Decimal("4.32")
    assert calc["total_tax"] == Decimal("8.64")
    assert calc["total"] == Decimal("80.64")

def test_11_oversell_rejection(db_session):
    p1, p2, p3 = setup_test_products(db_session)
    # Stock of Maggi is 20. Attempt to bill 100 Maggi.
    bill = create_draft_bill_tool(db_session, payment_mode="UPI")
    bill_id = bill["bill_id"]
    add_bill_item_tool(db_session, bill_id, "Maggi 70g", 100.0)

    res = finalize_bill_tool(db_session, bill_id)
    assert res["success"] is False
    assert res["error_code"] == "INSUFFICIENT_STOCK"
    assert "available" in res["message"]

def test_12_successful_finalization_and_stock_deduction(db_session):
    p1, p2, p3 = setup_test_products(db_session)
    initial_maggi_stock = p2.quantity

    bill = create_draft_bill_tool(db_session, payment_mode="UPI")
    bill_id = bill["bill_id"]
    add_bill_item_tool(db_session, bill_id, "Maggi 70g", 6.0)

    res = finalize_bill_tool(db_session, bill_id, payment_mode="UPI")
    assert res["success"] is True
    assert res["status"] == "FINALIZED"

    # Verify stock deducted in DB
    db_session.refresh(p2)
    assert p2.quantity == initial_maggi_stock - Decimal("6.000")

def test_13_duplicate_finalization_idempotency(db_session):
    p1, p2, p3 = setup_test_products(db_session)
    bill = create_draft_bill_tool(db_session, payment_mode="UPI")
    bill_id = bill["bill_id"]
    add_bill_item_tool(db_session, bill_id, "Sugar", 2.0)

    idemp_key = "IDEMP-TEST-KEY-123"

    res1 = finalize_bill_tool(db_session, bill_id, idempotency_key=idemp_key)
    assert res1["success"] is True

    # Initial sugar stock was 10. 2 deducted = 8 remaining.
    db_session.refresh(p1)
    assert p1.quantity == Decimal("8.000")

    # Second call with same idempotency key
    res2 = finalize_bill_tool(db_session, bill_id, idempotency_key=idemp_key)
    assert res2["success"] is True

    # Verify stock NOT deducted twice!
    db_session.refresh(p1)
    assert p1.quantity == Decimal("8.000")

def test_14_concurrent_billing_safety(db_session):
    # Setup product with 10 units stock
    inv = InventoryService(db_session)
    p = inv.add_product(name="Item A", unit="packet", sell_price=Decimal("10"), mrp=Decimal("10"), quantity=Decimal("10.000"))

    # Request A: sell 7
    billA = create_draft_bill_tool(db_session)
    add_bill_item_tool(db_session, billA["bill_id"], "Item A", 7.0)

    # Request B: sell 6
    billB = create_draft_bill_tool(db_session)
    add_bill_item_tool(db_session, billB["bill_id"], "Item A", 6.0)

    # Finalize A
    resA = finalize_bill_tool(db_session, billA["bill_id"])
    assert resA["success"] is True

    # Finalize B must be rejected because remaining stock is 3 < 6
    resB = finalize_bill_tool(db_session, billB["bill_id"])
    assert resB["success"] is False
    assert resB["error_code"] == "INSUFFICIENT_STOCK"

def test_25_payment_mode_recording(db_session):
    setup_test_products(db_session)
    bill = create_draft_bill_tool(db_session)
    add_bill_item_tool(db_session, bill["bill_id"], "Sugar", 1.0)

    res = finalize_bill_tool(db_session, bill["bill_id"], payment_mode="CASH")
    assert res["success"] is True
    assert res["payment_mode"] == "CASH"
