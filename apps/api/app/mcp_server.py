from fastmcp import FastMCP
from sqlalchemy import or_, select
from sqlalchemy.orm import selectinload

from app.db import AsyncSessionLocal
from app.models import Order, ProductTemplate, ProductVariant, Shipment

# Initialize FastMCP server layered on top of the decoupled commerce database
mcp = FastMCP("VaultPull Commerce MCP")


@mcp.tool()
async def search_catalog(query: str, only_in_stock: bool = False) -> list[dict]:
    """Search collectibles by title, franchise, SKU, or barcode for CS and AI triage."""
    async with AsyncSessionLocal() as db:
        stmt = (
            select(ProductVariant)
            .options(selectinload(ProductVariant.template))
            .join(ProductTemplate)
            .where(
                or_(
                    ProductTemplate.name.ilike(f"%{query}%"),
                    ProductTemplate.franchise.ilike(f"%{query}%"),
                    ProductVariant.sku.ilike(f"%{query}%"),
                    ProductVariant.barcode == query,
                )
            )
            .limit(10)
        )
        variants = (await db.execute(stmt)).scalars().all()
        results = []
        for v in variants:
            if only_in_stock and v.free_qty <= 0 and not v.allow_preorder:
                continue
            results.append(
                {
                    "title": v.template.name,
                    "variant": v.variant_label,
                    "sku": v.sku,
                    "barcode": v.barcode,
                    "price_php": str(v.price_php),
                    "free_qty": v.free_qty,
                    "allow_preorder": v.allow_preorder,
                    "eta_label": v.eta_label,
                }
            )
        return results


@mcp.tool()
async def get_order_status(order_no: str) -> dict:
    """Retrieve decoupled order status, VAT totals, payment state, and ERP sync state."""
    async with AsyncSessionLocal() as db:
        order = (
            await db.execute(
                select(Order)
                .options(selectinload(Order.payments), selectinload(Order.shipments))
                .where(Order.order_no == order_no)
            )
        ).scalar_one_or_none()
        if not order:
            return {"error": f"Order {order_no} not found"}
        return {
            "order_no": order.order_no,
            "status": order.status.value,
            "grand_total_php": str(order.grand_total_php),
            "erp_sync_status": order.erp_sync_status.value,
            "payment_status": order.payments[0].status if order.payments else "unpaid",
            "waybill_no": order.shipments[0].waybill_no if order.shipments else None,
        }


@mcp.tool()
async def get_tracking_timeline(waybill_no: str) -> dict:
    """Return normalized PH courier checkpoints for a given shipment waybill."""
    async with AsyncSessionLocal() as db:
        shipment = (
            await db.execute(
                select(Shipment)
                .options(selectinload(Shipment.events))
                .where(Shipment.waybill_no == waybill_no)
            )
        ).scalar_one_or_none()
        if not shipment:
            return {"error": f"Waybill {waybill_no} not found"}
        return {
            "waybill_no": shipment.waybill_no,
            "courier": shipment.courier,
            "current_status": shipment.current_status,
            "timeline": [
                {
                    "timestamp": e.event_at.isoformat(),
                    "status": e.normalized_status,
                    "location": e.location,
                    "description": e.description,
                }
                for e in sorted(shipment.events, key=lambda x: x.event_at, reverse=True)
            ],
        }


if __name__ == "__main__":
    # Start FastMCP over stdio or HTTP transport depending on client integration
    mcp.run()