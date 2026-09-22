import datetime
import uuid
from decimal import Decimal
from typing import Optional, Dict, Any, List
from sqlalchemy.orm import Session
from sqlalchemy import func

from app.db.models import Bill, BillItem, Product, StockTransaction, Customer, KhataTransaction
from app.domain.exceptions import (
    BillNotFoundError, BillAlreadyFinalizedError, InsufficientStockError,
    InvalidQuantityError, InvalidPaymentError, DuplicateRequestError, ProductNotFoundError
)
from app.services.inventory_service import InventoryService
from app.services.gst_service import GSTService

class BillingService:
    def __init__(self, db: Session):
        self.db = db
        self.inventory_service = InventoryService(db)

    def generate_bill_number(self) -> str:
        today_str = datetime.datetime.utcnow().strftime("%Y%m%d")
        count = self.db.query(Bill).filter(Bill.bill_number.like(f"INV-{today_str}-%")).count() + 1
        return f"INV-{today_str}-{count:04d}"

    def create_draft_bill(self, customer_id: Optional[str] = None, payment_mode: str = "UPI") -> Bill:
        bill_num = self.generate_bill_number()
        bill = Bill(
            bill_number=bill_num,
            customer_id=customer_id,
            status="DRAFT",
            payment_mode=payment_mode.upper(),
            subtotal=Decimal("0.00"),
            taxable_amount=Decimal("0.00"),
            cgst=Decimal("0.00"),
            sgst=Decimal("0.00"),
            total_tax=Decimal("0.00"),
            grand_total=Decimal("0.00")
        )
        self.db.add(bill)
        self.db.commit()
        self.db.refresh(bill)
        return bill

    def get_bill(self, bill_id: str) -> Bill:
        bill = self.db.query(Bill).filter(Bill.id == bill_id).first()
        if not bill:
            raise BillNotFoundError(f"Bill with ID '{bill_id}' not found.")
        return bill

    def get_or_create_active_draft_bill(self, active_bill_id: Optional[str] = None) -> Bill:
        if active_bill_id:
            bill = self.db.query(Bill).filter(Bill.id == active_bill_id, Bill.status == "DRAFT").first()
            if bill:
                return bill
        return self.create_draft_bill()

    def add_bill_item(
        self,
        bill_id: str,
        product_query: str,
        quantity: Decimal
    ) -> Bill:
        bill = self.get_bill(bill_id)
        if bill.status != "DRAFT":
            raise BillAlreadyFinalizedError("Cannot modify a finalized bill.")

        qty = Decimal(str(quantity))
        if qty <= 0:
            raise InvalidQuantityError("Item quantity must be greater than zero.")

        product = self.inventory_service.resolve_product(product_query)

        # Check existing item in bill
        existing_item = self.db.query(BillItem).filter(
            BillItem.bill_id == bill.id,
            BillItem.product_id == product.id
        ).first()

        if existing_item:
            existing_item.quantity = Decimal(str(existing_item.quantity)) + qty
            # Recalculate GST
            calc = GSTService.calculate_line_item(existing_item.quantity, product.sell_price, product.gst_rate)
            existing_item.taxable_amount = calc["taxable_amount"]
            existing_item.cgst = calc["cgst"]
            existing_item.sgst = calc["sgst"]
            existing_item.total = calc["total"]
        else:
            calc = GSTService.calculate_line_item(qty, product.sell_price, product.gst_rate)
            new_item = BillItem(
                bill_id=bill.id,
                product_id=product.id,
                quantity=qty,
                unit_price=product.sell_price,
                taxable_amount=calc["taxable_amount"],
                gst_rate=product.gst_rate,
                cgst=calc["cgst"],
                sgst=calc["sgst"],
                total=calc["total"]
            )
            self.db.add(new_item)

        self.db.commit()
        self.recalculate_bill_totals(bill.id)
        return self.get_bill(bill.id)

    def update_bill_item(
        self,
        bill_id: str,
        product_query: str,
        quantity: Decimal
    ) -> Bill:
        bill = self.get_bill(bill_id)
        if bill.status != "DRAFT":
            raise BillAlreadyFinalizedError("Cannot modify a finalized bill.")

        qty = Decimal(str(quantity))
        if qty <= 0:
            return self.remove_bill_item(bill_id, product_query)

        product = self.inventory_service.resolve_product(product_query)

        item = self.db.query(BillItem).filter(
            BillItem.bill_id == bill.id,
            BillItem.product_id == product.id
        ).first()

        if not item:
            return self.add_bill_item(bill_id, product_query, quantity)

        item.quantity = qty
        calc = GSTService.calculate_line_item(qty, product.sell_price, product.gst_rate)
        item.taxable_amount = calc["taxable_amount"]
        item.cgst = calc["cgst"]
        item.sgst = calc["sgst"]
        item.total = calc["total"]

        self.db.commit()
        self.recalculate_bill_totals(bill.id)
        return self.get_bill(bill.id)

    def remove_bill_item(self, bill_id: str, product_query: str) -> Bill:
        bill = self.get_bill(bill_id)
        if bill.status != "DRAFT":
            raise BillAlreadyFinalizedError("Cannot modify a finalized bill.")

        product = self.inventory_service.resolve_product(product_query)

        item = self.db.query(BillItem).filter(
            BillItem.bill_id == bill.id,
            BillItem.product_id == product.id
        ).first()

        if item:
            self.db.delete(item)
            self.db.commit()
            self.recalculate_bill_totals(bill.id)

        return self.get_bill(bill.id)

    def recalculate_bill_totals(self, bill_id: str) -> Bill:
        bill = self.get_bill(bill_id)
        line_items_data = []
        for item in bill.items:
            line_items_data.append({
                "quantity": Decimal(str(item.quantity)),
                "unit_price": Decimal(str(item.unit_price)),
                "taxable_amount": Decimal(str(item.taxable_amount)),
                "gst_rate": Decimal(str(item.gst_rate)),
                "cgst": Decimal(str(item.cgst)),
                "sgst": Decimal(str(item.sgst)),
                "total_tax": Decimal(str(item.cgst)) + Decimal(str(item.sgst)),
                "total": Decimal(str(item.total))
            })

        totals = GSTService.calculate_bill_totals(line_items_data)
        bill.subtotal = totals["subtotal"]
        bill.taxable_amount = totals["taxable_amount"]
        bill.cgst = totals["cgst"]
        bill.sgst = totals["sgst"]
        bill.total_tax = totals["total_tax"]
        bill.grand_total = totals["grand_total"]

        self.db.commit()
        self.db.refresh(bill)
        return bill

    def finalize_bill(
        self,
        bill_id: str,
        payment_mode: str = "UPI",
        idempotency_key: Optional[str] = None,
        payment_reference: Optional[str] = None
    ) -> Bill:
        """
        Finalizes a draft bill atomically within a database transaction.
        Checks idempotency key, locks product rows, enforces oversell protection,
        deducts stock, records stock transactions, and commits.
        """
        # Idempotency Check: if idempotency_key is given and already processed
        if idempotency_key:
            existing_finalized = self.db.query(Bill).filter(
                Bill.idempotency_key == idempotency_key,
                Bill.status == "FINALIZED"
            ).first()
            if existing_finalized:
                return existing_finalized

        bill = self.get_bill(bill_id)
        if bill.status == "FINALIZED":
            return bill

        if not bill.items:
            raise InvalidQuantityError("Cannot finalize an empty bill.")

        valid_payment_modes = ["CASH", "UPI", "CARD", "CREDIT"]
        pm_upper = payment_mode.upper()
        if pm_upper not in valid_payment_modes:
            raise InvalidPaymentError(f"Invalid payment mode '{payment_mode}'. Must be one of {valid_payment_modes}")

        # Begin Atomic Transaction & Verification
        try:
            # Re-verify and lock products
            for item in bill.items:
                # Use with_for_update for row locking (where supported, SQLite degrades gracefully)
                product_query = self.db.query(Product).filter(Product.id == item.product_id)
                if hasattr(product_query, 'with_for_update'):
                    product = product_query.with_for_update().first()
                else:
                    product = product_query.first()

                if not product:
                    raise ProductNotFoundError(f"Product ID '{item.product_id}' no longer exists.")

                req_qty = Decimal(str(item.quantity))
                avail_qty = Decimal(str(product.quantity))

                # Oversell Protection Check inside DB transaction!
                if avail_qty < req_qty:
                    raise InsufficientStockError(
                        f"Only {avail_qty:g} units of {product.name} are available.",
                        available_quantity=float(avail_qty)
                    )

                # Deduct stock atomically
                product.quantity = avail_qty - req_qty

                # Record stock transaction
                stock_tx = StockTransaction(
                    product_id=product.id,
                    transaction_type="OUT",
                    quantity=req_qty,
                    unit_cost=product.cost_price,
                    reference_id=bill.bill_number
                )
                self.db.add(stock_tx)

            # Update bill status & payment details
            bill.status = "FINALIZED"
            bill.payment_mode = pm_upper
            bill.payment_reference = payment_reference
            bill.idempotency_key = idempotency_key
            bill.finalized_at = datetime.datetime.utcnow()

            # Handle Credit Payment mode if Customer linked
            if pm_upper == "CREDIT":
                if not bill.customer_id:
                    raise InvalidPaymentError("Credit payment requires a customer to be associated with the bill.")
                khata_tx = KhataTransaction(
                    customer_id=bill.customer_id,
                    transaction_type="CREDIT",
                    amount=bill.grand_total,
                    bill_id=bill.id,
                    reference=f"Bill #{bill.bill_number}"
                )
                self.db.add(khata_tx)

            self.db.commit()
            self.db.refresh(bill)
            return bill

        except Exception:
            self.db.rollback()
            raise
