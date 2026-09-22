import os
from decimal import Decimal
import pytest

from app.agent.agent import SupermarketOpsAgent
from app.services.inventory_service import InventoryService
from app.services.memory_service import MemoryService

def test_audit_13_step_telegram_workflow(db_session):
    agent = SupermarketOpsAgent(db_session)
    chat_id = "audit_chat_1"
    owner_id = "123456789"

    # Pre-seed items for testing
    inv = InventoryService(db_session)
    inv.add_product(name="Maggi 70g", unit="packet", sell_price=Decimal("12"), mrp=Decimal("14"), quantity=Decimal("10"), gst_rate=Decimal("12"))
    inv.add_product(name="Sugar", unit="kg", sell_price=Decimal("50"), mrp=Decimal("55"), quantity=Decimal("50"), gst_rate=Decimal("5"))
    inv.add_product(name="Amul Butter 100g", unit="packet", sell_price=Decimal("58"), mrp=Decimal("62"), quantity=Decimal("20"), gst_rate=Decimal("12"))

    # STEP 1: Receive stock
    step1 = agent.process_message(chat_id, owner_id, "50 packets of Maggi came in, cost ₹12, MRP ₹14")
    assert step1.get("text") and "Received 50" in step1["text"]

    # STEP 2: Create multi-item bill
    step2 = agent.process_message(chat_id, owner_id, "make a bill: 2kg sugar, 4 Maggi, 1 butter, UPI")
    assert "Draft Bill" in step2["text"]
    assert "Sugar" in step2["text"]

    # STEP 3: Edit bill (drop item + edit quantity)
    step3a = agent.process_message(chat_id, owner_id, "drop the butter")
    assert "Removed" in step3a["text"] or "butter" in step3a["text"]

    step3b = agent.process_message(chat_id, owner_id, "make it 6 Maggi")
    assert "Updated" in step3b["text"] or "6" in step3b["text"]

    # STEP 4: Finalize
    step4 = agent.process_message(chat_id, owner_id, "finalize")
    assert "Finalized" in step4["text"] or "Bill #" in step4["text"]

    # STEP 5: Attempt oversell
    step5a = agent.process_message(chat_id, owner_id, "make a bill: 100 Maggi")
    step5b = agent.process_message(chat_id, owner_id, "finalize")
    assert "Failed" in step5b["text"] or "available" in step5b["text"]

    # Clear active bill
    agent.context_manager.set_active_bill_id(chat_id, owner_id, None)

    # STEP 6: Khata credit
    step6 = agent.process_message(chat_id, owner_id, "put ₹500 on Ramesh's credit")
    assert "Ramesh" in step6["text"] and "500" in step6["text"]

    # STEP 7: Khata payment
    step7 = agent.process_message(chat_id, owner_id, "Ramesh paid ₹300")
    assert "300" in step7["text"] and "200" in step7["text"]

    # STEP 8: Khata balance
    step8 = agent.process_message(chat_id, owner_id, "Ramesh balance?")
    assert "200" in step8["text"]

    # STEP 9: Generate PDF invoice
    step9 = agent.process_message(chat_id, owner_id, "send me that bill as a PDF")
    assert step9.get("file_path") is not None
    assert os.path.exists(step9["file_path"])
    assert step9["file_path"].endswith(".pdf")

    # STEP 10: Generate PPTX analysis
    step10 = agent.process_message(chat_id, owner_id, "make this week's sales analysis deck")
    assert step10.get("file_path") is not None
    assert os.path.exists(step10["file_path"])
    assert step10["file_path"].endswith(".pptx")

    # STEP 11: Save preference
    step11 = agent.process_message(chat_id, owner_id, "always assume UPI unless I say cash")
    assert "UPI" in step11["text"]

    # STEP 12 & 13: Start new conversation and verify preference persists
    new_chat_id = "audit_chat_2"
    mem_service = MemoryService(db_session)
    pref = mem_service.get_preference(owner_id, "default_payment_mode")
    assert pref == "UPI"

    # Context string in new conversation incorporates saved preference
    new_context = agent.context_manager.build_context_string(new_chat_id, owner_id)
    assert "default_payment_mode: UPI" in new_context
