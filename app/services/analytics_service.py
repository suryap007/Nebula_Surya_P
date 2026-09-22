import datetime
from decimal import Decimal
from typing import Optional, Dict, Any, List
from sqlalchemy.orm import Session
from sqlalchemy import func, desc

from app.db.models import Bill, BillItem, Product
from app.services.inventory_service import InventoryService

class AnalyticsService:
    def __init__(self, db: Session):
        self.db = db
        self.inventory_service = InventoryService(db)

    def get_daily_sales(self, target_date: Optional[datetime.date] = None) -> Dict[str, Any]:
        if not target_date:
            target_date = datetime.datetime.utcnow().date()

        start_dt = datetime.datetime.combine(target_date, datetime.time.min)
        end_dt = datetime.datetime.combine(target_date, datetime.time.max)

        finalized_bills = self.db.query(Bill).filter(
            Bill.status == "FINALIZED",
            Bill.finalized_at >= start_dt,
            Bill.finalized_at <= end_dt
        ).all()

        total_sales = Decimal("0.00")
        taxable_amount = Decimal("0.00")
        cgst_total = Decimal("0.00")
        sgst_total = Decimal("0.00")
        total_tax = Decimal("0.00")

        payment_breakdown = {"CASH": 0.0, "UPI": 0.0, "CARD": 0.0, "CREDIT": 0.0}

        for bill in finalized_bills:
            gt = float(bill.grand_total)
            total_sales += Decimal(str(bill.grand_total))
            taxable_amount += Decimal(str(bill.taxable_amount))
            cgst_total += Decimal(str(bill.cgst))
            sgst_total += Decimal(str(bill.sgst))
            total_tax += Decimal(str(bill.total_tax))

            mode = bill.payment_mode.upper()
            if mode in payment_breakdown:
                payment_breakdown[mode] += gt

        top_products = self.get_top_products(start_dt=start_dt, end_dt=end_dt, limit=5)

        return {
            "date": target_date.isoformat(),
            "total_bills": len(finalized_bills),
            "total_sales": float(total_sales),
            "taxable_amount": float(taxable_amount),
            "cgst": float(cgst_total),
            "sgst": float(sgst_total),
            "total_tax": float(total_tax),
            "cash_sales": payment_breakdown["CASH"],
            "upi_sales": payment_breakdown["UPI"],
            "card_sales": payment_breakdown["CARD"],
            "credit_sales": payment_breakdown["CREDIT"],
            "top_products": top_products
        }

    def get_weekly_sales(
        self,
        start_date: Optional[datetime.date] = None,
        end_date: Optional[datetime.date] = None
    ) -> Dict[str, Any]:
        if not start_date and not end_date:
            end_dt = datetime.datetime.utcnow()
            start_dt = end_dt - datetime.timedelta(days=7)
        elif start_date and not end_date:
            start_dt = datetime.datetime.combine(start_date, datetime.time.min)
            end_dt = start_dt + datetime.timedelta(days=7)
        elif not start_date and end_date:
            end_dt = datetime.datetime.combine(end_date, datetime.time.max)
            start_dt = end_dt - datetime.timedelta(days=7)
        else:
            start_dt = datetime.datetime.combine(start_date, datetime.time.min)
            end_dt = datetime.datetime.combine(end_date, datetime.time.max)

        finalized_bills = self.db.query(Bill).filter(
            Bill.status == "FINALIZED",
            Bill.finalized_at >= start_dt,
            Bill.finalized_at <= end_dt
        ).all()

        daily_totals: Dict[str, float] = {}
        curr = start_dt.date()
        while curr <= end_dt.date():
            daily_totals[curr.isoformat()] = 0.0
            curr += datetime.timedelta(days=1)

        total_sales = 0.0
        total_bills = len(finalized_bills)

        for bill in finalized_bills:
            if bill.finalized_at:
                d_str = bill.finalized_at.date().isoformat()
                gt = float(bill.grand_total)
                if d_str in daily_totals:
                    daily_totals[d_str] += gt
                total_sales += gt

        top_products = self.get_top_products(start_dt=start_dt, end_dt=end_dt, limit=5)
        payment_breakdown = self.get_payment_breakdown(start_dt=start_dt, end_dt=end_dt)
        tax_summary = self.get_tax_summary(start_dt=start_dt, end_dt=end_dt)
        stock_health = self.get_stock_health()

        return {
            "period": f"{start_dt.date().isoformat()} to {end_dt.date().isoformat()}",
            "total_sales": total_sales,
            "total_bills": total_bills,
            "daily_sales": daily_totals,
            "top_products": top_products,
            "payment_breakdown": payment_breakdown,
            "tax_summary": tax_summary,
            "stock_health": stock_health
        }

    def get_top_products(
        self,
        start_dt: Optional[datetime.datetime] = None,
        end_dt: Optional[datetime.datetime] = None,
        limit: int = 5
    ) -> List[Dict[str, Any]]:
        query = self.db.query(
            Product.name,
            func.sum(BillItem.quantity).label("total_qty"),
            func.sum(BillItem.total).label("total_revenue")
        ).join(BillItem, BillItem.product_id == Product.id)\
         .join(Bill, Bill.id == BillItem.bill_id)\
         .filter(Bill.status == "FINALIZED")

        if start_dt:
            query = query.filter(Bill.finalized_at >= start_dt)
        if end_dt:
            query = query.filter(Bill.finalized_at <= end_dt)

        results = query.group_by(Product.name)\
                       .order_by(desc("total_revenue"))\
                       .limit(limit)\
                       .all()

        return [
            {
                "product_name": r.name,
                "quantity_sold": float(r.total_qty or 0),
                "revenue": float(r.total_revenue or 0)
            }
            for r in results
        ]

    def get_payment_breakdown(
        self,
        start_dt: Optional[datetime.datetime] = None,
        end_dt: Optional[datetime.datetime] = None
    ) -> Dict[str, float]:
        query = self.db.query(
            Bill.payment_mode,
            func.sum(Bill.grand_total).label("total")
        ).filter(Bill.status == "FINALIZED")

        if start_dt:
            query = query.filter(Bill.finalized_at >= start_dt)
        if end_dt:
            query = query.filter(Bill.finalized_at <= end_dt)

        results = query.group_by(Bill.payment_mode).all()
        breakdown = {"CASH": 0.0, "UPI": 0.0, "CARD": 0.0, "CREDIT": 0.0}
        for r in results:
            mode = r.payment_mode.upper()
            breakdown[mode] = float(r.total or 0.0)
        return breakdown

    def get_tax_summary(
        self,
        start_dt: Optional[datetime.datetime] = None,
        end_dt: Optional[datetime.datetime] = None
    ) -> Dict[str, float]:
        query = self.db.query(
            func.sum(Bill.taxable_amount).label("taxable"),
            func.sum(Bill.cgst).label("cgst"),
            func.sum(Bill.sgst).label("sgst"),
            func.sum(Bill.total_tax).label("total_tax")
        ).filter(Bill.status == "FINALIZED")

        if start_dt:
            query = query.filter(Bill.finalized_at >= start_dt)
        if end_dt:
            query = query.filter(Bill.finalized_at <= end_dt)

        row = query.first()
        return {
            "taxable_amount": float(row.taxable or 0.0) if row else 0.0,
            "cgst": float(row.cgst or 0.0) if row else 0.0,
            "sgst": float(row.sgst or 0.0) if row else 0.0,
            "total_tax": float(row.total_tax or 0.0) if row else 0.0
        }

    def get_stock_health(self) -> Dict[str, Any]:
        total_products = self.db.query(Product).filter(Product.active == True).count()
        low_stock = self.inventory_service.get_low_stock()
        out_of_stock = self.db.query(Product).filter(
            Product.active == True,
            Product.quantity == 0
        ).count()

        return {
            "total_active_products": total_products,
            "low_stock_count": len(low_stock),
            "out_of_stock_count": out_of_stock,
            "low_stock_items": low_stock
        }
