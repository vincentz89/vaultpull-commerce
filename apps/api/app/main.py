from contextlib import asynccontextmanager
from datetime import datetime, timezone
from decimal import Decimal
import uuid
from fastapi import Depends, FastAPI, Header, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from sqlalchemy import desc, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.db import Base, engine, get_db
from app.locations import PH_LOCATIONS
from app.models import (
    CartItem,
    Customer,
    Order,
    OrderItem,
    OrderStatus,
    OutboxEvent,
    Payment,
    ProductTemplate,
    ProductVariant,
    RestockAlert,
    Shipment,
    SyncStatus,
    TrackingEvent,
)
from app.schemas import (
    CartItemUpsertIn,
    CourierWebhookIn,
    GuestOrderCreateIn,
    OrderOut,
    PaymentWebhookIn,
    ProductCardOut,
    VariantOut,
)
from app.services import (
    SHIPPING_RATES_PHP,
    compute_b2g1_discount,
    compute_ph_vat_breakdown,
    validate_payment_rules,
)

# Maps PH mobile order status tabs to internal decoupled state machine statuses
ORDER_TAB_STATUS_MAP: dict[str, list[OrderStatus]] = {
    "to_pay": [OrderStatus.PENDING_PAYMENT],
    "to_ship": [OrderStatus.PAID, OrderStatus.PACKING],
    "to_receive": [OrderStatus.SHIPPED, OrderStatus.OUT_FOR_DELIVERY],
    "completed": [OrderStatus.DELIVERED, OrderStatus.COMPLETED],
    "cancelled": [OrderStatus.CANCELLED],
}


class RestockAlertIn(BaseModel):
    """Captures buyer email or mobile number for out-of-stock notifications."""
    variant_id: int
    contact: str


@asynccontextmanager
async def lifespan(_: FastAPI):
    """Initialize database tables on startup for local sandbox development."""
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    yield


app = FastAPI(
    title="VaultPull Commerce API",
    version="1.0.0",
    description="Decoupled PH collectibles storefront API with B2C/B2B pricing, webhooks, and ERP outbox.",
    lifespan=lifespan,
)

# Enable CORS so the Next.js PWA running on localhost:3000 or 3001 can call FastAPI directly
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000", "http://localhost:3001", "https://vaultpull-ph.vercel.app"],
    allow_origin_regex=r"https://.*\.vercel\.app",
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


def serialize_product_card(template: ProductTemplate) -> ProductCardOut:
    """Group child variants under one parent template and compute live stock badges."""
    variants_out = [
        VariantOut(
            id=v.id,
            sku=v.sku,
            barcode=v.barcode,
            variant_label=v.variant_label,
            uom_pack_size=v.uom_pack_size,
            price_php=v.price_php,
            b2b_price_php=v.b2b_price_php,
            free_qty=v.free_qty,
            low_stock_alert=(0 < v.free_qty <= v.low_stock_threshold),
            is_purchasable=(v.free_qty > 0 or v.allow_preorder),
            effective_ribbon=v.effective_ribbon,
            eta_label=v.eta_label,
        )
        for v in template.variants
    ]
    prices = [v.price_php for v in template.variants] or [Decimal("0.00")]
    return ProductCardOut(
        id=template.id,
        slug=template.slug,
        name=template.name,
        category_slug=template.category_slug,
        franchise=template.franchise,
        condition_note=template.condition_note,
        image_url=template.image_url,
        promo_tags=template.promo_tags or [],
        min_price_php=min(prices),
        max_price_php=max(prices),
        variants=variants_out,
    )


@app.get("/api/v1/locations/ph", tags=["Locations"])
async def get_ph_locations():
    """Return cascading Region-Province-City-Barangay options for PH checkout."""
    return PH_LOCATIONS


@app.get("/api/v1/products", response_model=list[ProductCardOut], tags=["Catalog"])
async def list_products(
    q: str | None = Query(default=None),
    category: str | None = Query(default=None),
    franchise: str | None = Query(default=None),
    db: AsyncSession = Depends(get_db),
):
    """Return grouped product cards filtered by search query, category, or franchise."""
    stmt = select(ProductTemplate).options(selectinload(ProductTemplate.variants))
    if category and category != "all":
        stmt = stmt.where(ProductTemplate.category_slug == category)
    if franchise:
        stmt = stmt.where(ProductTemplate.franchise.ilike(f"%{franchise}%"))
    if q:
        stmt = stmt.where(ProductTemplate.name.ilike(f"%{q}%"))
    result = await db.execute(stmt.limit(40))
    return [serialize_product_card(t) for t in result.scalars().all()]


@app.get("/api/v1/products/{slug}", response_model=ProductCardOut, tags=["Catalog"])
async def get_product_detail(slug: str, db: AsyncSession = Depends(get_db)):
    """Return full product detail and variant list for a given slug."""
    template = (
        await db.execute(
            select(ProductTemplate)
            .options(selectinload(ProductTemplate.variants))
            .where(ProductTemplate.slug == slug)
        )
    ).scalar_one_or_none()
    if not template:
        raise HTTPException(status_code=404, detail="Product not found")
    return serialize_product_card(template)


@app.post("/api/v1/restock-alerts", tags=["Catalog"])
async def create_restock_alert(payload: RestockAlertIn, db: AsyncSession = Depends(get_db)):
    """Subscribe a buyer to restock alerts for a sold-out collectible variant."""
    variant = await db.get(ProductVariant, payload.variant_id)
    if not variant:
        raise HTTPException(status_code=404, detail="Variant not found")
    db.add(RestockAlert(variant_id=payload.variant_id, contact=payload.contact))
    await db.commit()
    return {"status": "subscribed", "sku": variant.sku}


@app.get("/api/v1/cart", tags=["Cart"])
async def get_cart(
    x_session_token: str = Header(..., alias="X-Session-Token"),
    db: AsyncSession = Depends(get_db),
):
    """Return session cart items with live selective-checkout subtotal and B2G1 promo preview."""
    rows = (
        await db.execute(
            select(CartItem)
            .options(selectinload(CartItem.variant).selectinload(ProductVariant.template))
            .where(CartItem.session_token == x_session_token)
            .order_by(CartItem.id)
        )
    ).scalars().all()

    items_out = []
    subtotal = Decimal("0.00")
    b2g1_units: list[Decimal] = []

    for row in rows:
        v = row.variant
        t = v.template
        line_total = v.price_php * row.qty
        if row.is_selected:
            subtotal += line_total
            if "b2g1" in (t.promo_tags or []):
                b2g1_units.extend([v.price_php] * row.qty)

        items_out.append(
            {
                "id": row.id,
                "variant_id": v.id,
                "slug": t.slug,
                "title": t.name,
                "variant_label": v.variant_label,
                "image_url": t.image_url,
                "price_php": str(v.price_php),
                "qty": row.qty,
                "max_qty": 99 if v.allow_preorder else v.free_qty,
                "is_selected": row.is_selected,
                "is_b2g1": "b2g1" in (t.promo_tags or []),
                "line_total_php": str(line_total),
            }
        )

    promo_discount = compute_b2g1_discount(b2g1_units)
    return {
        "items": items_out,
        "selected_count": sum(1 for row in rows if row.is_selected),
        "subtotal_php": str(subtotal),
        "promo_discount_php": str(promo_discount),
        "estimated_total_php": str(subtotal - promo_discount),
    }


@app.post("/api/v1/cart/items", tags=["Cart"])
async def upsert_cart_item(
    payload: CartItemUpsertIn,
    x_session_token: str = Header(..., alias="X-Session-Token"),
    db: AsyncSession = Depends(get_db),
):
    """Add or update a cart line item with stock ceiling validation."""
    variant = await db.get(ProductVariant, payload.variant_id)
    if not variant:
        raise HTTPException(status_code=404, detail="Variant not found")
    if not variant.allow_preorder and payload.qty > variant.free_qty:
        raise HTTPException(status_code=400, detail=f"Only {variant.free_qty} left in stock")

    stmt = select(CartItem).where(
        CartItem.session_token == x_session_token,
        CartItem.variant_id == payload.variant_id,
    )
    existing = (await db.execute(stmt)).scalar_one_or_none()
    if existing:
        existing.qty = payload.qty
        existing.is_selected = payload.is_selected
    else:
        db.add(
            CartItem(
                session_token=x_session_token,
                variant_id=payload.variant_id,
                qty=payload.qty,
                is_selected=payload.is_selected,
            )
        )
    await db.commit()
    return {"status": "ok"}


@app.delete("/api/v1/cart/items/{item_id}", tags=["Cart"])
async def delete_cart_item(
    item_id: int,
    x_session_token: str = Header(..., alias="X-Session-Token"),
    db: AsyncSession = Depends(get_db),
):
    """Remove a specific item from the buyer's session cart."""
    item = (
        await db.execute(
            select(CartItem).where(
                CartItem.id == item_id, CartItem.session_token == x_session_token
            )
        )
    ).scalar_one_or_none()
    if not item:
        raise HTTPException(status_code=404, detail="Cart item not found")
    await db.delete(item)
    await db.commit()
    return {"status": "deleted"}


@app.post("/api/v1/orders", response_model=OrderOut, tags=["Checkout & Orders"])
async def create_guest_order(
    payload: GuestOrderCreateIn,
    x_session_token: str = Header(..., alias="X-Session-Token"),
    idempotency_key: str = Header(..., alias="Idempotency-Key"),
    db: AsyncSession = Depends(get_db),
):
    """Create an idempotent guest order with B2G1 promo math, 12% VAT split, and payment intent."""
    existing_order = (
        await db.execute(
            select(Order)
            .options(selectinload(Order.payments))
            .where(Order.idempotency_key == idempotency_key)
        )
    ).scalar_one_or_none()
    if existing_order:
        return OrderOut(
            order_no=existing_order.order_no,
            status=existing_order.status.value,
            subtotal_php=existing_order.subtotal_php,
            promo_discount_php=existing_order.promo_discount_php,
            shipping_fee_php=existing_order.shipping_fee_php,
            vatable_sales_php=existing_order.vatable_sales_php,
            vat_amount_php=existing_order.vat_amount_php,
            grand_total_php=existing_order.grand_total_php,
            erp_sync_status=existing_order.erp_sync_status.value,
            payment_ref=existing_order.payments[0].provider_ref if existing_order.payments else None,
            created_at=existing_order.created_at,
        )

    cart_rows = (
        await db.execute(
            select(CartItem)
            .options(selectinload(CartItem.variant).selectinload(ProductVariant.template))
            .where(CartItem.session_token == x_session_token, CartItem.is_selected.is_(True))
        )
    ).scalars().all()
    if not cart_rows:
        raise HTTPException(status_code=400, detail="No selected items in cart")

    customer = (
        await db.execute(select(Customer).where(Customer.email == payload.email))
    ).scalar_one_or_none()
    if not customer:
        customer = Customer(email=payload.email, phone=payload.phone, full_name=payload.full_name)
        db.add(customer)
        await db.flush()

    subtotal = Decimal("0.00")
    b2g1_units: list[Decimal] = []
    order_items: list[OrderItem] = []

    for row in cart_rows:
        variant = row.variant
        if not variant.allow_preorder and row.qty > variant.free_qty:
            raise HTTPException(status_code=409, detail=f"Insufficient stock for SKU {variant.sku}")
        line_total = variant.price_php * row.qty
        subtotal += line_total
        if "b2g1" in (variant.template.promo_tags or []):
            b2g1_units.extend([variant.price_php] * row.qty)
        order_items.append(
            OrderItem(
                variant_id=variant.id,
                sku_snapshot=variant.sku,
                title_snapshot=f"{variant.template.name} ({variant.variant_label})",
                qty=row.qty,
                unit_price_php=variant.price_php,
                line_total_php=line_total,
            )
        )

    promo_discount = compute_b2g1_discount(b2g1_units)
    shipping_fee = SHIPPING_RATES_PHP[payload.fulfillment_method]
    grand_total = (subtotal - promo_discount) + shipping_fee

    try:
        validate_payment_rules(payload.payment_channel, grand_total)
    except ValueError as err:
        raise HTTPException(status_code=400, detail=str(err)) from err

    vatable_sales, vat_amount = compute_ph_vat_breakdown(subtotal - promo_discount)
    order_no = f"VP-{datetime.now(timezone.utc).strftime('%Y%m%d')}-{uuid.uuid4().hex[:6].upper()}"
    initial_status = (
        OrderStatus.PAID if payload.payment_channel == "cod" else OrderStatus.PENDING_PAYMENT
    )

    order = Order(
        order_no=order_no,
        idempotency_key=idempotency_key,
        customer_id=customer.id,
        status=initial_status,
        fulfillment_method=payload.fulfillment_method,
        shipping_address_snapshot=payload.address.model_dump(),
        subtotal_php=subtotal,
        promo_discount_php=promo_discount,
        shipping_fee_php=shipping_fee,
        vatable_sales_php=vatable_sales,
        vat_amount_php=vat_amount,
        grand_total_php=grand_total,
        items=order_items,
    )
    db.add(order)
    await db.flush()

    payment_ref = f"PAY-{uuid.uuid4().hex[:10].upper()}"
    db.add(
        Payment(
            order_id=order.id,
            provider="simulator",
            channel=payload.payment_channel,
            provider_ref=payment_ref,
            amount_php=grand_total,
            status="pending",
        )
    )

    if payload.payment_channel == "cod":
        db.add(OutboxEvent(event_type="order.confirmed", payload={"order_no": order_no}))

    for row in cart_rows:
        await db.delete(row)

    await db.commit()
    await db.refresh(order)

    return OrderOut(
        order_no=order.order_no,
        status=order.status.value,
        subtotal_php=order.subtotal_php,
        promo_discount_php=order.promo_discount_php,
        shipping_fee_php=order.shipping_fee_php,
        vatable_sales_php=order.vatable_sales_php,
        vat_amount_php=order.vat_amount_php,
        grand_total_php=order.grand_total_php,
        erp_sync_status=order.erp_sync_status.value,
        payment_ref=payment_ref,
        created_at=order.created_at,
    )


@app.get("/api/v1/orders", tags=["Checkout & Orders"])
async def list_orders(
    tab: str | None = Query(default=None),
    db: AsyncSession = Depends(get_db),
):
    """List decoupled orders grouped by Shopee-style status tabs with payment and tracking info."""
    stmt = (
        select(Order)
        .options(
            selectinload(Order.items),
            selectinload(Order.payments),
            selectinload(Order.shipments).selectinload(Shipment.events),
        )
        .order_by(desc(Order.created_at))
    )
    if tab and tab in ORDER_TAB_STATUS_MAP:
        stmt = stmt.where(Order.status.in_(ORDER_TAB_STATUS_MAP[tab]))

    orders = (await db.execute(stmt.limit(50))).scalars().all()
    response = []
    for o in orders:
        shipment = o.shipments[0] if o.shipments else None
        payment = o.payments[0] if o.payments else None
        response.append(
            {
                "order_no": o.order_no,
                "status": o.status.value,
                "fulfillment_method": o.fulfillment_method,
                "grand_total_php": str(o.grand_total_php),
                "vatable_sales_php": str(o.vatable_sales_php),
                "vat_amount_php": str(o.vat_amount_php),
                "erp_order_id": o.erp_order_id,
                "erp_sync_status": o.erp_sync_status.value,
                "payment": {
                    "channel": payment.channel,
                    "provider_ref": payment.provider_ref,
                    "status": payment.status,
                }
                if payment
                else None,
                "shipment": {
                    "courier": shipment.courier,
                    "waybill_no": shipment.waybill_no,
                    "current_status": shipment.current_status,
                    "events": [
                        {
                            "status": e.normalized_status,
                            "location": e.location,
                            "description": e.description,
                            "event_at": e.event_at.isoformat(),
                        }
                        for e in sorted(shipment.events, key=lambda ev: ev.event_at, reverse=True)
                    ],
                }
                if shipment
                else None,
                "items": [
                    {
                        "sku": i.sku_snapshot,
                        "title": i.title_snapshot,
                        "qty": i.qty,
                        "line_total_php": str(i.line_total_php),
                    }
                    for i in o.items
                ],
                "created_at": o.created_at.isoformat(),
            }
        )
    return response


@app.post("/api/v1/webhooks/payments/simulator", tags=["Webhooks & Simulators"])
async def handle_payment_webhook(
    payload: PaymentWebhookIn,
    db: AsyncSession = Depends(get_db),
):
    """Transition order to Paid and enqueue an ERP outbox event upon payment confirmation."""
    payment = (
        await db.execute(
            select(Payment)
            .options(selectinload(Payment.order))
            .where(Payment.provider_ref == payload.provider_ref)
        )
    ).scalar_one_or_none()
    if not payment:
        raise HTTPException(status_code=404, detail="Payment reference not found")

    payment.status = payload.status
    payment.raw_webhook_payload = payload.model_dump()

    if payload.status == "paid" and payment.order.status == OrderStatus.PENDING_PAYMENT:
        payment.paid_at = datetime.now(timezone.utc)
        payment.order.status = OrderStatus.PAID
        db.add(
            OutboxEvent(
                event_type="order.confirmed",
                payload={"order_no": payment.order.order_no, "payment_ref": payment.provider_ref},
            )
        )

    await db.commit()
    return {"order_no": payment.order.order_no, "new_status": payment.order.status.value}


@app.post("/api/v1/orders/{order_no}/simulate-pack", tags=["Webhooks & Simulators"])
async def simulate_warehouse_pack_and_erp_sync(order_no: str, db: AsyncSession = Depends(get_db)):
    """Simulate ERP outbox sync completion, warehouse packing, and courier waybill booking."""
    order = (
        await db.execute(
            select(Order)
            .options(selectinload(Order.shipments))
            .where(Order.order_no == order_no)
        )
    ).scalar_one_or_none()
    if not order:
        raise HTTPException(status_code=404, detail="Order not found")

    # Mark pending outbox events as synced and assign a simulated ERP Sales Order ID
    outbox_rows = (
        await db.execute(
            select(OutboxEvent).where(OutboxEvent.status == SyncStatus.PENDING)
        )
    ).scalars().all()
    for ev in outbox_rows:
        if ev.payload.get("order_no") == order_no:
            ev.status = SyncStatus.SYNCED
            ev.attempts += 1

    if not order.erp_order_id:
        order.erp_order_id = f"SO-{uuid.uuid4().hex[:6].upper()}"
    order.erp_sync_status = SyncStatus.SYNCED
    order.status = OrderStatus.PACKING

    # Book a mock PH courier waybill and record initial warehouse checkpoint
    if not order.shipments:
        courier_prefix = order.fulfillment_method.upper()[:3]
        waybill_no = f"{courier_prefix}-{uuid.uuid4().hex[:8].upper()}"
        shipment = Shipment(
            order_id=order.id,
            courier=order.fulfillment_method,
            waybill_no=waybill_no,
            current_status="packed",
        )
        db.add(shipment)
        await db.flush()
        db.add(
            TrackingEvent(
                shipment_id=shipment.id,
                normalized_status="packed",
                location="Mandaluyong Fulfillment Hub",
                description="Order packed and waybill generated. Awaiting courier pickup.",
            )
        )
    else:
        waybill_no = order.shipments[0].waybill_no

    await db.commit()
    return {
        "order_no": order.order_no,
        "erp_order_id": order.erp_order_id,
        "waybill_no": waybill_no,
        "status": order.status.value,
    }


@app.post("/api/v1/webhooks/couriers/simulator", tags=["Webhooks & Simulators"])
async def handle_courier_webhook(
    payload: CourierWebhookIn,
    db: AsyncSession = Depends(get_db),
):
    """Append a normalized tracking checkpoint and advance the parent order status."""
    shipment = (
        await db.execute(
            select(Shipment)
            .options(selectinload(Shipment.order))
            .where(Shipment.waybill_no == payload.waybill_no)
        )
    ).scalar_one_or_none()
    if not shipment:
        raise HTTPException(status_code=404, detail="Waybill not found")

    shipment.current_status = payload.normalized_status
    db.add(
        TrackingEvent(
            shipment_id=shipment.id,
            normalized_status=payload.normalized_status,
            location=payload.location,
            description=payload.description,
        )
    )

    status_map = {
        "picked_up": OrderStatus.SHIPPED,
        "in_transit": OrderStatus.SHIPPED,
        "out_for_delivery": OrderStatus.OUT_FOR_DELIVERY,
        "delivered": OrderStatus.DELIVERED,
    }
    shipment.order.status = status_map[payload.normalized_status]
    await db.commit()
    return {"waybill_no": shipment.waybill_no, "order_status": shipment.order.status.value}


@app.get("/api/v1/outbox", tags=["Mock ERP Boundary"])
async def list_outbox_events(db: AsyncSession = Depends(get_db)):
    """Expose the transactional ERP outbox queue for live decoupling demonstrations."""
    rows = (
        await db.execute(select(OutboxEvent).order_by(desc(OutboxEvent.created_at)).limit(25))
    ).scalars().all()
    return [
        {
            "id": r.id,
            "event_type": r.event_type,
            "payload": r.payload,
            "status": r.status.value,
            "attempts": r.attempts,
            "created_at": r.created_at.isoformat(),
        }
        for r in rows
    ]


@app.post("/mock-erp/orders", tags=["Mock ERP Boundary"])
async def mock_erp_receive_order(payload: dict):
    """Simulate the external ERP order ingestion endpoint for decoupled integration demos."""
    return {
        "erp_order_id": f"SO-{uuid.uuid4().hex[:6].upper()}",
        "received_external_order_no": payload.get("order_no"),
        "sync_state": "accepted",
    }