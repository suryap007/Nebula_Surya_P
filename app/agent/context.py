import json
from typing import Optional, Dict, Any
from sqlalchemy.orm import Session
from app.db.models import TelegramSession
from app.services.memory_service import MemoryService
from app.services.billing_service import BillingService

class ContextManager:
    def __init__(self, db: Session):
        self.db = db
        self.memory_service = MemoryService(db)
        self.billing_service = BillingService(db)

    def get_or_create_session(self, chat_id: str, owner_id: str) -> TelegramSession:
        chat_id_str = str(chat_id)
        owner_id_str = str(owner_id)

        session = self.db.query(TelegramSession).filter(TelegramSession.chat_id == chat_id_str).first()

        if not session:
            session = TelegramSession(
                chat_id=chat_id_str,
                owner_id=owner_id_str,
                state_data=json.dumps({"history": []})
            )
            self.db.add(session)
            self.db.commit()
            self.db.refresh(session)

        return session

    def get_active_bill_id(self, chat_id: str, owner_id: str) -> Optional[str]:
        session = self.get_or_create_session(chat_id, owner_id)
        if session.active_bill_id:
            # Check if active bill is still DRAFT
            try:
                bill = self.billing_service.get_bill(session.active_bill_id)
                if bill.status == "DRAFT":
                    return bill.id
            except Exception:
                pass
        return None

    def set_active_bill_id(self, chat_id: str, owner_id: str, bill_id: Optional[str]):
        session = self.get_or_create_session(chat_id, owner_id)
        session.active_bill_id = bill_id
        self.db.commit()

    def build_context_string(self, chat_id: str, owner_id: str) -> str:
        prefs = self.memory_service.list_preferences(owner_id)
        pref_lines = [f"- {k}: {v}" for k, v in prefs.items()] if prefs else ["None"]

        active_bill_id = self.get_active_bill_id(chat_id, owner_id)
        active_bill_summary = "No active draft bill."
        if active_bill_id:
            try:
                bill = self.billing_service.get_bill(active_bill_id)
                items_str = ", ".join([f"{item.product.name} ({float(item.quantity):g})" for item in bill.items])
                active_bill_summary = f"Draft Bill #{bill.bill_number} (ID: {bill.id}): Items = [{items_str}], Total = ₹{float(bill.grand_total):.2f}"
            except Exception:
                pass

        return f"""Owner ID: {owner_id}
Chat ID: {chat_id}
Persistent Owner Preferences:
{chr(10).join(pref_lines)}

Active Session State:
- Active Bill: {active_bill_summary}
"""
