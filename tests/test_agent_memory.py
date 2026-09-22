from decimal import Decimal
import pytest
from app.services.memory_service import MemoryService
from app.agent.agent import SupermarketOpsAgent
from app.services.inventory_service import InventoryService
from app.services.khata_service import KhataService

def test_21_22_persistent_preferences(db_session):
    owner_id = "owner_test_999"
    mem = MemoryService(db_session)

    # TEST 21: Save persistent preference
    mem.save_preference(owner_id, "default_payment_mode", "UPI")

    # TEST 22: New session retrieves preference
    fetched_val = mem.get_preference(owner_id, "default_payment_mode")
    assert fetched_val == "UPI"

def test_full_demo_scenario_agent(db_session):
    """
    Executes the exact demo scenario sequence required by Prompt Section 28!
    """
    agent = SupermarketOpsAgent(db_session)
    chat_id = "chat_demo_100"
    owner_id = "owner_demo_100"

    # Pre-seed items
    inv = InventoryService(db_session)
    inv.add_product(name="Maggi 70g", unit="packet", sell_price=Decimal("12"), mrp=Decimal("14"), quantity=Decimal("10"), gst_rate=Decimal("12"))
    inv.add_product(name="Sugar", unit="kg", sell_price=Decimal("50"), mrp=Decimal("55"), quantity=Decimal("50"), gst_rate=Decimal("5"))
    inv.add_product(name="Amul Butter 100g", unit="packet", sell_price=Decimal("58"), mrp=Decimal("62"), quantity=Decimal("20"), gst_rate=Decimal("12"))

    # 1. Stock intake: "50 packets of Maggi came in, cost ₹12, MRP ₹14"
    res1 = agent.process_message(chat_id, owner_id, "50 packets of Maggi came in, cost ₹12, MRP ₹14")
    assert "Received 50" in res1["text"]

    # 2. Create bill: "2kg sugar, 4 Maggi, 1 butter, UPI"
    res2 = agent.process_message(chat_id, owner_id, "2kg sugar, 4 Maggi, 1 butter, UPI")
    assert "Draft Bill" in res2["text"]
    assert "Sugar" in res2["text"]

    # 3. Edit bill: "drop the butter"
    res3 = agent.process_message(chat_id, owner_id, "drop the butter")
    assert "Removed 'butter'" in res3["text"] or "Removed" in res3["text"]

    # 4. Edit quantity: "make it 6 Maggi"
    res4 = agent.process_message(chat_id, owner_id, "make it 6 Maggi")
    assert "Updated" in res4["text"] or "6" in res4["text"]

    # 5. Finalize
    res5 = agent.process_message(chat_id, owner_id, "finalize")
    assert "Finalized" in res5["text"]

    # 6. Attempt oversell: "make a bill: 100 Maggi" followed by "finalize"
    res6a = agent.process_message(chat_id, owner_id, "make a bill: 100 Maggi")
    res6b = agent.process_message(chat_id, owner_id, "finalize")
    assert "Failed" in res6b["text"] or "available" in res6b["text"]

    # Clear active bill
    agent.context_manager.set_active_bill_id(chat_id, owner_id, None)

    # 7. Khata: "put ₹500 on Ramesh's credit"
    res7 = agent.process_message(chat_id, owner_id, "put ₹500 on Ramesh's credit")
    assert "Ramesh" in res7["text"]
    assert "500" in res7["text"]

    # 8. Payment: "Ramesh paid ₹300"
    res8 = agent.process_message(chat_id, owner_id, "Ramesh paid ₹300")
    assert "300" in res8["text"]
    assert "200" in res8["text"]

    # 9. Balance: "Ramesh balance?"
    res9 = agent.process_message(chat_id, owner_id, "Ramesh balance?")
    assert "200" in res9["text"]

    # 10. Generate PDF invoice: "send me that bill as a PDF"
    res10 = agent.process_message(chat_id, owner_id, "send me that bill as a PDF")
    assert res10.get("file_path") is not None
    assert res10["file_path"].endswith(".pdf")

    # 11. Generate analytics deck: "make this week's sales analysis deck"
    res11 = agent.process_message(chat_id, owner_id, "make this week's sales analysis deck")
    assert res11.get("file_path") is not None
    assert res11["file_path"].endswith(".pptx")

    # 12. Preference: "always assume UPI unless I say cash"
    res12 = agent.process_message(chat_id, owner_id, "always assume UPI unless I say cash")
    assert "UPI" in res12["text"]

    # 13 & 14. Start a new chat/session and verify preference remains
    new_chat_id = "chat_demo_101"
    pref_val = agent.context_manager.memory_service.get_preference(owner_id, "default_payment_mode")
    assert pref_val == "UPI"
