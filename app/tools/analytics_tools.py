import datetime
from typing import Dict, Any, Optional
from sqlalchemy.orm import Session
from app.services.analytics_service import AnalyticsService

def get_daily_sales_tool(db: Session, date_str: Optional[str] = None) -> Dict[str, Any]:
    try:
        service = AnalyticsService(db)
        target_date = datetime.datetime.strptime(date_str, "%Y-%m-%d").date() if date_str else None
        res = service.get_daily_sales(target_date)
        res["success"] = True
        return res
    except Exception as e:
        return {"success": False, "error_code": "INTERNAL_ERROR", "message": str(e)}

def get_weekly_sales_tool(db: Session, start_date_str: Optional[str] = None) -> Dict[str, Any]:
    try:
        service = AnalyticsService(db)
        start_date = datetime.datetime.strptime(start_date_str, "%Y-%m-%d").date() if start_date_str else None
        res = service.get_weekly_sales(start_date)
        res["success"] = True
        return res
    except Exception as e:
        return {"success": False, "error_code": "INTERNAL_ERROR", "message": str(e)}

def get_top_products_tool(db: Session, limit: int = 5) -> Dict[str, Any]:
    try:
        service = AnalyticsService(db)
        items = service.get_top_products(limit=limit)
        return {"success": True, "top_products": items}
    except Exception as e:
        return {"success": False, "error_code": "INTERNAL_ERROR", "message": str(e)}

def get_payment_breakdown_tool(db: Session) -> Dict[str, Any]:
    try:
        service = AnalyticsService(db)
        res = service.get_payment_breakdown()
        return {"success": True, "payment_breakdown": res}
    except Exception as e:
        return {"success": False, "error_code": "INTERNAL_ERROR", "message": str(e)}

def get_tax_summary_tool(db: Session) -> Dict[str, Any]:
    try:
        service = AnalyticsService(db)
        res = service.get_tax_summary()
        return {"success": True, "tax_summary": res}
    except Exception as e:
        return {"success": False, "error_code": "INTERNAL_ERROR", "message": str(e)}

def get_stock_health_tool(db: Session) -> Dict[str, Any]:
    try:
        service = AnalyticsService(db)
        res = service.get_stock_health()
        res["success"] = True
        return res
    except Exception as e:
        return {"success": False, "error_code": "INTERNAL_ERROR", "message": str(e)}
