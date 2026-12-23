from datetime import datetime
from decimal import Decimal
from pydantic import BaseModel, EmailStr, Field


class VariantOut(BaseModel):
    """Variant payload with computed low-stock and purchasability flags."""
    id: int
    sku: str
    barcode: str | None
    variant_label: str
    uom_pack_size: int
    price_php: Decimal
    b2b_price_php: Decimal | None
    free_qty: int
    low_stock_alert: bool
    is_purchasable: bool
    effective_ribbon: str | None
    eta_label: str | None


class ProductCardOut(BaseModel):
    """Grouped parent product payload for clean mobile storefront rendering."""
    id: int
    slug: str
    name: str
    category_slug: str
    franchise: str
    condition_note: str | None
    image_url: str | None
    promo_tags: list[str]
    min_price_php: Decimal
    max_price_php: Decimal
    variants: list[VariantOut]


class CartItemUpsertIn(BaseModel):
    """Enforces positive integer quantities for collectibles."""
    variant_id: int
    qty: int = Field(ge=1, le=99)
    is_selected: bool = True


class PHAddressIn(BaseModel):
    """Philippine cascading address payload (Region to Barangay)."""
    recipient_name: str = Field(min_length=2, max_length=255)
    phone: str = Field(min_length=10, max_length=32)
    region: str
    province: str
    city_municipality: str
    barangay: str
    street_line: str
    landmark: str | None = None
    postal_code: str | None = None


class GuestOrderCreateIn(BaseModel):
    """Frictionless guest checkout request with no mandatory password wall."""
    email: EmailStr
    phone: str
    full_name: str
    fulfillment_method: str = Field(pattern="^(lbc|jnt|sameday_ncr|warehouse_pickup)$")
    payment_channel: str = Field(pattern="^(gcash|maya|qrph|cod)$")
    address: PHAddressIn


class OrderOut(BaseModel):
    """Order summary mapped directly to PH mobile status tabs."""
    order_no: str
    status: str
    subtotal_php: Decimal
    promo_discount_php: Decimal
    shipping_fee_php: Decimal
    vatable_sales_php: Decimal
    vat_amount_php: Decimal
    grand_total_php: Decimal
    erp_sync_status: str
    payment_ref: str | None = None
    created_at: datetime


class PaymentWebhookIn(BaseModel):
    """Incoming payment confirmation payload from gateway or demo simulator."""
    provider_ref: str
    status: str = Field(pattern="^(paid|failed|refunded)$")


class CourierWebhookIn(BaseModel):
    """Incoming courier checkpoint update from PH logistics provider or simulator."""
    waybill_no: str
    normalized_status: str = Field(
        pattern="^(picked_up|in_transit|out_for_delivery|delivered)$"
    )
    location: str
    description: str