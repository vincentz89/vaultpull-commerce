from datetime import datetime
from decimal import Decimal
import enum
from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    Enum,
    ForeignKey,
    Integer,
    JSON,
    Numeric,
    String,
    Text,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.db import Base


class CustomerType(str, enum.Enum):
    B2C = "b2c"
    B2B = "b2b"


class OrderStatus(str, enum.Enum):
    PENDING_PAYMENT = "pending_payment"  # UI Tab: To Pay
    PAID = "paid"                        # UI Tab: To Ship
    PACKING = "packing"                  # UI Tab: To Ship
    SHIPPED = "shipped"                  # UI Tab: To Receive
    OUT_FOR_DELIVERY = "out_for_delivery"  # UI Tab: To Receive
    DELIVERED = "delivered"              # UI Tab: Completed
    COMPLETED = "completed"              # UI Tab: Completed
    CANCELLED = "cancelled"              # UI Tab: Cancelled


class SyncStatus(str, enum.Enum):
    PENDING = "pending"
    SYNCED = "synced"
    FAILED = "failed"


class Customer(Base):
    """Stores both guest buyers and vetted B2B reseller accounts."""
    __tablename__ = "customers"

    id: Mapped[int] = mapped_column(primary_key=True)
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True)
    phone: Mapped[str] = mapped_column(String(32), index=True)
    full_name: Mapped[str] = mapped_column(String(255))
    customer_type: Mapped[CustomerType] = mapped_column(
        Enum(CustomerType), default=CustomerType.B2C
    )
    pricelist_id: Mapped[int] = mapped_column(Integer, default=1)
    erp_partner_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    addresses: Mapped[list["CustomerAddress"]] = relationship(back_populates="customer")


class CustomerAddress(Base):
    """Stores structured Philippine shipping addresses (Region to Barangay)."""
    __tablename__ = "customer_addresses"

    id: Mapped[int] = mapped_column(primary_key=True)
    customer_id: Mapped[int] = mapped_column(ForeignKey("customers.id", ondelete="CASCADE"))
    recipient_name: Mapped[str] = mapped_column(String(255))
    phone: Mapped[str] = mapped_column(String(32))
    region: Mapped[str] = mapped_column(String(120))
    province: Mapped[str] = mapped_column(String(120))
    city_municipality: Mapped[str] = mapped_column(String(120))
    barangay: Mapped[str] = mapped_column(String(120))
    street_line: Mapped[str] = mapped_column(String(255))
    landmark: Mapped[str | None] = mapped_column(String(255), nullable=True)
    postal_code: Mapped[str | None] = mapped_column(String(16), nullable=True)
    is_default: Mapped[bool] = mapped_column(Boolean, default=False)

    customer: Mapped["Customer"] = relationship(back_populates="addresses")


class ProductTemplate(Base):
    """Parent product record used to prevent variant flooding in storefront feeds."""
    __tablename__ = "product_templates"

    id: Mapped[int] = mapped_column(primary_key=True)
    erp_template_id: Mapped[int] = mapped_column(Integer, unique=True, index=True)
    slug: Mapped[str] = mapped_column(String(255), unique=True, index=True)
    name: Mapped[str] = mapped_column(String(255), index=True)
    category_slug: Mapped[str] = mapped_column(String(64), index=True)
    franchise: Mapped[str] = mapped_column(String(120), index=True)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    condition_note: Mapped[str | None] = mapped_column(Text, nullable=True)
    image_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    promo_tags: Mapped[list] = mapped_column(JSON, default=list)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )

    variants: Mapped[list["ProductVariant"]] = relationship(
        back_populates="template", cascade="all, delete-orphan"
    )


class ProductVariant(Base):
    """Purchasable SKU with resolved ribbon, stock count, and B2C/B2B pricing."""
    __tablename__ = "product_variants"

    id: Mapped[int] = mapped_column(primary_key=True)
    template_id: Mapped[int] = mapped_column(ForeignKey("product_templates.id", ondelete="CASCADE"))
    erp_product_id: Mapped[int] = mapped_column(Integer, unique=True, index=True)
    sku: Mapped[str] = mapped_column(String(100), unique=True, index=True)
    barcode: Mapped[str | None] = mapped_column(String(64), index=True, nullable=True)
    variant_label: Mapped[str] = mapped_column(String(120))  # e.g., Sealed Box, Confirmed Pull, Full Set
    uom_pack_size: Mapped[int] = mapped_column(Integer, default=1)
    price_php: Mapped[Decimal] = mapped_column(Numeric(12, 2))
    b2b_price_php: Mapped[Decimal | None] = mapped_column(Numeric(12, 2), nullable=True)
    b2b_moq: Mapped[int] = mapped_column(Integer, default=1)
    free_qty: Mapped[int] = mapped_column(Integer, default=0)
    low_stock_threshold: Mapped[int] = mapped_column(Integer, default=5)
    allow_preorder: Mapped[bool] = mapped_column(Boolean, default=False)
    effective_ribbon: Mapped[str | None] = mapped_column(String(32), nullable=True)  # new, preorder, out_of_stock
    eta_label: Mapped[str | None] = mapped_column(String(120), nullable=True)

    template: Mapped["ProductTemplate"] = relationship(back_populates="variants")


class CartItem(Base):
    """Session-based cart row supporting selective checkbox checkout and strict integer qty."""
    __tablename__ = "cart_items"
    __table_args__ = (CheckConstraint("qty >= 1", name="ck_cart_item_qty_positive"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    session_token: Mapped[str] = mapped_column(String(128), index=True)
    variant_id: Mapped[int] = mapped_column(ForeignKey("product_variants.id", ondelete="CASCADE"))
    qty: Mapped[int] = mapped_column(Integer, default=1)
    is_selected: Mapped[bool] = mapped_column(Boolean, default=True)

    variant: Mapped["ProductVariant"] = relationship()


class Order(Base):
    """Decoupled transactional order with idempotency protection and 12% PH VAT breakdown."""
    __tablename__ = "orders"

    id: Mapped[int] = mapped_column(primary_key=True)
    order_no: Mapped[str] = mapped_column(String(40), unique=True, index=True)
    idempotency_key: Mapped[str] = mapped_column(String(128), unique=True, index=True)
    customer_id: Mapped[int] = mapped_column(ForeignKey("customers.id"))
    status: Mapped[OrderStatus] = mapped_column(Enum(OrderStatus), default=OrderStatus.PENDING_PAYMENT)
    fulfillment_method: Mapped[str] = mapped_column(String(40))  # lbc, jnt, sameday_ncr, warehouse_pickup
    shipping_address_snapshot: Mapped[dict] = mapped_column(JSON)
    subtotal_php: Mapped[Decimal] = mapped_column(Numeric(12, 2))
    promo_discount_php: Mapped[Decimal] = mapped_column(Numeric(12, 2), default=Decimal("0.00"))
    shipping_fee_php: Mapped[Decimal] = mapped_column(Numeric(12, 2), default=Decimal("0.00"))
    vatable_sales_php: Mapped[Decimal] = mapped_column(Numeric(12, 2))
    vat_amount_php: Mapped[Decimal] = mapped_column(Numeric(12, 2))
    grand_total_php: Mapped[Decimal] = mapped_column(Numeric(12, 2))
    erp_order_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    erp_sync_status: Mapped[SyncStatus] = mapped_column(Enum(SyncStatus), default=SyncStatus.PENDING)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    items: Mapped[list["OrderItem"]] = relationship(back_populates="order", cascade="all, delete-orphan")
    payments: Mapped[list["Payment"]] = relationship(back_populates="order")
    shipments: Mapped[list["Shipment"]] = relationship(back_populates="order")


class OrderItem(Base):
    """Immutable line-item snapshot captured at order placement time."""
    __tablename__ = "order_items"
    __table_args__ = (CheckConstraint("qty >= 1", name="ck_order_item_qty_positive"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    order_id: Mapped[int] = mapped_column(ForeignKey("orders.id", ondelete="CASCADE"))
    variant_id: Mapped[int] = mapped_column(ForeignKey("product_variants.id"))
    sku_snapshot: Mapped[str] = mapped_column(String(100))
    title_snapshot: Mapped[str] = mapped_column(String(255))
    qty: Mapped[int] = mapped_column(Integer)
    unit_price_php: Mapped[Decimal] = mapped_column(Numeric(12, 2))
    line_total_php: Mapped[Decimal] = mapped_column(Numeric(12, 2))

    order: Mapped["Order"] = relationship(back_populates="items")


class Payment(Base):
    """Tracks PH payment gateway transactions and raw webhook audit logs."""
    __tablename__ = "payments"

    id: Mapped[int] = mapped_column(primary_key=True)
    order_id: Mapped[int] = mapped_column(ForeignKey("orders.id", ondelete="CASCADE"))
    provider: Mapped[str] = mapped_column(String(40))  # paymongo, maya, cod, simulator
    channel: Mapped[str] = mapped_column(String(40))   # gcash, maya, qrph, cod
    provider_ref: Mapped[str] = mapped_column(String(128), unique=True, index=True)
    amount_php: Mapped[Decimal] = mapped_column(Numeric(12, 2))
    status: Mapped[str] = mapped_column(String(32), default="pending")  # pending, paid, failed, refunded
    paid_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    raw_webhook_payload: Mapped[dict | None] = mapped_column(JSON, nullable=True)

    order: Mapped["Order"] = relationship(back_populates="payments")


class Shipment(Base):
    """Tracks PH courier waybills decoupled from ERP fulfillment."""
    __tablename__ = "shipments"

    id: Mapped[int] = mapped_column(primary_key=True)
    order_id: Mapped[int] = mapped_column(ForeignKey("orders.id", ondelete="CASCADE"))
    courier: Mapped[str] = mapped_column(String(40))  # lbc, jnt, flash, sameday_ncr, pickup
    waybill_no: Mapped[str] = mapped_column(String(100), unique=True, index=True)
    current_status: Mapped[str] = mapped_column(String(64), default="booked")
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )

    order: Mapped["Order"] = relationship(back_populates="shipments")
    events: Mapped[list["TrackingEvent"]] = relationship(
        back_populates="shipment", cascade="all, delete-orphan"
    )


class TrackingEvent(Base):
    """Normalized chronological tracking checkpoints shown in the PWA Orders tab."""
    __tablename__ = "tracking_events"

    id: Mapped[int] = mapped_column(primary_key=True)
    shipment_id: Mapped[int] = mapped_column(ForeignKey("shipments.id", ondelete="CASCADE"))
    normalized_status: Mapped[str] = mapped_column(String(64))
    location: Mapped[str] = mapped_column(String(160))
    description: Mapped[str] = mapped_column(String(255))
    event_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    shipment: Mapped["Shipment"] = relationship(back_populates="events")


class OutboxEvent(Base):
    """Transactional outbox ensuring reliable asynchronous ERP synchronization."""
    __tablename__ = "outbox_events"

    id: Mapped[int] = mapped_column(primary_key=True)
    event_type: Mapped[str] = mapped_column(String(64), index=True)  # order.confirmed, order.cancelled
    payload: Mapped[dict] = mapped_column(JSON)
    status: Mapped[SyncStatus] = mapped_column(Enum(SyncStatus), default=SyncStatus.PENDING)
    attempts: Mapped[int] = mapped_column(Integer, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class RestockAlert(Base):
    """Captures high-intent buyers waiting for sold-out collectibles."""
    __tablename__ = "restock_alerts"

    id: Mapped[int] = mapped_column(primary_key=True)
    variant_id: Mapped[int] = mapped_column(ForeignKey("product_variants.id", ondelete="CASCADE"))
    contact: Mapped[str] = mapped_column(String(255))
    notified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)