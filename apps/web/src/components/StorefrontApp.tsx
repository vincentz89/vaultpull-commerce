"use client";

import { useCallback, useEffect, useMemo, useState } from "react";
import {
  AlertTriangle,
  Bell,
  CheckCircle2,
  ClipboardList,
  Grid2X2,
  Home,
  Minus,
  PackageCheck,
  Plus,
  Search,
  ShieldCheck,
  ShoppingCart,
  Trash2,
  Truck,
  User,
  X,
} from "lucide-react";
import {
  apiFetch,
  type CartResponse,
  type OrderRecord,
  type OutboxRecord,
  type PHRegion,
  type ProductCard,
  type Variant,
} from "@/lib/api";

type ScreenTab = "home" | "categories" | "cart" | "checkout" | "orders" | "me";
type OrderTab = "to_pay" | "to_ship" | "to_receive" | "completed";

const CATEGORIES = [
  { slug: "all", label: "All" },
  { slug: "blindboxes", label: "Blind Boxes" },
  { slug: "figures", label: "Figures" },
  { slug: "plushies", label: "Plushies" },
  { slug: "standees", label: "Standees" },
];

const SHIPPING_OPTIONS = [
  { id: "jnt", label: "J&T Express", eta: "2-4 days", fee: 95 },
  { id: "lbc", label: "LBC Express", eta: "2-3 days", fee: 165 },
  { id: "sameday_ncr", label: "Same-Day NCR / Laguna", eta: "Today (cutoff 3PM)", fee: 180 },
  { id: "warehouse_pickup", label: "Warehouse Pickup", eta: "Mandaluyong Hub", fee: 0 },
];

// Format numeric strings into Philippine Peso display format
function formatPHP(value: string | number): string {
  return `₱${Number(value).toLocaleString("en-PH", {
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
  })}`;
}

export default function StorefrontApp() {
  // Navigation, pricing mode, and feedback banner state
  const [activeTab, setActiveTab] = useState<ScreenTab>("home");
  const [isB2BMode, setIsB2BMode] = useState(false);
  const [toast, setToast] = useState<string | null>(null);

  // Catalog search, filter, and variant modal state
  const [products, setProducts] = useState<ProductCard[]>([]);
  const [searchQuery, setSearchQuery] = useState("");
  const [selectedCategory, setSelectedCategory] = useState("all");
  const [activeProduct, setActiveProduct] = useState<ProductCard | null>(null);
  const [selectedVariant, setSelectedVariant] = useState<Variant | null>(null);
  const [sheetQty, setSheetQty] = useState(1);
  const [restockContact, setRestockContact] = useState("");

  // Cart, PH locations, orders, and ERP outbox state
  const [cart, setCart] = useState<CartResponse>({
    items: [],
    selected_count: 0,
    subtotal_php: "0.00",
    promo_discount_php: "0.00",
    estimated_total_php: "0.00",
  });
  const [locations, setLocations] = useState<PHRegion[]>([]);
  const [orders, setOrders] = useState<OrderRecord[]>([]);
  const [orderTab, setOrderTab] = useState<OrderTab>("to_pay");
  const [outbox, setOutbox] = useState<OutboxRecord[]>([]);

  // Single-page PH guest checkout form state
  const [guestName, setGuestName] = useState("Juan Dela Cruz");
  const [guestEmail, setGuestEmail] = useState("juan.collector@example.com");
  const [guestPhone, setGuestPhone] = useState("09171234567");
  const [regionIdx, setRegionIdx] = useState(0);
  const [provinceIdx, setProvinceIdx] = useState(0);
  const [cityIdx, setCityIdx] = useState(0);
  const [barangay, setBarangay] = useState("");
  const [streetLine, setStreetLine] = useState("Unit 4B Sample Street");
  const [landmark, setLandmark] = useState("Near Pavilion Mall");
  const [fulfillmentMethod, setFulfillmentMethod] = useState("jnt");
  const [paymentChannel, setPaymentChannel] = useState("gcash");
  const [isSubmitting, setIsSubmitting] = useState(false);

  // Display a short auto-dismissing status banner
  const showToast = useCallback((message: string) => {
    setToast(message);
    setTimeout(() => setToast(null), 3200);
  }, []);

  // Fetch grouped catalog cards from FastAPI using search and category filters
  const loadProducts = useCallback(async () => {
    const params = new URLSearchParams();
    if (searchQuery.trim()) params.set("q", searchQuery.trim());
    if (selectedCategory !== "all") params.set("category", selectedCategory);
    const data = await apiFetch<ProductCard[]>(`/api/v1/products?${params.toString()}`);
    setProducts(data);
  }, [searchQuery, selectedCategory]);

  // Fetch session cart with live selective-checkout totals and B2G1 promo discount
  const loadCart = useCallback(async () => {
    const data = await apiFetch<CartResponse>("/api/v1/cart");
    setCart(data);
  }, []);

  // Fetch decoupled orders filtered by Shopee-style status tab
  const loadOrders = useCallback(async (tab: OrderTab) => {
    const data = await apiFetch<OrderRecord[]>(`/api/v1/orders?tab=${tab}`);
    setOrders(data);
  }, []);

  // Fetch transactional ERP outbox queue for live decoupling demonstrations
  const loadOutbox = useCallback(async () => {
    const data = await apiFetch<OutboxRecord[]>("/api/v1/outbox");
    setOutbox(data);
  }, []);

  // Load initial catalog, cart, and Philippine cascading location dataset on mount
  useEffect(() => {
    loadProducts().catch((e) => showToast(e.message));
    loadCart().catch(() => {});
    apiFetch<PHRegion[]>("/api/v1/locations/ph")
      .then((locs) => {
        setLocations(locs);
        const defaultBrgy = locs[0]?.provinces[0]?.cities[0]?.barangays[0] || "";
        setBarangay(defaultBrgy);
      })
      .catch(() => {});
  }, [loadProducts, loadCart, showToast]);

  // Refresh orders and outbox whenever the user opens the Orders or Me tabs
  useEffect(() => {
    if (activeTab === "orders") {
      loadOrders(orderTab).catch((e) => showToast(e.message));
      loadOutbox().catch(() => {});
    }
    if (activeTab === "me") {
      loadOutbox().catch(() => {});
    }
  }, [activeTab, orderTab, loadOrders, loadOutbox, showToast]);

  // Resolve current cascading Region -> Province -> City -> Barangay selections
  const currentRegion = locations[regionIdx];
  const currentProvince = currentRegion?.provinces[provinceIdx];
  const currentCity = currentProvince?.cities[cityIdx];

  const selectedShipping = useMemo(
    () => SHIPPING_OPTIONS.find((s) => s.id === fulfillmentMethod) || SHIPPING_OPTIONS[0],
    [fulfillmentMethod]
  );

  const checkoutGrandTotal = Number(cart.estimated_total_php) + selectedShipping.fee;
  const isCodBlocked = checkoutGrandTotal > 3000;

  // Automatically switch off COD if high-ticket collectibles exceed the PHP 3,000 threshold
  useEffect(() => {
    if (isCodBlocked && paymentChannel === "cod") {
      setPaymentChannel("gcash");
    }
  }, [isCodBlocked, paymentChannel]);

  // Open the variant picker sheet/modal for a selected product card
  const openVariantSheet = (product: ProductCard) => {
    setActiveProduct(product);
    setSelectedVariant(product.variants[0] || null);
    setSheetQty(1);
    setRestockContact("");
  };

  // Add chosen variant to cart and optionally jump straight to single-page checkout
  const handleAddToCart = async (goToCheckout = false) => {
    if (!selectedVariant) return;
    try {
      await apiFetch("/api/v1/cart/items", {
        method: "POST",
        body: JSON.stringify({
          variant_id: selectedVariant.id,
          qty: sheetQty,
          is_selected: true,
        }),
      });
      await loadCart();
      setActiveProduct(null);
      if (goToCheckout) {
        setActiveTab("checkout");
      } else {
        showToast("Added to cart");
      }
    } catch (e) {
      showToast(e instanceof Error ? e.message : "Unable to add item");
    }
  };

  // Register a restock alert for sold-out collectible variants
  const handleRestockSubscribe = async () => {
    if (!selectedVariant || !restockContact.trim()) return;
    try {
      await apiFetch("/api/v1/restock-alerts", {
        method: "POST",
        body: JSON.stringify({
          variant_id: selectedVariant.id,
          contact: restockContact.trim(),
        }),
      });
      setRestockContact("");
      showToast("Restock alert saved");
    } catch (e) {
      showToast(e instanceof Error ? e.message : "Failed to save alert");
    }
  };

  // Update quantity or selective-checkout checkbox on a cart row
  const handleUpdateCartRow = async (variantId: number, qty: number, isSelected: boolean) => {
    try {
      await apiFetch("/api/v1/cart/items", {
        method: "POST",
        body: JSON.stringify({ variant_id: variantId, qty, is_selected: isSelected }),
      });
      await loadCart();
    } catch (e) {
      showToast(e instanceof Error ? e.message : "Update failed");
    }
  };

  // Delete an item from the active session cart
  const handleDeleteCartRow = async (itemId: number) => {
    await apiFetch(`/api/v1/cart/items/${itemId}`, { method: "DELETE" });
    await loadCart();
  };

  // Submit an idempotent guest order with PH address and payment intent
  const handlePlaceOrder = async () => {
    if (!currentRegion || !currentProvince || !currentCity) return;
    setIsSubmitting(true);
    try {
      const idempotencyKey = `ord_${crypto.randomUUID()}`;
      const created = await apiFetch<{ order_no: string; status: string }>("/api/v1/orders", {
        method: "POST",
        headers: { "Idempotency-Key": idempotencyKey },
        body: JSON.stringify({
          email: guestEmail,
          phone: guestPhone,
          full_name: guestName,
          fulfillment_method: fulfillmentMethod,
          payment_channel: paymentChannel,
          address: {
            recipient_name: guestName,
            phone: guestPhone,
            region: currentRegion.region,
            province: currentProvince.province,
            city_municipality: currentCity.city,
            barangay: barangay || currentCity.barangays[0],
            street_line: streetLine,
            landmark,
            postal_code: currentCity.postal_code,
          },
        }),
      });
      await loadCart();
      const targetTab: OrderTab = created.status === "paid" ? "to_ship" : "to_pay";
      setOrderTab(targetTab);
      setActiveTab("orders");
      await loadOrders(targetTab);
      await loadOutbox();
      showToast(`Order ${created.order_no} placed`);
    } catch (e) {
      showToast(e instanceof Error ? e.message : "Checkout failed");
    } finally {
      setIsSubmitting(false);
    }
  };

  // Trigger simulated PH e-wallet payment confirmation webhook
  const simulatePaymentPaid = async (providerRef: string) => {
    await apiFetch("/api/v1/webhooks/payments/simulator", {
      method: "POST",
      body: JSON.stringify({ provider_ref: providerRef, status: "paid" }),
    });
    setOrderTab("to_ship");
    await loadOrders("to_ship");
    await loadOutbox();
    showToast("Payment webhook processed — moved to To Ship");
  };

  // Trigger simulated ERP outbox sync completion, warehouse pack, and waybill booking
  const simulateWarehousePack = async (orderNo: string) => {
    const res = await apiFetch<{ waybill_no: string; erp_order_id: string }>(
      `/api/v1/orders/${orderNo}/simulate-pack`,
      { method: "POST" }
    );
    await loadOrders(orderTab);
    await loadOutbox();
    showToast(`Synced ${res.erp_order_id} • Waybill ${res.waybill_no}`);
  };

  // Trigger simulated PH courier webhook progression (in transit or delivered)
  const simulateCourierEvent = async (
    waybillNo: string,
    status: "in_transit" | "delivered",
    location: string,
    description: string
  ) => {
    await apiFetch("/api/v1/webhooks/couriers/simulator", {
      method: "POST",
      body: JSON.stringify({
        waybill_no: waybillNo,
        normalized_status: status,
        location,
        description,
      }),
    });
    const nextTab: OrderTab = status === "delivered" ? "completed" : "to_receive";
    setOrderTab(nextTab);
    await loadOrders(nextTab);
    showToast(`Courier updated: ${status.replaceAll("_", " ")}`);
  };

  const navItems = [
    { id: "home", label: "Home", icon: Home },
    { id: "categories", label: "Categories", icon: Grid2X2 },
    { id: "cart", label: "Cart", icon: ShoppingCart },
    { id: "orders", label: "Orders", icon: ClipboardList },
    { id: "me", label: "ERP Sync", icon: User },
  ] as const;

  return (
    <div className="min-h-screen bg-[#F5F6FA] flex flex-col text-slate-900 pb-20 md:pb-0">
      {/* DESKTOP TOP UTILITY STRIP (Shopee/Lazada PH Pattern) */}
      <div className="hidden md:block bg-[#1E2154] text-indigo-100 text-[11px] border-b border-white/10">
        <div className="max-w-7xl mx-auto px-6 py-1.5 flex items-center justify-between">
          <div className="flex items-center gap-4">
            <span className="flex items-center gap-1">
              <ShieldCheck className="w-3.5 h-3.5 text-emerald-400" />
              100% Authentic Collectibles
            </span>
            <span className="text-indigo-300/60">|</span>
            <span>Nationwide PH Shipping (J&amp;T • LBC • Same-Day NCR/Laguna)</span>
            <span className="text-indigo-300/60">|</span>
            <span>12% PH VAT Inclusive</span>
          </div>
          <div className="flex items-center gap-3">
            <span className="text-indigo-200">
              Pricing Tier:{" "}
              <strong className="text-white">{isB2BMode ? "B2B Reseller" : "B2C Retail"}</strong>
            </span>
          </div>
        </div>
      </div>

      {/* STICKY BRAND HEADER — Mobile Compact / Desktop Full-Width E-Commerce Bar */}
      <header className="sticky top-0 z-30 bg-[#292C6A] text-white shadow-md">
        <div className="max-w-7xl mx-auto px-4 md:px-6 py-3">
          <div className="flex items-center justify-between gap-4">
            {/* Brand Logo */}
            <button
              type="button"
              onClick={() => setActiveTab("home")}
              className="flex items-center gap-2.5 text-left shrink-0 cursor-pointer"
            >
              <div className="w-8 h-8 md:w-9 md:h-9 rounded-lg bg-white text-[#292C6A] font-black text-sm md:text-base flex items-center justify-center shadow-xs">
                VP
              </div>
              <div>
                <p className="font-bold text-sm md:text-base leading-none tracking-wide">
                  VAULTPULL PH
                </p>
                <p className="text-[10px] md:text-[11px] text-indigo-200 mt-0.5">
                  Decoupled PWA Sandbox
                </p>
              </div>
            </button>

            {/* Desktop Wide Search Bar */}
            <div className="hidden md:block flex-1 max-w-xl">
              <div className="relative">
                <Search className="w-4 h-4 text-slate-400 absolute left-3.5 top-2.5" />
                <input
                  type="search"
                  value={searchQuery}
                  onChange={(e) => {
                    setSearchQuery(e.target.value);
                    if (activeTab !== "home") setActiveTab("home");
                  }}
                  placeholder="Search figures, blind boxes, plushies..."
                  className="w-full bg-white text-slate-900 text-sm rounded-lg pl-10 pr-4 py-2 focus:outline-none focus:ring-2 focus:ring-indigo-300 shadow-xs"
                />
              </div>
            </div>

            {/* Desktop Navigation Links + B2B Toggle + Cart */}
            <div className="hidden md:flex items-center gap-1.5">
              {navItems
                .filter((n) => n.id !== "cart")
                .map((nav) => {
                  const Icon = nav.icon;
                  const isActive = activeTab === nav.id;
                  return (
                    <button
                      key={nav.id}
                      onClick={() => setActiveTab(nav.id)}
                      className={`flex items-center gap-1.5 px-3 py-2 rounded-lg text-xs font-semibold transition cursor-pointer ${
                        isActive
                          ? "bg-white/20 text-white"
                          : "text-indigo-100 hover:bg-white/10 hover:text-white"
                      }`}
                    >
                      <Icon className="w-4 h-4" />
                      <span>{nav.label}</span>
                    </button>
                  );
                })}

              <button
                onClick={() => setIsB2BMode((prev) => !prev)}
                className={`ml-1 text-xs font-semibold px-3 py-1.5 rounded-full border transition cursor-pointer ${
                  isB2BMode
                    ? "bg-amber-400 text-slate-900 border-amber-300"
                    : "bg-white/10 text-white border-white/25 hover:bg-white/20"
                }`}
              >
                {isB2BMode ? "B2B Reseller" : "B2C Retail"}
              </button>

              <button
                onClick={() => setActiveTab("cart")}
                aria-label="Cart"
                className={`ml-1 relative flex items-center gap-1.5 px-3.5 py-2 rounded-lg text-xs font-bold transition cursor-pointer ${
                  activeTab === "cart" || activeTab === "checkout"
                    ? "bg-white text-[#292C6A]"
                    : "bg-white/15 text-white hover:bg-white/25"
                }`}
              >
                <ShoppingCart className="w-4 h-4" />
                <span>Cart</span>
                {cart.items.length > 0 && (
                  <span className="bg-rose-600 text-white text-[10px] font-bold px-1.5 py-0.5 rounded-full leading-none">
                    {cart.items.length}
                  </span>
                )}
              </button>
            </div>

            {/* Mobile B2B Toggle */}
            <button
              onClick={() => setIsB2BMode((prev) => !prev)}
              className={`md:hidden text-[11px] font-semibold px-2.5 py-1 rounded-full border transition ${
                isB2BMode
                  ? "bg-amber-400 text-slate-900 border-amber-300"
                  : "bg-white/10 text-white border-white/25"
              }`}
            >
              {isB2BMode ? "B2B Reseller" : "B2C Retail"}
            </button>
          </div>

          {/* Mobile Search Bar (shown on Home tab) */}
          {activeTab === "home" && (
            <div className="relative mt-2.5 md:hidden">
              <Search className="w-4 h-4 text-slate-400 absolute left-3 top-2.5" />
              <input
                type="search"
                value={searchQuery}
                onChange={(e) => setSearchQuery(e.target.value)}
                placeholder="Search figures, blind boxes, plushies..."
                className="w-full bg-white text-slate-900 text-sm rounded-lg pl-9 pr-3 py-2 focus:outline-none"
              />
            </div>
          )}
        </div>
      </header>

      {/* Floating toast notification */}
      {toast && (
        <div className="fixed top-20 left-1/2 -translate-x-1/2 z-50 bg-slate-900 text-white text-xs md:text-sm font-medium px-4 py-2.5 rounded-full shadow-lg">
          {toast}
        </div>
      )}

      {/* MAIN CONTENT SHELL */}
      <div className="w-full max-w-7xl mx-auto px-3 md:px-6 py-4 md:py-6 flex-1">
        {/* SCREEN 1: HOME & DISCOVERY */}
        {activeTab === "home" && (
          <main className="space-y-4 md:space-y-6">
            {/* Buy 2 Get 1 Promo Hero Banner */}
            <div className="rounded-2xl bg-gradient-to-r from-[#292C6A] via-[#3730A3] to-[#4F46E5] text-white p-4 md:p-7 shadow-sm flex flex-col md:flex-row md:items-center md:justify-between gap-4">
              <div className="space-y-1.5">
                <span className="inline-block text-[10px] md:text-xs font-bold uppercase tracking-wider bg-white/20 px-2.5 py-0.5 rounded-full">
                  Live Promo Engine
                </span>
                <h1 className="font-bold text-base md:text-2xl leading-tight">
                  Buy 2 Get 1 FREE on Tagged Collectibles
                </h1>
                <p className="text-xs md:text-sm text-indigo-100 max-w-xl">
                  Mix and match 3 B2G1 items — cheapest unit auto-deducts in Cart.
                </p>
              </div>
              <div className="hidden md:flex items-center gap-3 bg-white/10 border border-white/20 rounded-xl px-4 py-3 backdrop-blur-xs shrink-0">
                <div className="text-right">
                  <p className="text-[11px] uppercase tracking-wider text-indigo-200 font-semibold">
                    Guest Checkout Ready
                  </p>
                  <p className="text-sm font-bold text-white">GCash • Maya • QR Ph • COD</p>
                </div>
              </div>
            </div>

            {/* Category Filter Pills + Count */}
            <div className="flex items-center justify-between gap-3">
              <div className="flex gap-2 overflow-x-auto pb-1">
                {CATEGORIES.map((cat) => (
                  <button
                    key={cat.slug}
                    onClick={() => setSelectedCategory(cat.slug)}
                    className={`px-3.5 py-1.5 md:px-4 md:py-2 rounded-full text-xs md:text-sm font-semibold whitespace-nowrap transition cursor-pointer ${
                      selectedCategory === cat.slug
                        ? "bg-[#292C6A] text-white shadow-xs"
                        : "bg-white text-slate-700 border border-slate-200 hover:border-[#292C6A]"
                    }`}
                  >
                    {cat.label}
                  </button>
                ))}
              </div>
              <p className="hidden md:block text-xs text-slate-500 shrink-0">
                Showing <strong className="text-slate-800">{products.length}</strong> collectibles
              </p>
            </div>

            {/* Responsive Product Grid: 2 cols mobile -> 3 cols tablet -> 4 cols desktop */}
            <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-4 gap-2.5 md:gap-5">
              {products.map((product) => {
                const hasPreorder = product.variants.some((v) => v.effective_ribbon === "preorder");
                const hasLowStock = product.variants.some((v) => v.low_stock_alert);
                const minDisplayPrice = isB2BMode
                  ? Math.min(
                      ...product.variants.map((v) => Number(v.b2b_price_php || v.price_php))
                    )
                  : Number(product.min_price_php);

                return (
                  <button
                    key={product.id}
                    onClick={() => openVariantSheet(product)}
                    className="group bg-white rounded-xl md:rounded-2xl overflow-hidden border border-slate-200/80 text-left flex flex-col shadow-xs hover:shadow-md hover:border-[#292C6A] hover:-translate-y-0.5 transition-all cursor-pointer"
                  >
                    <div className="relative aspect-square bg-slate-100 w-full overflow-hidden">
                      <img
                        src={product.image_url || "https://placehold.co/400x400"}
                        alt={product.name}
                        loading="lazy"
                        className="w-full h-full object-cover group-hover:scale-105 transition-transform duration-300"
                      />
                      {hasPreorder && (
                        <span className="absolute top-2 left-2 bg-[#A433E1] text-white text-[10px] font-bold px-2 py-0.5 rounded shadow-xs">
                          Pre-Order
                        </span>
                      )}
                      {product.promo_tags.includes("b2g1") && (
                        <span className="absolute top-2 right-2 bg-emerald-600 text-white text-[10px] font-bold px-1.5 py-0.5 rounded shadow-xs">
                          B2G1
                        </span>
                      )}
                    </div>
                    <div className="p-2.5 md:p-4 flex-1 flex flex-col justify-between">
                      <div>
                        <p className="text-[10px] md:text-[11px] font-semibold uppercase tracking-wide text-indigo-700">
                          {product.franchise}
                        </p>
                        <h2 className="text-xs md:text-sm font-semibold text-slate-900 line-clamp-2 mt-1 leading-snug">
                          {product.name}
                        </h2>
                      </div>
                      <div className="mt-3 pt-2 border-t border-slate-100">
                        <div className="flex items-baseline gap-1.5">
                          <span className="text-sm md:text-base font-bold text-[#292C6A]">
                            {formatPHP(minDisplayPrice)}
                          </span>
                          {isB2BMode && (
                            <span className="text-[10px] font-bold bg-amber-100 text-amber-800 px-1.5 py-0.5 rounded">
                              B2B
                            </span>
                          )}
                        </div>
                        <div className="flex items-center justify-between mt-1.5">
                          <span className="text-[10px] md:text-xs text-slate-500">
                            {product.variants.length} options
                          </span>
                          {hasLowStock && (
                            <span className="text-[10px] md:text-xs font-semibold text-rose-600">
                              Low stock
                            </span>
                          )}
                        </div>
                      </div>
                    </div>
                  </button>
                );
              })}
            </div>
          </main>
        )}

        {/* SCREEN 2: CATEGORIES */}
        {activeTab === "categories" && (
          <main className="space-y-4">
            <h1 className="font-bold text-base md:text-xl text-[#292C6A]">Browse Categories</h1>
            <div className="grid grid-cols-2 md:grid-cols-4 gap-3 md:gap-5">
              {CATEGORIES.filter((c) => c.slug !== "all").map((cat) => (
                <button
                  key={cat.slug}
                  onClick={() => {
                    setSelectedCategory(cat.slug);
                    setActiveTab("home");
                  }}
                  className="bg-white border border-slate-200 rounded-xl md:rounded-2xl p-4 md:p-6 text-left hover:border-[#292C6A] hover:shadow-md transition cursor-pointer"
                >
                  <p className="font-bold text-sm md:text-base text-slate-900">{cat.label}</p>
                  <p className="text-xs text-slate-500 mt-1">Tap to filter catalog</p>
                </button>
              ))}
            </div>
          </main>
        )}

        {/* SCREEN 3: CART WITH SELECTIVE CHECKBOXES & B2G1 PREVIEW */}
        {activeTab === "cart" && (
          <main className="space-y-4">
            <h1 className="font-bold text-base md:text-xl text-[#292C6A]">
              My Cart ({cart.items.length})
            </h1>

            {cart.items.length === 0 ? (
              <div className="bg-white rounded-2xl p-8 md:p-12 text-center border border-slate-200 max-w-lg mx-auto">
                <p className="text-sm md:text-base text-slate-600">Your cart is empty.</p>
                <button
                  onClick={() => setActiveTab("home")}
                  className="mt-4 bg-[#292C6A] text-white text-xs md:text-sm font-semibold px-5 py-2.5 rounded-lg hover:bg-[#1e2154] transition cursor-pointer"
                >
                  Browse Collectibles
                </button>
              </div>
            ) : (
              <div className="grid grid-cols-1 lg:grid-cols-12 gap-4 lg:gap-6 items-start">
                {/* Left: Cart Items */}
                <div className="lg:col-span-8 space-y-3">
                  {cart.items.map((item) => (
                    <div
                      key={item.id}
                      className="bg-white rounded-xl md:rounded-2xl p-3 md:p-4 border border-slate-200 flex gap-3 items-start shadow-2xs"
                    >
                      <input
                        type="checkbox"
                        checked={item.is_selected}
                        onChange={(e) =>
                          handleUpdateCartRow(item.variant_id, item.qty, e.target.checked)
                        }
                        className="mt-1 accent-[#292C6A] w-4 h-4 cursor-pointer"
                      />
                      <img
                        src={item.image_url || "https://placehold.co/120x120"}
                        alt={item.title}
                        className="w-16 h-16 md:w-20 md:h-20 rounded-lg object-cover bg-slate-100 shrink-0"
                      />
                      <div className="flex-1 min-w-0">
                        <p className="text-xs md:text-sm font-semibold line-clamp-1">
                          {item.title}
                        </p>
                        <div className="flex flex-wrap gap-1.5 mt-1">
                          <span className="inline-block text-[10px] md:text-xs bg-slate-100 text-slate-700 px-2 py-0.5 rounded">
                            {item.variant_label}
                          </span>
                          {item.is_b2g1 && (
                            <span className="inline-block text-[10px] md:text-xs bg-emerald-100 text-emerald-800 px-2 py-0.5 rounded font-semibold">
                              B2G1 Eligible
                            </span>
                          )}
                        </div>
                        <div className="flex items-center justify-between mt-3">
                          <span className="text-xs md:text-base font-bold text-[#292C6A]">
                            {formatPHP(item.price_php)}
                          </span>
                          <div className="flex items-center gap-1.5">
                            <button
                              onClick={() =>
                                item.qty > 1 &&
                                handleUpdateCartRow(item.variant_id, item.qty - 1, item.is_selected)
                              }
                              className="w-7 h-7 rounded border border-slate-300 flex items-center justify-center hover:bg-slate-50 cursor-pointer"
                            >
                              <Minus className="w-3 h-3" />
                            </button>
                            <span className="text-xs md:text-sm font-semibold w-6 text-center">
                              {item.qty}
                            </span>
                            <button
                              onClick={() =>
                                item.qty < item.max_qty &&
                                handleUpdateCartRow(item.variant_id, item.qty + 1, item.is_selected)
                              }
                              className="w-7 h-7 rounded border border-slate-300 flex items-center justify-center hover:bg-slate-50 cursor-pointer"
                            >
                              <Plus className="w-3 h-3" />
                            </button>
                            <button
                              onClick={() => handleDeleteCartRow(item.id)}
                              className="ml-2 text-slate-400 hover:text-rose-600 cursor-pointer"
                            >
                              <Trash2 className="w-4 h-4" />
                            </button>
                          </div>
                        </div>
                      </div>
                    </div>
                  ))}
                </div>

                {/* Right: Sticky Cart Summary Sidebar */}
                <div className="lg:col-span-4 lg:sticky lg:top-24 bg-white rounded-xl md:rounded-2xl p-4 md:p-5 border border-slate-200 space-y-3 shadow-xs">
                  <h2 className="text-xs md:text-sm font-bold uppercase tracking-wide text-slate-700">
                    Order Summary
                  </h2>
                  <div className="space-y-2 text-xs md:text-sm">
                    <div className="flex justify-between text-slate-600">
                      <span>Selected Subtotal</span>
                      <span>{formatPHP(cart.subtotal_php)}</span>
                    </div>
                    {Number(cart.promo_discount_php) > 0 && (
                      <div className="flex justify-between text-emerald-700 font-semibold">
                        <span>Buy 2 Get 1 Promo Applied</span>
                        <span>-{formatPHP(cart.promo_discount_php)}</span>
                      </div>
                    )}
                  </div>
                  <div className="pt-3 border-t border-slate-100 flex lg:flex-col justify-between items-center lg:items-stretch gap-3">
                    <div className="lg:flex lg:justify-between lg:items-baseline">
                      <p className="text-[11px] md:text-xs text-slate-500">
                        Estimated Total (VAT incl.)
                      </p>
                      <p className="text-base md:text-xl font-bold text-[#292C6A]">
                        {formatPHP(cart.estimated_total_php)}
                      </p>
                    </div>
                    <button
                      disabled={cart.selected_count === 0}
                      onClick={() => setActiveTab("checkout")}
                      className="bg-[#292C6A] hover:bg-[#1e2154] disabled:bg-slate-300 text-white text-xs md:text-sm font-bold px-5 py-3 rounded-xl transition cursor-pointer"
                    >
                      Check Out ({cart.selected_count})
                    </button>
                  </div>
                </div>
              </div>
            )}
          </main>
        )}

        {/* SCREEN 4: SINGLE-PAGE PH GUEST CHECKOUT (ZERO LOGIN WALL) */}
        {activeTab === "checkout" && (
          <main className="space-y-4">
            <div className="flex items-center justify-between">
              <h1 className="font-bold text-base md:text-xl text-[#292C6A]">Guest Checkout</h1>
              <span className="text-[10px] md:text-xs font-semibold bg-emerald-100 text-emerald-800 px-2.5 py-1 rounded-full">
                No Login Required
              </span>
            </div>

            <div className="grid grid-cols-1 lg:grid-cols-12 gap-4 lg:gap-6 items-start">
              {/* Left Column: Checkout Form Sections */}
              <div className="lg:col-span-8 space-y-4">
                {/* 1. Contact Details */}
                <section className="bg-white rounded-xl md:rounded-2xl p-4 md:p-5 border border-slate-200 space-y-3">
                  <h2 className="text-xs md:text-sm font-bold text-slate-700 uppercase">
                    1. Contact Details
                  </h2>
                  <input
                    value={guestName}
                    onChange={(e) => setGuestName(e.target.value)}
                    placeholder="Full Name"
                    className="w-full border border-slate-300 rounded-lg px-3 py-2.5 text-xs md:text-sm focus:outline-none focus:border-[#292C6A]"
                  />
                  <div className="grid grid-cols-1 sm:grid-cols-2 gap-2.5">
                    <input
                      value={guestPhone}
                      onChange={(e) => setGuestPhone(e.target.value)}
                      placeholder="0917XXXXXXX"
                      className="w-full border border-slate-300 rounded-lg px-3 py-2.5 text-xs md:text-sm focus:outline-none focus:border-[#292C6A]"
                    />
                    <input
                      type="email"
                      value={guestEmail}
                      onChange={(e) => setGuestEmail(e.target.value)}
                      placeholder="Email for tracking"
                      className="w-full border border-slate-300 rounded-lg px-3 py-2.5 text-xs md:text-sm focus:outline-none focus:border-[#292C6A]"
                    />
                  </div>
                </section>

                {/* 2. Cascading PH Delivery Address */}
                <section className="bg-white rounded-xl md:rounded-2xl p-4 md:p-5 border border-slate-200 space-y-3">
                  <h2 className="text-xs md:text-sm font-bold text-slate-700 uppercase">
                    2. PH Delivery Address
                  </h2>
                  <select
                    value={regionIdx}
                    onChange={(e) => {
                      const idx = Number(e.target.value);
                      setRegionIdx(idx);
                      setProvinceIdx(0);
                      setCityIdx(0);
                      setBarangay(locations[idx]?.provinces[0]?.cities[0]?.barangays[0] || "");
                    }}
                    className="w-full border border-slate-300 rounded-lg px-3 py-2.5 text-xs md:text-sm bg-white"
                  >
                    {locations.map((r, i) => (
                      <option key={r.region} value={i}>
                        {r.region}
                      </option>
                    ))}
                  </select>

                  <div className="grid grid-cols-1 sm:grid-cols-3 gap-2.5">
                    <select
                      value={provinceIdx}
                      onChange={(e) => {
                        const idx = Number(e.target.value);
                        setProvinceIdx(idx);
                        setCityIdx(0);
                        setBarangay(currentRegion?.provinces[idx]?.cities[0]?.barangays[0] || "");
                      }}
                      className="w-full border border-slate-300 rounded-lg px-3 py-2.5 text-xs md:text-sm bg-white"
                    >
                      {currentRegion?.provinces.map((p, i) => (
                        <option key={p.province} value={i}>
                          {p.province}
                        </option>
                      ))}
                    </select>

                    <select
                      value={cityIdx}
                      onChange={(e) => {
                        const idx = Number(e.target.value);
                        setCityIdx(idx);
                        setBarangay(currentProvince?.cities[idx]?.barangays[0] || "");
                      }}
                      className="w-full border border-slate-300 rounded-lg px-3 py-2.5 text-xs md:text-sm bg-white"
                    >
                      {currentProvince?.cities.map((c, i) => (
                        <option key={c.city} value={i}>
                          {c.city}
                        </option>
                      ))}
                    </select>

                    <select
                      value={barangay}
                      onChange={(e) => setBarangay(e.target.value)}
                      className="w-full border border-slate-300 rounded-lg px-3 py-2.5 text-xs md:text-sm bg-white"
                    >
                      {currentCity?.barangays.map((b) => (
                        <option key={b} value={b}>
                          Brgy. {b}
                        </option>
                      ))}
                    </select>
                  </div>

                  <div className="grid grid-cols-1 sm:grid-cols-2 gap-2.5">
                    <input
                      value={streetLine}
                      onChange={(e) => setStreetLine(e.target.value)}
                      placeholder="House No. / Street / Subdivision"
                      className="w-full border border-slate-300 rounded-lg px-3 py-2.5 text-xs md:text-sm"
                    />
                    <input
                      value={landmark}
                      onChange={(e) => setLandmark(e.target.value)}
                      placeholder="Landmark (optional)"
                      className="w-full border border-slate-300 rounded-lg px-3 py-2.5 text-xs md:text-sm"
                    />
                  </div>
                </section>

                {/* 3. Delivery Option */}
                <section className="bg-white rounded-xl md:rounded-2xl p-4 md:p-5 border border-slate-200 space-y-2.5">
                  <h2 className="text-xs md:text-sm font-bold text-slate-700 uppercase">
                    3. Delivery Option
                  </h2>
                  <div className="grid grid-cols-1 sm:grid-cols-2 gap-2.5">
                    {SHIPPING_OPTIONS.map((opt) => (
                      <label
                        key={opt.id}
                        className={`flex items-center justify-between p-3 rounded-xl border cursor-pointer text-xs md:text-sm transition ${
                          fulfillmentMethod === opt.id
                            ? "border-[#292C6A] bg-indigo-50/50"
                            : "border-slate-200 hover:border-slate-300"
                        }`}
                      >
                        <div className="flex items-center gap-2.5">
                          <input
                            type="radio"
                            name="shipping"
                            checked={fulfillmentMethod === opt.id}
                            onChange={() => setFulfillmentMethod(opt.id)}
                            className="accent-[#292C6A]"
                          />
                          <div>
                            <p className="font-semibold text-slate-900">{opt.label}</p>
                            <p className="text-[11px] text-slate-500">{opt.eta}</p>
                          </div>
                        </div>
                        <span className="font-bold text-[#292C6A] shrink-0 ml-2">
                          {opt.fee === 0 ? "FREE" : formatPHP(opt.fee)}
                        </span>
                      </label>
                    ))}
                  </div>
                </section>

                {/* 4. Payment Method */}
                <section className="bg-white rounded-xl md:rounded-2xl p-4 md:p-5 border border-slate-200 space-y-2.5">
                  <h2 className="text-xs md:text-sm font-bold text-slate-700 uppercase">
                    4. Payment Method
                  </h2>
                  <div className="grid grid-cols-2 sm:grid-cols-4 gap-2.5">
                    {[
                      { id: "gcash", label: "GCash" },
                      { id: "maya", label: "Maya" },
                      { id: "qrph", label: "QR Ph" },
                      { id: "cod", label: "Cash on Delivery" },
                    ].map((ch) => {
                      const disabled = ch.id === "cod" && isCodBlocked;
                      return (
                        <button
                          key={ch.id}
                          type="button"
                          disabled={disabled}
                          onClick={() => setPaymentChannel(ch.id)}
                          className={`p-3 rounded-xl border text-xs md:text-sm font-semibold text-left transition ${
                            paymentChannel === ch.id
                              ? "border-[#292C6A] bg-[#292C6A] text-white"
                              : disabled
                                ? "border-slate-200 bg-slate-100 text-slate-400 cursor-not-allowed"
                                : "border-slate-200 bg-white text-slate-800 hover:border-[#292C6A] cursor-pointer"
                          }`}
                        >
                          {ch.label}
                        </button>
                      );
                    })}
                  </div>
                  {isCodBlocked && (
                    <p className="text-xs text-amber-700 bg-amber-50 p-2.5 rounded-lg">
                      COD is disabled for orders above ₱3,000.00 to reduce RTS risk on high-ticket
                      collectibles.
                    </p>
                  )}
                </section>
              </div>

              {/* Right Column: Sticky Order Summary */}
              <section className="lg:col-span-4 lg:sticky lg:top-24 bg-white rounded-xl md:rounded-2xl p-4 md:p-5 border border-slate-200 space-y-3 shadow-xs">
                <h2 className="text-xs md:text-sm font-bold uppercase tracking-wide text-slate-700">
                  Payment Summary
                </h2>
                <div className="space-y-2 text-xs md:text-sm">
                  <div className="flex justify-between text-slate-600">
                    <span>Items Subtotal</span>
                    <span>{formatPHP(cart.subtotal_php)}</span>
                  </div>
                  {Number(cart.promo_discount_php) > 0 && (
                    <div className="flex justify-between text-emerald-700 font-semibold">
                      <span>B2G1 Discount</span>
                      <span>-{formatPHP(cart.promo_discount_php)}</span>
                    </div>
                  )}
                  <div className="flex justify-between text-slate-600">
                    <span>Shipping ({selectedShipping.label})</span>
                    <span>{formatPHP(selectedShipping.fee)}</span>
                  </div>
                </div>
                <div className="pt-3 border-t border-slate-100 flex lg:flex-col justify-between items-center lg:items-stretch gap-3">
                  <div className="lg:flex lg:justify-between lg:items-baseline">
                    <p className="text-[10px] md:text-xs text-slate-500">12% VAT Included</p>
                    <p className="text-base md:text-xl font-bold text-[#292C6A]">
                      {formatPHP(checkoutGrandTotal)}
                    </p>
                  </div>
                  <button
                    disabled={isSubmitting || cart.selected_count === 0}
                    onClick={handlePlaceOrder}
                    className="bg-[#292C6A] hover:bg-[#1e2154] disabled:bg-slate-300 text-white text-xs md:text-sm font-bold px-6 py-3 rounded-xl transition cursor-pointer"
                  >
                    {isSubmitting ? "Placing..." : "Place Order"}
                  </button>
                </div>
              </section>
            </div>
          </main>
        )}

        {/* SCREEN 5: ORDERS, TRACKING TIMELINE & DEMO WEBHOOK SIMULATOR */}
        {activeTab === "orders" && (
          <main className="max-w-4xl mx-auto space-y-4">
            <h1 className="font-bold text-base md:text-xl text-[#292C6A]">My Orders</h1>

            {/* Shopee-style status tabs */}
            <div className="grid grid-cols-4 bg-white rounded-xl border border-slate-200 overflow-hidden shadow-2xs">
              {(
                [
                  { id: "to_pay", label: "To Pay" },
                  { id: "to_ship", label: "To Ship" },
                  { id: "to_receive", label: "To Receive" },
                  { id: "completed", label: "Completed" },
                ] as const
              ).map((t) => (
                <button
                  key={t.id}
                  onClick={() => setOrderTab(t.id)}
                  className={`py-3 text-[11px] md:text-sm font-semibold border-b-2 transition cursor-pointer ${
                    orderTab === t.id
                      ? "border-[#292C6A] text-[#292C6A] bg-indigo-50/40"
                      : "border-transparent text-slate-500 hover:text-slate-800"
                  }`}
                >
                  {t.label}
                </button>
              ))}
            </div>

            {orders.length === 0 ? (
              <div className="bg-white rounded-2xl p-8 text-center border border-slate-200 text-xs md:text-sm text-slate-500">
                No orders in this status tab yet.
              </div>
            ) : (
              <div className="space-y-4">
                {orders.map((order) => (
                  <div
                    key={order.order_no}
                    className="bg-white rounded-xl md:rounded-2xl p-4 md:p-5 border border-slate-200 space-y-3 shadow-2xs"
                  >
                    <div className="flex items-center justify-between border-b border-slate-100 pb-2.5">
                      <div>
                        <p className="text-xs md:text-sm font-bold text-slate-900">
                          {order.order_no}
                        </p>
                        <p className="text-[10px] md:text-xs text-slate-500">
                          ERP Sync:{" "}
                          <span className="font-semibold uppercase text-indigo-700">
                            {order.erp_sync_status}
                          </span>
                          {order.erp_order_id ? ` (${order.erp_order_id})` : ""}
                        </p>
                      </div>
                      <span className="text-[10px] md:text-xs font-bold uppercase px-2.5 py-1 rounded-md bg-indigo-50 text-[#292C6A]">
                        {order.status.replaceAll("_", " ")}
                      </span>
                    </div>

                    {/* Line items & 12% PH VAT transparency */}
                    <div className="space-y-1.5">
                      {order.items.map((item) => (
                        <div key={item.sku} className="flex justify-between text-xs md:text-sm">
                          <span className="text-slate-700 line-clamp-1">
                            {item.qty}x {item.title}
                          </span>
                          <span className="font-semibold shrink-0 ml-2">
                            {formatPHP(item.line_total_php)}
                          </span>
                        </div>
                      ))}
                    </div>

                    <div className="bg-slate-50 rounded-lg p-2.5 text-[11px] md:text-xs text-slate-600 flex flex-wrap justify-between gap-2">
                      <span>
                        Vatable: {formatPHP(order.vatable_sales_php)} • 12% VAT:{" "}
                        {formatPHP(order.vat_amount_php)}
                      </span>
                      <span className="font-bold text-slate-900 text-xs md:text-sm">
                        {formatPHP(order.grand_total_php)}
                      </span>
                    </div>

                    {/* Normalized PH Courier Tracking Timeline */}
                    {order.shipment && (
                      <div className="border-t border-slate-100 pt-2.5 space-y-2">
                        <p className="text-xs font-bold text-slate-800 flex items-center gap-1.5">
                          <Truck className="w-4 h-4 text-[#292C6A]" />
                          {order.shipment.courier.toUpperCase()} • {order.shipment.waybill_no}
                        </p>
                        <div className="space-y-1.5 pl-3 border-l-2 border-indigo-200">
                          {order.shipment.events.map((ev, idx) => (
                            <div key={idx} className="text-xs">
                              <p className="font-semibold text-slate-800">{ev.description}</p>
                              <p className="text-[11px] text-slate-500">{ev.location}</p>
                            </div>
                          ))}
                        </div>
                      </div>
                    )}

                    {/* Built-in Demo Simulator controls */}
                    <div className="pt-2.5 border-t border-dashed border-slate-200 flex flex-wrap gap-2">
                      {order.status === "pending_payment" && order.payment && (
                        <button
                          onClick={() => simulatePaymentPaid(order.payment!.provider_ref)}
                          className="text-xs font-semibold bg-emerald-600 hover:bg-emerald-700 text-white px-3 py-2 rounded-lg flex items-center gap-1.5 transition cursor-pointer"
                        >
                          <CheckCircle2 className="w-4 h-4" />
                          Simulate {order.payment.channel.toUpperCase()} Paid
                        </button>
                      )}

                      {order.status === "paid" && (
                        <button
                          onClick={() => simulateWarehousePack(order.order_no)}
                          className="text-xs font-semibold bg-[#292C6A] hover:bg-[#1e2154] text-white px-3 py-2 rounded-lg flex items-center gap-1.5 transition cursor-pointer"
                        >
                          <PackageCheck className="w-4 h-4" />
                          Simulate ERP Sync &amp; Pack
                        </button>
                      )}

                      {order.status === "packing" && order.shipment && (
                        <button
                          onClick={() =>
                            simulateCourierEvent(
                              order.shipment!.waybill_no,
                              "in_transit",
                              "South Luzon Sorting Hub",
                              "Parcel picked up and departed Mandaluyong Hub"
                            )
                          }
                          className="text-xs font-semibold bg-indigo-600 hover:bg-indigo-700 text-white px-3 py-2 rounded-lg transition cursor-pointer"
                        >
                          Simulate Courier Pickup
                        </button>
                      )}

                      {(order.status === "shipped" || order.status === "out_for_delivery") &&
                        order.shipment && (
                          <button
                            onClick={() =>
                              simulateCourierEvent(
                                order.shipment!.waybill_no,
                                "delivered",
                                "Buyer Delivery Address",
                                "Delivered and signed by recipient"
                              )
                            }
                            className="text-xs font-semibold bg-emerald-600 hover:bg-emerald-700 text-white px-3 py-2 rounded-lg transition cursor-pointer"
                          >
                            Simulate Delivered
                          </button>
                        )}
                    </div>
                  </div>
                ))}
              </div>
            )}
          </main>
        )}

        {/* SCREEN 6: ME & ERP OUTBOX MONITOR */}
        {activeTab === "me" && (
          <main className="max-w-4xl mx-auto space-y-4">
            <div className="bg-white rounded-xl md:rounded-2xl p-5 border border-slate-200 shadow-2xs">
              <h1 className="font-bold text-base md:text-xl text-[#292C6A]">
                Architecture &amp; ERP Sync Monitor
              </h1>
              <p className="text-xs md:text-sm text-slate-600 mt-1">
                Live view of the transactional outbox queue decoupling the storefront from the
                back-office ERP.
              </p>
            </div>

            <div className="bg-white rounded-xl md:rounded-2xl p-5 border border-slate-200 space-y-3 shadow-2xs">
              <h2 className="text-xs md:text-sm font-bold uppercase text-slate-700">
                ERP Outbox Events ({outbox.length})
              </h2>
              {outbox.length === 0 ? (
                <p className="text-xs md:text-sm text-slate-500">
                  Place and pay for an order to see asynchronous ERP sync events appear here.
                </p>
              ) : (
                <div className="space-y-2.5">
                  {outbox.map((ev) => (
                    <div
                      key={ev.id}
                      className="p-3 rounded-xl bg-slate-50 border border-slate-200 text-xs md:text-sm"
                    >
                      <div className="flex justify-between font-semibold">
                        <span>{ev.event_type}</span>
                        <span
                          className={
                            ev.status === "synced" ? "text-emerald-700" : "text-amber-700"
                          }
                        >
                          {ev.status.toUpperCase()}
                        </span>
                      </div>
                      <p className="text-[11px] md:text-xs text-slate-500 mt-1 font-mono break-all">
                        {JSON.stringify(ev.payload)}
                      </p>
                    </div>
                  ))}
                </div>
              )}
            </div>
          </main>
        )}
      </div>

      {/* RESPONSIVE VARIANT PICKER — Bottom Sheet on Mobile / Centered Modal on Desktop */}
      {activeProduct && selectedVariant && (
        <div
          onClick={() => setActiveProduct(null)}
          className="fixed inset-0 z-40 bg-black/50 flex items-end md:items-center justify-center md:p-4"
        >
          <div
            onClick={(e) => e.stopPropagation()}
            className="w-full max-w-md md:max-w-lg bg-white rounded-t-2xl md:rounded-2xl p-4 md:p-6 space-y-4 max-h-[85vh] overflow-y-auto shadow-2xl"
          >
            <div className="flex gap-3.5 items-start">
              <img
                src={activeProduct.image_url || "https://placehold.co/160x160"}
                alt={activeProduct.name}
                className="w-20 h-20 md:w-24 md:h-24 rounded-xl object-cover bg-slate-100 shrink-0"
              />
              <div className="flex-1">
                <div className="flex justify-between items-start gap-2">
                  <h2 className="font-bold text-sm md:text-base text-slate-900 leading-snug">
                    {activeProduct.name}
                  </h2>
                  <button
                    onClick={() => setActiveProduct(null)}
                    className="text-slate-400 hover:text-slate-700 cursor-pointer"
                  >
                    <X className="w-5 h-5" />
                  </button>
                </div>
                <p className="text-base md:text-lg font-bold text-[#292C6A] mt-1">
                  {formatPHP(
                    isB2BMode && selectedVariant.b2b_price_php
                      ? selectedVariant.b2b_price_php
                      : selectedVariant.price_php
                  )}
                  <span className="text-[10px] md:text-xs font-normal text-slate-500 ml-1">
                    (12% VAT incl.)
                  </span>
                </p>
                <p className="text-[11px] md:text-xs text-slate-500">
                  SKU: {selectedVariant.sku}
                  {selectedVariant.eta_label ? ` • ${selectedVariant.eta_label}` : ""}
                </p>
              </div>
            </div>

            {/* Collector box-condition warning banner */}
            {activeProduct.condition_note && (
              <div className="bg-amber-50 border border-amber-200 rounded-lg p-2.5 flex gap-2 text-[11px] md:text-xs text-amber-900">
                <AlertTriangle className="w-4 h-4 shrink-0 text-amber-600 mt-0.5" />
                <span>{activeProduct.condition_note}</span>
              </div>
            )}

            {/* Variant selection pills */}
            <div>
              <p className="text-xs font-bold text-slate-700 mb-2">Select Variant</p>
              <div className="flex flex-wrap gap-2">
                {activeProduct.variants.map((v) => (
                  <button
                    key={v.id}
                    onClick={() => {
                      setSelectedVariant(v);
                      setSheetQty(1);
                    }}
                    className={`px-3 py-1.5 rounded-lg text-xs font-semibold border transition cursor-pointer ${
                      selectedVariant.id === v.id
                        ? "border-[#292C6A] bg-[#292C6A] text-white"
                        : "border-slate-200 bg-slate-50 text-slate-800 hover:border-[#292C6A]"
                    }`}
                  >
                    {v.variant_label}
                  </button>
                ))}
              </div>
            </div>

            {/* Live stock badge and integer quantity stepper OR Restock Alert capture */}
            {selectedVariant.is_purchasable ? (
              <>
                <div className="flex items-center justify-between pt-1">
                  <div>
                    <p className="text-xs font-bold text-slate-700">Quantity</p>
                    <p className="text-[11px] text-slate-500">
                      {selectedVariant.effective_ribbon === "preorder"
                        ? "Pre-Order Allocation Open"
                        : selectedVariant.low_stock_alert
                          ? `Only ${selectedVariant.free_qty} left in stock`
                          : `${selectedVariant.free_qty} available`}
                    </p>
                  </div>
                  <div className="flex items-center gap-2">
                    <button
                      onClick={() => setSheetQty((q) => Math.max(1, q - 1))}
                      className="w-8 h-8 rounded-lg border border-slate-300 flex items-center justify-center hover:bg-slate-50 cursor-pointer"
                    >
                      <Minus className="w-4 h-4" />
                    </button>
                    <span className="w-6 text-center text-sm font-bold">{sheetQty}</span>
                    <button
                      onClick={() =>
                        setSheetQty((q) =>
                          selectedVariant.effective_ribbon === "preorder"
                            ? q + 1
                            : Math.min(selectedVariant.free_qty, q + 1)
                        )
                      }
                      className="w-8 h-8 rounded-lg border border-slate-300 flex items-center justify-center hover:bg-slate-50 cursor-pointer"
                    >
                      <Plus className="w-4 h-4" />
                    </button>
                  </div>
                </div>

                {/* Add to Cart & Buy Now CTA row */}
                <div className="grid grid-cols-2 gap-2.5 pt-2">
                  <button
                    onClick={() => handleAddToCart(false)}
                    className="border border-[#292C6A] text-[#292C6A] hover:bg-indigo-50 font-bold text-xs md:text-sm py-3 rounded-xl transition cursor-pointer"
                  >
                    Add to Cart
                  </button>
                  <button
                    onClick={() => handleAddToCart(true)}
                    className="bg-[#292C6A] hover:bg-[#1e2154] text-white font-bold text-xs md:text-sm py-3 rounded-xl transition cursor-pointer"
                  >
                    Buy Now
                  </button>
                </div>
              </>
            ) : (
              <div className="bg-slate-50 border border-slate-200 rounded-xl p-3 space-y-2">
                <p className="text-xs font-bold text-rose-600 flex items-center gap-1">
                  <Bell className="w-3.5 h-3.5" /> Out of Stock — Notify Me on Restock
                </p>
                <div className="flex gap-2">
                  <input
                    value={restockContact}
                    onChange={(e) => setRestockContact(e.target.value)}
                    placeholder="Email or mobile number"
                    className="flex-1 border border-slate-300 rounded-lg px-3 py-2 text-xs bg-white"
                  />
                  <button
                    onClick={handleRestockSubscribe}
                    className="bg-[#292C6A] text-white text-xs font-bold px-3.5 py-2 rounded-lg cursor-pointer"
                  >
                    Notify
                  </button>
                </div>
              </div>
            )}
          </div>
        </div>
      )}

      {/* MOBILE-ONLY PERSISTENT 5-TAB SHOPEE-PATTERN BOTTOM NAVIGATION */}
      <nav className="md:hidden fixed bottom-0 left-0 right-0 bg-white border-t border-slate-200 grid grid-cols-5 py-2 z-30">
        {navItems.map((nav) => {
          const Icon = nav.icon;
          const isActive = activeTab === nav.id || (activeTab === "checkout" && nav.id === "cart");
          return (
            <button
              key={nav.id}
              onClick={() => setActiveTab(nav.id)}
              className={`flex flex-col items-center gap-0.5 text-[10px] font-semibold relative ${
                isActive ? "text-[#292C6A]" : "text-slate-400"
              }`}
            >
              <div className="relative">
                <Icon className="w-5 h-5" />
                {nav.id === "cart" && cart.items.length > 0 && (
                  <span className="absolute -top-1.5 -right-2 bg-rose-600 text-white text-[9px] font-bold px-1.5 rounded-full">
                    {cart.items.length}
                  </span>
                )}
              </div>
              <span>{nav.label}</span>
            </button>
          );
        })}
      </nav>
    </div>
  );
}