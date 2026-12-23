from decimal import Decimal
import uuid
import pytest

from app.services import compute_b2g1_discount, compute_ph_vat_breakdown


def make_sample_address() -> dict:
    """Build a valid Philippine cascading address payload for guest checkout tests."""
    return {
        "recipient_name": "Test Collector",
        "phone": "09171234567",
        "region": "Region IV-A (CALABARZON)",
        "province": "Laguna",
        "city_municipality": "Biñan City",
        "barangay": "Canlalay",
        "street_line": "123 Test Street",
        "landmark": "Near Pavilion Mall",
        "postal_code": "4024",
    }


async def get_variant_id_by_sku(client, sku: str) -> int:
    """Look up a seeded variant ID from the public catalog endpoint by SKU."""
    res = await client.get("/api/v1/products")
    assert res.status_code == 200
    for product in res.json():
        for variant in product["variants"]:
            if variant["sku"] == sku:
                return variant["id"]
    raise AssertionError(f"Seeded SKU {sku} not found")


def test_b2g1_promo_and_ph_vat_math():
    """Verify Buy 2 Get 1 Free discount math and 12% VAT-inclusive breakdown calculations."""
    # Fewer than 3 items should receive zero discount
    assert compute_b2g1_discount([Decimal("480.00"), Decimal("450.00")]) == Decimal("0.00")

    # 3 qualifying items make the cheapest unit free
    assert compute_b2g1_discount(
        [Decimal("1290.00"), Decimal("480.00"), Decimal("450.00")]
    ) == Decimal("450.00")

    # 6 qualifying items make the 2 cheapest units free
    assert compute_b2g1_discount(
        [
            Decimal("1290.00"),
            Decimal("1290.00"),
            Decimal("480.00"),
            Decimal("480.00"),
            Decimal("450.00"),
            Decimal("450.00"),
        ]
    ) == Decimal("900.00")

    # 12% VAT-inclusive split on PHP 1,120.00 should equal PHP 1,000.00 vatable + PHP 120.00 VAT
    vatable, vat = compute_ph_vat_breakdown(Decimal("1120.00"))
    assert vatable == Decimal("1000.00")
    assert vat == Decimal("120.00")


@pytest.mark.asyncio
async def test_b2g1_applied_in_cart_preview(client):
    """Verify the cart endpoint automatically applies B2G1 discounts on selected qualifying items."""
    session_token = f"test_b2g1_{uuid.uuid4().hex}"
    headers = {"X-Session-Token": session_token}

    sealed_box_id = await get_variant_id_by_sku(client, "VP-CCS-SEALED")  # PHP 480.00 (b2g1)
    standee_id = await get_variant_id_by_sku(client, "VP-STND-LYRA")      # PHP 450.00 (b2g1)

    # Add 2 blind boxes and 1 standee so 3 qualifying units trigger 1 free standee
    await client.post(
        "/api/v1/cart/items",
        headers=headers,
        json={"variant_id": sealed_box_id, "qty": 2, "is_selected": True},
    )
    await client.post(
        "/api/v1/cart/items",
        headers=headers,
        json={"variant_id": standee_id, "qty": 1, "is_selected": True},
    )

    cart_res = await client.get("/api/v1/cart", headers=headers)
    assert cart_res.status_code == 200
    body = cart_res.json()
    assert body["subtotal_php"] == "1410.00"
    assert body["promo_discount_php"] == "450.00"
    assert body["estimated_total_php"] == "960.00"


@pytest.mark.asyncio
async def test_cod_cap_blocks_high_ticket_collectibles(client):
    """Ensure Cash on Delivery is rejected when the order total exceeds PHP 3,000.00."""
    session_token = f"test_cod_{uuid.uuid4().hex}"
    scale_figure_id = await get_variant_id_by_sku(client, "VP-VALK-STD")  # PHP 5,699.00

    await client.post(
        "/api/v1/cart/items",
        headers={"X-Session-Token": session_token},
        json={"variant_id": scale_figure_id, "qty": 1, "is_selected": True},
    )

    order_res = await client.post(
        "/api/v1/orders",
        headers={
            "X-Session-Token": session_token,
            "Idempotency-Key": f"idem_{uuid.uuid4().hex}",
        },
        json={
            "email": f"cod_{uuid.uuid4().hex[:8]}@example.com",
            "phone": "09171234567",
            "full_name": "High Ticket Buyer",
            "fulfillment_method": "lbc",
            "payment_channel": "cod",
            "address": make_sample_address(),
        },
    )
    assert order_res.status_code == 400
    assert "COD is unavailable" in order_res.json()["detail"]


@pytest.mark.asyncio
async def test_idempotent_guest_checkout_prevents_duplicates(client):
    """Ensure retrying checkout with the same Idempotency-Key returns the original order."""
    session_token = f"test_idem_{uuid.uuid4().hex}"
    idempotency_key = f"idem_{uuid.uuid4().hex}"
    standee_id = await get_variant_id_by_sku(client, "VP-STND-LYRA")  # PHP 450.00

    await client.post(
        "/api/v1/cart/items",
        headers={"X-Session-Token": session_token},
        json={"variant_id": standee_id, "qty": 1, "is_selected": True},
    )

    payload = {
        "email": f"guest_{uuid.uuid4().hex[:8]}@example.com",
        "phone": "09171234567",
        "full_name": "Retry Buyer",
        "fulfillment_method": "jnt",
        "payment_channel": "gcash",
        "address": make_sample_address(),
    }
    headers = {
        "X-Session-Token": session_token,
        "Idempotency-Key": idempotency_key,
    }

    first_res = await client.post("/api/v1/orders", headers=headers, json=payload)
    second_res = await client.post("/api/v1/orders", headers=headers, json=payload)

    assert first_res.status_code == 200
    assert second_res.status_code == 200
    assert first_res.json()["order_no"] == second_res.json()["order_no"]
    assert first_res.json()["payment_ref"] == second_res.json()["payment_ref"]


@pytest.mark.asyncio
async def test_full_webhook_state_machine_and_erp_outbox(client):
    """Verify order transitions from Pending Payment -> Paid -> Packing -> Shipped -> Delivered."""
    session_token = f"test_flow_{uuid.uuid4().hex}"
    sealed_box_id = await get_variant_id_by_sku(client, "VP-CCS-SEALED")  # PHP 480.00

    await client.post(
        "/api/v1/cart/items",
        headers={"X-Session-Token": session_token},
        json={"variant_id": sealed_box_id, "qty": 1, "is_selected": True},
    )

    # 1. Place guest order using GCash + LBC (480 + 165 = 645.00)
    create_res = await client.post(
        "/api/v1/orders",
        headers={
            "X-Session-Token": session_token,
            "Idempotency-Key": f"idem_{uuid.uuid4().hex}",
        },
        json={
            "email": f"flow_{uuid.uuid4().hex[:8]}@example.com",
            "phone": "09171234567",
            "full_name": "Webhook Tester",
            "fulfillment_method": "lbc",
            "payment_channel": "gcash",
            "address": make_sample_address(),
        },
    )
    assert create_res.status_code == 200
    order = create_res.json()
    order_no = order["order_no"]
    payment_ref = order["payment_ref"]
    assert order["status"] == "pending_payment"
    assert order["grand_total_php"] == "645.00"

    # 2. Simulate payment gateway webhook confirming GCash payment
    pay_res = await client.post(
        "/api/v1/webhooks/payments/simulator",
        json={"provider_ref": payment_ref, "status": "paid"},
    )
    assert pay_res.status_code == 200
    assert pay_res.json()["new_status"] == "paid"

    # Verify a pending ERP outbox event was enqueued upon payment confirmation
    outbox_before = (await client.get("/api/v1/outbox")).json()
    matching_before = [ev for ev in outbox_before if ev["payload"].get("order_no") == order_no]
    assert len(matching_before) == 1
    assert matching_before[0]["status"] == "pending"

    # 3. Simulate ERP outbox sync completion, warehouse packing, and waybill booking
    pack_res = await client.post(f"/api/v1/orders/{order_no}/simulate-pack")
    assert pack_res.status_code == 200
    pack_data = pack_res.json()
    waybill_no = pack_data["waybill_no"]
    assert pack_data["status"] == "packing"
    assert pack_data["erp_order_id"].startswith("SO-")

    # Verify outbox event transitioned to synced
    outbox_after = (await client.get("/api/v1/outbox")).json()
    matching_after = [ev for ev in outbox_after if ev["payload"].get("order_no") == order_no]
    assert matching_after[0]["status"] == "synced"

    # 4. Simulate PH courier pickup (in_transit) and final delivery webhooks
    transit_res = await client.post(
        "/api/v1/webhooks/couriers/simulator",
        json={
            "waybill_no": waybill_no,
            "normalized_status": "in_transit",
            "location": "Laguna Sorting Hub",
            "description": "Departed Mandaluyong hub for Laguna",
        },
    )
    assert transit_res.status_code == 200
    assert transit_res.json()["order_status"] == "shipped"

    deliver_res = await client.post(
        "/api/v1/webhooks/couriers/simulator",
        json={
            "waybill_no": waybill_no,
            "normalized_status": "delivered",
            "location": "Biñan City, Laguna",
            "description": "Parcel delivered and received",
        },
    )
    assert deliver_res.status_code == 200
    assert deliver_res.json()["order_status"] == "delivered"

    # 5. Confirm the order appears under the Completed tab with all 3 tracking checkpoints
    completed_orders = (await client.get("/api/v1/orders?tab=completed")).json()
    completed_match = next(o for o in completed_orders if o["order_no"] == order_no)
    assert completed_match["erp_sync_status"] == "synced"
    assert len(completed_match["shipment"]["events"]) == 3