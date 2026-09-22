from decimal import Decimal, ROUND_HALF_UP
from typing import Dict, Any, List

TWO_PLACES = Decimal('0.01')

def round_money(amount: Decimal) -> Decimal:
    return amount.quantize(TWO_PLACES, rounding=ROUND_HALF_UP)

class GSTService:
    @staticmethod
    def calculate_line_item(
        quantity: Decimal,
        unit_price: Decimal,
        gst_rate: Decimal
    ) -> Dict[str, Decimal]:
        """
        Calculates line item taxable amount, CGST, SGST, total tax, and total.
        Uses precise Decimal arithmetic with ROUND_HALF_UP.
        """
        qty = Decimal(str(quantity))
        price = Decimal(str(unit_price))
        rate = Decimal(str(gst_rate))

        # Taxable amount for line item
        taxable_amount = round_money(qty * price)

        # Intra-state GST split: CGST = SGST = (gst_rate / 2)%
        half_rate = rate / Decimal('2')
        cgst = round_money(taxable_amount * half_rate / Decimal('100'))
        sgst = round_money(taxable_amount * half_rate / Decimal('100'))
        total_tax = cgst + sgst
        total = taxable_amount + total_tax

        return {
            "quantity": qty,
            "unit_price": price,
            "taxable_amount": taxable_amount,
            "gst_rate": rate,
            "cgst": cgst,
            "sgst": sgst,
            "total_tax": total_tax,
            "total": total
        }

    @staticmethod
    def calculate_bill_totals(line_items: List[Dict[str, Decimal]]) -> Dict[str, Decimal]:
        """
        Summarizes line items to compute bill subtotal, taxable_amount, CGST total, SGST total, total tax, and grand total.
        """
        subtotal = Decimal('0.00')
        taxable_amount = Decimal('0.00')
        cgst_total = Decimal('0.00')
        sgst_total = Decimal('0.00')
        total_tax = Decimal('0.00')
        grand_total = Decimal('0.00')

        for item in line_items:
            subtotal += item["quantity"] * item["unit_price"]
            taxable_amount += item["taxable_amount"]
            cgst_total += item["cgst"]
            sgst_total += item["sgst"]
            total_tax += item["total_tax"]
            grand_total += item["total"]

        return {
            "subtotal": round_money(subtotal),
            "taxable_amount": round_money(taxable_amount),
            "cgst": round_money(cgst_total),
            "sgst": round_money(sgst_total),
            "total_tax": round_money(total_tax),
            "grand_total": round_money(grand_total)
        }
