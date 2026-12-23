import asyncio
import json
from fastmcp import Client
from sqlalchemy import desc, select
from sqlalchemy.orm import selectinload

from app.db import AsyncSessionLocal, engine
from app.mcp_server import mcp
from app.models import Order


def extract_tool_output(result):
    """Normalize FastMCP tool response payloads across minor client versions."""
    if hasattr(result, "data") and result.data is not None:
        return result.data
    content = getattr(result, "content", result)
    if isinstance(content, list) and content and hasattr(content[0], "text"):
        try:
            return json.loads(content[0].text)
        except json.JSONDecodeError:
            return content[0].text
    return content


async def main() -> None:
    """Connect to the FastMCP server in-memory and invoke all commerce lookup tools."""
    # Fetch the most recent order and waybill from Postgres for live tool verification
    async with AsyncSessionLocal() as db:
        latest_order = (
            await db.execute(
                select(Order)
                .options(selectinload(Order.shipments))
                .order_by(desc(Order.created_at))
                .limit(1)
            )
        ).scalar_one_or_none()

    async with Client(mcp) as client:
        # 1. Verify all registered MCP tools are discoverable
        tools = await client.list_tools()
        print("Registered FastMCP tools:", [t.name for t in tools])

        # 2. Test catalog search tool by keyword
        catalog_res = await client.call_tool(
            "search_catalog", {"query": "Cyber", "only_in_stock": True}
        )
        print("\n[search_catalog('Cyber')]:")
        print(json.dumps(extract_tool_output(catalog_res), indent=2))

        # 3. Test order status and courier tracking timeline tools if an order exists
        if latest_order:
            order_res = await client.call_tool(
                "get_order_status", {"order_no": latest_order.order_no}
            )
            print(f"\n[get_order_status('{latest_order.order_no}')]:")
            print(json.dumps(extract_tool_output(order_res), indent=2))

            if latest_order.shipments:
                waybill = latest_order.shipments[0].waybill_no
                track_res = await client.call_tool(
                    "get_tracking_timeline", {"waybill_no": waybill}
                )
                print(f"\n[get_tracking_timeline('{waybill}')]:")
                print(json.dumps(extract_tool_output(track_res), indent=2))
            else:
                print("\nNo waybill yet on the latest order. Run Pytest or click 'Simulate ERP Sync & Pack' first.")
        else:
            print("\nNo orders in DB yet. Run Pytest first to generate a sample order and waybill.")

    await engine.dispose()


if __name__ == "__main__":
    asyncio.run(main())