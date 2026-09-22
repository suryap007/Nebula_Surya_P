from decimal import Decimal
from typing import Dict, Any, Optional
from sqlalchemy.orm import Session
from app.services.billing_service import BillingService
from app.domain.exceptions import DomainError, AmbiguousProductError

def format_bill_dict(bill) -> Dict[str, Any]:
    return {
        "bill_id": bill.id,
        "bill_number": bill.bill_number,
        "status": bill.status,
        "payment_mode": bill.payment_mode,
        "customer_id": bill.customer_id,
        "items": [
            {
                "product_id": item.product_id,
                "name": item.product.name if item.product else "Unknown",
                "quantity": float(item.quantity),
                "unit": item.product.unit if item.product else "",
                "unit_price": float(item.unit_price),
                "taxable_amount": float(item.taxable_amount),
                "gst_rate": float(item.gst_rate),
                "cgst": float(item.cgst),
                "sgst": float(item.sgst),
                "total": float(item.total)
            }
            for item in bill.items
        ],
        "subtotal": float(bill.subtotal),
        "taxable_amount": float(bill.taxable_amount),
        "cgst": float(bill.cgst),
        "sgst": float(bill.sgst),
        "total_tax": float(bill.total_tax),
        "grand_total": float(bill.grand_total),
        "finalized_at": bill.finalized_at.isoformat() if bill.finalized_at else None
    }

def create_draft_bill_tool(db: Session, customer_id: Optional[str] = None, payment_mode: str = "UPI") -> Dict[str, Any]:
    try:
        service = BillingService(db)
        bill = service.create_draft_bill(customer_id=customer_id, payment_mode=payment_mode)
        res = format_bill_dict(bill)
        res["success"] = True
        return res
    except Exception as e:
        return {"success": False, "error_code": "INTERNAL_ERROR", "message": str(e)}

def get_draft_bill_tool(db: Session, bill_id: str) -> Dict[str, Any]:
    try:
        service = BillingService(db)
        bill = service.get_bill(bill_id)
        res = format_bill_dict(bill)
        res["success"] = True
        return res
    except DomainError as e:
        return {"success": False, "error_code": e.code, "message": e.message}
    except Exception as e:
        return {"success": False, "error_code": "INTERNAL_ERROR", "message": str(e)}

def add_bill_item_tool(db: Session, bill_id: str, product_query: str, quantity: float) -> Dict[str, Any]:
    try:
        service = BillingService(db)
        bill = service.add_bill_item(bill_id, product_query, Decimal(str(quantity)))
        res = format_bill_dict(bill)
        res["success"] = True
        return res
    except AmbiguousProductError as e:
        return {"success": False, "error_code": e.code, "message": e.message, "matches": e.matches}
    except DomainError as e:
        return {"success": False, "error_code": e.code, "message": e.message}
    except Exception as e:
        return {"success": False, "error_code": "INTERNAL_ERROR", "message": str(e)}

def remove_bill_item_tool(db: Session, bill_id: str, product_query: str) -> Dict[str, Any]:
    try:
        service = BillingService(db)
        bill = service.remove_bill_item(bill_id, product_query)
        res = format_bill_dict(bill)
        res["success"] = True
        return res
    except AmbiguousProductError as e:
        return {"success": False, "error_code": e.code, "message": e.message, "matches": e.matches}
    except DomainError as e:
        return {"success": False, "error_code": e.code, "message": e.message}
    except Exception as e:
        return {"success": False, "error_code": "INTERNAL_ERROR", "message": str(e)}

def update_bill_item_tool(db: Session, bill_id: str, product_query: str, quantity: float) -> Dict[str, Any]:
    try:
        service = BillingService(db)
        bill = service.update_bill_item(bill_id, product_query, Decimal(str(quantity)))
        res = format_bill_dict(bill)
        res["success"] = True
        return res
    except AmbiguousProductError as e:
        return {"success": False, "error_code": e.code, "message": e.message, "matches": e.matches}
    except DomainError as e:
        return {"success": False, "error_code": e.code, "message": e.message}
    except Exception as e:
        return {"success": False, "error_code": "INTERNAL_ERROR", "message": str(e)}

def calculate_bill_tool(db: Session, bill_id: str) -> Dict[str, Any]:
    try:
        service = BillingService(db)
        bill = service.recalculate_bill_totals(bill_id)
        res = format_bill_dict(bill)
        res["success"] = True
        return res
    except DomainError as e:
        return {"success": False, "error_code": e.code, "message": e.message}
    except Exception as e:
        return {"success": False, "error_code": "INTERNAL_ERROR", "message": str(e)}

def finalize_bill_tool(
    db: Session,
    bill_id: str,
    payment_mode: str = "UPI",
    idempotency_key: Optional[str] = None,
    payment_reference: Optional[str] = None
) -> Dict[str, Any]:
    try:
        service = BillingService(db)
        bill = service.finalize_bill(
            bill_id=bill_id,
            payment_mode=payment_mode,
            idempotency_key=idempotency_key,
            payment_reference=payment_reference
        )
        res = format_bill_dict(bill)
        res["success"] = True
        return res
    except DomainError as e:
        res = {"success": False, "error_code": e.code, "message": e.message}
        if hasattr(e, 'available_quantity'):
            res["available_quantity"] = e.available_quantity
        return res
    except Exception as e:
        return {"success": False, "error_code": "INTERNAL_ERROR", "message": str(e)}
