import os
import datetime
from typing import Optional
from sqlalchemy.orm import Session

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

from pptx import Presentation
from pptx.util import Inches, Pt
from pptx.dml.color import RGBColor
from pptx.enum.text import PP_ALIGN

from app.config.settings import settings
from app.services.analytics_service import AnalyticsService
from app.domain.exceptions import DocumentGenerationError

class PresentationService:
    def __init__(self, db: Session):
        self.db = db
        self.analytics_service = AnalyticsService(db)

    def generate_sales_analysis_pptx(
        self,
        start_date: Optional[datetime.date] = None,
        end_date: Optional[datetime.date] = None,
        output_dir: str = "artifacts/decks"
    ) -> str:
        os.makedirs(output_dir, exist_ok=True)
        pptx_filename = f"Sales_Analysis_{datetime.datetime.utcnow().strftime('%Y%m%d_%H%M%S')}.pptx"
        file_path = os.path.join(output_dir, pptx_filename)

        weekly_data = self.analytics_service.get_weekly_sales(start_date=start_date)

        prs = Presentation()
        prs.slide_width = Inches(10)
        prs.slide_height = Inches(5.625)  # 16:9 Aspect Ratio

        # Colors
        PRIMARY = RGBColor(15, 23, 42)    # Slate 900
        SECONDARY = RGBColor(14, 116, 144) # Cyan 700
        ACCENT = RGBColor(16, 185, 129)   # Emerald 500

        # Helper function to add standard slide headers
        def add_header(slide, title_text, subtitle_text=""):
            txBox = slide.shapes.add_textbox(Inches(0.8), Inches(0.4), Inches(8.4), Inches(0.8))
            tf = txBox.text_frame
            tf.word_wrap = True
            p = tf.paragraphs[0]
            p.text = title_text
            p.font.size = Pt(24)
            p.font.bold = True
            p.font.color.rgb = PRIMARY

            if subtitle_text:
                p2 = tf.add_paragraph()
                p2.text = subtitle_text
                p2.font.size = Pt(12)
                p2.font.color.rgb = RGBColor(100, 116, 139)

        # -------------------------------------------------------------
        # Slide 1: Title Slide
        # -------------------------------------------------------------
        blank_layout = prs.slide_layouts[6]
        slide1 = prs.slides.add_slide(blank_layout)
        txBox = slide1.shapes.add_textbox(Inches(1.0), Inches(1.5), Inches(8.0), Inches(2.5))
        tf = txBox.text_frame
        p = tf.paragraphs[0]
        p.text = f"{settings.SHOP_NAME}"
        p.font.size = Pt(36)
        p.font.bold = True
        p.font.color.rgb = PRIMARY

        p2 = tf.add_paragraph()
        p2.text = f"Sales & Operations Analysis Report"
        p2.font.size = Pt(22)
        p2.font.color.rgb = SECONDARY

        p3 = tf.add_paragraph()
        p3.text = f"Period: {weekly_data['period']} | Generated: {datetime.datetime.utcnow().strftime('%d %b %Y')}"
        p3.font.size = Pt(12)
        p3.font.color.rgb = RGBColor(100, 116, 139)

        # -------------------------------------------------------------
        # Slide 2: Executive Summary
        # -------------------------------------------------------------
        slide2 = prs.slides.add_slide(blank_layout)
        add_header(slide2, "Executive Sales Summary", f"High-level metrics for {weekly_data['period']}")

        metrics = [
            ("Total Revenue", f"₹{weekly_data['total_sales']:,.2f}"),
            ("Total Bills", f"{weekly_data['total_bills']}"),
            ("GST Collected", f"₹{weekly_data['tax_summary']['total_tax']:,.2f}"),
            ("UPI Volume", f"₹{weekly_data['payment_breakdown']['UPI']:,.2f}")
        ]

        for idx, (label, val) in enumerate(metrics):
            col = idx % 2
            row = idx // 2
            left = Inches(1.0 + col * 4.2)
            top = Inches(1.5 + row * 1.8)

            shape = slide2.shapes.add_shape(
                1, left, top, Inches(3.8), Inches(1.4)  # MSO_SHAPE.RECTANGLE
            )
            shape.fill.solid()
            shape.fill.fore_color.rgb = RGBColor(241, 245, 249)
            shape.line.color.rgb = RGBColor(203, 213, 225)

            tf = shape.text_frame
            tf.word_wrap = True
            p = tf.paragraphs[0]
            p.text = label.upper()
            p.font.size = Pt(11)
            p.font.bold = True
            p.font.color.rgb = RGBColor(100, 116, 139)

            p_val = tf.add_paragraph()
            p_val.text = val
            p_val.font.size = Pt(26)
            p_val.font.bold = True
            p_val.font.color.rgb = PRIMARY

        # -------------------------------------------------------------
        # Slide 3: Daily Sales Trend Chart
        # -------------------------------------------------------------
        slide3 = prs.slides.add_slide(blank_layout)
        add_header(slide3, "Daily Sales Performance", "Daily revenue progression over the selected period")

        daily_dict = weekly_data["daily_sales"]
        dates = list(daily_dict.keys())
        sales = list(daily_dict.values())

        plt.figure(figsize=(7, 3.2), dpi=200)
        plt.plot(dates, sales, marker='o', color='#0E7490', linewidth=2.5, markersize=6)
        plt.title("Daily Revenue (₹)", fontsize=11, fontweight='bold', pad=10)
        plt.xticks(rotation=25, fontsize=8)
        plt.yticks(fontsize=8)
        plt.grid(True, linestyle='--', alpha=0.5)
        plt.tight_layout()

        chart_img_path = os.path.join(output_dir, "daily_trend.png")
        plt.savefig(chart_img_path)
        plt.close()

        slide3.shapes.add_picture(chart_img_path, Inches(1.5), Inches(1.5), Inches(7.0), Inches(3.5))

        # -------------------------------------------------------------
        # Slide 4: Top Selling Products
        # -------------------------------------------------------------
        slide4 = prs.slides.add_slide(blank_layout)
        add_header(slide4, "Top-Selling Products", "Products generating highest revenue")

        top_prods = weekly_data["top_products"]
        if top_prods:
            prod_names = [p["product_name"] for p in top_prods]
            prod_revs = [p["revenue"] for p in top_prods]

            plt.figure(figsize=(7, 3.2), dpi=200)
            bars = plt.barh(prod_names[::-1], prod_revs[::-1], color='#10B981')
            plt.title("Top Products by Revenue (₹)", fontsize=11, fontweight='bold', pad=10)
            plt.xlabel("Revenue (₹)", fontsize=9)
            plt.xticks(fontsize=8)
            plt.yticks(fontsize=8)
            plt.grid(axis='x', linestyle='--', alpha=0.5)
            plt.tight_layout()

            top_chart_path = os.path.join(output_dir, "top_products.png")
            plt.savefig(top_chart_path)
            plt.close()

            slide4.shapes.add_picture(top_chart_path, Inches(1.5), Inches(1.5), Inches(7.0), Inches(3.5))
        else:
            txBox = slide4.shapes.add_textbox(Inches(2.0), Inches(2.5), Inches(6.0), Inches(1.0))
            tf = txBox.text_frame
            p = tf.paragraphs[0]
            p.text = "No product sales recorded in this period."
            p.font.size = Pt(16)

        # -------------------------------------------------------------
        # Slide 5: Payment Mode Breakdown
        # -------------------------------------------------------------
        slide5 = prs.slides.add_slide(blank_layout)
        add_header(slide5, "Payment Method Share", "Distribution of revenue across Cash, UPI, Card, and Credit")

        pm_dict = weekly_data["payment_breakdown"]
        labels = [k for k, v in pm_dict.items() if v > 0]
        values = [v for k, v in pm_dict.items() if v > 0]

        if values:
            plt.figure(figsize=(6, 3.2), dpi=200)
            colors_list = ['#10B981', '#0E7490', '#F59E0B', '#EF4444']
            plt.pie(values, labels=labels, autopct='%1.1f%%', colors=colors_list[:len(labels)], startangle=140)
            plt.title("Payment Channels", fontsize=11, fontweight='bold', pad=10)
            plt.tight_layout()

            pie_chart_path = os.path.join(output_dir, "payment_pie.png")
            plt.savefig(pie_chart_path)
            plt.close()

            slide5.shapes.add_picture(pie_chart_path, Inches(2.0), Inches(1.5), Inches(6.0), Inches(3.5))
        else:
            txBox = slide5.shapes.add_textbox(Inches(2.0), Inches(2.5), Inches(6.0), Inches(1.0))
            tf = txBox.text_frame
            p = tf.paragraphs[0]
            p.text = "No payments recorded yet."
            p.font.size = Pt(16)

        # -------------------------------------------------------------
        # Slide 6: GST Collected Summary
        # -------------------------------------------------------------
        slide6 = prs.slides.add_slide(blank_layout)
        add_header(slide6, "Tax Collection Summary (GST)", "Breakdown of Taxable Value, CGST, SGST, and Total Tax")

        tax_summary = weekly_data["tax_summary"]
        tx_box = slide6.shapes.add_textbox(Inches(1.5), Inches(1.6), Inches(7.0), Inches(3.2))
        tf = tx_box.text_frame

        tax_data = [
            ("Taxable Sales Subtotal", f"₹{tax_summary['taxable_amount']:,.2f}"),
            ("Central GST (CGST)", f"₹{tax_summary['cgst']:,.2f}"),
            ("State GST (SGST)", f"₹{tax_summary['sgst']:,.2f}"),
            ("Total Tax Collected", f"₹{tax_summary['total_tax']:,.2f}")
        ]

        for label, val in tax_data:
            p = tf.add_paragraph()
            p.text = f"{label}:  {val}"
            p.font.size = Pt(16)
            p.font.bold = True
            p.font.color.rgb = PRIMARY
            p.space_after = Pt(14)

        # -------------------------------------------------------------
        # Slide 7: Stock Health & Low Stock Alerts
        # -------------------------------------------------------------
        slide7 = prs.slides.add_slide(blank_layout)
        add_header(slide7, "Inventory & Stock Health", "Overview of current stock levels and reorder requirements")

        stock_health = weekly_data["stock_health"]
        tx_box = slide7.shapes.add_textbox(Inches(1.0), Inches(1.5), Inches(8.0), Inches(3.5))
        tf = tx_box.text_frame

        p1 = tf.paragraphs[0]
        p1.text = f"Total Active Catalog Items: {stock_health['total_active_products']}"
        p1.font.size = Pt(15)
        p1.font.bold = True

        p2 = tf.add_paragraph()
        p2.text = f"Low-Stock Alerts: {stock_health['low_stock_count']} items below reorder threshold"
        p2.font.size = Pt(14)
        p2.font.color.rgb = RGBColor(225, 29, 72) if stock_health['low_stock_count'] > 0 else ACCENT

        if stock_health["low_stock_items"]:
            p_list_hdr = tf.add_paragraph()
            p_list_hdr.text = "Items requiring restock:"
            p_list_hdr.font.size = Pt(13)
            p_list_hdr.font.bold = True
            p_list_hdr.space_before = Pt(10)

            for item in stock_health["low_stock_items"][:5]:
                p_item = tf.add_paragraph()
                p_item.text = f"• {item['name']}: {item['quantity']:g} {item['unit']} remaining (Reorder Level: {item['reorder_level']:g})"
                p_item.font.size = Pt(12)
                p_item.font.color.rgb = RGBColor(71, 85, 105)

        # -------------------------------------------------------------
        # Slide 8: Key Observations & Recommendations
        # -------------------------------------------------------------
        slide8 = prs.slides.add_slide(blank_layout)
        add_header(slide8, "Key Observations & Action Items", "Strategic operational recommendations for store owner")

        tx_box = slide8.shapes.add_textbox(Inches(1.0), Inches(1.5), Inches(8.0), Inches(3.5))
        tf = tx_box.text_frame

        obs = [
            f"1. Revenue Performance: Achieved ₹{weekly_data['total_sales']:,.2f} across {weekly_data['total_bills']} transactions.",
            f"2. Payment Preference: Digital payments (UPI/Card) comprise a key portion of revenue.",
            f"3. Inventory Focus: Restock {stock_health['low_stock_count']} low-stock items promptly to prevent lost sales.",
            "4. Operational Action: Maintain continuous khata settlement tracking for active credit customers."
        ]

        for o in obs:
            p = tf.add_paragraph()
            p.text = o
            p.font.size = Pt(14)
            p.font.color.rgb = PRIMARY
            p.space_after = Pt(12)

        try:
            prs.save(file_path)
            return file_path
        except Exception as e:
            raise DocumentGenerationError(f"Failed to generate PPTX sales deck: {str(e)}")
