import os
import datetime
from decimal import Decimal
from typing import Optional
from sqlalchemy.orm import Session

from reportlab.lib.pagesizes import letter
from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, HRFlowable

from app.config.settings import settings
from app.db.models import Bill
from app.domain.exceptions import BillNotFoundError, DocumentGenerationError

class InvoiceService:
    def __init__(self, db: Session):
        self.db = db

    def generate_invoice_pdf(self, bill_id: str, output_dir: str = "artifacts/invoices") -> str:
        bill = self.db.query(Bill).filter(Bill.id == bill_id).first()
        if not bill:
            raise BillNotFoundError(f"Bill with ID '{bill_id}' not found.")

        os.makedirs(output_dir, exist_ok=True)
        pdf_filename = f"Invoice_{bill.bill_number.replace('/', '_')}.pdf"
        file_path = os.path.join(output_dir, pdf_filename)

        doc = SimpleDocTemplate(
            file_path,
            pagesize=letter,
            rightMargin=36,
            leftMargin=36,
            topMargin=36,
            bottomMargin=36
        )

        styles = getSampleStyleSheet()
        title_style = ParagraphStyle(
            'InvoiceTitle',
            parent=styles['Heading1'],
            fontSize=20,
            leading=24,
            textColor=colors.HexColor('#1E293B'),
            bold=True
        )
        subtitle_style = ParagraphStyle(
            'InvoiceSubtitle',
            parent=styles['Normal'],
            fontSize=10,
            leading=14,
            textColor=colors.HexColor('#64748B')
        )
        bold_style = ParagraphStyle(
            'BoldText',
            parent=styles['Normal'],
            fontSize=10,
            leading=14,
            bold=True,
            textColor=colors.HexColor('#0F172A')
        )
        normal_style = ParagraphStyle(
            'NormalText',
            parent=styles['Normal'],
            fontSize=9,
            leading=13,
            textColor=colors.HexColor('#334155')
        )

        story = []

        # Header - Shop Details & Tax Invoice Title
        header_data = [
            [
                Paragraph(f"<b>{settings.SHOP_NAME}</b><br/>{settings.SHOP_ADDRESS}<br/>GSTIN: {settings.SHOP_GSTIN}", normal_style),
                Paragraph(f"<b>TAX INVOICE</b><br/>Bill No: {bill.bill_number}<br/>Date: {bill.created_at.strftime('%Y-%m-%d %H:%M')}<br/>Payment: {bill.payment_mode}", title_style)
            ]
        ]
        header_table = Table(header_data, colWidths=[300, 240])
        header_table.setStyle(TableStyle([
            ('VALIGN', (0, 0), (-1, -1), 'TOP'),
            ('ALIGN', (1, 0), (1, 0), 'RIGHT'),
        ]))
        story.append(header_table)
        story.append(Spacer(1, 12))
        story.append(HRFlowable(width="100%", thickness=1, color=colors.HexColor('#CBD5E1'), spaceAfter=12))

        # Customer Info if present
        if bill.customer:
            cust_info = f"<b>Billed To:</b> {bill.customer.name}"
            if bill.customer.phone:
                cust_info += f" ({bill.customer.phone})"
            story.append(Paragraph(cust_info, normal_style))
            story.append(Spacer(1, 8))

        # Table Headers
        table_data = [
            [
                Paragraph("<b>#</b>", bold_style),
                Paragraph("<b>Item Name</b>", bold_style),
                Paragraph("<b>Qty</b>", bold_style),
                Paragraph("<b>Rate (₹)</b>", bold_style),
                Paragraph("<b>Taxable (₹)</b>", bold_style),
                Paragraph("<b>GST %</b>", bold_style),
                Paragraph("<b>CGST (₹)</b>", bold_style),
                Paragraph("<b>SGST (₹)</b>", bold_style),
                Paragraph("<b>Total (₹)</b>", bold_style),
            ]
        ]

        # Populate Line Items
        for idx, item in enumerate(bill.items, start=1):
            table_data.append([
                Paragraph(str(idx), normal_style),
                Paragraph(item.product.name, normal_style),
                Paragraph(f"{float(item.quantity):g} {item.product.unit}", normal_style),
                Paragraph(f"{float(item.unit_price):.2f}", normal_style),
                Paragraph(f"{float(item.taxable_amount):.2f}", normal_style),
                Paragraph(f"{float(item.gst_rate):g}%", normal_style),
                Paragraph(f"{float(item.cgst):.2f}", normal_style),
                Paragraph(f"{float(item.sgst):.2f}", normal_style),
                Paragraph(f"{float(item.total):.2f}", normal_style),
            ])

        # Column widths totaling 540 pt
        col_widths = [25, 155, 55, 55, 60, 45, 45, 45, 55]
        item_table = Table(table_data, colWidths=col_widths)
        item_table.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#F1F5F9')),
            ('TEXTCOLOR', (0, 0), (-1, 0), colors.HexColor('#0F172A')),
            ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#E2E8F0')),
            ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
            ('ALIGN', (2, 0), (-1, -1), 'RIGHT'),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 4),
            ('TOPPADDING', (0, 0), (-1, -1), 4),
        ]))
        story.append(item_table)
        story.append(Spacer(1, 12))

        # Totals Summary Table
        totals_data = [
            [Paragraph("Subtotal:", normal_style), Paragraph(f"₹{float(bill.subtotal):.2f}", bold_style)],
            [Paragraph("Taxable Amount:", normal_style), Paragraph(f"₹{float(bill.taxable_amount):.2f}", bold_style)],
            [Paragraph("CGST Total:", normal_style), Paragraph(f"₹{float(bill.cgst):.2f}", bold_style)],
            [Paragraph("SGST Total:", normal_style), Paragraph(f"₹{float(bill.sgst):.2f}", bold_style)],
            [Paragraph("Total Tax:", normal_style), Paragraph(f"₹{float(bill.total_tax):.2f}", bold_style)],
            [Paragraph("<b>Grand Total:</b>", title_style), Paragraph(f"<b>₹{float(bill.grand_total):.2f}</b>", title_style)],
        ]

        totals_table = Table(totals_data, colWidths=[380, 160])
        totals_table.setStyle(TableStyle([
            ('ALIGN', (0, 0), (-1, -1), 'RIGHT'),
            ('LINEABOVE', (0, -1), (-1, -1), 1, colors.HexColor('#0F172A')),
            ('TOPPADDING', (0, 0), (-1, -1), 3),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 3),
        ]))
        story.append(totals_table)

        story.append(Spacer(1, 20))
        story.append(Paragraph("Thank you for shopping with us!", subtitle_style))

        try:
            doc.build(story)
            return file_path
        except Exception as e:
            raise DocumentGenerationError(f"Failed to generate PDF invoice: {str(e)}")
