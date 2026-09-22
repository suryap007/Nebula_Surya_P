import datetime
from typing import Dict, Any, Optional
from sqlalchemy.orm import Session
from app.services.invoice_service import InvoiceService
from app.services.presentation_service import PresentationService
from app.domain.exceptions import DomainError

def generate_invoice_pdf_tool(db: Session, bill_id: str) -> Dict[str, Any]:
    """Generates a PDF invoice for a given bill_id."""
    try:
        service = InvoiceService(db)
        file_path = service.generate_invoice_pdf(bill_id)
        return {
            "success": True,
            "file_path": file_path,
            "filename": file_path.split("/")[-1].split("\\")[-1],
            "message": f"PDF Invoice generated successfully at {file_path}"
        }
    except DomainError as e:
        return {"success": False, "error_code": e.code, "message": e.message}
    except Exception as e:
        return {"success": False, "error_code": "INTERNAL_ERROR", "message": str(e)}

def generate_sales_analysis_pptx_tool(
    db: Session,
    start_date_str: Optional[str] = None,
    end_date_str: Optional[str] = None
) -> Dict[str, Any]:
    """Generates a PowerPoint sales analysis presentation."""
    try:
        service = PresentationService(db)
        s_date = datetime.datetime.strptime(start_date_str, "%Y-%m-%d").date() if start_date_str else None
        e_date = datetime.datetime.strptime(end_date_str, "%Y-%m-%d").date() if end_date_str else None

        file_path = service.generate_sales_analysis_pptx(start_date=s_date, end_date=e_date)
        return {
            "success": True,
            "file_path": file_path,
            "filename": file_path.split("/")[-1].split("\\")[-1],
            "message": f"Sales Analysis PowerPoint deck generated successfully at {file_path}"
        }
    except DomainError as e:
        return {"success": False, "error_code": e.code, "message": e.message}
    except Exception as e:
        return {"success": False, "error_code": "INTERNAL_ERROR", "message": str(e)}
