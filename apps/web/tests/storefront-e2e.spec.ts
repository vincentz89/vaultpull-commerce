import { expect, test } from "@playwright/test";

test("completes full decoupled PH guest checkout and webhook lifecycle", async ({ page }) => {
  // 1. Load storefront home and verify grouped catalog cards render
  await page.goto("/");
  const productCard = page
    .getByRole("button", { name: /Cyber Chibi Squad Blind Box Vol\. 1/i })
    .first();
  await expect(productCard).toBeVisible();

  // 2. Open Shopee-style bottom-sheet variant picker and jump straight to Buy Now
  await productCard.click();
  await page.getByRole("button", { name: "Sealed Blind Box (1 Random)" }).click();
  await page.getByRole("button", { name: "Buy Now" }).click();

  // 3. Verify frictionless single-page Guest Checkout loads with zero login wall
  await expect(page.getByRole("heading", { name: "Guest Checkout" })).toBeVisible();
  await expect(page.getByText("No Login Required")).toBeVisible();

  // 4. Submit guest order using default PH address and GCash payment channel
  await page.getByRole("button", { name: "Place Order" }).click();
  await expect(page.getByRole("heading", { name: "My Orders" })).toBeVisible();

  // 5. Simulate GCash payment webhook -> transitions order to To Ship tab
  await page.getByRole("button", { name: /Simulate GCASH Paid/i }).first().click();
  await expect(page.getByRole("button", { name: /Simulate ERP Sync & Pack/i }).first()).toBeVisible();

  // 6. Simulate ERP outbox sync, warehouse packing, and courier waybill booking
  await page.getByRole("button", { name: /Simulate ERP Sync & Pack/i }).first().click();
  await expect(page.getByRole("button", { name: /Simulate Courier Pickup/i }).first()).toBeVisible();

  // 7. Simulate courier pickup -> transitions order to To Receive tab
  await page.getByRole("button", { name: /Simulate Courier Pickup/i }).first().click();
  await expect(page.getByRole("button", { name: /Simulate Delivered/i }).first()).toBeVisible();

  // 8. Simulate final delivery -> transitions order to Completed tab with tracking timeline
  await page.getByRole("button", { name: /Simulate Delivered/i }).first().click();
  await expect(page.getByText("Delivered and signed by recipient").first()).toBeVisible();

  // 9. Open the ERP Sync tab and verify outbox events are visible
  await page.getByRole("button", { name: "ERP Sync" }).click();
  await expect(page.getByRole("heading", { name: /ERP Outbox Events/i })).toBeVisible();
});