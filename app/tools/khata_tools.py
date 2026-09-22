from decimal import Decimal
from typing import Dict, Any, Optional
from sqlalchemy.orm import Session
from app.services.khata_service import KhataService
from app.domain.exceptions import DomainError

def create_customer_tool(db: Session, name: str, phone: Optional[str] = None) -> Dict[str, Any]:
    try:
        service = KhataService(db)
        customer = service.create_customer(name, phone)
        return {
            "success": True,
            "customer_id": customer.id,
            "name": customer.name,
            "phone": customer.phone
        }
    except DomainError as e:
        return {"success": False, "error_code": e.code, "message": e.message}
    except Exception as e:
        return {"success": False, "error_code": "INTERNAL_ERROR", "message": str(e)}

def search_customer_tool(db: Session, query: str) -> Dict[str, Any]:
    try:
        service = KhataService(db)
        customers = service.search_customers(query)
        return {
            "success": True,
            "count": len(customers),
            "customers": [{"customer_id": c.id, "name": c.name, "phone": c.phone} for c in customers]
        }
    except Exception as e:
        return {"success": False, "error_code": "INTERNAL_ERROR", "message": str(e)}

def add_credit_tool(
    db: Session,
    customer_query: str,
    amount: float,
    bill_id: Optional[str] = None,
    reference: Optional[str] = None
) -> Dict[str, Any]:
    try:
        service = KhataService(db)
        tx = service.add_credit(customer_query, Decimal(str(amount)), bill_id, reference)
        bal = service.get_customer_balance(customer_query)
        return {
            "success": True,
            "transaction_id": tx.id,
            "customer_name": bal["name"],
            "added_credit": float(tx.amount),
            "outstanding_balance": bal["outstanding_balance"]
        }
    except DomainError as e:
        return {"success": False, "error_code": e.code, "message": e.message}
    except Exception as e:
        return {"success": False, "error_code": "INTERNAL_ERROR", "message": str(e)}

def record_payment_tool(
    db: Session,
    customer_query: str,
    amount: float,
    reference: Optional[str] = None
) -> Dict[str, Any]:
    try:
        service = KhataService(db)
        tx = service.record_payment(customer_query, Decimal(str(amount)), reference)
        bal = service.get_customer_balance(customer_query)
        return {
            "success": True,
            "transaction_id": tx.id,
            "customer_name": bal["name"],
            "recorded_payment": float(tx.amount),
            "outstanding_balance": bal["outstanding_balance"]
        }
    except DomainError as e:
        return {"success": False, "error_code": e.code, "message": e.message}
    except Exception as e:
        return {"success": False, "error_code": "INTERNAL_ERROR", "message": str(e)}

def get_customer_balance_tool(db: Session, customer_query: str) -> Dict[str, Any]:
    try:
        service = KhataService(db)
        res = service.get_customer_balance(customer_query)
        res["success"] = True
        return res
    except DomainError as e:
        return {"success": False, "error_code": e.code, "message": e.message}
    except Exception as e:
        return {"success": False, "error_code": "INTERNAL_ERROR", "message": str(e)}

def get_customer_ledger_tool(db: Session, customer_query: str) -> Dict[str, Any]:
    try:
        service = KhataService(db)
        res = service.get_customer_ledger(customer_query)
        res["success"] = True
        return res
    except DomainError as e:
        return {"success": False, "error_code": e.code, "message": e.message}
    except Exception as e:
        return {"success": False, "error_code": "INTERNAL_ERROR", "message": str(e)}
