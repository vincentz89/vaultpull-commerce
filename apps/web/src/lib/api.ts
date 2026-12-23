const API_BASE = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";

export interface Variant {
  id: number;
  sku: string;
  barcode: string | null;
  variant_label: string;
  uom_pack_size: number;
  price_php: string;
  b2b_price_php: string | null;
  free_qty: number;
  low_stock_alert: boolean;
  is_purchasable: boolean;
  effective_ribbon: string | null;
  eta_label: string | null;
}

export interface ProductCard {
  id: number;
  slug: string;
  name: string;
  category_slug: string;
  franchise: string;
  condition_note: string | null;
  image_url: string | null;
  promo_tags: string[];
  min_price_php: string;
  max_price_php: string;
  variants: Variant[];
}

export interface CartItem {
  id: number;
  variant_id: number;
  slug: string;
  title: string;
  variant_label: string;
  image_url: string | null;
  price_php: string;
  qty: number;
  max_qty: number;
  is_selected: boolean;
  is_b2g1: boolean;
  line_total_php: string;
}

export interface CartResponse {
  items: CartItem[];
  selected_count: number;
  subtotal_php: string;
  promo_discount_php: string;
  estimated_total_php: string;
}

export interface PHRegion {
  region: string;
  provinces: {
    province: string;
    cities: {
      city: string;
      postal_code: string;
      sameday_eligible: boolean;
      barangays: string[];
    }[];
  }[];
}

export interface OrderRecord {
  order_no: string;
  status: string;
  fulfillment_method: string;
  grand_total_php: string;
  vatable_sales_php: string;
  vat_amount_php: string;
  erp_order_id: string | null;
  erp_sync_status: string;
  payment: { channel: string; provider_ref: string; status: string } | null;
  shipment: {
    courier: string;
    waybill_no: string;
    current_status: string;
    events: { status: string; location: string; description: string; event_at: string }[];
  } | null;
  items: { sku: string; title: string; qty: number; line_total_php: string }[];
  created_at: string;
}

export interface OutboxRecord {
  id: number;
  event_type: string;
  payload: Record<string, unknown>;
  status: string;
  attempts: number;
  created_at: string;
}

// Persist an anonymous session token in localStorage for frictionless guest cart and checkout
export function getSessionToken(): string {
  if (typeof window === "undefined") return "ssr-session";
  let token = localStorage.getItem("vp_session_token");
  if (!token) {
    token = `sess_${crypto.randomUUID()}`;
    localStorage.setItem("vp_session_token", token);
  }
  return token;
}

// Generic fetch wrapper that attaches session headers and surfaces FastAPI error details
export async function apiFetch<T>(path: string, options: RequestInit = {}): Promise<T> {
  const headers = new Headers(options.headers);
  headers.set("Content-Type", "application/json");
  headers.set("X-Session-Token", getSessionToken());

  const res = await fetch(`${API_BASE}${path}`, {
    ...options,
    headers,
    cache: "no-store",
  });

  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: "Request failed" }));
    throw new Error(err.detail || `HTTP ${res.status}`);
  }
  return res.json() as Promise<T>;
}