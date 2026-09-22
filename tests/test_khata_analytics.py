import os
from decimal import Decimal
import pytest

from app.services.khata_service import KhataService
from app.tools.khata_tools import add_credit_tool, record_payment_tool, get_customer_balance_tool
from app.tools.analytics_tools import get_daily_sales_tool
from app.tools.document_tools import generate_invoice_pdf_tool, generate_sales_analysis_pptx_tool
from app.services.inventory_service import InventoryService
from app.tools.billing_tools import create_draft_bill_tool, add_bill_item_tool, finalize_bill_tool

def test_15_16_17_khata_credit_payment_balance(db_session):
    khata = KhataService(db_session)
    cust = khata.create_customer("Ramesh", "9876543210")

    # 15. Credit ₹500 on Ramesh
    res_credit = add_credit_tool(db_session, "Ramesh", 500.0)
    assert res_credit["success"] is True
    assert res_credit["outstanding_balance"] == 500.0

    # 16. Ramesh paid ₹300
    res_pay = record_payment_tool(db_session, "Ramesh", 300.0)
    assert res_pay["success"] is True
    assert res_pay["outstanding_balance"] == 200.0

    # 17. Check balance
    res_bal = get_customer_balance_tool(db_session, "Ramesh")
    assert res_bal["success"] is True
    assert res_bal["outstanding_balance"] == 200.0
    assert res_bal["total_credit"] == 500.0
    assert res_bal["total_payment"] == 300.0

def test_18_daily_sales(db_session):
    inv = InventoryService(db_session)
    inv.add_product(name="Rice", unit="kg", sell_price=Decimal("60"), mrp=Decimal("60"), quantity=Decimal("50"), gst_rate=Decimal("5"))

    bill = create_draft_bill_tool(db_session)
    add_bill_item_tool(db_session, bill["bill_id"], "Rice", 5.0)
    finalize_bill_tool(db_session, bill["bill_id"], payment_mode="UPI")

    res = get_daily_sales_tool(db_session)
    assert res["success"] is True
    assert res["total_bills"] == 1
    assert res["total_sales"] == 315.0
    assert res["upi_sales"] == 315.0

def test_19_pdf_invoice_generation(db_session):
    inv = InventoryService(db_session)
    inv.add_product(name="Atta", unit="packet", sell_price=Decimal("250"), mrp=Decimal("270"), quantity=Decimal("10"), gst_rate=Decimal("5"))

    bill = create_draft_bill_tool(db_session)
    add_bill_item_tool(db_session, bill["bill_id"], "Atta", 1.0)
    final_bill = finalize_bill_tool(db_session, bill["bill_id"])

    res = generate_invoice_pdf_tool(db_session, final_bill["bill_id"])
    assert res["success"] is True
    assert os.path.exists(res["file_path"])
    assert res["file_path"].endswith(".pdf")

def test_20_pptx_generation(db_session):
    inv = InventoryService(db_session)
    inv.add_product(name="Dal", unit="kg", sell_price=Decimal("110"), mrp=Decimal("120"), quantity=Decimal("40"), gst_rate=Decimal("5"))

    bill = create_draft_bill_tool(db_session)
    add_bill_item_tool(db_session, bill["bill_id"], "Dal", 2.0)
    finalize_bill_tool(db_session, bill["bill_id"])

    res = generate_sales_analysis_pptx_tool(db_session)
    assert res["success"] is True
    assert os.path.exists(res["file_path"])
    assert res["file_path"].endswith(".pptx")
