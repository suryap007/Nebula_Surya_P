from decimal import Decimal
from typing import Optional, List, Dict, Any
from sqlalchemy.orm import Session
from sqlalchemy import func, or_

from app.db.models import Customer, KhataTransaction
from app.domain.exceptions import CustomerNotFoundError, AmbiguousProductError

class KhataService:
    def __init__(self, db: Session):
        self.db = db

    def create_customer(self, name: str, phone: Optional[str] = None) -> Customer:
        customer = Customer(
            name=name.strip(),
            phone=phone.strip() if phone else None
        )
        self.db.add(customer)
        self.db.commit()
        self.db.refresh(customer)
        return customer

    def search_customers(self, query: str) -> List[Customer]:
        q = f"%{query.strip()}%"
        return self.db.query(Customer).filter(
            or_(
                Customer.name.ilike(q),
                Customer.phone.ilike(q)
            )
        ).all()

    def resolve_customer(self, query: str) -> Customer:
        q_str = query.strip()
        # Direct ID check
        by_id = self.db.query(Customer).filter(Customer.id == q_str).first()
        if by_id:
            return by_id

        matches = self.search_customers(q_str)
        if not matches:
            # Auto-create customer if single word name or reasonable name requested
            return self.create_customer(name=q_str)

        if len(matches) == 1:
            return matches[0]

        exact_name_matches = [m for m in matches if m.name.lower() == q_str.lower()]
        if len(exact_name_matches) == 1:
            return exact_name_matches[0]

        return matches[0]

    def add_credit(
        self,
        customer_query: str,
        amount: Decimal,
        bill_id: Optional[str] = None,
        reference: Optional[str] = None
    ) -> KhataTransaction:
        amt = Decimal(str(amount))
        if amt <= 0:
            raise ValueError("Credit amount must be positive")

        customer = self.resolve_customer(customer_query)

        tx = KhataTransaction(
            customer_id=customer.id,
            transaction_type="CREDIT",
            amount=amt,
            bill_id=bill_id,
            reference=reference or "Manual credit entry"
        )
        self.db.add(tx)
        self.db.commit()
        self.db.refresh(tx)
        return tx

    def record_payment(
        self,
        customer_query: str,
        amount: Decimal,
        reference: Optional[str] = None
    ) -> KhataTransaction:
        amt = Decimal(str(amount))
        if amt <= 0:
            raise ValueError("Payment amount must be positive")

        customer = self.resolve_customer(customer_query)

        tx = KhataTransaction(
            customer_id=customer.id,
            transaction_type="PAYMENT",
            amount=amt,
            reference=reference or "Customer payment"
        )
        self.db.add(tx)
        self.db.commit()
        self.db.refresh(tx)
        return tx

    def get_customer_balance(self, customer_query: str) -> Dict[str, Any]:
        """Calculates total outstanding balance dynamically from ledger transactions."""
        customer = self.resolve_customer(customer_query)

        # Sum of CREDIT transactions
        total_credit = self.db.query(func.coalesce(func.sum(KhataTransaction.amount), 0)).filter(
            KhataTransaction.customer_id == customer.id,
            KhataTransaction.transaction_type == "CREDIT"
        ).scalar()

        # Sum of PAYMENT transactions
        total_payment = self.db.query(func.coalesce(func.sum(KhataTransaction.amount), 0)).filter(
            KhataTransaction.customer_id == customer.id,
            KhataTransaction.transaction_type == "PAYMENT"
        ).scalar()

        balance = Decimal(str(total_credit)) - Decimal(str(total_payment))

        return {
            "customer_id": customer.id,
            "name": customer.name,
            "phone": customer.phone,
            "total_credit": float(total_credit),
            "total_payment": float(total_payment),
            "outstanding_balance": float(balance)
        }

    def get_customer_ledger(self, customer_query: str) -> Dict[str, Any]:
        customer = self.resolve_customer(customer_query)
        transactions = self.db.query(KhataTransaction).filter(
            KhataTransaction.customer_id == customer.id
        ).order_by(KhataTransaction.created_at.asc()).all()

        ledger_entries = []
        running_balance = Decimal('0.00')

        for tx in transactions:
            amt = Decimal(str(tx.amount))
            if tx.transaction_type == "CREDIT":
                running_balance += amt
            elif tx.transaction_type == "PAYMENT":
                running_balance -= amt

            ledger_entries.append({
                "id": tx.id,
                "type": tx.transaction_type,
                "amount": float(tx.amount),
                "reference": tx.reference,
                "created_at": tx.created_at.isoformat(),
                "running_balance": float(running_balance)
            })

        return {
            "customer_id": customer.id,
            "name": customer.name,
            "phone": customer.phone,
            "outstanding_balance": float(running_balance),
            "transactions": ledger_entries
        }
