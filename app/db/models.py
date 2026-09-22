import datetime
import uuid
from sqlalchemy import (
    Column, String, Integer, Numeric, Boolean, DateTime, ForeignKey, Text, CheckConstraint, Index
)
from sqlalchemy.orm import declarative_base, relationship

Base = declarative_base()

def generate_uuid():
    return str(uuid.uuid4())

class Product(Base):
    __tablename__ = "products"

    id = Column(String(36), primary_key=True, default=generate_uuid)
    sku = Column(String(64), unique=True, nullable=False, index=True)
    name = Column(String(255), nullable=False, index=True)
    brand = Column(String(128), nullable=True)
    description = Column(Text, nullable=True)
    unit = Column(String(32), nullable=False)  # kg, g, litre, ml, packet, dozen, piece
    packaged_or_loose = Column(String(32), nullable=False, default="packaged")  # packaged, loose
    cost_price = Column(Numeric(10, 2), nullable=False, default=0.00)
    sell_price = Column(Numeric(10, 2), nullable=False, default=0.00)
    mrp = Column(Numeric(10, 2), nullable=False, default=0.00)
    quantity = Column(Numeric(10, 3), nullable=False, default=0.000)
    reorder_level = Column(Numeric(10, 3), nullable=False, default=5.000)
    gst_rate = Column(Numeric(5, 2), nullable=False, default=0.00)  # e.g., 5.00 for 5%
    hsn_code = Column(String(32), nullable=True)
    active = Column(Boolean, nullable=False, default=True)
    created_at = Column(DateTime, nullable=False, default=datetime.datetime.utcnow)
    updated_at = Column(DateTime, nullable=False, default=datetime.datetime.utcnow, onupdate=datetime.datetime.utcnow)

    stock_transactions = relationship("StockTransaction", back_populates="product", cascade="all, delete-orphan")
    bill_items = relationship("BillItem", back_populates="product")

    __table_args__ = (
        CheckConstraint("quantity >= 0", name="chk_product_quantity_non_negative"),
    )

class StockTransaction(Base):
    __tablename__ = "stock_transactions"

    id = Column(String(36), primary_key=True, default=generate_uuid)
    product_id = Column(String(36), ForeignKey("products.id"), nullable=False, index=True)
    transaction_type = Column(String(32), nullable=False)  # IN, OUT, ADJUST
    quantity = Column(Numeric(10, 3), nullable=False)
    unit_cost = Column(Numeric(10, 2), nullable=False, default=0.00)
    reference_id = Column(String(128), nullable=True)
    created_at = Column(DateTime, nullable=False, default=datetime.datetime.utcnow)

    product = relationship("Product", back_populates="stock_transactions")

class Customer(Base):
    __tablename__ = "customers"

    id = Column(String(36), primary_key=True, default=generate_uuid)
    name = Column(String(255), nullable=False, index=True)
    phone = Column(String(32), nullable=True)
    created_at = Column(DateTime, nullable=False, default=datetime.datetime.utcnow)

    bills = relationship("Bill", back_populates="customer")
    khata_transactions = relationship("KhataTransaction", back_populates="customer", cascade="all, delete-orphan")

class Bill(Base):
    __tablename__ = "bills"

    id = Column(String(36), primary_key=True, default=generate_uuid)
    bill_number = Column(String(64), unique=True, nullable=False, index=True)
    customer_id = Column(String(36), ForeignKey("customers.id"), nullable=True)
    status = Column(String(32), nullable=False, default="DRAFT")  # DRAFT, FINALIZED, CANCELLED
    subtotal = Column(Numeric(10, 2), nullable=False, default=0.00)
    taxable_amount = Column(Numeric(10, 2), nullable=False, default=0.00)
    cgst = Column(Numeric(10, 2), nullable=False, default=0.00)
    sgst = Column(Numeric(10, 2), nullable=False, default=0.00)
    total_tax = Column(Numeric(10, 2), nullable=False, default=0.00)
    grand_total = Column(Numeric(10, 2), nullable=False, default=0.00)
    payment_mode = Column(String(32), nullable=False, default="UPI")  # Cash, UPI, Card, Credit
    payment_reference = Column(String(128), nullable=True)
    idempotency_key = Column(String(128), unique=True, nullable=True, index=True)
    created_at = Column(DateTime, nullable=False, default=datetime.datetime.utcnow)
    finalized_at = Column(DateTime, nullable=True)

    customer = relationship("Customer", back_populates="bills")
    items = relationship("BillItem", back_populates="bill", cascade="all, delete-orphan")

class BillItem(Base):
    __tablename__ = "bill_items"

    id = Column(String(36), primary_key=True, default=generate_uuid)
    bill_id = Column(String(36), ForeignKey("bills.id"), nullable=False, index=True)
    product_id = Column(String(36), ForeignKey("products.id"), nullable=False, index=True)
    quantity = Column(Numeric(10, 3), nullable=False)
    unit_price = Column(Numeric(10, 2), nullable=False)
    taxable_amount = Column(Numeric(10, 2), nullable=False)
    gst_rate = Column(Numeric(5, 2), nullable=False)
    cgst = Column(Numeric(10, 2), nullable=False)
    sgst = Column(Numeric(10, 2), nullable=False)
    total = Column(Numeric(10, 2), nullable=False)

    bill = relationship("Bill", back_populates="items")
    product = relationship("Product", back_populates="bill_items")

class KhataTransaction(Base):
    __tablename__ = "khata_transactions"

    id = Column(String(36), primary_key=True, default=generate_uuid)
    customer_id = Column(String(36), ForeignKey("customers.id"), nullable=False, index=True)
    transaction_type = Column(String(32), nullable=False)  # CREDIT, PAYMENT
    amount = Column(Numeric(10, 2), nullable=False)
    bill_id = Column(String(36), ForeignKey("bills.id"), nullable=True)
    reference = Column(String(255), nullable=True)
    created_at = Column(DateTime, nullable=False, default=datetime.datetime.utcnow)

    customer = relationship("Customer", back_populates="khata_transactions")

class Preference(Base):
    __tablename__ = "preferences"

    id = Column(String(36), primary_key=True, default=generate_uuid)
    owner_id = Column(String(64), nullable=False, index=True)
    key = Column(String(128), nullable=False, index=True)
    value = Column(Text, nullable=False)
    created_at = Column(DateTime, nullable=False, default=datetime.datetime.utcnow)
    updated_at = Column(DateTime, nullable=False, default=datetime.datetime.utcnow, onupdate=datetime.datetime.utcnow)

class TelegramSession(Base):
    __tablename__ = "telegram_sessions"

    id = Column(String(36), primary_key=True, default=generate_uuid)
    chat_id = Column(String(64), unique=True, nullable=False, index=True)
    owner_id = Column(String(64), nullable=False)
    active_bill_id = Column(String(36), nullable=True)
    state_data = Column(Text, nullable=True)  # JSON formatted string
    created_at = Column(DateTime, nullable=False, default=datetime.datetime.utcnow)
    updated_at = Column(DateTime, nullable=False, default=datetime.datetime.utcnow, onupdate=datetime.datetime.utcnow)
